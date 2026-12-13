"""Fixed-angle 3D hand library. NumPy and OpenCV only; Blender runs in an isolated worker.

The imported rigged model (LibHand, CC BY 3.0) is posed a few ways and viewed from a
few fixed angles once. Each frame then picks the best-fitting library entry and
turns it in the picture plane. Fingers stay in the model's own range of motion.
"""

from hashlib import sha256
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import json

import cv2
import numpy as np

import glove_pack

CREDIT = ("LibHand 3D Hand Model by Marin Saric, CC BY 3.0, "
          "https://github.com/libhand/libhand/tree/d4e85aea22cd4e591e97befb3a24ab37dcd05664/hand_model")

# Finger flexion at the knuckle, then added bend at the next two joints and
# sideways lean, little finger to index. Thumb: three bone directions.
SPEC = dict(
    fingers=((74, 85, 50, 11.8), (74, 82, 55, 3.5), (73, 85, 60, -.3), (69, 85, 60, -3.8)),
    thumb=((-.42, -.46, -.84), (-.72, .60, -.47), (-.42, .92, .1)),
)
RELAX = (0.0, 6.0)  # degrees of loosening taken off the knuckle flexion
VIEWS = tuple((yaw, pitch) for yaw in (-12, 0, 12, 24) for pitch in (0, 12, 24))
LEFT, TOP, SCALE = -120, -150, 4  # tile corner in glove units, pixels per unit
ORDER = [4, 3, 2, 1, 0]  # model fingers are little..index, thumb; joints are thumb..little
SWITCH = .05  # residual added whenever the view changes between frames

# Acceptance of a library entry and of a whole run. Calibrated on this take;
# see the report for each decision.
MAX_COLLISIONS = 600  # BVH overlaps; a closed fist touches itself, so this only screens broken poses
MAX_RESIDUAL = .38  # fit error / hand size; this take's runs split into <=.32 and >=.45
MAX_P90 = .42
SCALE_RANGE = (.55, 1.7)
MIN_CROSSINGS = 20


def jobs():
    return [dict(key=f"{r:g}_{y}_{p}", relax=r, yaw=y, pitch=p, **SPEC)
            for r in RELAX for y, p in VIEWS]


def closure_runs(ratios, minimum=5, gap=2):
    """Contiguous frames where all four long fingers are curled. ratios: (N, 4)."""
    closed = (ratios.max(-1) <= .8) & (ratios.mean(-1) <= .7)
    index = np.flatnonzero(closed)
    if not index.size:
        return []
    groups = np.split(index, np.flatnonzero(np.diff(index) > gap + 1) + 1)
    return [(int(g[0]), int(g[-1])) for g in groups if g[-1] - g[0] + 1 >= minimum]


def _flip(a, side):
    return np.ascontiguousarray(a[:, ::-1]) if side == 0 else a


def _cel_points(px, side):
    x, y = LEFT + px[..., 0] / SCALE, TOP + px[..., 1] / SCALE
    return np.stack([-x if side == 0 else x, y], axis=-1)


def _disk(r):
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1,) * 2)


def _trace(data, side, k):
    depth, _, stripe, alpha = (_flip(data["beauty"][..., i], side) for i in range(4))
    mask = (alpha > .5).astype(np.uint8)
    z = depth / np.maximum(.01, alpha)
    fill = mask.copy()
    fill[(stripe > .78) & (stripe < 1.05) & (mask > 0)] = 2
    # Ink only depth jumps between surfaces, away from the silhouette.
    folds = ((cv2.dilate(z, _disk(1)) - cv2.erode(z, _disk(1)) > .055)
             & (cv2.erode(mask, _disk(3)) > 0)).astype(np.uint8)
    _, labels, stats, _ = cv2.connectedComponentsWithStats(cv2.dilate(folds, _disk(2)))
    crease = (((stats[labels, cv2.CC_STAT_AREA] > 145) & (labels != 0)) * 255).astype(np.uint8)
    origin = np.array([LEFT, TOP], float)
    cel = glove_pack._outline(fill, crease, origin, SCALE, k, SCALE / (3.25 * k))
    wrist = (_flip(data["bind"], side) > 1.25 * np.maximum(.1, _flip(data["alpha"], side))).astype(np.uint8)
    paths = glove_pack._paths(cv2.dilate(wrist, _disk(8)), origin, SCALE, .42, 5)
    cuff = np.concatenate([np.array([len(paths)], "<i2"), *paths])
    return cel, cuff, int(mask.sum()) / SCALE**2


def digest(model, k):
    h = sha256(Path(model).read_bytes())
    for name in ("hand_model", "hand_model_worker", "glove_pack"):
        h.update(Path(__file__).with_name(name + ".py").read_bytes())
    h.update(f"{k:.3f}".encode())
    return h.hexdigest()


class Library:
    def __init__(self, entries, token, credit=CREDIT):
        self.entries, self.token, self.credit = entries, token, credit
        self.keys = list(entries)
        # joints[side]: (20, 2) in glove units, same frame and orientation as the cels.
        self.joints = np.array([[entries[key]["joints"][s] for s in (0, 1)] for key in self.keys])
        self.collisions = np.array([entries[key]["collisions"] for key in self.keys])


