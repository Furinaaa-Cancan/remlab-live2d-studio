"""Paint concealed overlap at the jaw and shoulder seams of an automatic rig."""

from __future__ import annotations

import cv2
import numpy as np
from PIL import Image


def _solid(parts, box, accept):
    """Sample only fully opaque pixels. Never cover an antialiased edge."""
    x, y, w, h = box
    result = np.zeros((h, w, 4), np.uint8)
    for part in reversed(parts):
        if not accept(part):
            continue
        u, v = part["x"] - x, part["y"] - y
        image = part["image"]
        left, top = max(0, u), max(0, v)
        right, bottom = min(w, u + image.width), min(h, v + image.height)
        if right <= left or bottom <= top:
            continue
        src = np.asarray(image)[top - v : bottom - v, left - u : right - u]
        opaque = src[:, :, 3] == 255
        result[top:bottom, left:right][opaque] = src[opaque]
    return result


def _islands(mask, area):
    _, labels, stats, _ = cv2.connectedComponentsWithStats(mask.astype("uint8"))
    good = stats[:, 4] >= area
    good[0] = False
    return good[labels]


def _distance(mask):
    return cv2.distanceTransform((~mask).astype("uint8"), cv2.DIST_L2, 5)


def _extend(pixels, seeds, scale):
    """Continue the adjacent surface from inside the ink line."""
    pad = max(1, round(scale * 0.006))
    inner = cv2.erode(
        seeds.astype("uint8"), np.ones((2 * pad + 1, 2 * pad + 1), np.uint8)
    ).astype(bool)
    if inner.any():
        seeds = inner
    _, labels = cv2.distanceTransformWithLabels(
        (~seeds).astype("uint8"), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL
    )
    lut = np.zeros((labels.max() + 1, 3), np.uint8)
    lut[labels[seeds]] = pixels[seeds, :3]
    return cv2.GaussianBlur(lut[labels], (0, 0), pad)


def _skin(parts, box, unit):
    # SAM sometimes leaves exposed shoulders on the visible silhouette.
    skin = _solid(
        parts, box, lambda p: p["kind"] in ("neck", "skin") or p["name"] == "主体轮廓"
    )
    r, g, b, a = np.moveaxis(skin.astype(np.int16), 2, 0)
    warm = (
        (a > 0)
        & (r > 145)
        & (g > 90)
        & (b > 70)
        & (r - g > 6)
        & (r - g < 105)
        & (g > b)
    )
    opened = cv2.morphologyEx(
        warm.astype("uint8"), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)
    )
    return skin, _islands(opened, 0.002 * unit)


def _neck(parts, box, scale):
    skin, seeds = _skin(parts, box, scale**2)
    jaw = _solid(parts, box, lambda p: p["kind"] == "face")[:, :, 3] > 0
    if not seeds.any() or not jaw.any():
        return None
    # Follow the measured jawline, and stop at the sides of the visible neck.
    y = np.arange(box[3])[:, None]
    edge = np.where(jaw, y, -1).max(axis=0)
    top = np.where(seeds, y, box[3]).min(axis=0)
    contact = (
        (edge >= 0)
        & (top < box[3])
        & (top > edge)
        & (top - edge <= max(2, 0.035 * scale))
    )
    if contact.sum() < 0.08 * scale:
        return None
    overlap = jaw & contact & (edge - y < round(0.11 * scale))
    return _extend(skin, seeds, scale), overlap


def _shoulder(parts, box, scale):
    skin, seeds = _skin(parts, box, scale**2)
    cloth = _solid(
        parts,
        box,
        lambda p: (
            p["kind"] == "clothes"
            and any(tag in p["name"].casefold() for tag in ("袖", "肩部红饰", "sleeve"))
        ),
    )
    sleeve = cloth[:, :, 3] > 0
    if not seeds.any() or not sleeve.any():
        return None
    skin_d, cloth_d = _distance(seeds), _distance(sleeve)
    # Allow for the ink line and detector margins between the two cutouts.
    rim = max(2, round(scale * 0.025))
    depth = max(3, round(scale * 0.08))
    contact = sleeve & (skin_d <= rim)
    if contact.sum() < 0.0006 * scale**2:
        return None
    near = _distance(contact) <= depth + rim
    hair = (
        _solid(parts, box, lambda p: p["kind"] in ("hair", "backhair", "ribbon"))[
            :, :, 3
        ]
        > 0
    )
    # Continue both materials under the other surface. Where a hanging curl
    # hides the seam, continue the closer material up to their meeting line.
    beneath_sleeve = near & (sleeve | (hair & (skin_d <= cloth_d)))
    beneath_skin = near & (seeds | (hair & (cloth_d < skin_d)))
    color = _extend(skin, seeds, scale)
    fabric = _extend(cloth, sleeve & (skin_d <= 2 * (depth + rim)), scale)
    color[beneath_skin] = fabric[beneath_skin]
    return color, beneath_sleeve | beneath_skin


def repair_joints(parts, rig):
    """Keep original parts in order and insert editable patches behind them."""
    if rig.get("binding", "automatic") != "automatic":
        return list(parts)
    fx, fy, fw, fh = rig["face"]
    scale = min(fw, fh)
    cx, chin = fx + fw / 2, fy + fh
    front = []
    stop = 0
    for i, part in enumerate(parts):
        if (
            part["visible"]
            and part["kind"] != "bg"
            and not part["name"].endswith("补片")
        ):
            front.append(part)
            stop = i + 1
    patches = []
    repairs = rig.setdefault("repairs", {})

    def add(key, name, kind, x, y, w, h, painter):
        if any(p["name"] == name for p in parts):
            return
        box = tuple(round(n) for n in (x, y, w, h))
        result = painter(front, box, scale)
        if result is None:
            return
        colors, mask = result
        mask = _islands(mask, max(16, 0.001 * scale**2))
        if not mask.any():
            return
        u, v, bw, bh = cv2.boundingRect(mask.astype("uint8"))
        roi = np.s_[v : v + bh, u : u + bw]
        rgba = np.zeros((bh, bw, 4), np.uint8)
        rgba[mask[roi], :3] = colors[roi][mask[roi]]
        rgba[mask[roi], 3] = 255
        patches.append(
            dict(
                name=name,
                kind=kind,
                group="base",
                visible=True,
                x=box[0] + u,
                y=box[1] + v,
                image=Image.fromarray(rgba),
            )
        )
        repairs[key] = int(mask.sum())

    add(
        "neck",
        "下巴下方 · 颈部补片",
        "neck",
        cx - 0.36 * fw,
        chin - 0.3 * fh,
        0.72 * fw,
        0.5 * fh,
        _neck,
    )
    for side, key, x in (
        ("画面左", "shoulderLeft", cx - 1.65 * fw),
        ("画面右", "shoulderRight", cx + 0.36 * fw),
    ):
        add(
            key,
            side + " · 肩袖衔接补片",
            "skin",
            x,
            chin + 0.04 * fh,
            1.29 * fw,
            1.25 * fh,
            _shoulder,
        )

    # Keep these local repairs above generic inpaint and background plates.
    return [*parts[:stop], *patches, *parts[stop:]]
