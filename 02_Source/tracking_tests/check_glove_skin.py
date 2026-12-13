"""Run the real JS skinner against the source meshes and independent joint motions."""

import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from scipy.spatial.transform import Rotation

SOURCE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SOURCE))
import glove_rig as rig  # noqa: E402

DRIVER = """
const [side,poses]=JSON.parse(require('fs').readFileSync(0,'utf8'));
const hand=GloveSkin.create(side), stride=side.vertices.length;
const out=new Float32Array(poses.length*stride);
poses.forEach((pose,i)=>out.set(hand.deform(pose),stride*i));
process.stdout.write(Buffer.from(out.buffer));
"""


def deform(side, poses):
    js = (SOURCE / "glove_skin.js").read_text(encoding="utf-8")
    result = subprocess.run(
        ["node", "-e", js + DRIVER],
        input=json.dumps([side, poses.tolist()], allow_nan=False).encode(),
        stdout=subprocess.PIPE,
        check=True,
    )
    vertices = np.frombuffer(result.stdout, dtype=np.float32).reshape(len(poses), -1, 3)
    assert np.isfinite(vertices).all()
    return vertices


def check_motion(s, side, hands, mesh):
    weld = mesh["weld"][s]
    keep = np.unique(weld, return_index=True)[1]
    kind = mesh["kind"][s].copy()
    rgb = mesh["rgb"][s].astype(float)
    kind[(kind == 1) & (rgb[:, 0] - rgb[:, 2] < 10)] = 0
    surface, triangles, materials = rig._surface(
        weld[mesh["tri"][s]], kind, mesh["axis"][s, keep]
    )
    assert np.array_equal(triangles.ravel(), side["triangles"])
    assert np.array_equal(materials, side["materials"]) and set(side["materials"]) == {
        1,
        2,
    }
    joints, vertices = rig._palm_space(s, hands[:, s], mesh["verts"][:, s, keep])
    parent = np.arange(20)
    parent[::4] = 0
    lengths = np.linalg.norm(joints[:, 1:] - joints[:, parent], axis=2)
    assert lengths.std(axis=0).max() < 0.001
    # The wrist ring follows the forearm, which is bound separately at render time.
    palm = np.asarray(side["axis"]) >= 0.012
    holdout = np.arange(len(joints)) % 8 != 0
    result = deform(side, joints[holdout])
    error = np.array(
        [
            np.linalg.norm((out - surface @ target)[palm], axis=1)
            for out, target in zip(result, vertices[holdout])
        ]
    )
    median, p95 = np.percentile(error, [50, 95])
    assert median < 1 and p95 < 4, (median, p95)
    print(
        f"side {s}, {len(error)} held-out poses, palm and finger errors "
        f"median {median:.2f} px, p95 {p95:.2f} px"
    )


def check_independence(side):
    rest = np.asarray(side["joints"])
    vertices = np.asarray(side["vertices"]).reshape(-1, 3)
    poses = []
    for base in rig.BASES:
        for pivot in range(base, base + 3):
            pose = rest.copy()
            chain = slice(pivot + 1, base + 4)
            turn = Rotation.from_euler("x", 65, degrees=True)
            pose[chain] = rest[pivot] + turn.apply(rest[chain] - rest[pivot])
            poses.append(pose)
    movements = np.linalg.norm(deform(side, np.array(poses)) - vertices, axis=-1)
    tips = np.linalg.norm(vertices[:, None] - rest[None, 4::4], axis=-1) < 10
    for i, movement in enumerate(movements):
        assert movement[tips[:, i // 3]].mean() > 8
        assert movement[np.delete(tips, i // 3, axis=1).any(axis=1)].max() < 0.001
    # A continuous full palm roll, including edge-on views, upside down and scaled.
    rotation = Rotation.from_euler("y", np.arange(0, 361, 10), degrees=True)
    matrices = rotation.as_matrix().transpose(0, 2, 1) * 1.3
    bent = np.array(poses[-1])
    original = deform(side, bent[None])[0]
    actual = deform(side, bent @ matrices)
    np.testing.assert_allclose(actual, original @ matrices, atol=0.001)
    np.testing.assert_allclose(deform(side, rest[None])[0], vertices, atol=0.001)


if __name__ == "__main__":
    sides = rig.build()
    with (
        np.load(rig.MOTION / "关节.npz") as data,
        np.load(rig.MOTION / "手套.npz") as mesh,
    ):
        for s, side in enumerate(sides):
            check_motion(s, side, data["hand"], mesh)
            check_independence(side)
    print("All individual joint, palm rotation, scale and bind pose checks passed.")
