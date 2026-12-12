"""Pack-time wrist rotations. No interpolation of fingers or mesh vertices."""

import numpy as np
from scipy.spatial.transform import Rotation, Slerp


# Pinhole fit to the 20 constant bone lengths in 关节.npz across 635 frames.
# 960 / wrist_z in glove_pack is a depth-test scale, not the camera focal length.
CENTER = np.array([640.0, 360.0])
FOCAL = 817.778
# R316–324, fitted offline to wrist-relative acceleration and changes in
# angular speed of the 21 joints. Pin R315, R319 (visible web) and R325.
# Camera-space rotation vectors in degrees, as in POSES below.
FACE_TURN = (
    (-1.632, 3.465, -0.506),
    (-1.942, 4.703, -5.135),
    (-1.794, 3.428, -3.837),
    (0, 0, 0),
    (2.594, -4.100, -3.286),
    (6.290, -7.430, -8.540),
    (3.607, -5.952, -6.946),
    (2.931, -1.646, -3.700),
    (2.901, -0.548, -1.500),
)

# Blender wrist-pivot deltas for this performance, exported as camera-space
# rotation vectors in degrees (not Euler angles). Columns: frame, R, L.
# The V and elbow are one continuous transition. Identity keys pin the joins.
REST = (0, 0, 0)
POSES = (
    (
        (118, REST, REST),
        (132, (-2.965, 22.178, 5.324), (-10.4034, -29.0419, -8.505)),
        (153, (31.901, -15.0232, -10.0303), (41.1709, -26.152, -10.484)),
        (164, REST, REST),
    ),
    (
        (409, REST, REST),
        (419, (-2.9612, -36.3284, -14.1130), (-14.0744, 29.3479, 11.5305)),
        (427, REST, REST),
    ),
)


def _camera(p):
    xyz = p.astype(float)
    xyz[..., :2] = (xyz[..., :2] - CENTER) * xyz[..., 2:] / FOCAL
    return xyz


def correction(hand):
    """Return per-frame, per-hand transforms shared by cels and palm bearings."""
    turn = np.tile(np.eye(3), (len(hand), 2, 1, 1))
    for keys in POSES:
        for (start, *a), (stop, *b) in zip(keys, keys[1:]):
            # Ease the added offset, not the motion already in the take.
            phase = np.arange(stop - start) / (stop - start)
            times = 0.5 - 0.5 * np.cos(np.pi * phase)
            for side in range(2):
                endpoints = Rotation.from_rotvec([a[side], b[side]], degrees=True)
                rotations = Slerp([0, 1], endpoints)(times)
                turn[start:stop, side] = rotations.inv().as_matrix()
    turn[316:325, 0] = Rotation.from_rotvec(FACE_TURN, degrees=True).inv().as_matrix()
    return turn


def rotate(points, wrist, turn):
    """Apply the same rigid transform to wrist-relative mesh or joint samples."""
    region = np.any(turn != np.eye(3), axis=(-2, -1))
    origin = wrist[region][:, None].astype(float)
    pivot = _camera(origin)
    xyz = (_camera(points[region] + origin) - pivot) @ turn[region] + pivot
    xyz[..., :2] = CENTER + FOCAL * xyz[..., :2] / xyz[..., 2:]
    points[region] = xyz - origin


def palm_offsets(hand, turn):
    """Wrist to middle knuckle, in the same projection as the exported glove."""
    palms = hand[:, :, 9:10] - hand[:, :, :1]
    rotate(palms, hand[:, :, 0], turn)
    return palms[:, :, 0, :2]
