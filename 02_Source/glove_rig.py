"""Bind each welded glove to the 21 tracked landmarks in portrait pixels."""

from pathlib import Path

import numpy as np
from scipy.optimize import nnls

from glove_pack import _surface

MOTION = Path(__file__).resolve().parent.parent / "03_Assets" / "Motion"
# Open, separated fingers. Only the bind surface and its weights go to the player.
REST = (520, 528)
BASES = np.arange(1, 21, 4)


def _unproject(points):
    # Pinhole intrinsics recovered by minimizing bone length variance over all
    # 635 pairs of hands. Source xy are screen pixels and z is depth in metres.
    xyz = points.astype(np.float64)
    xyz[..., :2] = (xyz[..., :2] - [640, 360]) * xyz[..., 2:] / 817.7776
    return xyz


def _unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def _palm_space(side, landmarks, mesh):
    j = _unproject(landmarks)
    wrist = j[:, :1]
    y = _unit(j[:, 0] - j[:, 9])
    z = _unit(np.cross((1 - 2 * side) * (j[:, 17] - j[:, 5]), y))
    x = np.cross(y, z)
    frame = np.stack([x, y, z], axis=-1) * (90 / np.linalg.norm(j[0, 9] - j[0, 0]))
    return (j - wrist) @ frame, (_unproject(mesh) - wrist) @ frame


def _finger_poses(joints, bind, vertices, base):
    # Follow the palm, then apply only the swing needed to aim each successive
    # segment. This transports the roll of its parent, even at full extension.
    rotation = np.broadcast_to(np.eye(3), (len(joints), 3, 3))
    for i in range(base, base + 3):
        axis = bind[i + 1] - bind[i]
        a = _unit(rotation @ axis)
        b = _unit(joints[:, i + 1] - joints[:, i])
        x, y, z = np.cross(a, b).T
        zero = np.zeros_like(x)
        skew = np.stack([zero, -z, y, z, zero, -x, -y, x, zero], axis=1).reshape(
            -1, 3, 3
        )
        swing = np.eye(3) + skew + (skew @ skew) / (1 + (a * b).sum(1))[:, None, None]
        rotation = swing @ rotation
        delta = vertices - bind[i]
        dist = np.linalg.norm(
            delta - np.clip(delta @ axis / (axis @ axis), 0, 1)[:, None] * axis, axis=1
        )
        yield joints[:, i : i + 1] + delta @ rotation.transpose(0, 2, 1), dist


def _weights(joints, points, rest, axis):
    # Fit at the welded cage. A vertex may follow the palm and ONE finger.
    # Subdivision subsequently blends neighbouring weights at the webbing.
    bind, vertices = joints[rest], points[rest]
    sample = slice(None, None, 8)
    target = points[sample]
    weights = np.zeros((len(vertices), 16))
    weights[:, 0] = 1
    best = np.sum((target - vertices) ** 2, axis=(0, 2))
    palm = np.broadcast_to(vertices, target.shape)
    for finger, base in enumerate(BASES):
        moving, distances = zip(*_finger_poses(joints[sample], bind, vertices, base))
        d = np.stack(distances, axis=1)
        poses = np.stack([palm, *moving], axis=-1)
        for v in np.flatnonzero((axis > 0.012) & (d.min(1) < 33)):
            # Prefer adjacent joints when two bone motions are correlated.
            penalty = np.diag(
                np.r_[0, 0.16 * np.maximum(d[v] - 14, 0)] * np.sqrt(len(target))
            )
            model = np.vstack(
                [
                    (poses[:, v] - target[:, v, :, None]).reshape(-1, 4),
                    penalty,
                    np.full((1, 4), 1e4),
                ]
            )
            rhs = np.zeros(len(model))
            rhs[-1] = 1e4
            w, _ = nnls(model, rhs)
            w /= w.sum()
            cost = np.sum((model[:-1] @ w) ** 2)
            if cost < best[v]:
                best[v] = cost
                weights[v] = 0
                weights[v, 0] = w[0]
                weights[v, 1 + 3 * finger : 4 + 3 * finger] = w[1:]
    return weights


def build():
    rigs = []
    with np.load(MOTION / "关节.npz") as data:
        hands = data["hand"]
    with np.load(MOTION / "手套.npz") as mesh:
        vertices = mesh["verts"]
        for side, rest in enumerate(REST):
            weld = mesh["weld"][side]
            keep = np.unique(weld, return_index=True)[1]
            axis = mesh["axis"][side, keep]
            triangles = weld[mesh["tri"][side]]
            kind = mesh["kind"][side].copy()
            rgb = mesh["rgb"][side].astype(float)
            kind[(kind == 1) & (rgb[:, 0] - rgb[:, 2] < 10)] = 0
            surface, faces, materials = _surface(triangles, kind, axis)
            joints, points = _palm_space(side, hands[:, side], vertices[:, side, keep])
            weights = surface @ _weights(joints, points, rest, axis)
            indices = np.argsort(-weights, axis=1)[:, :4]
            values = np.take_along_axis(weights, indices, axis=1)
            values /= values.sum(axis=1, keepdims=True)
            rigs.append(
                dict(
                    bones=indices.ravel().tolist(),
                    weights=values.round(6).ravel().tolist(),
                    joints=joints[rest].round(5).tolist(),
                    vertices=(surface @ points[rest]).round(4).ravel().tolist(),
                    triangles=faces.ravel().tolist(),
                    materials=materials.tolist(),
                    axis=(surface @ axis).round(7).tolist(),
                )
            )
    return rigs
