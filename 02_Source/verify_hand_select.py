"""Offline selection checks. With --hand-model, also checks the per-frame 3D fist path."""

import argparse
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np

from compare_hands import cels, model
import dance
import glove_pack
import glove_turn
import hand_direct
import hand_pose_library as poses
import hand_select
from hand_quality import paths


def check(renderer):
    with np.load(dance.DATA / "关节.npz") as joints:
        ref = dict(joints)
    hand = ref["hand"]
    _, arms = dance.retarget(ref, dance.torso_motion(ref)[0])
    path = dance.DATA / "手套.npz"

    def plan(decisions=None, take=hand, renderer=None):
        return hand_select.evaluate(path, take, ref["elbow"], arms, decisions, renderer)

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
    runs = [hand_direct.closure_runs(poses.extension(glove_turn._camera(hand[:, s]))) for s in (0, 1)]
    assert (388, 446) in runs[0] and (390, 472) in runs[1] and (582, 618) in runs[0]
    # An open hand and a sudden one-frame curl never form a run.
    assert hand_direct.closure_runs(np.array([[1, 1, 1, 1.]] * 9)) == []
    assert hand_direct.closure_runs(np.array([[.6] * 4] * 2 + [[1] * 4] * 7)) == []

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
    if renderer is None:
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

    chosen = plan(renderer=renderer)
    clips = chosen.report["clips"]
    runs = {k: v for k, v in clips.items() if v["name"] == "model-run"}
    picked = {k for k, v in runs.items() if v["selected"] == "model"}
    assert {"3d:R:388-446", "3d:L:390-472", "3d:R:582-618", "3d:L:583-627"} <= picked
    # Runs inside the keyed V, elbow and face clips stay 2D and are never rendered.
    for key in ("3d:R:163-167", "3d:L:114-121"):
        assert runs[key]["selected"] == "2d" and runs[key]["reason"] == "2d-clip" and "residual" not in runs[key]
    for key, clip in runs.items():
        side = "RL".index(key[3])
        have = {n for (s, n) in chosen.models if s == side}
        span = set(range(clip["first"], clip["last"] + 1))
        assert (span <= have) if clip["selected"] == "model" else not (span & have), key
        if clip["selected"] == "model":
            assert clip["residual"]["median"] <= hand_direct.MAX_RESIDUAL, key
            assert clip["crossings"] >= hand_direct.MIN_CROSSINGS and clip["peak"] <= 20, key
    assert chosen.report["credit"].startswith("LibHand")
    for cel, cuff in chosen.models.values():
        groups = list(paths(cel))
        assert groups[0] and cel.dtype == np.dtype("<i2") and cuff.dtype == np.dtype("<i2")
        assert cuff[0] > 0 and int(cuff[1]) >= 3
        body = np.concatenate(groups[0])
        assert -200 < body.min() and body.max() < 200

    # The same selection must be reproducible, from the cache and from a cold render,
    # and rolling one run back must only remove that run's 3D cels.
    again = plan(renderer=renderer)
    assert again.report == chosen.report
    assert all(np.array_equal(chosen.models[k][0], again.models[k][0]) for k in chosen.models)
    with TemporaryDirectory() as cold:
        fresh = hand_direct.Renderer(renderer.model, renderer.python, cold)
        xyz = glove_turn._camera(hand)
        jobs = [((s, n), hand_direct.params(xyz[n, s], chosen.turns[n, s], hand[n, s, 0], s))
                for s in (0, 1) for n in (419, 600)]
        out = fresh.render(jobs, [arms[n, s, 4] for (s, n), _ in jobs])
        for (s, n), _ in jobs:
            assert np.array_equal(out[s, n]["cel"], chosen.models[s, n][0]), (s, n)
            assert np.array_equal(out[s, n]["cuff"], chosen.models[s, n][1]), (s, n)
    back = plan(dict(signature=chosen.report["signature"], choices={"3d:R:388-446": "2d"}), renderer=renderer)
    assert {k for k in chosen.models} - {k for k in back.models} == {(0, n) for n in range(388, 447)}
    forced = plan(dict(signature=chosen.report["signature"], choices={"3d:R:163-167": "model"}), renderer=renderer)
    assert (0, 165) in forced.models and (0, 165) not in chosen.models
    with np.testing.assert_raises(ValueError):
        plan(dict(signature=chosen.report["signature"], choices={"3d:R:582-618": "mapped"}), renderer=renderer)

    both, plain = pack_model(path, arms, hand, chosen, auto)
    for s, part in enumerate(both):
        a, b = cels(part), cels(plain[s])
        for i, n in enumerate(MODEL_SAMPLES):
            assert (a[i] != b[i]) == ((s, n) in chosen.models), (s, n)
    print("3D fists: gates, rollback, reproducibility and packed cels OK")


MODEL_SAMPLES = [380, 395, 419, 440, 480, 600, 319, 153]


def pack_model(path, arms, hand, chosen, plain):
    frames = lambda selection: glove_pack.pack(path, arms, iter(MODEL_SAMPLES), selection=selection, hand=hand)
    return frames(chosen), frames(plain)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--hand-model", type=Path)
    parser.add_argument("--blender-python", type=Path)
    args = parser.parse_args()
    renderer = None
    if args.hand_model:
        renderer = hand_direct.Renderer(args.hand_model, args.blender_python, dance.here.parent / ".hand-cache")
    check(renderer)
