"""Read-only Flow triage. Run before flow_refine.py, never send a browser action.

python3 flow_review.py --source Inbox/person.png --flow path/to/export
The default cache is Output/.masks next to Inbox. --cache also accepts one .npz.
Scores prioritize the next split, not calibrated probabilities. Rectangles
are [x, y, width, height] in the batch canvas before transparent-edge trimming.
"""

import argparse
from hashlib import sha256
import json
from pathlib import Path

import cv2
import numpy as np

from batch import base_image
from flow_ingest import _read_layers, _read_manifest
from rigging import compose
from segment import load_cache


def _edge(rgb):
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
    return gray - cv2.GaussianBlur(gray, (0, 0), 2)


def _register(rgb, canvas, layers):
    """Find the local pass in the source, discounting the artificial alpha rim."""
    w, h = canvas
    if w > rgb.shape[1] or h > rgb.shape[0]:
        return None
    merged = np.asarray(compose(canvas, layers))
    feature = _edge(merged[:, :, :3])
    inside = cv2.erode(
        (merged[:, :, 3] > 200).astype("uint8"), np.ones((9, 9), np.uint8)
    )
    feature[inside == 0] = 0
    if feature.std() < 1:
        return None
    matches = cv2.matchTemplate(_edge(rgb), feature, cv2.TM_CCOEFF_NORMED)
    _, best, _, (x, y) = cv2.minMaxLoc(matches)
    # A broad local peak is OK. A second plausible location is not.
    skip = max(4, round(min(w, h) * 0.03))
    matches[max(0, y - skip) : y + skip + 1, max(0, x - skip) : x + skip + 1] = 0
    if best < 0.15 or best - matches.max() < 0.07:
        return None
    return x, y, round(best, 3)


def _regions(rgb, masks, x, y, canvas):
    w, h = canvas
    roi = np.s_[y : y + h, x : x + w]
    regions = {
        key: m[roi] > 0
        for key, m in masks.items()
        if key
        in (
            "face",
            "eyes",
            "brows",
            "mouth",
            "hair",
            "bang",
            "headdress",
            "ribbon",
            "clothes",
            "sleeve",
            "bow",
            "collar",
            "iris",
            "pupil",
        )
    }
    if "hair" in regions and "bang" in regions:
        regions["other_hair"] = regions["hair"] & ~regions["bang"]
    # The detector's lash mask can cover the entire eye, including iris and
    # white. Separate the dark outline and neutral white outside the iris.
    if "eyes" in regions and "iris" in regions:
        iris = regions["iris"] | regions.get("pupil", False)
        regions["iris"] = iris
        outer = regions["eyes"] & ~iris
        hsv = cv2.cvtColor(rgb[roi], cv2.COLOR_RGB2HSV)
        regions["ink"] = outer & (hsv[:, :, 2] < 152)
        regions["white"] = outer & (hsv[:, :, 2] > 190) & (hsv[:, :, 1] < 52)
    return {k: m for k, m in regions.items() if m.sum() >= 12}


def _coverage(layers, canvas, regions):
    # Weight by front-to-back transmittance so fully painted hidden duplicates
    # (including the opaque background) cannot win a feature assignment.
    remaining = np.ones(canvas[::-1], np.float32)
    totals = {k: float(m.sum()) for k, m in regions.items()}
    for p in layers:
        if not p["visible"]:
            yield {}, {}
            continue
        x, y = p["x"], p["y"]
        a = np.asarray(p["image"].getchannel("A"), np.float32) / 255
        roi = np.s_[y : y + a.shape[0], x : x + a.shape[1]]
        visible = a * remaining[roi]
        remaining[roi] *= 1 - a
        mass = max(float(visible.sum()), 1)
        hit = {k: float(visible[m[roi]].sum()) for k, m in regions.items()}
        purity = {k: v / mass for k, v in hit.items()}
        # An obscured hair backing can be labelled from its paint footprint,
        # but only the visible ownership above may drive a split decision.
        if "hair" in regions:
            purity["raw_hair"] = float(a[regions["hair"][roi]].sum()) / max(
                float(a.sum()), 1
            )
        yield {k: hit[k] / totals[k] for k in hit}, purity


