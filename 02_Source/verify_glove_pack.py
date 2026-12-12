"""Offline hand-motion checks in source pixels, before sleeve binding."""

from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

import glove_fist
import glove_turn
from wrist_stabilize import stabilize


DATA = Path(__file__).resolve().parents[1] / "03_Assets" / "Motion"


def acceleration(points):
    second = np.diff(points[..., :2], n=2, axis=0)
    return np.sqrt(np.mean(np.sum(second**2, axis=-1), axis=1))


def bone_lengths(joints):
    parents = [0, 1, 2, 3, 0, 5, 6, 7, 0, 9, 10, 11, 0, 13, 14, 15, 0, 17, 18, 19]
    xyz = glove_turn._camera(joints)
    return np.linalg.norm(xyz[:, 1:] - xyz[:, parents], axis=-1)


def crossings(xyz, faces):
    """Count non-adjacent triangle pairs with a transverse edge/face crossing."""
    triangles = xyz[faces]
    centres = triangles.mean(axis=1)
    radius = np.linalg.norm(triangles - centres[:, None], axis=-1).max()
    i, j = cKDTree(centres).query_pairs(2 * radius, output_type="ndarray").T
    separate = ~(faces[i, :, None] == faces[j, None, :]).any(axis=(1, 2))
    a, b = triangles[i[separate]], triangles[j[separate]]

    def pierces(edges, target):
        # Signed tetrahedron volumes. The ends must straddle the face, and
        # the three edges of that face must wind the same way around the ray.
        start = edges[:, :, None]
        end = np.roll(start, 1, axis=1)
        normal = np.cross(target[:, 1] - target[:, 0], target[:, 2] - target[:, 0])
        heights = ((edges - target[:, :1]) * normal[:, None]).sum(-1)
        straddle = heights * np.roll(heights, 1, axis=1) < 0
        vectors = target[:, None] - start
        signs = (np.cross(vectors, np.roll(vectors, 1, axis=2)) * (end - start)).sum(-1)
        inside = (signs > 0).all(axis=2) | (signs < 0).all(axis=2)
        return (straddle & inside).any(axis=1)

    return np.count_nonzero(pierces(a, b) | pierces(b, a))


def check_fist(side, joints, points, weld, faces, kind, axis):
    xyz = glove_turn._camera(joints[glove_fist.SPAN])
    basis = glove_fist._basis(xyz, side)
    local = (xyz - xyz[:, :1]) @ basis
    posed, _ = glove_fist._pose(local)
    rest = local[:, 1:].reshape(posed.shape)
    np.testing.assert_array_equal(posed[:, :, 0], rest[:, :, 0])

    def lengths(p):
        return np.linalg.norm(np.diff(p, axis=2), axis=-1)

    np.testing.assert_allclose(lengths(posed), lengths(rest), atol=1e-12, rtol=0)

    keep = np.unique(weld, return_index=True)[1]
    mesh = points[:, keep].copy()
    tri = weld[faces]
    glove_fist.articulate(mesh, joints, tri, side)
    changed = np.flatnonzero(np.any(mesh != points[:, keep], axis=(1, 2)))
    np.testing.assert_array_equal(changed, np.arange(410, 427))
    rim = axis[keep] < 0
    np.testing.assert_array_equal(mesh[:, rim], points[:, keep[rim]])
    n = glove_fist.KEY
    before, after = [
        crossings(glove_turn._camera(p + joints[n, 0]), tri[kind == 0])
        for p in (points[n, keep], mesh[n])
    ]
    print(f"{'RL'[side]}{n} intersecting face pairs: {before} -> {after}")
    assert after < before / 2
    points[glove_fist.SPAN] = mesh[glove_fist.SPAN][:, weld]


def check_turn():
    with np.load(DATA / "关节.npz") as data:
        hands = data["hand"]
        elbow = data["elbow"]
    turns = glove_turn.correction(hands)
    with np.load(DATA / "手套.npz") as data:
        wrists, verts, axes = data["wrist"], data["verts"], data["axis"]
        weld, faces, kind = data["weld"], data["tri"], data["kind"]
    np.testing.assert_array_equal(wrists, hands[:, :, 0])
    for s in range(2):
        points = verts[:, s] - wrists[:, s, None]
        stabilize(points, axes[s])
        original = points.copy()
        check_fist(s, hands[:, s], points, weld[s], faces[s], kind[s], axes[s])
        check_side(s, hands[:, s], elbow[:, s], points, turns[:, s], original)


def check_side(side, hand, elbow, points, turn, before):
    wrist = hand[:, 0]
    lengths = bone_lengths(hand)
    assert (np.ptp(lengths, axis=0) / lengths.mean(axis=0)).max() < 0.00003

    np.testing.assert_allclose(np.linalg.det(turn), 1, atol=1e-12)
    joints = hand - wrist[:, None]
    glove_turn.rotate(joints, wrist, turn)
    corrected = joints.astype(float) + wrist[:, None]
    np.testing.assert_allclose(bone_lengths(corrected), lengths, rtol=0, atol=1e-7)
    np.testing.assert_allclose(corrected[:, 0], wrist, rtol=0, atol=1e-10)
    # Check the elbow in camera space, not the foreshortened screen projection.
    def bend(pose):
        xyz = glove_turn._camera(pose[153])
        forearm = xyz[0] - glove_turn._camera(elbow[153])
        palm = xyz[9] - xyz[0]
        return np.degrees(np.arccos(
            (forearm @ palm) / (np.linalg.norm(forearm) * np.linalg.norm(palm))
        ))

    print(f"{'RL'[side]}153 bend: {bend(hand):.1f} -> {bend(corrected):.1f} deg")
    assert bend(corrected) < bend(hand) - 10

    glove_turn.rotate(points, wrist, turn)
    changed = np.zeros(len(points), bool)
    changed[119:164] = changed[410:427] = True
    if side == 0:
        changed[316:325] = True
        changed[319] = False
        assert np.max(Rotation.from_matrix(turn[316:325]).magnitude()) < np.deg2rad(13)
    np.testing.assert_array_equal(np.any(points != before, axis=(1, 2)), changed)
    raw, fixed = acceleration(before), acceleration(points)
    for start, end in [(118, 164), (409, 427)]:
        window = slice(start - 1, end)
        print(f"{'RL'[side]}{start}–{end} peak: {raw[window].max():.2f} -> {fixed[window].max():.2f} px")
        assert fixed[window].max() < max(7, raw[window].max() * 1.1)
    if side:
        return
    # Index zero is frame 1. Include both joins to catch displaced spikes.
    span = slice(314, 325)
    print(f"R315–325 peak: {raw[span].max():.2f} -> {fixed[span].max():.2f} px")
    assert fixed[span].max() < 0.65 * raw[span].max()
    assert max(fixed[314], fixed[324]) < 5


if __name__ == "__main__":
    check_turn()
