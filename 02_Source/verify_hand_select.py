"""Offline selection checks. With --hand-model, also checks the 3D library path."""

import argparse
from pathlib import Path
import sys

import numpy as np

from compare_hands import cels, model
import dance
import glove_pack
import glove_turn
import hand_model
import hand_pose_library as poses
import hand_select
from hand_quality import paths


def check(library):
    with np.load(dance.DATA / "关节.npz") as joints:
        ref = dict(joints)
    hand = ref["hand"]
    _, arms = dance.retarget(ref, dance.torso_motion(ref)[0])
    path = dance.DATA / "手套.npz"

    def plan(decisions=None, take=hand, lib=None):
        return hand_select.evaluate(path, take, ref["elbow"], arms, decisions, lib)

    auto = plan()
    signature = auto.report["signature"]
    clips = auto.report["clips"]
    assert {k for k, v in clips.items() if v["selected"] == "mapped"} == {
        "R:119-163", "L:119-163", "R:316-324", "R:410-426", "L:410-426",
    }
    assert clips["R:552-555"]["key"] == 555 and clips["L:32-35"]["key"] == 32
    assert clips["R:316-324"]["mapped"]["peak"] < 15
    assert hand_select.recommend(poses.FIST, "fist", {"peak": 4}, {"peak": 12})[0] == "original"
    np.testing.assert_array_equal(auto.turns, glove_turn.correction(hand))
    np.testing.assert_array_equal(auto.turns[319, 0], np.eye(3))
    assert not auto.models
    for n, name in [(132, "v"), (419, "fist"), (495, "open")]:
        for ratio in poses.extension(glove_turn._camera(hand[n])):
            assert poses.classify(ratio) == name
    runs = [hand_model.closure_runs(poses.extension(glove_turn._camera(hand[:, s]))) for s in (0, 1)]
    assert (388, 446) in runs[0] and (390, 472) in runs[1] and (582, 618) in runs[0]
    # An open hand and a sudden one-frame curl never form a run.
    assert hand_model.closure_runs(np.array([[1, 1, 1, 1.]] * 9)) == []
    assert hand_model.closure_runs(np.array([[.6] * 4] * 2 + [[1] * 4] * 7)) == []

    other = hand.copy()
    other[0, 0, 1, 0] += 1
    unknown = plan(take=other)
    assert not any(unknown.fists) and not np.any(unknown.turns != np.eye(3))
    for bad in [dict(signature="old", choices={}),
                dict(signature=signature, choices={"R:6-7": "mapped"}),
                dict(signature=signature, choices={"L:316-324": "mapped"})]:
        with np.testing.assert_raises(ValueError):
            plan(bad)

    override = plan(dict(signature=signature, choices={"R:410-426": "original"}))
    assert override.fists == [False, True]
    expected = auto.turns.copy()
    expected[poses.FIST.span, 0] = np.eye(3)
    np.testing.assert_array_equal(override.turns, expected)
    indexes = [409, 419, 427, 319, 153, 132, 195, 428]

    def pack(selection):
        return glove_pack.pack(path, arms, iter(indexes), selection=selection, hand=hand)

    packed, restored = pack(auto), pack(override)
    assert packed[1] == restored[1]
    assert [n for n, a, b in zip(indexes, cels(packed[0]), cels(restored[0])) if a != b] == [419]
    if library is None:
        # Frames outside every closed-fist run must equal the shipped player.
        current = model(dance.TARGET.read_text(encoding="utf-8"))
        for side, part in enumerate(packed):
            for k in (None, "cuff"):
                full = current["gloves"][side]
                frames = cels(full[k] if k else full)
                for i, n in enumerate(indexes):
                    if n in (319, 153, 132, 195):
                        assert frames[n] == cels(part[k] if k else part)[i], (side, n)
        print("2D selection, unknown take, stale data, single-hand rollback and player samples OK")
        return
    assert "bpy" not in sys.modules

    chosen = plan(lib=library)
    clips = chosen.report["clips"]
    picked = {k for k, v in clips.items() if v["name"] == "model-run" and v["selected"] == "model"}
    assert {"3d:R:388-446", "3d:L:390-472"} <= picked
    # Clear gap between followed and rejected runs, and a rejected run keeps 2D.
    for key, clip in clips.items():
        if clip["name"] != "model-run":
            continue
        median = clip["residual"]["median"]
        assert (clip["selected"] == "model") == (median <= hand_model.MAX_RESIDUAL), key
        assert all(abs(median - t) > .05 for t in (hand_model.MAX_RESIDUAL,)), key
        side = "RL".index(key[3])
        have = {n for (s, n) in chosen.models if s == side}
        span = set(range(clip["first"], clip["last"] + 1))
        assert (span <= have) if clip["selected"] == "model" else not (span & have), key
        assert clip["selected"] == "2d" or len(clip["views"]) <= 3
    assert clips["3d:R:582-618"]["selected"] == "2d" and clips["3d:R:582-618"]["review"]
    assert chosen.report["credit"].startswith("LibHand")
    for cel, cuff in chosen.models.values():
        groups = list(paths(cel))
        assert groups[0] and cel.dtype == np.dtype("<i2") and cuff.dtype == np.dtype("<i2")
        assert cuff[0] > 0 and int(cuff[1]) >= 3
        body = np.concatenate(groups[0])
        assert -200 < body.min() and body.max() < 200

    # The same selection must be reproducible, and rolling one run back must only
    # remove that run's 3D cels.
    again = plan(lib=library)
    assert again.report == chosen.report
    assert all(np.array_equal(chosen.models[k][0], again.models[k][0]) for k in chosen.models)
    back = plan(dict(signature=chosen.report["signature"], choices={"3d:R:388-446": "2d"}), lib=library)
    assert {k for k in chosen.models} - {k for k in back.models} == {(0, n) for n in range(388, 447)}
    forced = plan(dict(signature=chosen.report["signature"], choices={"3d:R:582-618": "model"}), lib=library)
    assert (0, 600) in forced.models and (0, 600) not in chosen.models
    with np.testing.assert_raises(ValueError):
        plan(dict(signature=chosen.report["signature"], choices={"3d:R:582-618": "mapped"}), lib=library)

    both, plain = pack_model(path, arms, hand, chosen, auto)
    for s, part in enumerate(both):
        a, b = cels(part), cels(plain[s])
        for i, n in enumerate(MODEL_SAMPLES):
            assert (a[i] != b[i]) == ((s, n) in chosen.models), (s, n)
    print("3D library: fit gates, rollback, reproducibility and packed cels OK")


MODEL_SAMPLES = [380, 395, 419, 440, 480, 600]


def pack_model(path, arms, hand, chosen, plain):
    frames = lambda selection: glove_pack.pack(path, arms, iter(MODEL_SAMPLES), selection=selection, hand=hand)
    return frames(chosen), frames(plain)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--hand-model", type=Path)
    parser.add_argument("--blender-python", type=Path)
    args = parser.parse_args()
    lib = None
    if args.hand_model:
        with np.load(dance.DATA / "关节.npz") as joints:
            ref = dict(joints)
        k = float(np.median(dance.retarget(ref, dance.torso_motion(ref)[0])[1][..., 4]))
        lib = hand_model.build(args.hand_model, args.blender_python, k, dance.here.parent / ".hand-cache")
    check(lib)
