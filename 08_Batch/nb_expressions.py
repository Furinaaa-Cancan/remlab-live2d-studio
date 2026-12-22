"""Register a verified Flow expression edit and isolate the three hidden poses."""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from rigging import compose


def _align(source, reference, rig):
    """Fit a small similarity transform using features outside the edited areas."""
    size = source.size
    ref = np.asarray(reference.convert("RGB").resize(size, Image.Resampling.LANCZOS))
    target = np.asarray(source.convert("L"))
    gray = cv2.cvtColor(ref, cv2.COLOR_RGB2GRAY)
    mask = np.full(target.shape, 255, np.uint8)
    for x, y, w, h in (*rig["eyes"], rig["mouth"]):
        pad = round(w * 0.3)
        mask[max(0, y - pad) : y + h + pad, max(0, x - pad) : x + w + pad] = 0
    fw = rig["face"][2]
    old = cv2.goodFeaturesToTrack(target, 1500, 0.01, max(4, fw * 0.03), mask=mask)
    if old is None or len(old) < 20:
        raise ValueError("无法定位表情参考图的稳定特征")
    new, status, error = cv2.calcOpticalFlowPyrLK(
        target, gray, old, None, winSize=(17, 17), maxLevel=3
    )
    ok = (status.ravel() == 1) & (error.ravel() < 10)
    if ok.sum() < max(20, len(old) * 0.3):
        raise ValueError("表情参考图与当前原画的共同特征不足")
    matrix, inliers = cv2.estimateAffinePartial2D(
        new[ok], old[ok], ransacReprojThreshold=max(1.5, fw * 0.008)
    )
    if (
        matrix is None
        or inliers.mean() < 0.75
        or np.linalg.norm(matrix[:, :2] - np.eye(2)) > 0.08
        or np.linalg.norm(matrix[:, 2]) > 0.15 * fw
    ):
        raise ValueError("表情参考图的位置或比例变化过大")
    aligned = cv2.warpAffine(ref, matrix, size, flags=cv2.INTER_CUBIC)
    return aligned, dict(
        matrix=matrix.round(6).tolist(),
        anchors=int(inliers.sum()),
        tracked=int(ok.sum()),
    )


