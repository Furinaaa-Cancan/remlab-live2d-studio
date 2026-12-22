"""Register a same-framing Nano Banana rear-hair plate behind the painted head."""

from pathlib import Path

import cv2
import numpy as np
from PIL import Image


PLATE = "NB3_后发底_2K.jpg"


def _registered_hair(path, size):
    with Image.open(path) as source:
        w, h = size
        if abs(source.width * h / (source.height * w) - 1) > 0.01:
            raise ValueError("后发底图须与原画保持同一画幅")
        # Preserve the full frame. Fitting a cropped hair silhouette to the
        # face would move the two curls and distort the painted nape.
        rgb = cv2.resize(
            np.asarray(source.convert("RGB")), (w, h), interpolation=cv2.INTER_AREA
        )
    red, green, blue = np.moveaxis(rgb.astype(np.int16), -1, 0)
    if np.mean(green > np.maximum(red, blue) + 55) < 0.2:
        raise ValueError("后发底图缺少可辨识的纯绿背景")
    # The reviewed plate is warm brown. Exclude JPEG spill along the key.
    hair = (red > green + 8) & (red > blue + 6)
    clean = cv2.erode(hair.astype("uint8"), np.ones((3, 3), np.uint8))
    return rgb, clean > 0


def apply_nape(parts, rig, folder):
    """Add the back-hair layer beneath all repairs but above the background."""
    if any(p["group"] == "nape" for p in parts):
        return list(parts)
    w, h = rig["canvas"]
    fx, fy, fw, fh = rig["face"]
    rgb, hair = _registered_hair(Path(folder) / PLATE, (w, h))

    stop = next((i for i, p in enumerate(parts) if p["kind"] == "bg"), len(parts))
    opaque = np.zeros((h, w), bool)
    face = np.zeros_like(opaque)
    for part in parts[:stop]:
        if not part["visible"] or part["name"].endswith("补片"):
            continue
        x, y = part["x"], part["y"]
        solid = np.asarray(part["image"].getchannel("A")) == 255
        area = np.s_[y : y + solid.shape[0], x : x + solid.shape[1]]
        opaque[area] |= solid
        if part["kind"] in {"face", "ear", "eye", "brow", "mouth"}:
            face[area] |= solid

    # Follow the actual cheeks and jaw. The curved upper cut excludes the
    # generated fringe in the middle, retaining the rear curls at both ears.
    distance = cv2.distanceTransform((~face).astype("uint8"), cv2.DIST_L2, 5)
    yy, xx = np.ogrid[:h, :w]
    u = (xx - (fx + fw / 2)) / (0.45 * fw)
    roof = fy + fh * (0.16 + 0.24 * np.maximum(0, 1 - u * u) ** 2)
    keep = opaque & hair & (distance <= 0.28 * fw) & (yy >= roof)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(keep.astype("uint8"))
    if n < 2:
        raise ValueError("后发底图未覆盖原画的头部")
    keep = labels == 1 + stats[1:, cv2.CC_STAT_AREA].argmax()
    if (keep & face).sum() < max(1, 0.5 * face.sum()):
        raise ValueError("后发底图与本轮脸部轮廓未对齐")

    x, y, width, height = cv2.boundingRect(keep.astype("uint8"))
    roi = np.s_[y : y + height, x : x + width]
    pixels = np.zeros((height, width, 4), np.uint8)
    pixels[keep[roi], :3] = rgb[roi][keep[roi]]
    pixels[keep[roi], 3] = 255
    patch = dict(
        name="后发 · NB3 耳侧与颈后补片",
        kind="backhair",
        group="nape",
        visible=True,
        x=x,
        y=y,
        image=Image.fromarray(pixels),
    )
    rig.setdefault("repairs", {})["nape"] = int(keep.sum())
    return [*parts[:stop], patch, *parts[stop:]]
