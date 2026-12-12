"""Pose the two closed fists in palm space before rotating the wrists."""

import numpy as np
from scipy.spatial.transform import Rotation

import glove_turn


START, KEY, END = 409, 419, 427
SPAN = slice(START + 1, END)

# Direction guides at the contact key, not positions or bone lengths.
# Thumb through little finger, proximal to distal. Palm X points toward
# the index, Y up the palm, negative Z curls in toward the palm.
GUIDES = np.array([
    [(3, 18, -22), (-10, 10, -18), (-23, 4, 0)],
    [(1, 12, -25), (0, -21, -8), (-2, -10, 17)],
    [(1, 8, -30), (2, -23, -10), (2, -14, 17)],
    [(1, 6, -30), (3, -22, -8), (1, -10, 19)],
    [(0, 5, -24), (3, -16, -4), (5, -10, 14)],
], float)


def _unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def _basis(hand, side):
    y = _unit(hand[:, 9] - hand[:, 0])
    normal = _unit(np.cross(hand[:, 5] - hand[:, 17], y))
    return np.stack([np.cross(y, normal), y, (1 - 2 * side) * normal], axis=2)


def _weights(mesh, hand, tri):
    # Bind once across many poses. In a closed fist a vertex can be nearer
    # the neighbouring finger than its own joint. Include the palm as a
    # stationary influence; diffuse only across welded mesh edges.
    distances = []
    for j in range(1, 21):
        start = hand[:, 0 if j % 4 == 1 else j - 1, None]
        bone = hand[:, j, None] - start
        delta = mesh - start
        t = (delta * bone).sum(-1, keepdims=True) / (bone * bone).sum(-1, keepdims=True)
        residual = delta - np.clip(t, 0, 1) * bone
        distances.append(np.mean((residual**2).sum(-1), axis=0))
    labels = np.argmin(distances, axis=0) + 1
    labels[labels % 4 == 1] = 0
    weights = np.eye(21)[labels]
    i, j = tri.ravel(), np.roll(tri, 1, axis=1).ravel()
    for _ in range(3):
        total = np.zeros_like(weights)
        np.add.at(total, i, weights[j])
        np.add.at(total, j, weights[i])
        weights = 0.5 * (weights + total / total.sum(axis=1, keepdims=True))
    return weights[:, np.arange(1, 21).reshape(5, 4)[:, 1:]]


def _pose(hand):
    """Forward kinematics in palm space. Ease only the rotation offsets."""
    fingers = hand[:, 1:].reshape(-1, 5, 4, 3)
    bones = np.diff(fingers, axis=2)
    source = _unit(bones[KEY - SPAN.start])
    target = _unit(GUIDES)
    cross = np.cross(source, target)
    angle = np.arctan2(np.linalg.norm(cross, axis=-1), (source * target).sum(-1))
    axis = cross / np.maximum(np.linalg.norm(cross, axis=-1, keepdims=True), 1e-12)
    phase = np.interp(np.arange(SPAN.start, END), [START, KEY, END], [0, 1, 0])
    strength = 0.5 - 0.5 * np.cos(phase * np.pi)
    turns = strength[:, None, None, None] * angle[..., None] * axis
    matrices = Rotation.from_rotvec(turns.reshape(-1, 3)).as_matrix()
    matrices = matrices.reshape(*bones.shape, 3)
    moved = (matrices @ bones[..., None])[..., 0]
    posed = fingers.copy()
    posed[:, :, 1:] = fingers[:, :, :1] + np.cumsum(moved, axis=2)
    return posed, matrices


def articulate(points, joints, tri, side):
    """Deform only the welded finger mesh. Wrist-relative input, in place."""
    sample = slice(None, None, 16)
    hand = glove_turn._camera(joints)
    wrist = joints[:, :1]
    mesh = glove_turn._camera(points[sample] + wrist[sample])
    weights = _weights(mesh, hand[sample], tri)
    basis = _basis(hand[SPAN], side)
    origin = hand[SPAN, :1]
    local = (hand[SPAN] - origin) @ basis
    posed, rotations = _pose(local)
    fingers = local[:, 1:].reshape(posed.shape)
    xyz = glove_turn._camera(points[SPAN] + wrist[SPAN])
    rest = (xyz - origin) @ basis
    moved = rest.copy()
    for f in range(5):
        for b in range(3):
            weight = weights[:, f, b]
            use = weight > 0
            offset = rest[:, use] - fingers[:, f, b, None]
            rotated = offset @ rotations[:, f, b].transpose(0, 2, 1)
            delta = rotated + posed[:, f, b, None] - rest[:, use]
            moved[:, use] += weight[use, None] * delta
    use = weights.sum(axis=(1, 2)) > 0
    xyz = moved[:, use] @ basis.transpose(0, 2, 1) + origin
    xyz[..., :2] = glove_turn.CENTER + glove_turn.FOCAL * xyz[..., :2] / xyz[..., 2:]
    points[SPAN, use] = xyz - wrist[SPAN]