def _isolate(rgb, box, support=None):
    """Use only the visible eye matte or the closed contour of the open mouth."""
    x, y, w, h = box
    eye = support is not None
    margin = 0 if eye else round(w * 0.35)
    left, top = max(0, x - margin), max(0, y - margin)
    roi = np.s_[top : y + h + margin, left : x + w + margin]
    region = rgb[roi]
    gray = cv2.cvtColor(region, cv2.COLOR_RGB2GRAY)
    contrast = float(np.percentile(gray, 80)) - gray.astype(np.float32)
    if eye:
        # The lashes may touch vertical locks. Only follow horizontal strokes
        # inside the input eye matte, including the fainter eyelid crease.
        dark = (contrast > 21) & support[roi]
        line = np.ones((1, 2 * max(1, round(w * 0.024)) + 1), np.uint8)
        dark = cv2.morphologyEx(dark.astype("uint8"), cv2.MORPH_OPEN, line)
    else:
        dark = (contrast > 30).astype("uint8")

    count, labels, stats, centers = cv2.connectedComponentsWithStats(dark)
    if count < 2:
        raise ValueError("表情参考图没有清晰笔画")
    primary = 1 + int(np.argmax(stats[1:, 4]))
    _, _, width, height, _ = stats[primary]
    if not (
        w * 0.48 <= width <= w * 1.25
        and (height < h * 0.65 if eye else w * 0.2 < height < w * 0.9)
    ):
        raise ValueError("表情参考图的闭眼或张口轮廓不合适")
    layers = []

    def cut(name, pixels, alpha):
        alpha = np.rint(255 * alpha.astype(np.float32)).astype("uint8")
        u, v, bw, bh = cv2.boundingRect(alpha)
        if bw and bh:
            tile = np.dstack([pixels, alpha])[v : v + bh, u : u + bw].copy()
            tile[tile[:, :, 3] == 0] = 0
            layers.append(
                dict(name=name, image=Image.fromarray(tile), x=left + u, y=top + v)
            )

    ink = labels == primary
    kernel = np.ones((3, 3), np.uint8)
    if eye:
        crease = np.zeros_like(ink)
        for i in range(1, count):
            if stats[i, 2] >= 0.2 * w and 0.2 * h < centers[i, 1] < centers[primary, 1]:
                crease |= labels == i

        def stroke(mask):
            fringe = cv2.dilate(mask.astype("uint8"), kernel).astype(bool)
            return fringe & (contrast > 6) & support[roi]

        lashes = stroke(ink)
        fold = stroke(crease) & ~lashes
        cut("睫线", region, lashes)
        cut("眼皮褶影", region, fold)
        # The source eye matte contains a few fringe tips. The same matte
        # restores them on blink. Continue skin only behind removable strokes.
        skin = cv2.inpaint(
            region, (lashes | fold).astype("uint8"), 3, cv2.INPAINT_TELEA
        )
        cut("眼周补色", skin, support[roi])
        return layers

    contours, _ = cv2.findContours(
        ink.astype("uint8"), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )
    ink = cv2.drawContours(np.zeros_like(gray), contours, -1, 1, -1).astype(bool)
    edge = cv2.dilate(ink.astype("uint8"), kernel).astype(bool)
    matte = np.where(ink, 1, edge * np.clip((contrast - 7) / 50, 0, 1))

    def feature(mask):
        count, ids, stats, _ = cv2.connectedComponentsWithStats(
            (mask & ink).astype("uint8")
        )
        if count == 1:
            return np.zeros_like(ink)
        index = 1 + int(np.argmax(stats[1:, 4]))
        return ids == index if stats[index, 2] > 0.25 * width else np.zeros_like(ink)

    top_edge = stats[primary, 1]
    v = (np.arange(len(ink))[:, None] - top_edge) / height
    r, g, b = np.moveaxis(region.astype(np.int16), 2, 0)
    teeth = feature((v < 0.32) & (g > 181) & (abs(g - r) < 42))
    tongue = feature((v >= 0.25) & (r > 206) & (r - g > 47) & (g > 116))
    cut("张口 · 上齿", region, teeth)
    cut("张口 · 舌面", region, tongue)
    # Fill occluded areas with the reference's inner-mouth colour so hiding
    # the teeth or tongue exposes continuous dark paint in the editable PSD.
    cavity = region.copy()
    base = ink & ~teeth & ~tongue & (g > 58) & (g < 120)
    if base.any():
        cavity[teeth | tongue] = np.median(region[base], axis=0)
    cut("张口 · 口腔与唇缘", cavity, matte)
    return layers


def apply_expressions(parts, rig, folder):
    """Use this portrait's local NB3 reference; keep the neutral stack intact."""
    if not folder or rig.get("binding", "automatic") != "automatic":
        return list(parts)
    folder = Path(folder)
    if not (folder / "reference.json").is_file():
        return list(parts)
    info = json.loads((folder / "reference.json").read_text(encoding="utf-8"))
    path = folder / "闭眼张口_NB3.jpg"
    if (
        info["model"] != "Nano Banana 3"
        or sha256(path.read_bytes()).hexdigest() != info["sha256"]
    ):
        raise ValueError("表情参考图来源或哈希校验失败")
    targets = ("lid0", "lid1", "cavity")
    if not rig.get("mouth") or any(
        sum(not p["visible"] and p["group"] == k for p in parts) != 1 for k in targets
    ):
        raise ValueError("自动分层中缺少独立闭眼或张口替换层")
    size = tuple(rig["canvas"])
    source = compose(size, parts)
    if sha256(source.tobytes()).hexdigest() != info["workingRgbaSha256"]:
        raise ValueError("表情参考图与本次原画的中性位指纹不一致")
    with Image.open(path) as ref:
        rgb, alignment = _align(source, ref, rig)
    edits = {"cavity": _isolate(rgb, rig["mouth"])}
    for i, eye in enumerate(rig["eyes"]):
        support = (
            np.asarray(
                compose(
                    size, [p for p in parts if p["group"] in (f"eye{i}", f"iris{i}")]
                )
            )[:, :, 3]
            > 0
        )
        edits[f"lid{i}"] = _isolate(rgb, eye, support)
    rig["expressionSource"] = dict(
        model="Google Flow · Nano Banana 3",
        file=path.name,
        sha256=info["sha256"],
        sourceSha256=info["sourceSha256"],
        groups=list(targets),
        **alignment,
    )
    result = []
    for p in parts:
        group = p["group"]
        if p["visible"] or group not in edits:
            result.append(p)
            continue
        for region in edits[group]:
            child = dict(p, **region)
            if group.startswith("lid"):
                child["name"] = p["name"] + " · " + region["name"]
            result.append(child)
    return result
