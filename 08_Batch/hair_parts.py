"""Refine visible hair and headpieces in a newly segmented portrait.

Only repartition RGBA samples. All children inherit the parent deformation.
"""

import cv2
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter1d
from scipy.signal import find_peaks


def _cut(part, raster, mask, name):
    x, y, w, h = cv2.boundingRect(mask.astype("uint8"))
    region = np.s_[y : y + h, x : x + w]
    data = raster[region].copy()
    data[~mask[region]] = 0
    return dict(
        part, name=name, x=part["x"] + x, y=part["y"] + y, image=Image.fromarray(data)
    )


def _branch(mask, gray, fw):
    # Start on a genuine fork and trace the linework to the ends of the lock.
    margin = max(2, round(fw * 0.018))
    gap = (
        ~mask
        & (mask.cumsum(axis=1) > margin)
        & (mask[:, ::-1].cumsum(axis=1)[:, ::-1] > margin)
    )
    n, labels, stats, _ = cv2.connectedComponentsWithStats(gap.astype("uint8"))
    if n < 2:
        return
    k = 1 + stats[1:, 4].argmax()
    _, y, w, h, area = stats[k]
    if h < 0.12 * fw or w < 0.02 * fw or area < fw * fw * 0.003:
        return
    start = int(y + min(3, h // 8))
    seed = int(np.median(np.where(labels[start] == k)[0]))
    low, med = np.percentile(gray[mask], (4, 50))
    if med - low < 32:
        return
    response = np.clip((gray.astype(float) - low) / (med - low), 0, 1)
    cost = np.where(mask, response + 0.06, 0)
    path = np.full(len(mask), seed)
    steps = np.arange(-3, 4)
    candidates = np.clip(
        np.arange(mask.shape[1])[:, None] + steps, 0, mask.shape[1] - 1
    )
    for sign, end in [(-1, 0), (1, len(mask) - 1)]:
        penalty = np.full(mask.shape[1], np.inf)
        penalty[seed] = 0
        parent = []
        for j in range(start + sign, end + sign, sign):
            options = penalty[candidates] + 0.065 * np.square(steps)
            parent.append(steps[options.argmin(axis=1)])
            penalty = options.min(axis=1) + cost[j]
        x = int(penalty.argmin())
        for j, delta in zip(range(end, start, -sign), reversed(parent)):
            path[j] = x
            x += delta[x]
    left = mask & (np.arange(mask.shape[1]) < path[:, None])
    ink = response[np.arange(len(mask)), path]
    on = mask[np.arange(len(mask)), path]
    if not on.any() or (ink[on] < 0.6).mean() < 0.58:
        return
    if min(left.sum(), mask.sum() - left.sum()) < 0.045 * mask.sum():
        return
    return left


def _locks(part, fw):
    rgba = np.asarray(part["image"])
    mask = rgba[:, :, 3] > 0
    total = mask.sum()
    if total < 0.008 * fw**2:
        return [part]
    _, labels, stats, _ = cv2.connectedComponentsWithStats(mask.astype("uint8"))
    ids = [
        i
        for i in range(1, len(stats))
        if stats[i, 4] >= max(total * 0.025, 0.006 * fw**2)
    ]
    if not ids:
        return [part]
    ids.sort(key=lambda i: -int(stats[i, 4]))
    core = labels == ids[0]
    ribbon = part["kind"] == "ribbon"
    left = None
    if not ribbon and stats[ids[0], 3] > 0.32 * fw:
        left = _branch(core, cv2.cvtColor(rgba, cv2.COLOR_RGBA2GRAY), fw)
    if len(ids) == 1 and left is None:
        return [part]
    name = part["name"] + " · "
    result = []
    rest = mask.copy()
    # Keep small flecks with the parent instead of exporting isolated dots.
    for i, label in enumerate(sorted(ids[1:], key=lambda k: int(stats[k, 1])), 1):
        region = labels == label
        if ribbon:
            desc = "尾段" if stats[label, 1] > stats[ids[0], 1] else "上段"
        else:
            desc = "独立发束"
        if len(ids) > 2:
            desc += f" {i}"
        result.append(_cut(part, rgba, region, name + desc))
        rest[region] = False
    if left is not None:
        branch = left if left.sum() < core.sum() * 0.5 else core & ~left
        result.append(_cut(part, rgba, branch, name + "分束"))
        rest[branch] = False
    return [_cut(part, rgba, rest, name + ("主段" if ribbon else "主束")), *result]


def _petals(mask, gold, center, fw):
    # Profile the outside edge in polar coordinates. Only a well-defined
    # scalloped silhouette gives rise to separate, unequal petals.
    ys, xs = np.nonzero(mask)
    dx, dy = xs - center[0], center[1] - ys
    theta = np.rint(np.degrees(np.arctan2(dx, dy))).astype(int) + 180
    # Peripheral snippets of the outline must not form false scallops.
    _, cc, stats, _ = cv2.connectedComponentsWithStats(mask.astype("uint8"))
    main = cc[ys, xs] == (1 + stats[1:, 4].argmax())
    radius = np.zeros(361)
    np.maximum.at(radius, theta[main], np.hypot(dx[main], dy[main]))
    outer = gaussian_filter1d(radius, 2)
    valleys = find_peaks(-outer, prominence=0.023 * fw, distance=10)[0]
    valleys = valleys[(outer[valleys] > 0.6 * fw) & (abs(valleys - 180) < 85)]
    if not 2 <= len(valleys) <= 8 or valleys.min() >= 180 or valleys.max() <= 180:
        return []
    # The inlay may cross a complete petal. Remove it only after using the
    # uninterrupted silhouette to locate the seams.
    sectors = np.full(mask.shape, -1, np.int16)
    sectors[ys, xs] = np.searchsorted(valleys, theta)
    sectors[gold] = -1
    petals = [sectors == i for i in range(len(valleys) + 1)]
    return petals if min(m.sum() for m in petals) >= mask.sum() * 0.035 else []


def _ornaments(hats, face):
    # Segmentation can divide one bow between the head outline and headdress.
    # Reunite just these disjoint samples before detecting the motifs.
    x0 = min(p["x"] for p in hats)
    y0 = min(p["y"] for p in hats)
    width = max(p["x"] + p["image"].width for p in hats) - x0
    height = max(p["y"] + p["image"].height for p in hats) - y0
    fx, fy, fw, fh = face
    cx = fx + fw / 2 - x0
    fy -= y0
    if width < fw or height < 0.35 * fh:
        return []
    rgba = np.zeros((height, width, 4), np.uint8)
    for p in hats:
        x, y = p["x"] - x0, p["y"] - y0
        image = np.asarray(p["image"])
        view = rgba[y : y + len(image), x : x + image.shape[1]]
        visible = image[:, :, 3] > 0
        if view[visible, 3].any():
            return []
        view[visible] = image[visible]
    mask = rgba[:, :, 3] > 0
    h, s, v = cv2.split(cv2.cvtColor(rgba[:, :, :3], cv2.COLOR_RGB2HSV))
    pale = mask & (s < 45) & (v > 190)
    gold = mask & (h >= 9) & (h <= 35) & (s > 56) & (v > 150)
    if (
        pale.sum() < 0.45 * mask.sum()
        or not 0.02 * mask.sum() < gold.sum() < 0.4 * mask.sum()
    ):
        return []
    _, cc, stats, _ = cv2.connectedComponentsWithStats(mask.astype("uint8"))
    gold &= cc == (1 + stats[1:, 4].argmax())
    _, cc, stats, _ = cv2.connectedComponentsWithStats(gold.astype("uint8"))
    gold &= stats[cc, 4] > 0.0015 * fw**2
    if gold.sum() < 0.02 * mask.sum():
        return []
    base = dict(hats[0], x=x0, y=y0)
    result = []
    yy, xx = np.ogrid[:height, :width]
    dark = (
        mask & (v < 120) & (s < 130) & (abs(xx - cx) > 0.6 * fw) & (yy > fy - 0.2 * fh)
    )
    _, cc, stats, _ = cv2.connectedComponentsWithStats(dark.astype("uint8"))
    for side, field in (("画面左", xx < cx), ("画面右", xx >= cx)):
        bow = dark & field & (stats[cc, 4] > 0.006 * fw**2)
        if (
            bow.any()
            and cv2.distanceTransform(bow.astype("uint8"), cv2.DIST_L2, 3).max()
            > 0.016 * fw
        ):
            result.append(_cut(base, rgba, bow, side + " · 深色发结"))
            mask[bow] = False
    result.append(_cut(base, rgba, gold, "发箍 · 金边纹饰"))
    petals = _petals(mask, gold, (cx, fy + 0.38 * fh), fw)
    if petals:
        for i, petal in enumerate(petals, 1):
            result.append(_cut(base, rgba, petal, f"发箍 · 花瓣 {i}"))
    else:
        result.append(_cut(base, rgba, mask & ~gold, "发箍 · 底饰"))
    return result


def refine_hair(parts, rig):
    """Return a front-to-back list. Ambiguous layers are kept as supplied."""
    fw = rig["face"][2]
    hats = [
        p
        for p in parts
        if p["visible"]
        and p["group"] == "base"
        and p["kind"] == "hat"
        and p["name"] in {"发饰", "头部轮廓"}
    ]
    details = _ornaments(hats, rig["face"]) if hats else []
    selected = {id(p) for p in hats} if details else set()
    result = []
    for p in parts:
        if id(p) in selected:
            if p is hats[0]:
                result.extend(details)
        elif p["visible"] and p["kind"] in ("hair", "bangs", "ribbon"):
            result.extend(_locks(p, fw))
        else:
            result.append(p)
    return result
