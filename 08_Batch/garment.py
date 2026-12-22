"""Refine detected costume layers using only the current drawing's visible ink."""

from __future__ import annotations

from typing import NamedTuple

import cv2
import numpy as np
from PIL import Image


class _Region(NamedTuple):
    mask: np.ndarray
    x: float
    y: float
    w: int
    h: int
    area: int


def _regions(mask, minimum, radius=0):
    ink = mask.astype("uint8")
    if radius:
        size = 2 * radius + 1
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size))
        ink = cv2.morphologyEx(ink, cv2.MORPH_OPEN, kernel)
    n, labels, stats, centers = cv2.connectedComponentsWithStats(ink)
    for i in sorted(range(1, n), key=lambda j: -stats[j, 4]):
        _, _, w, h, area = stats[i]
        if area < minimum:
            break
        yield _Region(labels == i, *centers[i], w, h, area)


def _diamond(region):
    """A tilted four-corner outline. Keep highlights inside the same jewel."""
    if not (
        0.48 < region.w / region.h < 1.6
        and 0.30 < region.area / (region.w * region.h) < 0.72
    ):
        return None
    contours, _ = cv2.findContours(
        region.mask.astype("uint8"), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )
    outline = max(contours, key=cv2.contourArea)
    corners = cv2.approxPolyDP(outline, 0.045 * cv2.arcLength(outline, True), True)
    if len(corners) != 4 or not cv2.isContourConvex(corners):
        return None
    filled = np.zeros_like(region.mask, dtype="uint8")
    cv2.fillConvexPoly(filled, cv2.convexHull(outline), 1)
    return filled.astype(bool)


