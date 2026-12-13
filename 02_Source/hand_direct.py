"""Per-frame 3D hand renders for closed fists. NumPy and OpenCV only; Blender runs in an isolated worker.

The imported rigged model (LibHand, CC BY 3.0) is posed from each frame's own finger
directions, seen through the same pinhole camera and wrist turn as the 2D glove, and
rendered once offline. The depth, stripe and wrist passes are traced into the same vector
cels the player already draws. Nothing is interpolated between frames and the player needs
neither Blender nor the model.
"""

from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import cv2
import numpy as np

import glove_fist
import glove_pack
import glove_turn

CREDIT = ("LibHand 3D Hand Model by Marin Saric, CC BY 3.0, "
          "https://github.com/libhand/libhand/tree/d4e85aea22cd4e591e97befb3a24ab37dcd05664/hand_model")

SIZE = 1920
LEFT = TOP = -SIZE / 6  # glove units at the render's top-left corner (the wrist is the centre)
SCALE = 3  # render pixels per glove unit

# Acceptance of a run. Calibrated on this take; see the report for each decision.
MAX_RESIDUAL = .45  # joint reprojection error / hand size
MIN_CROSSINGS = 20  # a 2D fist with fewer crossings is already clean

# Palm axes of the model: bone directions are mapped through P.
P = np.array([[0, -1, 0], [-1, 0, 0], [0, 0, 1.]])
BIND_PALM = np.linalg.norm(np.array([-.3755, -.0393, .0038]) - [1.53, 0, -.07])


def closure_runs(ratios, minimum=5, gap=2):
    """Contiguous frames where all four long fingers are curled. ratios: (N, 4)."""
    closed = (ratios.max(-1) <= .8) & (ratios.mean(-1) <= .7)
    index = np.flatnonzero(closed)
    if not index.size:
        return []
    groups = np.split(index, np.flatnonzero(np.diff(index) > gap + 1) + 1)
    return [(int(g[0]), int(g[-1])) for g in groups if g[-1] - g[0] + 1 >= minimum]


def params(xyz, turn, wrist, side):
    """Camera and finger directions for one hand in one frame.

    xyz: (21, 3) joints in camera space. turn: the wrist turn the 2D cel uses.
    wrist: the wrist's pixel position. side: 0 is the screen-right hand, mirrored after rendering.
    """
    flip = -1 if side == 0 else 1
    basis = glove_fist._basis(xyz[None], side)[0]
    local = (xyz - xyz[:1]) @ basis
    guide = glove_fist._unit(np.diff(local[1:].reshape(5, 4, 3), axis=1))
    align = np.diag([flip, -1, -1]) @ turn.T @ basis @ P
    assert abs(np.linalg.det(align) - 1) < 1e-6
    scale = np.linalg.norm(local[9]) / BIND_PALM
    light = align.T @ np.array([-.44 if side else .44, .63, .64])
    return dict(
        side=side, guide=(guide @ P).tolist(), align=align.tolist(),
        wrist=(xyz[0] * np.array([flip, -1, -1]) / scale).tolist(),
        shift=((np.asarray(wrist, float)[:2] - glove_turn.CENTER) * [flip, -1]).tolist(),
        focal=glove_turn.FOCAL, light=light.tolist())


def _disk(r):
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1,) * 2)


def trace(data, k):
    """Vector body, trim, ink and cuff mask from one rendered frame (already mirrored)."""
    depth, _, stripe, alpha = (data["beauty"][..., i] for i in range(4))
    mask = (alpha > .5).astype(np.uint8)
    z = depth / np.maximum(.01, alpha)
    fill = mask.copy()
    fill[(stripe > .78) & (stripe < 1.05) & (mask > 0)] = 2
    # Ink only depth jumps between surfaces, away from the silhouette.
    folds = ((cv2.dilate(z, _disk(1)) - cv2.erode(z, _disk(1)) > .055)
             & (cv2.erode(mask, _disk(3)) > 0)).astype(np.uint8)
    _, labels, stats, _ = cv2.connectedComponentsWithStats(cv2.dilate(folds, _disk(2)))
    crease = (((stats[labels, cv2.CC_STAT_AREA] > 145) & (labels != 0)) * 255).astype(np.uint8)
    origin = np.array([LEFT, TOP]) + data["offset"] / SCALE
    cel = glove_pack._outline(fill, crease, origin, SCALE, k, SCALE / (3.25 * k))
    wrist = (data["bind"] > 1.25 * np.maximum(.1, data["alpha"])).astype(np.uint8)
    paths = glove_pack._paths(cv2.dilate(wrist, _disk(8)), origin, SCALE, .42, 5)
    cuff = np.concatenate([np.array([len(paths)], "<i2"), *paths])
    return cel, cuff, int(mask.sum()) / SCALE**2