def _cheeks(layer, eyes):
    """Paired warm pink patches under the left and right eyes."""
    x, y, w, h = cv2.boundingRect(eyes.astype("uint8"))
    pixels = np.asarray(layer["image"])
    ys, xs = np.where(pixels[:, :, 3] > 100)
    if len(xs) < 16:
        return False
    r, g, b = np.median(pixels[ys, xs, :3], axis=0)
    xs = xs + layer["x"] - x
    ys = ys + layer["y"] - y
    return (
        r > 150
        and r > g + 30
        and abs(g - b) < 30
        and np.mean((ys > h * 0.7) & (ys < 2 * h)) > 0.8
        and np.mean(xs < 0.3 * w) > 0.3
        and np.mean(xs > 0.7 * w) > 0.3
    )


def _describe(hit, purity, local):
    """Labels and optional suggested action, based only on visible evidence."""

    def c(key):
        return hit.get(key, 0.0)

    if local:
        details = [
            (key, label)
            for key, label in (("ink", "睫线"), ("iris", "虹膜"), ("white", "眼白"))
            if c(key) > 0.49
        ]
        if details:
            label = "、".join(v for _, v in details)
            if len(details) >= 2:
                score = min(c(k) for k, _ in details)
                return label, ("split", score, f"{label}仍在同一层")
            return label, None
        if c("eyes") > 0.60:
            return "双眼", ("split", c("eyes"), "两眼集中，眼内边界需复核")
        if c("brows") > 0.5:
            return "眉", None
        if c("mouth") > 0.5:
            return "嘴部", None
        return "面部局部待核对", None

    face_keys = [c(k) for k in ("eyes", "brows", "mouth") if k in hit]
    features = sum(face_keys) / max(1, len(face_keys))
    if len(face_keys) >= 2 and features > 0.57 and c("eyes") > 0.55:
        if c("hair") > 0.14 and purity.get("hair", 0) > 0.15:
            # Prioritize the whole face/hair assembly. Once most hair is
            # separate, leave small mixed sections behind the other assemblies.
            priority = (features + c("hair")) / 2
            if c("hair") < 0.5:
                priority *= 0.9
            return "五官与头发", (
                "split",
                priority,
                f"五官覆盖 {features:.0%}，仍混有头发 {c('hair'):.0%}",
            )
        if c("face") > 0.55:
            return "脸与五官", (
                "new_extract",
                min(c("face"), features),
                "脸部已独立，取此层原尺寸图片另开局部二拆",
            )
        return "五官", ("split", features, "多个五官仍在同一层")
    if c("bang") > 0.55 and c("other_hair") > 0.5:
        return "额发与其余头发", (
            "split",
            min(c("bang"), c("other_hair")),
            "额发和其余发束仍主要由同一层承载",
        )
    if c("clothes") > 0.55 and c("sleeve") > 0.48:
        return "衣身与衣袖", (
            "split",
            0.5 * c("clothes") + 0.35 * c("sleeve"),
            f"衣料覆盖 {c('clothes'):.0%}，含衣袖 {c('sleeve'):.0%}",
        )
    if c("headdress") > 0.55 and c("bow") > 0.55:
        return "头饰与蝴蝶结", (
            "split",
            0.74 * min(c("headdress"), c("bow")),
            "头饰与蝴蝶结集中在同一层",
        )
    for k, label in (
        ("headdress", "头饰"),
        ("bow", "蝴蝶结"),
        ("ribbon", "垂带"),
        ("bang", "额发"),
        ("sleeve", "衣袖"),
        ("face", "脸底"),
        ("eyes", "双眼"),
        ("brows", "眉"),
        ("mouth", "嘴部"),
    ):
        if c(k) > 0.55:
            return label, None
    if purity.get("hair", 0) > 0.48:
        return "头发", None
    if purity.get("raw_hair", 0) > 0.9:
        return "后层头发", None
    if purity.get("clothes", 0) > 0.48:
        return "衣料", None
    return "遮挡或待核对", None


