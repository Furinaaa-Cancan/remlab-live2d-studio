"""Fit a portrait's masked Nano Banana 3 neck plate behind its own opaque jaw."""

from hashlib import sha256
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from joints import _solid
from rigging import compose


def _registered_skin(plate, mask, info):
    # The editor slightly widens the V. Follow the returned contour column by
    # column, clear of the side strokes and the narrow line along the top.
    rgb = np.asarray(plate.convert("RGB"))
    h, w = rgb.shape[:2]
    if [w, h] != info["size"]:
        raise ValueError("NB3 上颈参考图尺寸不符")
    scale = w / info["guideWidth"]
    x = np.linspace(*info["skinSpan"], mask.shape[1], dtype=np.float32) * scale
    r, g, b = np.moveaxis(rgb[:, x.round().astype(int)].astype(np.int16), 2, 0)
    warm = (r > 75) & (r - g > 36) & (g - b > 3)
    if not warm.any(axis=0).all() or not mask.any(axis=0).all():
        raise ValueError("无法逐列对应上颈轮廓")
    rows = np.arange(mask.shape[0])[:, None]
    fraction = (rows - mask.argmax(axis=0)) / np.maximum(mask.sum(axis=0) - 1, 1)
    top, bottom = info["skinDepth"]
    y = warm.argmax(axis=0) + (top + fraction * (bottom - top)) * scale
    smooth = cv2.GaussianBlur(rgb, (0, 0), scale * 0.34)
    sample = cv2.remap(
        smooth, np.broadcast_to(x, mask.shape), y.astype(np.float32), cv2.INTER_LINEAR
    )
    r, g, b = sample[mask].astype(np.int16).T
    if not ((r > 130) & (r > g + 12) & (g > b)).all():
        raise ValueError("上颈取样超出肤色区域")
    return sample


def _jawline(result, box, strip, skin):
    """Move the original two-pixel jaw fringe with the face, leaving skin beneath."""
    (fi,) = [i for i, p in enumerate(result) if p["name"] == "脸与耳"]
    (ni,) = [i for i, p in enumerate(result) if p["name"] == "颈肩"]
    face, neck = result[fi], result[ni]
    y, x = np.nonzero(strip)
    fx, fy = x + box[0] - face["x"], y + box[1] - face["y"]
    nx, ny = x + box[0] - neck["x"], y + box[1] - neck["y"]
    head = np.array(face["image"])
    lower = np.array(neck["image"])
    extra = max(0, int(fy.max()) + 1 - head.shape[0])
    head = np.pad(head, ((0, extra), (0, 0), (0, 0)))
    # The far right corner belongs to the skull outline, not the neck.
    keep = (ny >= 0) & (nx >= 0) & (ny < lower.shape[0]) & (nx < lower.shape[1])
    indices = np.flatnonzero(keep)
    take = indices[
        (lower[ny[keep], nx[keep], 3] == 255) & (head[fy[keep], fx[keep], 3] == 0)
    ]
    source = ny[take], nx[take]
    head[fy[take], fx[take]] = lower[source]
    lower[ny[take], nx[take], :3] = skin[y[take], x[take]]
    result[fi] = dict(face, image=Image.fromarray(head))
    result[ni] = dict(neck, image=Image.fromarray(lower))
    return int(take.size)


def apply_neck(parts, rig, folder):
    """Use generated skin exclusively behind opaque face pixels in the neutral pose."""
    result = list(parts)
    if not folder or rig.get("binding", "automatic") != "automatic":
        return result
    folder = Path(folder)
    if not (folder / "reference.json").is_file():
        return result
    info = json.loads((folder / "reference.json").read_text(encoding="utf-8"))
    path = folder / "NB3_上颈_2K.jpg"
    if (
        info["model"] != "Nano Banana 3"
        or sha256(path.read_bytes()).hexdigest() != info["sha256"]
    ):
        raise ValueError("上颈补画来源或哈希校验失败")
    size = tuple(rig["canvas"])
    before = compose(size, parts).tobytes()
    if sha256(before).hexdigest() != info["workingRgbaSha256"]:
        raise ValueError("上颈补画与本次原画的中性位指纹不一致")
    matches = [i for i, p in enumerate(result) if p["name"] == "下巴下方 · 颈部补片"]
    if len(matches) != 1:
        raise ValueError("请先生成唯一的颈部补片")
    i = matches[0]
    patch = result[i]
    box = (patch["x"], patch["y"], *patch["image"].size)
    rgba = np.array(patch["image"])
    alpha = rgba[:, :, 3]
    mask = alpha == 255
    if (
        list(box) != info["box"]
        or sha256(alpha.tobytes()).hexdigest() != info["alphaSha256"]
    ):
        raise ValueError("上颈补画与本次缺口的坐标或遮罩不一致")
    face = _solid(result[:i], box, lambda p: p["visible"] and p["kind"] == "face")
    if not (face[:, :, 3][mask] == 255).all():
        raise ValueError("颈部补片超出正面脸底的完全遮挡范围")
    # The matte ends just above the original antialiased contour. Register
    # another two rows of the returned skin to remove that contour from the neck.
    full = np.pad(mask, ((0, 2), (0, 0)))
    extended = full | np.roll(full, 1, axis=0) | np.roll(full, 2, axis=0)
    with Image.open(path) as plate:
        skin = _registered_skin(plate, extended, info)
    rgba[mask, :3] = skin[full]
    result[i] = dict(patch, image=Image.fromarray(rgba))
    jaw_pixels = _jawline(result, box, extended & ~full, skin)
    if compose(size, result).tobytes() != before:
        raise ValueError("上颈补画改变了中性位")
    rig["neckSource"] = dict(
        model="Google Flow · Nano Banana 3",
        file=path.name,
        sha256=info["sha256"],
        sourceSha256=info["sourceSha256"],
        pixels=int(mask.sum()),
        jawPixels=jaw_pixels,
        box=list(box),
    )
    return result
