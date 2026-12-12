"""Run offline, optionally checking actual Cycles review artifacts too."""

import argparse
import json
from pathlib import Path
import sys

import numpy as np

from compare_hands import cels, model
import dance
import glove_pack
import glove_turn
import hand_pose_library as poses
import hand_select
from hand_quality import silhouette_delta


def check(folder):
    with np.load(dance.DATA / "关节.npz") as joints:
        ref = dict(joints)
    hand = ref["hand"]
    _, arms = dance.retarget(ref, dance.torso_motion(ref)[0])
    path = dance.DATA / "手套.npz"

    def plan(decisions=None, take=hand):
        return hand_select.evaluate(path, take, ref["elbow"], arms, decisions, folder)

    auto = plan()
    signature = auto.report["signature"]
    clips = auto.report["clips"]
    assert {k for k, v in clips.items() if v["selected"] == "mapped"} == {
        "R:119-163", "L:119-163", "R:316-324", "R:410-426", "L:410-426",
    }
    assert {k for k, v in clips.items() if v["render_candidate"]} == {
        "R:410-426", "L:410-426",
    }
    assert clips["R:552-555"]["key"] == 555 and clips["L:32-35"]["key"] == 32
    assert clips["R:316-324"]["mapped"]["peak"] < 15
    assert hand_select.recommend(poses.FIST, "fist", {"peak": 4}, {"peak": 12})[0] == "original"
    np.testing.assert_array_equal(auto.turns, glove_turn.correction(hand))
    np.testing.assert_array_equal(auto.turns[319, 0], np.eye(3))
    for n, name in [(132, "v"), (419, "fist"), (495, "open")]:
        for ratio in poses.extension(glove_turn._camera(hand[n])):
            assert poses.classify(ratio) == name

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
    current = model(dance.TARGET.read_text(encoding="utf-8"))
    for side, part in enumerate(packed):
        for k in (None, "cuff"):
            full = current["gloves"][side]
            frames = cels(full[k] if k else full)
            assert [frames[n] for n in indexes] == cels(part[k] if k else part)
    print("Auto, unknown take, stale data, single-hand rollback and player samples OK")

    if folder is not None:
        report = json.loads((folder / "report.json").read_text())
        assert report["signature"] == signature
        for key, entry in report["clips"].items():
            if not entry["render_candidate"]:
                continue
            assert len(entry["silhouette"]) == 17
            if "rejected" in entry:
                assert "approval" not in entry
                print(key, "rejected as a unit", entry["rejected"])
                continue
            choice = entry["approval"]
            with np.testing.assert_raises(ValueError):
                plan(dict(signature=signature, choices={key: choice + "0"}))
            selected = plan(dict(signature=signature, choices={key: choice}))
            assert len(selected.rendered) == 17
            np.testing.assert_array_equal(auto.turns, selected.turns)
            updated = pack(selected)
            s = "RL".index(key[0])
            assert updated[1 - s] == packed[1 - s]
            assert updated[s]["cuff"] == packed[s]["cuff"]
            assert cels(updated[s])[1] == selected.rendered[s, 419].tobytes()
            for n in range(410, 427):
                cel = np.frombuffer(cels(current["gloves"][s])[n], "<i2")
                assert silhouette_delta(cel, selected.rendered[s, n])["safe"]
            print(key, "approved cache replay OK")
    assert "bpy" not in sys.modules


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--review", type=Path)
    check(parser.parse_args().review)