def digest(model):
    h = sha256(Path(model).read_bytes())
    for name in ("hand_direct", "hand_direct_worker", "glove_pack"):
        h.update(Path(__file__).with_name(name + ".py").read_bytes())
    return h.hexdigest()


def reprojection(joints, target):
    """Rendered joints (finger 1..5, little first) against the performer's thumb-first 20 joints.

    Wrist at the origin; the error is relative to hand size."""
    local = np.array([LEFT, TOP]) + joints[::-1].reshape(-1, 2) / SCALE
    target = np.asarray(target, float)
    return float(np.sqrt(((local - target) ** 2).sum(-1).mean() / (target ** 2).sum(-1).mean()))


class Renderer:
    def __init__(self, model, python, cache=None, credit=CREDIT, *, toon=False):
        self.model, self.python, self.credit = Path(model), Path(python), credit
        self.cache = None if cache is None else Path(cache)
        self.token = digest(model)
        self.toon = toon

    def _path(self, job, k):
        text = json.dumps([self.token, job, round(float(k), 6)], sort_keys=True)
        return self.cache / f"direct-{self.token[:16]}" / (sha256(text.encode()).hexdigest() + ".npz")

    def render(self, jobs, scales, *, strict=True):
        """jobs: [(key, params)]. scales: matching glove scale per job. -> {key: result}.

        A hand that leaves the render frame is refused. strict=False leaves it out of the
        result instead of failing the batch; either way the refusal is cached."""
        results, missing, refused = {}, [], []
        for (key, job), k in zip(jobs, scales, strict=True):
            store = None if self.cache is None else self._path(job, k)
            if store is not None and store.exists():
                with np.load(store) as raw:
                    data = dict(raw)
                if "refused" in data:
                    refused.append(key)
                else:
                    results[key] = data
            else:
                missing.append((key, job, k, store))
        if missing:
            with TemporaryDirectory(prefix="hand-direct-") as tmp:
                folder = Path(tmp)
                listing = [dict(job, key=f"j{i}") for i, (_, job, _, _) in enumerate(missing)]
                (folder / "jobs.json").write_text(json.dumps(listing))
                worker = Path(__file__).with_name("hand_direct_worker.py")
                run = subprocess.run([self.python.absolute(), worker, self.model.absolute(),
                                      folder / "jobs.json", folder],
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=tmp)
                if run.returncode:
                    raise RuntimeError(run.stdout[-1800:].decode(errors="replace"))
                for i, (key, job, k, store) in enumerate(missing):
                    with np.load(folder / f"j{i}.npz") as raw:
                        data = dict(raw)
                    if data["edge"].any():
                        refused.append(key)
                        if store is not None:
                            store.parent.mkdir(parents=True, exist_ok=True)
                            np.savez_compressed(store, refused=np.array(True))
                        continue
                    cel, cuff, area = trace(data, k)
                    result = dict(cel=cel, cuff=cuff, area=np.array(area), joints=data["joints"],
                                  collisions=data["collisions"])
                    if job.get("toon"):
                        import hand_toon

                        result["png"], result["rect"] = hand_toon.ink(data, k)
                    if store is not None:
                        store.parent.mkdir(parents=True, exist_ok=True)
                        np.savez_compressed(store, **result)
                    results[key] = result
        if refused and strict:
            raise ValueError(f"{refused[0]}: render touches the frame edge")
        return results