def review(source, flow, cache=None):
    """Return a compact JSON-compatible recommendation. No model or browser launch."""
    source, flow = Path(source), Path(flow)
    root, meta, canvas, rows = _read_manifest(flow)
    record = dict(
        source=source.name,
        flow=root.name,
        canvas=list(canvas),
        action="review",
        candidates=[],
        layers=[],
    )

    def manual(reason):
        return dict(record, action="review", reason=reason)

    if (
        not 2 <= len(rows) <= 12
        or min(canvas) < 16
        or canvas[0] * canvas[1] > 16_000_000
    ):
        return manual("图层数或画布尺寸异常，请核对导出")
    if any(
        not isinstance(row.get("name"), str) or not row["name"].strip() for row in rows
    ):
        return manual("图层缺少原始名称，请人工核对")
    if len({row["name"] for row in rows}) != len(rows):
        return manual("存在同名图层，无法唯一指定拆分目标")
    _, rgb, _, _ = base_image(source)
    path = Path(cache) if cache else source.parent.parent / "Output" / ".masks"
    if path.is_dir():
        key = sha256(str(rgb.size).encode() + rgb.tobytes()).hexdigest()
        path = path / (key + ".npz")
    masks = load_cache(rgb, path)
    if masks is None:
        return manual("缺少与这张原画匹配的分割缓存，请核对 --cache")
    layers, boxes = _read_layers(root, meta, canvas, rows)
    image = np.asarray(rgb)
    match = _register(image, canvas, layers)
    if match is None:
        return manual("与原画无法唯一对齐，请核对来源、裁切和缩放")
    x, y, fit = match
    local = canvas != rgb.size
    record.update(origin=[x, y], alignment=fit, mode="crop" if local else "full")
    regions = _regions(image, masks, x, y, canvas)
    coverage = list(_coverage(layers, canvas, regions))
    if local and (
        "eyes" not in regions
        or regions["eyes"].sum() < 0.7 * np.count_nonzero(masks["eyes"])
    ):
        return manual("局部图未覆盖完整双眼，请核对局部类型")
    for row, layer, box, (hit, purity) in zip(
        rows, layers, boxes, coverage, strict=True
    ):
        if row is rows[-1]:
            record["layers"].append(
                dict(name=row["name"], label="面部底图" if local else "背景")
            )
            continue
        label, proposal = _describe(hit, purity, local)
        if not layer["visible"]:
            label = "隐藏层"
        elif local and label == "面部局部待核对" and _cheeks(layer, regions["eyes"]):
            label = "双颊腮红"
        record["layers"].append(dict(name=row["name"], label=label))
        if proposal:
            action, score, reason = proposal
            if action == "split" and len(rows) >= 12:
                continue
            # Keep the original file and untrimmed display rectangle for the
            # next extraction; transparent margins matter to eye registration.
            rect = [x + box[0], y + box[1], *box[2:]]
            record["candidates"].append(
                dict(
                    name=row["name"],
                    file=row["file"],
                    label=label,
                    action=action,
                    rect=rect,
                    score=round(score, 3),
                    reason=reason,
                )
            )
    ranked = record["candidates"]
    ranked.sort(key=lambda item: -item["score"])
    for key in ("ink", "iris", "white") if local else ("eyes", "face"):
        fractions = sorted((hit.get(key, 0.0) for hit, _ in coverage), reverse=True)
        if fractions[1] > 0.3 and fractions[0] - fractions[1] < 0.15:
            return manual("同一特征由多个图层近似均分，请人工核对候选")
    if ranked:
        record["action"] = ranked[0]["action"]
        record["reason"] = ranked[0]["reason"]
        return record
    if local and {"睫线", "虹膜", "眼白"} <= {p["label"] for p in record["layers"]}:
        return dict(record, action="done", reason="睫线、虹膜、眼白已分别成层")
    if len(rows) == 12:
        return manual("主图已达 12 层，需确认目标后另开局部二拆")
    return manual("未找到可可靠继续拆分的混合层，请人工核对")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--flow", type=Path, required=True)
    parser.add_argument("--cache", type=Path)
    args = parser.parse_args()
    try:
        result = review(args.source, args.flow, args.cache)
    except (OSError, ValueError, KeyError, TypeError, cv2.error) as exc:
        result = dict(
            action="review",
            source=args.source.name,
            flow=args.flow.name,
            reason=str(exc)[:160],
            candidates=[],
        )
    print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))


if __name__ == "__main__":
    main()
