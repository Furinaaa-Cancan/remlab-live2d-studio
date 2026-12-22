"""Import local Flow image layers or normal PSD pixel layers in front-to-back order.

Coordinates refer to the original canvas, including after alpha trimming.  The
runtime representation bakes scale and opacity into each RGBA texture.  The
visible flag is separate, so a hidden expression can still be enabled later.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path
from tempfile import NamedTemporaryFile

from PIL import Image
from psd_tools import PSDImage
from psd_tools.api.layers import PixelLayer
from psd_tools.constants import BlendMode


_TAGS = {
    "bg": r"背景|底色背景|\b(?:bg|background)\b",
    "brow": r"眉|\b(?:eye ?brows?|brows?)\b",
    "mouth": r"嘴|口腔|开口|张口|闭口|唇|舌|牙|上齿|\b(?:mouth|lips?|teeth|tongue)\b",
    "nose": r"鼻|\bnose\b",
    "eye": r"眼|睫|虹膜|瞳|\b(?:eyes?|iris|pupils?|sclera|eyelashes?|eyelids?|lashes?)\b",
    "ear": r"耳廓|耳根|耳朵|\bears?\b",
    "face": r"脸|下颌|下巴|腮红|面颊|\b(?:face|jaw|chin|cheeks?|blush)\b",
    "neck": r"颈肩|颈部|脖|\bneck\b",
    "ribbon": r"红带|飘带|丝带|\b(?:ribbons?|bow)\b",
    "hat": r"头饰|帽|头箍|发箍|发卡|\b(?:hat|cap|headdress|headband)\b",
    "backhair": r"后发|后脑|内发|\b(?:back ?hair|rear ?hair|hair back)\b",
    "bangs": r"刘海|前发|\b(?:bangs?|fringe|front ?hair|hair front)\b",
    "hair": r"长发|短发|卷发|头发|发束|发梢|发丝|侧发|碎发|鬓|长卷|发尾|后颈短卷|耳后.*卷|\bhair\b",
    "skin": r"肤色|皮肤|裸肩|\bskin\b",
    "body": r"身体|躯干|手臂|上臂|前臂|\b(?:body|torso|arms?)\b",
    "clothes": r"衣|袖|裙|领|颈饰|颈结|腰|胸结|\b(?:clothes|dress|shirt|sleeves?|skirt|jacket)\b",
}


def _kind(name, tag=None, subgroup=None):
    if tag is not None:
        if tag not in (*_TAGS, "other"):
            raise ValueError(f"{name} 的 kind 无效 {tag!r}")
        return tag
    label = re.sub(r"[_\-.]+", " ", name.casefold())
    label = re.split(r"[（(]", label, maxsplit=1)[0] or label
    # A single layer with several features should not be animated as one of them.
    if "五官" in label or ("眉" in label and ("鼻" in label or "嘴" in label)):
        return "other"
    if subgroup in ("睁眼", "闭眼"):
        return "eye"
    if "蝴蝶结" in label and "头饰" not in label:
        return "ribbon"
    return next(
        (k for k, pattern in _TAGS.items() if re.search(pattern, label)), "other"
    )


def _integer(value):
    if isinstance(value, bool) or not re.fullmatch(
        r"[+-]?\d+(?:\.0+)?", str(value).strip()
    ):
        raise ValueError(f"需要整数像素，得到 {value!r}")
    return int(str(value).strip().split(".")[0])


def _pair(value, *, size=True):
    if isinstance(value, str):
        value = re.split(r"\s*[xX×,]\s*", value.strip())
    if isinstance(value, dict):
        value = [
            value.get("width", value.get("w")),
            value.get("height", value.get("h")),
        ]
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError(f"需要一对坐标或宽高，得到 {value!r}")
    a, b = map(_integer, value)
    if size and min(a, b) <= 0:
        raise ValueError(f"宽高应为正数，得到 {a}×{b}")
    return a, b


def _percent(value, field):
    n = float(str(value).strip().removesuffix("%"))
    if (
        not math.isfinite(n)
        or n < 0
        or (field == "scale" and n == 0)
        or (field == "opacity" and n > 100)
    ):
        raise ValueError(f"{field} 百分比无效 {value!r}")
    return n


def _check_box(x, y, w, h, canvas, name):
    if x < 0 or y < 0 or x + w > canvas[0] or y + h > canvas[1]:
        raise ValueError(f"{name} 超出 {canvas} 画布，位置 {(x, y)}，大小 {(w, h)}")


def _tight(name, im, x, y, visible, kind, opacity=100.0):
    if not isinstance(visible, bool):
        raise ValueError(f"{name} 的 visible 必须是布尔值")
    alpha = im.getchannel("A")
    box = alpha.getbbox()
    if box is None:
        raise ValueError(f"{name} 没有非透明像素")
    if opacity == 0:
        visible = False
    elif opacity != 100:
        im.putalpha(alpha.point([round(i * opacity / 100) for i in range(256)]))
        box = im.getchannel("A").getbbox() or box
    return dict(
        name=name,
        image=im.crop(box),
        x=x + box[0],
        y=y + box[1],
        visible=visible,
        kind=kind,
    )


def _read_manifest(folder):
    path = Path(folder)
    if path.is_dir():
        path = next(
            (
                path / f
                for f in ("原位.json", "图层与坐标.json", "layout.json")
                if (path / f).is_file()
            ),
            path / "原位.json",
        )
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("清单必须包含画布和按前到后排列的图层")
    rows = data.get("frontToBack", data.get("layers", data.get("rows")))
    if (
        not isinstance(rows, list)
        or not rows
        or not all(isinstance(r, dict) for r in rows)
    ):
        raise ValueError("缺少 frontToBack 或 layers 图层记录")
    canvas = data.get("canvas")
    if canvas is None and "width" in data:
        canvas = (data["width"], data["height"])
    if canvas is None and data.get("canvasLabel"):
        match = re.search(r"\d+\s*[×xX]\s*\d+", data["canvasLabel"])
        canvas = match.group() if match else None
    if canvas is None:
        # Some coordinate sheets record the canvas only in the last background.
        last = rows[-1]
        if _kind(last.get("name", "")) == "bg" and (last.get("x"), last.get("y")) == (
            0,
            0,
        ):
            canvas = last.get("size")
    return path.parent.resolve(), data, _pair(canvas), rows


def _read_layers(root, meta, canvas, rows, *, native_target=None):
    result, boxes = [], []
    for row in rows:
        file = row.get("file")
        if not isinstance(file, str) or not file:
            raise ValueError("清单中的图层缺少 file")
        path = (root / file).resolve()
        if not path.is_relative_to(root):
            raise ValueError("图层文件必须位于清单目录内")
        raw = row.get("name") or path.stem
        name = row.get("label") or meta.get("labels", {}).get(raw) or raw
        x, y = _pair(row.get("position", [row.get("x"), row.get("y")]), size=False)
        if float(row.get("rotation", 0)) != 0:
            raise ValueError(f"{name} 需要先烘焙旋转")
        scale = _percent(row.get("scale", 100), "scale") / 100
        opacity = _percent(row.get("opacity", 100), "opacity")
        with Image.open(path) as src:
            if row.get("size") is not None and src.size != _pair(row["size"]):
                raise ValueError(
                    f"{name} 图像像素大小 {src.size} 与清单 {row['size']} 不同"
                )
            im = src.convert("RGBA")
        if "displaySize" in row:
            size = _pair(row["displaySize"])
            _check_box(x, y, *size, canvas, name)
            if im.size == canvas:
                # Registered local passes can already be padded out to the full canvas.
                bx = im.getchannel("A").getbbox()
                if bx and (
                    bx[0] < x or bx[1] < y or bx[2] > x + size[0] or bx[3] > y + size[1]
                ):
                    raise ValueError(f"{name} 的可见像素超出了 displaySize")
                im = im.crop((x, y, x + size[0], y + size[1]))
        elif native_target is not None:
            # The inspector already reports offsets in display pixels. Ratios for
            # X and Y differ slightly when the native crop was upscaled by Flow.
            size = tuple(
                round(n * d / s) for n, d, s in zip(im.size, native_target, canvas)
            )
            if abs(im.width * scale - size[0]) > 1:
                raise ValueError(f"{name} 副本比例与待替换图层不一致")
        else:
            size = tuple(round(n * scale) for n in im.size)
        size = _pair(size)
        _check_box(x, y, *size, native_target or canvas, name)
        if im.size != size:
            im = im.resize(size, Image.Resampling.LANCZOS)
        result.append(
            _tight(
                name,
                im,
                x,
                y,
                row.get("visible", True),
                _kind(name, row.get("kind"), row.get("subgroup")),
                opacity,
            )
        )
        boxes.append((x, y, *size))
    return result, boxes


def _replace_eyes(eyes, canvas, layers, rows, boxes):
    root, meta, child_canvas, children = _read_manifest(eyes)
    registered = "sourcePosition" in meta or "sourceSize" in meta
    if registered and child_canvas != canvas:
        raise ValueError("眼部原位清单的画布与主图不同")
    if registered:
        size = _pair(meta["sourceSize"])
        xy = _pair(meta["sourcePosition"], size=False)
    else:
        # A raw extract stores the canvas at export resolution. The last
        # full-frame layer carries the display scale of the uploaded crop.
        base = children[-1]
        ratio = _percent(base.get("scale", 100), "scale") / 100
        size = tuple(round(n * ratio) for n in child_canvas)
        xy = None
    possible = [
        i for i, b in enumerate(boxes) if b[2:] == size and (xy is None or b[:2] == xy)
    ]
    if meta.get("source") and any(
        Path(r.get("file", "")).name == Path(meta["source"]).name for r in rows
    ):
        possible = [
            i
            for i in possible
            if Path(rows[i].get("file", "")).name == Path(meta["source"]).name
        ]
    if len(possible) != 1:
        raise ValueError("无法按文件名、位置和尺寸唯一匹配原双眼图层")
    (idx,) = possible
    parts, _ = _read_layers(
        root, meta, child_canvas, children, native_target=None if registered else size
    )
    for item in parts:
        if not registered:
            item["x"] += boxes[idx][0]
            item["y"] += boxes[idx][1]
        item["kind"] = "eye"
        item["visible"] &= layers[idx]["visible"]
    layers[idx : idx + 1] = parts


def _read_psd(path):
    doc = PSDImage.open(path)
    layers = []
    for part in reversed(list(doc.descendants())):
        if (
            part.has_mask()
            or part.clipping
            or part.blend_mode not in (BlendMode.NORMAL, BlendMode.PASS_THROUGH)
        ):
            raise ValueError(f"请先将 {part.name} 的蒙版、剪贴或混合效果栅格化")
        if part.is_group():
            if part.opacity != 255:
                raise ValueError(f"请先烘焙组 {part.name} 的不透明度")
            continue
        if part.kind != "pixel" or part.has_effects():
            raise ValueError(f"请将 {part.name} 转成无图层样式的像素图层")
        image = part.topil()
        if image is None:
            continue
        image = image.convert("RGBA")
        if not image.getchannel("A").getbbox():
            continue
        item = _tight(
            part.name,
            image,
            *part.offset,
            part.is_visible(),
            _kind(part.name, subgroup=getattr(part.parent, "name", None)),
            part.opacity * 100 / 255,
        )
        _check_box(item["x"], item["y"], *item["image"].size, doc.size, item["name"])
        layers.append(item)
    if not layers:
        raise ValueError("PSD 不含可用像素图层")
    return doc.width, doc.height, layers


def load_flow(folder: Path, eyes: Path | None = None) -> tuple[int, int, list[dict]]:
    """Load a directory, layout JSON, or flat/grouped normal pixel PSD."""
    folder = Path(folder)
    if folder.suffix.lower() in (".psd", ".psb") and folder.is_file():
        if eyes is not None:
            raise ValueError("替换双眼需要 Flow 原位清单，以保留裁切前的尺寸")
        return _read_psd(folder)
    root, meta, canvas, rows = _read_manifest(folder)
    layers, boxes = _read_layers(root, meta, canvas, rows)
    if eyes is not None:
        _replace_eyes(eyes, canvas, layers, rows, boxes)
    return canvas[0], canvas[1], layers


def write_psd(target: Path, width: int, height: int, layers: list[dict]) -> None:
    """Write a separate editable pixel layer per entry, including hidden variants."""
    if not layers:
        raise ValueError("无法写入空图层列表")
    size = _pair((width, height))
    psd = PSDImage.new("RGBA", size, color=(0, 0, 0, 0))
    preview = Image.new("RGBA", size)
    for item in reversed(layers):
        name = item["name"]
        x, y = _integer(item["x"]), _integer(item["y"])
        im = item["image"].convert("RGBA")
        _check_box(x, y, *im.size, size, name)
        layer = PixelLayer.frompil(im, psd, left=x, top=y)
        layer.name = name
        layer.visible = item.get("visible", True)
        if layer.visible:
            preview.alpha_composite(im, (x, y))
    # PSD's first extra channel is merged transparency only when the layer count
    # is negative. RGB in the composite preview is then stored over white.
    if preview.getchannel("A").getextrema()[0] != 255:
        info = psd._record.layer_and_mask_information.layer_info
        info.layer_count = -abs(info.layer_count)
        matte = Image.new("RGB", size, "white")
        matte.paste(preview, mask=preview.getchannel("A"))
        matte.putalpha(preview.getchannel("A"))
        preview = matte
    psd._record.image_data.set_data(
        [c.tobytes() for c in preview.split()], psd._record.header
    )
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=target.parent, suffix=".psd", delete=False) as tmp:
        temp = Path(tmp.name)
    try:
        with temp.open("wb") as f:
            psd._record.write(f)
        temp.replace(target)
    finally:
        temp.unlink(missing_ok=True)