def _split(part, face):
    name = part["name"]
    sleeve = name.endswith(" · 衣袖")
    if not sleeve and name not in ("胸前蝴蝶结", "衣领", "衣身"):
        return [part]

    rgba = np.asarray(part["image"])
    valid = rgba[:, :, 3] > 0
    h, w = valid.shape
    fx, _, fw, fh = face
    cx = fx + fw / 2 - part["x"]
    unit = fw * fh
    radius = max(1, round(fw * 0.004))
    if valid.sum() < max(160, unit * 0.025):
        return [part]

    r, g, b = np.moveaxis(rgba[:, :, :3].astype(np.int16), -1, 0)
    # Seed the saturated interiors, leaving mixed edge pixels for assignment below.
    gold = valid & (r > 118) & (g - b > 12) & (r - g > 6)
    red = valid & (r > 98) & (r - g > 51) & (g < 92) & (b < 93) & (g - b < 12)
    ivory = valid & ~gold & (r > 130) & (g > 125) & (b > 135) & (abs(g - b) < 48)
    dark = valid & (r < 115) & (g < 103) & (b < 111) & (abs(r - b) < 34)
    if gold.sum() < max(32, unit * 0.002):
        return [part]

    owner = np.zeros(valid.shape, np.uint16)
    groups = {}

    def mark(label, mask):
        available = mask & valid & (owner == 0)
        if available.any():
            owner[available] = groups.setdefault(label, len(groups) + 1)

    def side(region):
        return "画面左" if region.x < cx else "画面右"

    if sleeve:
        # Separate the cuff band from small upper-sleeve jewels. The darkest
        # ink separates the relief folds from the surrounding sleeve cloth.
        if dark.sum() < 0.3 * valid.sum():
            return [part]
        gems = []
        for piece in _regions(gold, 0.002 * unit):
            jewel = _diamond(piece)
            if jewel is not None and piece.y < h * 0.6:
                gems.append((piece.x, piece.y, jewel))
            else:
                mark("袖口金边" if piece.y > h * 0.6 else "袖部金饰", piece.mask)
        for i, (_, _, jewel) in enumerate(sorted(gems, key=lambda item: item[0]), 1):
            mark(f"金色菱饰 {i}", jewel)
        for piece in _regions(ivory, 0.005 * unit):
            if piece.y > h * 0.6:
                mark("袖口白褶", piece.mask)
        if gems:
            band = np.median([y for _, y, _ in gems])
            fill = dark & (g >= 0.70 * np.median(g[dark]))
            for piece in _regions(fill, 0.006 * unit, radius):
                label = "袖身"
                if piece.h < h * 0.22:
                    if piece.y < band - 0.05 * h:
                        label = "上袖"
                    elif piece.y < band + 0.15 * h:
                        label = "袖褶"
                mark(label, piece.mask)

    elif name in ("胸前蝴蝶结", "衣领"):
        bow = name == "胸前蝴蝶结"
        fabric = (ivory & (g >= 185)) if bow else dark
        wings = set()
        for piece in _regions(fabric, 0.006 * unit, radius):
            if abs(piece.x - w / 2) < 0.09 * w:
                mark("中央垂片", piece.mask)
            else:
                direction = "画面左" if piece.x < w / 2 else "画面右"
                mark(direction + ("褶瓣" if direction in wings else "结翼"), piece.mask)
                wings.add(direction)
        if len(wings) != 2:
            return [part]
        for piece in _regions(red, 0.002 * unit):
            jewel = _diamond(piece)
            if jewel is not None:
                mark("红色菱形宝石", jewel)
        for piece in _regions(gold, 0.0006 * unit):
            mark("金色扣饰", piece.mask)

    else:
        # The waist is located by its actual jewel and surrounding tracery.
        # No straight cut at the estimated waistline: classify whole islands.
        trim = next(_regions(gold, 0.05 * unit), None)
        if trim is None or abs(trim.x - cx) > 0.3 * fw or trim.w < 0.42 * fw:
            return [part]
        waist = None
        for piece in _regions(red, 0.002 * unit):
            if (
                abs(piece.x - trim.x) < trim.w * 0.2
                and abs(piece.y - trim.y) < trim.h * 0.32
            ):
                jewel = _diamond(piece)
                if jewel is not None:
                    mark("腰扣红色菱形宝石", jewel)
                    waist = piece
                    break
        if waist is None:
            return [part]
        mark("束腰金纹", trim.mask)
        for piece in _regions(gold, 0.003 * unit):
            if abs(piece.x - waist.x) < 0.25 * trim.w:
                label = "领口金饰" if piece.y < waist.y - trim.h else "束腰金纹"
            else:
                label = side(piece) + ("胸衣金边" if piece.y < waist.y else "裙侧金边")
            mark(label, piece.mask)
        for piece in _regions(red, 0.002 * unit):
            mark(
                side(piece) + ("肩部红饰" if piece.y < waist.y else "红色侧裙"),
                piece.mask,
            )
        for piece in _regions(ivory, 0.009 * unit, radius):
            if piece.w > trim.w * 0.7:
                label = "胸衣白片" if piece.y < waist.y else "白裙前片"
            else:
                label = side(piece) + (
                    "胸衣侧褶" if piece.y < waist.y - trim.h / 3 else "裙侧白褶"
                )
            mark(label, piece.mask)
        for piece in _regions(dark, 0.004 * unit, radius):
            label = (
                "束腰底布"
                if abs(piece.x - waist.x) < trim.w * 0.38
                else side(piece) + "腰侧衣片"
            )
            mark(label, piece.mask)

    if len(groups) < 2:
        return [part]

    # Attach outlines and antialiasing to the closest painted interior. Unrelated
    # fragments stay in the source layer. Every source pixel has exactly one owner.
    dist, nearest = cv2.distanceTransformWithLabels(
        (owner == 0).astype("uint8"), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL
    )
    lookup = np.zeros(nearest.max() + 1, dtype=owner.dtype)
    seeds = owner != 0
    lookup[nearest[seeds]] = owner[seeds]
    fringe = valid & ~seeds & (dist <= max(3, 0.025 * fw))
    if (valid & ~seeds & ~fringe).sum() < 0.003 * unit:
        fringe = valid & ~seeds
    owner[fringe] = lookup[nearest[fringe]]

    result = []
    for label, index in [*groups.items(), ("", 0)]:
        mask = valid & (owner == index)
        x, y, width, height = cv2.boundingRect(mask.astype("uint8"))
        if width and height:
            roi = np.s_[y : y + height, x : x + width]
            pixels = rgba[roi].copy()
            pixels[~mask[roi]] = 0
            result.append(
                dict(
                    part,
                    name=name + " · " + label if label else name,
                    x=part["x"] + x,
                    y=part["y"] + y,
                    image=Image.fromarray(pixels),
                )
            )
    return result


def refine_garment(parts, rig):
    """Refine only automatically detected costume pieces in front-to-back order."""
    if rig.get("binding", "automatic") != "automatic":
        return list(parts)
    result = []
    for part in parts:
        if part["kind"] == "clothes" and part["visible"]:
            result.extend(_split(part, rig["face"]))
        else:
            result.append(part)
    return result
