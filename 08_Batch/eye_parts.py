"""Conservative eye refinements for a disjoint automatic portrait stack."""

import cv2
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter1d
from scipy.signal import find_peaks


def _layer(parent, box, rgba, keep, name):
    x, y, w, h = cv2.boundingRect(keep.astype("uint8"))
    roi = np.s_[y : y + h, x : x + w]
    pixels = rgba[roi].copy()
    pixels[~keep[roi]] = 0
    return dict(
        parent, name=name, image=Image.fromarray(pixels), x=box[0] + x, y=box[1] + y
    )


def _closed(parent, box, rgba, ink, side):
    # Only replace the plain single-ink placeholder. Leave painted poses intact.
    old = np.asarray(parent["image"])
    old_ink = old[old[:, :, 3] > 0, :3]
    if not len(old_ink) or np.ptp(old_ink, axis=0).any():
        return parent
    if side:
        ink = ink[:, ::-1]
        rgba = rgba[:, ::-1]
    h, w = ink.shape
    x0, _, width, _ = cv2.boundingRect(ink.astype("uint8"))
    margin = max(2, round(0.065 * width))
    corners = []
    for x in (x0, x0 + width - margin):
        y = np.nonzero(ink[:, x : x + margin])[0]
        if not y.size:
            return parent
        corners.append(np.median(y))
    if (
        min(corners) < 0.28 * h
        or max(corners) > 0.76 * h
        or abs(corners[0] - corners[1]) > 0.23 * h
    ):
        return parent

    # The compressed open eye converges at 53% of its height in the player.
    # Keep the arc close to that line, with a shallow dip over the iris.
    yy, xx = np.ogrid[:h, :w]
    u = np.clip((xx - x0) / (width - 1), 0, 1)
    line = corners[0] * (1 - u) + corners[1] * u + 0.083 * h * 4 * u * (1 - u)
    thickness = gaussian_filter1d(ink.sum(axis=0).astype(float), 0.06 * width)
    radius = (
        np.clip(0.23 * thickness, 0.027 * h, 0.083 * h)
        * (1.15 - 0.4 * u)
        * np.sin(np.pi * u) ** 0.45
    )
    edge = radius - abs(yy - line)
    edge[:, :x0] = -1
    edge[:, x0 + width :] = -1

    # Find protruding lash tips above the smooth upper lid. Sweep these
    # outwards as the eyelid closes, preserving the original asymmetry.
    top = ink[:, x0 : x0 + width].argmax(axis=0).astype(float)
    relief = gaussian_filter1d(top, 0.06 * width) - gaussian_filter1d(
        top, max(0.6, 0.007 * width)
    )
    tips = find_peaks(relief, height=0.046 * h, distance=max(1, 0.08 * width))[0]
    for tip in tips[tips < 0.48 * width]:
        root = int(x0 + tip + round(0.053 * width))
        length = min(0.15 * width, 2.7 * relief[tip])
        t = (root - xx) / length
        curve = line[0, root] + 1.5 * relief[tip] * (2 * t - t * t)
        lash = 0.95 * radius[0, root] * (1 - t) - abs(yy - curve)
        edge = np.maximum(edge, np.where((t >= 0) & (t <= 1), lash, -1))

    # Draw the core and feathered edge using two pigment samples from the
    # original lash. Nothing is composited into the neutral eye.
    low, high = np.percentile(rgba[ink, :3], [18, 74], axis=0)
    shade = np.clip(0.38 + 0.42 * (yy - line) / np.maximum(1, radius) + 0.18 * u, 0, 1)
    data = np.empty((h, w, 4), np.uint8)
    data[:, :, :3] = np.rint(low + shade[:, :, None] * (high - low))
    data[:, :, 3] = np.rint(255 * np.clip(edge + 0.5, 0, 1))
    if side:
        data = data[:, ::-1]
    return _layer(parent, box, data, data[:, :, 3] > 0, parent["name"])


