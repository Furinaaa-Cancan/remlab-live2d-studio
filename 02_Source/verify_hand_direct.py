"""Per-frame fist render checks. Without --hand-model only the Blender-free geometry runs."""

import argparse
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np

import dance
import glove_turn
import hand_direct
import hand_pose_library as poses
from hand_quality import paths


def geometry(hand, turns):
    assert hand_direct.closure_runs(np.array([[1, 1, 1, 1.]] * 9)) == []
    assert hand_direct.closure_runs(np.array([[.6] * 4] * 2 + [[1] * 4] * 7)) == []
    assert hand_direct.closure_runs(np.array([[.6] * 4] * 6)) == [(0, 5)]
    # A single missed frame inside a fist keeps one run; a long gap splits it.
    broken = np.array([[.6] * 4] * 5 + [[1] * 4] + [[.6] * 4] * 5)
    assert hand_direct.closure_runs(broken) == [(0, 10)]
    xyz = glove_turn._camera(hand)
    for n in (6, 132, 419, 600):
        for s in (0, 1):
            p = hand_direct.params(xyz[n, s], turns[n, s], hand[n, s, 0], s)
            align = np.array(p["align"])
            np.testing.assert_allclose(align @ align.T, np.eye(3), atol=1e-9)
            assert abs(np.linalg.det(align) - 1) < 1e-9
            guide = np.array(p["guide"])
            assert guide.shape == (5, 3, 3)
            np.testing.assert_allclose(np.linalg.norm(guide, axis=-1), 1, atol=1e-9)
            assert np.isfinite(p["wrist"]).all() and abs(p["wrist"][2]) > 1
            # The key light is fixed in screen space whatever the palm does.
            np.testing.assert_allclose(align @ np.array(p["light"]), [-.44 if s else .44, .63, .64], atol=1e-9)
    # The wrist turn in the 2D cel and the 3D camera are the same matrix.
    a = hand_direct.params(xyz[419, 0], turns[419, 0], hand[419, 0, 0], 0)
    b = hand_direct.params(xyz[419, 0], np.eye(3), hand[419, 0, 0], 0)
    assert a["guide"] == b["guide"] and a["align"] != b["align"]
    # Joint reprojection is zero for the same joints and grows with a displaced hand.
    target = np.random.default_rng(0).normal(size=(20, 2)) * 40
    thumb_first = ((target - [hand_direct.LEFT, hand_direct.TOP]) * hand_direct.SCALE).reshape(5, 4, 2)
    worker = thumb_first[::-1].copy()  # the worker lists the little finger first
    assert hand_direct.reprojection(worker, target) < 1e-12
    assert hand_direct.reprojection(worker + 3 * hand_direct.SCALE, target) > .02
    print("Blender-free geometry OK")


def render(renderer, hand, turns, arms):
    xyz = glove_turn._camera(hand)
    jobs = [((s, n), hand_direct.params(xyz[n, s], turns[n, s], hand[n, s, 0], s))
            for n in (415, 419, 423) for s in (0, 1)]
    scales = [arms[n, s, 4] for (s, n), _ in jobs]
    out = renderer.render(jobs, scales)
    for (s, n), _ in jobs:
        result = out[s, n]
        target = (hand[n, s, 1:, :2] - hand[n, s, 0, :2]).astype(float)
        if n == 419:  # the keyed fist turn moves the joints too
            moved = (hand[n, s] - hand[n, s, :1]).astype(float)[None]
            glove_turn.rotate(moved, hand[n, s, 0][None], turns[n, s][None])
            target = moved[0, 1:, :2]
        error = hand_direct.reprojection(result["joints"], target)
        assert error < .25, (s, n, error)
        groups = list(paths(result["cel"]))
        body = np.concatenate(groups[0])
        assert body.min(0)[0] < 0 < body.max(0)[0] and body.min(0)[1] < 0 < body.max(0)[1], (s, n)
        assert -320 < body.min() and body.max() < 320
        assert result["cel"].dtype == np.dtype("<i2") and result["cuff"][0] > 0
    # A warm cache and a cold render return the same bytes.
    again = renderer.render(jobs, scales)
    with TemporaryDirectory() as cold:
        fresh = hand_direct.Renderer(renderer.model, renderer.python, cold).render(jobs, scales)
    for key in out:
        for name in ("cel", "cuff"):
            assert np.array_equal(out[key][name], again[key][name])
            assert np.array_equal(out[key][name], fresh[key][name]), (key, name)
    assert "bpy" not in sys.modules
    print("3D fist render: reprojection, wrist placement and reproducibility OK")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--hand-model", type=Path)
    parser.add_argument("--blender-python", type=Path)
    args = parser.parse_args()
    with np.load(dance.DATA / "关节.npz") as joints:
        ref = dict(joints)
    hand = ref["hand"]
    turns = glove_turn.correction(hand)
    assert poses.take_id(hand) == poses.TRACKMAKER
    geometry(hand, turns)
    if args.hand_model:
        _, arms = dance.retarget(ref, dance.torso_motion(ref)[0])
        render(hand_direct.Renderer(args.hand_model, args.blender_python,
                                    dance.here.parent / ".hand-cache"), hand, turns, arms)