def build(model, python, k, cache=None):
    """Render each pose and angle once. Reuse the vector results on later builds."""
    token = digest(model, k)
    store = None if cache is None else Path(cache) / f"library-{token}.npz"
    if store is not None and store.exists():
        data = np.load(store)
        entries = {key: dict(collisions=int(data[f"{key}.collisions"]),
                             joints=data[f"{key}.joints"],
                             cel=[data[f"{key}.cel{s}"] for s in (0, 1)],
                             cuff=[data[f"{key}.cuff{s}"] for s in (0, 1)],
                             area=data[f"{key}.area"])
                   for key in json.loads(str(data["keys"]))}
        return Library(entries, token)
    entries = {}
    with TemporaryDirectory(prefix="hand-library-") as tmp:
        folder = Path(tmp)
        (folder / "jobs.json").write_text(json.dumps(jobs()))
        worker = Path(__file__).with_name("hand_model_worker.py")
        run = subprocess.run([Path(python).absolute(), worker, Path(model).absolute(),
                              folder / "jobs.json", folder],
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=tmp)
        if run.returncode:
            raise RuntimeError(run.stdout[-1800:].decode(errors="replace"))
        for job in jobs():
            with np.load(folder / f"{job['key']}.npz") as raw:
                data = dict(raw)
            traced = [_trace(data, s, k) for s in (0, 1)]
            px = data["joints"][ORDER].reshape(-1, 2)
            # The wrist pivot is the origin of every tile, so cels share the glove frame.
            assert np.abs(_cel_points(data["pivot"], 1)).max() < 1.5, data["pivot"]
            entries[job["key"]] = dict(
                collisions=int(data["collisions"]),
                joints=np.stack([_cel_points(px, s) for s in (0, 1)]),
                cel=[t[0] for t in traced], cuff=[t[1] for t in traced],
                area=np.array([t[2] for t in traced]))
    if store is not None:
        store.parent.mkdir(parents=True, exist_ok=True)
        flat = {"keys": json.dumps(list(entries))}
        for key, e in entries.items():
            flat.update({f"{key}.collisions": e["collisions"], f"{key}.joints": e["joints"],
                         f"{key}.area": e["area"]})
            for s in (0, 1):
                flat[f"{key}.cel{s}"], flat[f"{key}.cuff{s}"] = e["cel"][s], e["cuff"][s]
        np.savez_compressed(store, **flat)
    return Library(entries, token)


def similarity(model, target):
    """Rotation and uniform scale about the wrist, as one complex factor per row."""
    m = model[..., 0] + 1j * model[..., 1]
    t = target[..., 0] + 1j * target[..., 1]
    a = (np.conj(m) * t).sum(-1) / (np.abs(m) ** 2).sum(-1)
    error = np.sqrt((np.abs(a[..., None] * m - t) ** 2).mean(-1))
    return a, error / np.sqrt((np.abs(t) ** 2).mean(-1))


def fit(library, side, target):
    """Pick one library entry per frame. target: (N, 20, 2), wrist at the origin."""
    models = library.joints[:, side][:, None]  # (K, 1, 20, 2)
    a, residual = similarity(models, target[None])
    bad = (library.collisions > MAX_COLLISIONS)[:, None] | (np.abs(a) < SCALE_RANGE[0]) | (np.abs(a) > SCALE_RANGE[1])
    cost = np.where(bad, np.inf, residual).T  # (N, K)
    best = np.zeros(cost.shape, float)
    back = np.zeros(cost.shape, int)
    best[0] = cost[0]
    for n in range(1, len(cost)):
        step = best[n - 1][:, None] + SWITCH * ~np.eye(cost.shape[1], dtype=bool)
        back[n] = step.argmin(0)
        best[n] = step.min(0) + cost[n]
    path = np.zeros(len(cost), int)
    path[-1] = best[-1].argmin()
    for n in range(len(cost) - 1, 0, -1):
        path[n - 1] = back[n, path[n]]
    rows = np.arange(len(cost))
    return path, a[path, rows], residual[path, rows], np.isfinite(cost[rows, path])


def _turn(cel, a, groups):
    out, i = [], 0
    for _ in range(groups):
        count = int(cel[i])
        i += 1
        out.append(np.array([count], "<i2"))
        for _ in range(count):
            n = int(cel[i])
            xy = cel[i + 1:i + 1 + 2 * n].reshape(n, 2) / 16.0
            z = (xy[:, 0] + 1j * xy[:, 1]) * a
            out.append(np.r_[np.int16(n), np.rint(16 * np.c_[z.real, z.imag]).astype("<i2").ravel()])
            i += 1 + 2 * n
    assert i == len(cel)
    return np.concatenate(out)


def place(library, side, key, a):
    entry = library.entries[library.keys[key]]
    return _turn(entry["cel"][side], a, 3), _turn(entry["cuff"][side], a, 1)