def _details(rgba, iris, ink, gray):
    s = cv2.cvtColor(rgba[:, :, :3], cv2.COLOR_RGB2HSV)[:, :, 1]
    visible = rgba[:, :, 3] > 0
    x, y, w, h = cv2.boundingRect(iris.astype("uint8"))
    # White skin above the lid is not sclera. Require a cool near-white
    # patch underneath the lid, touching the edge of the iris on each side.
    warm = rgba[:, :, 0].astype(int) - rgba[:, :, 2]
    pale = visible & ~iris & (gray > 170) & (s < 37) & (warm <= 20)
    pale &= np.maximum.accumulate(ink, axis=0)
    _, labels, stats, centers = cv2.connectedComponentsWithStats(pale.astype("uint8"))
    near = cv2.dilate(iris.astype("uint8"), np.ones((3, 3), np.uint8)) > 0
    sides = {}
    for j in range(1, len(stats)):
        cx, cy = centers[j]
        if (
            not 0.018 * w * h < stats[j, 4] < 0.6 * w * h
            or not y + 0.2 * h < cy < y + 0.93 * h
        ):
            continue
        region = labels == j
        if abs(cx - x - 0.5 * w) > 0.34 * w and (region & near).any():
            key = cx < x + w * 0.5
            if key not in sides or stats[j, 4] > stats[sides[key], 4]:
                sides[key] = j
    white = (
        np.isin(labels, list(sides.values()))
        if len(sides) == 2
        else np.zeros_like(iris)
    )

    # Reflections must sit within the iris and be locally brighter than it.
    bright = iris & (gray > 218) & (s < 50)
    _, labels, stats, _ = cv2.connectedComponentsWithStats(bright.astype("uint8"))
    shine = np.zeros_like(iris)
    for j in range(1, len(stats)):
        if not max(3, 0.002 * w * h) <= stats[j, 4] <= 0.1 * w * h:
            continue
        region = labels == j
        rim = (
            cv2.dilate(region.astype("uint8"), np.ones((5, 5), np.uint8)) > 0
        ) & ~region
        if (
            rim.any()
            and iris[rim].mean() > 0.85
            and gray[region].mean() - gray[rim].mean() > 32
        ):
            shine |= region
    return white, shine


def _refine(parts, box, side):
    group = f"eye{side}"
    ids = [i for i, p in enumerate(parts) if p["group"] == group and p["visible"]]
    x0, y0, w, h = box
    if not ids or w < 32 or h < 14 or ids[-1] - ids[0] + 1 != len(ids):
        return
    rgba = np.zeros((h, w, 4), np.uint8)
    owners = np.full((h, w), -1, np.int32)
    for i in ids:
        p = parts[i]
        x, y = p["x"] - x0, p["y"] - y0
        image = np.asarray(p["image"])
        if x < 0 or y < 0 or x + image.shape[1] > w or y + len(image) > h:
            return
        roi = np.s_[y : y + len(image), x : x + image.shape[1]]
        active = image[:, :, 3] > 0
        if (owners[roi][active] >= 0).any():
            return
        owners[roi][active] = i
        rgba[roi][active] = image[active]

    def named(*words):
        return [i for i in ids if any(t in parts[i]["name"] for t in words)]

    iris = np.isin(owners, named("虹膜", "瞳孔"))
    if not named("虹膜") or not 0.07 * h * w < iris.sum() < 0.62 * h * w:
        return
    gray = cv2.cvtColor(rgba, cv2.COLOR_RGBA2GRAY)
    dark = (owners >= 0) & ~iris & (gray < 120)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(dark.astype("uint8"))
    if n < 2:
        return
    k = 1 + stats[1:, 4].argmax()
    if stats[k, 2] < 0.68 * w or not 0.03 * w * h < stats[k, 4] < 0.47 * w * h:
        return
    ink = labels == k
    lids = [
        i
        for i, p in enumerate(parts)
        if p["group"] == f"lid{side}" and not p["visible"]
    ]
    if len(lids) == 1:
        idx = lids[0]
        parts[idx] = _closed(parts[idx], box, rgba, ink, side)

    white, shine = _details(rgba, iris, ink, gray)
    prefix = ("画面左", "画面右")[side] + " · "
    new = []
    taken = np.zeros_like(iris)
    for title, mask in (("高光", shine), ("眼白", white)):
        if not named(title) and mask.any():
            label = "眼部高光" if title == "高光" else title
            new.append(_layer(parts[ids[0]], box, rgba, mask, prefix + label))
            taken |= mask
    if not new:
        return
    # Every original pixel goes to exactly one child in its original group.
    for i in ids:
        remain = (owners == i) & ~taken
        if not remain.any():
            return
        new.append(_layer(parts[i], box, rgba, remain, parts[i]["name"]))
    parts[ids[0] : ids[-1] + 1] = new


def refine_eyes(parts, rig):
    """Keep all painted samples registered to their original eye motion."""
    result = list(parts)
    for side, box in enumerate(rig["eyes"][:2]):
        _refine(result, box, side)
    return result
