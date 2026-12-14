"""Pack the first-version production record into the homepage workflow poster.

The poster replays how Sandrone went from one portrait to 103 parts: Flow's
seven splits, the eye split, the NB3 repairs and the Python refinement. This
script reads the original snapshots outside the repository once and writes
small derived files to 03_Assets/Workflow. Only names, sizes and canvas
coordinates are kept. Flow project addresses, receipts and accounts are not.

    python3 02_Source/workflow_assets.py \
      --flow  "<桑多涅_人物设定>/Flow拆层" \
      --proof "<00_桑多涅第一版_流程核查>/03_证据"
"""

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import workflow_en as EN

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "03_Assets/Workflow"
CANVAS = (960, 1200)

# Flow's own layer names, shortened. F is Front and B is Back.
ROOTS = [
    ("L4", "01_Layer 4.png", "头饰"),
    ("L3", "02_Layer 3.png", "头发"),
    ("L2", "03_Layer 2.png", "脸颈"),
    ("L1", "04_Layer 1.png", "衣身"),
    ("BG", "05_Background.jpg", "背景"),
]
LEAVES = [
    ("4F", "01_Layer 4 · Front.png", "白金头饰与黑结"),
    ("4B", "02_Layer 4 · Back.png", "头饰红带"),
    ("3FF", "03_Layer 3 · Front · Front.png", "刘海与短发"),
    ("3FB", "04_Layer 3 · Front · Back.png", "长发"),
    ("3B", "05_Layer 3 · Back.png", "红带与碎发"),
    ("2FF", "06_Layer 2 · Front · Front.png", "双眼"),
    ("2FBF", "07_Layer 2 · Front · Back · Front.png", "眉鼻嘴"),
    ("2FBB", "08_Layer 2 · Front · Back · Back.png", "腮红"),
    ("2BF", "09_Layer 2 · Back · Front.png", "脸底含耳"),
    ("2BB", "10_Layer 2 · Back · Back.png", "颈肩"),
    ("L1", "11_Layer 1.png", "衣身"),
    ("BG", "12_Background.jpg", "背景"),
]
# The seven scissor rounds, in the order they were run (流程核查 §03).
ROUNDS = [
    ("L2", "2F", "2B"),
    ("2F", "2FF", "2FB"),
    ("L3", "3F", "3B"),
    ("2FB", "2FBF", "2FBB"),
    ("3F", "3FF", "3FB"),
    ("2B", "2BF", "2BB"),
    ("L4", "4F", "4B"),
]
NODE_NAMES = {"2F": "五官", "2B": "空白脸颈", "2FB": "其余五官", "3F": "主发"}
# Manual fix at 12 layers: the clothes go in front of the neck.
ORDER12 = ["4F", "4B", "3FF", "3FB", "3B", "2FF", "2FBF", "2FBB", "2BF", "L1", "2BB", "BG"]
EYES = ["上下眼线与睫毛", "眼部高光", "虹膜与瞳孔", "眼白"]
GROUPS = ["头发与头饰", "脸与五官", "肩袖与服装", "颈部与后发"]


def rgba(path):
    im = Image.open(path)
    return im.convert("RGBA")


def trim(im, x, y):
    box = im.getchannel("A").point(lambda a: 255 if a > 2 else 0).getbbox()
    if box is None:
        raise ValueError("Empty layer")
    return im.crop(box), x + box[0], y + box[1]


def on_canvas(layer):
    im, x, y = layer["im"], layer["x"], layer["y"]
    full = Image.new("RGBA", CANVAS)
    full.alpha_composite(im, (x, y))
    return full


def composite(layers):
    """Front-to-back list in, flattened canvas out."""
    out = Image.new("RGBA", CANVAS)
    for layer in reversed(layers):
        out.alpha_composite(on_canvas(layer))
    return out


class Atlas:
    """Shelf packing. Each item keeps its canvas box and its own pixel scale."""

    def __init__(self, width, pad=2):
        self.width, self.pad, self.items, self.images = width, pad, {}, []

    def add(self, key, im, x, y, scale):
        w, h = im.size
        size = (max(1, round(w * scale)), max(1, round(h * scale)))
        small = im.resize(size, Image.LANCZOS) if size != im.size else im
        self.images.append((key, small))
        self.items[key] = {"x": x, "y": y, "w": w, "h": h, "s": scale}

    def pack(self, mode):
        order = sorted(self.images, key=lambda kv: -kv[1].height)
        cx = cy = shelf = 0
        spots = {}
        for key, im in order:
            w, h = im.size
            if cx + w > self.width:
                cx, cy, shelf = 0, cy + shelf + self.pad, 0
            spots[key] = (cx, cy)
            cx += w + self.pad
            shelf = max(shelf, h)
        sheet = Image.new(mode, (self.width, cy + shelf), (0, 0, 0, 0) if mode == "RGBA" else "#10151c")
        for key, im in order:
            ax, ay = spots[key]
            sheet.paste(im, (ax, ay))
            self.items[key]["a"] = [ax, ay, im.width, im.height]
        return sheet


def parent_of(layer, candidates):
    """The earlier layer this one shares most opaque pixels with."""
    a = np.array(on_canvas(layer).getchannel("A").reduce(2)) > 40
    best, score = None, -1
    for key, other in candidates.items():
        b = other["_mask"]
        s = int((a & b).sum())
        if s > score:
            best, score = key, s
    return best


def checker(size, cell=10):
    im = Image.new("RGB", size, "#2a313b")
    d = ImageDraw.Draw(im)
    for y in range(0, size[1], cell):
        for x in range(0, size[0], cell):
            if (x // cell + y // cell) % 2:
                d.rectangle([x, y, x + cell - 1, y + cell - 1], fill="#353d48")
    return im


def flatten(im, size=None):
    base = checker(im.size)
    base.paste(im, (0, 0), im)
    return base.resize(size, Image.LANCZOS) if size else base


def qr_code(path):
    """A QR code to the repository for the poster banner. Only needs the
    optional qrcode package here; the Pages build reads the saved SVG."""
    try:
        import qrcode
        import qrcode.image.svg
    except ImportError:
        print("qrcode is not installed, keeping", path.name)
        return
    img = qrcode.make("https://github.com/Furinaaa-Cancan/remlab-live2d-studio",
                      image_factory=qrcode.image.svg.SvgPathImage, border=1)
    svg = img.to_string(encoding="unicode")
    svg = svg[svg.index("<svg"):]
    path.write_text(svg, encoding="utf-8")


NINE = ["Up-left", "Up", "Up-right", "Left", "Front", "Right", "Down-left", "Down", "Down-right"]


def nine_english(path):
    """The nine-direction figure with its tile titles in English."""
    im = Image.open(ROOT / "00_Start/Figures/Nine.jpg").convert("RGB")
    draw = ImageDraw.Draw(im)
    font = ImageFont.truetype("/System/Library/Fonts/HelveticaNeue.ttc", 30, index=1)
    for i, title in enumerate(NINE):
        x, y = (i % 3) * 640, (i // 3) * 360
        # Paint over the Chinese title only; the X / Y lines below stay.
        draw.rectangle((x + 14, y + 16, x + 150, y + 58), fill=im.getpixel((x + 160, y + 40)))
        draw.text((x + 21, y + 20), title, font=font, fill=(38, 47, 58))
    im.save(path, "JPEG", quality=90, optimize=True)


def build(flow, proof):
    OUT.mkdir(parents=True, exist_ok=True)
    cut = Atlas(2048)
    fig = Atlas(2048, pad=4)
    meta = {"canvas": list(CANVAS)}

    # 1. The portrait, scaled to the 960 × 1200 working canvas.
    portrait = rgba(ROOT / "05_Artwork/Portrait.png").resize(CANVAS, Image.LANCZOS)
    cut.add("portrait", portrait, 0, 0, 0.55)

    # 2. Flow: five first layers, the twelve leaves and the composites between.
    first = json.loads((flow / "01_首次拆层/原位.json").read_text(encoding="utf-8"))
    twelve = json.loads((flow / "02_十二层原件/原位.json").read_text(encoding="utf-8"))
    pos = {r["file"]: (r["x"], r["y"]) for r in first["frontToBack"] + twelve["frontToBack"]}
    nodes = {}
    for key, file, label in ROOTS:
        folder = flow / "01_首次拆层"
        im = rgba(folder / file)
        x, y = pos[file]
        if key == "BG":
            meta["bg"] = "#%02x%02x%02x" % tuple(np.array(im.convert("RGB")).reshape(-1, 3).mean(0).round().astype(int))
        nodes["r" + key] = {"im": im, "x": x, "y": y, "name": label}
    for key, file, label in LEAVES:
        im = rgba(flow / "02_十二层原件" / file)
        x, y = pos[file]
        nodes[key] = {"im": im, "x": x, "y": y, "name": label}
    nodes["L4"], nodes["L3"], nodes["L2"] = nodes["rL4"], nodes["rL3"], nodes["rL2"]
    nodes["L1"], nodes["BG"] = nodes["L1"], nodes["BG"]
    # Intermediate parents are shown as their two children laid back together.
    children = {p: (a, b) for p, a, b in ROUNDS}
    for parent in ["2FB", "2F", "2B", "3F"]:
        a, b = children[parent]
        flat = composite([nodes[a], nodes[b]])
        im, x, y = trim(flat, 0, 0)
        nodes[parent] = {"im": im, "x": x, "y": y, "name": NODE_NAMES[parent], "composite": True}
    flow_keys = ["L4", "L3", "L2", "L1", "BG", "2F", "2B", "2FF", "2FB", "3F", "3B", "2FBF", "2FBB", "3FF", "3FB", "2BF", "2BB", "4F", "4B"]
    for key in flow_keys:
        n = nodes[key]
        if key == "BG":
            continue
        cut.add("f:" + key, n["im"], n["x"], n["y"], 0.55)
        # Whole-canvas thumbnails for the split tree.
        thumb = Image.new("RGBA", CANVAS)
        thumb.alpha_composite(n["im"], (n["x"], n["y"]))
        cut.add("t:" + key, thumb, 0, 0, 0.12)
    meta["flow"] = {
        "names": {k: EN.FLOW[k] for k in flow_keys},
        "composite": [k for k in flow_keys if nodes[k].get("composite")],
        "first": ["L4", "L3", "L2", "L1", "BG"],
        "rounds": [list(r) for r in ROUNDS],
        "order12": ORDER12,
        "pos": {k: [nodes[k]["x"], nodes[k]["y"], *nodes[k]["im"].size] for k in flow_keys},
    }

    # 3. The eyes, from Flow's native crops scaled to twice their place.
    eyes = json.loads((flow / "03_双眼二次拆分/原位.json").read_text(encoding="utf-8"))
    eye_layers = []
    for i, row in enumerate(eyes["frontToBack"]):
        native = rgba(flow / "03_双眼二次拆分" / row["nativeFile"])
        dw, dh = row["displaySize"]
        big = native.resize((dw * 2, dh * 2), Image.LANCZOS)
        x, y = row["position"]
        cut.add(f"e:{i + 1}", big, x, y, 1)
        cut.items[f"e:{i + 1}"].update(w=dw, h=dh, s=2)
        shown = native.resize((dw, dh), Image.LANCZOS)
        eye_layers.append({"im": shown, "x": x, "y": y, "name": EYES[i], "key": f"e:{i + 1}"})
        cut.add(f"t:e{i + 1}", shown, x, y, 1)
    meta["eyes"] = [{"name": EN.EYES[i], "native": eyes["frontToBack"][i]["nativeSize"], "at": eyes["frontToBack"][i]["position"],
                     "size": eyes["frontToBack"][i]["displaySize"]} for i in range(4)]

    # 4. Fifteen layers: the twelve with the eye pair replaced by four.
    fifteen = []
    for key in ORDER12:
        if key == "2FF":
            fifteen += eye_layers
        else:
            fifteen.append({**nodes[key], "key": "f:" + key})
    for layer in fifteen:
        if layer["key"] != "f:BG":
            layer["_mask"] = np.array(on_canvas(layer).getchannel("A").reduce(2)) > 40

    # 5. Twenty-eight refined layers.
    rows28 = json.loads((proof / "05_28层原件/清单.json").read_text(encoding="utf-8"))
    refined = []
    for i, row in enumerate(rows28):
        im = rgba(proof / "05_28层原件" / row["file"])
        layer = {"im": im, "x": row["x"], "y": row["y"], "name": row["name"], "key": f"r:{i + 1:02d}"}
        refined.append(layer)
    lineage = {}
    fifteen_masks = {l["key"]: l for l in fifteen if "_mask" in l}
    for layer in refined:
        if layer["name"] == "米白背景" or layer["im"].size == CANVAS and layer["im"].getchannel("A").getextrema()[0] == 255:
            lineage[layer["key"]] = "f:BG"
            layer["bg"] = True
            continue
        lineage[layer["key"]] = parent_of(layer, fifteen_masks)
        layer["_mask"] = np.array(on_canvas(layer).getchannel("A").reduce(2)) > 40
        im, x, y = trim(layer["im"], layer["x"], layer["y"])
        cut.add(layer["key"], im, x, y, 0.55)
    meta["refined"] = [{"key": l["key"], "name": EN.name(l["name"]), "from": lineage[l["key"]], "bg": bool(l.get("bg"))} for l in refined]

    # 6. The 103 character parts, front to back.
    table = json.loads((ROOT / "03_Assets/Layers/图层与坐标.json").read_text(encoding="utf-8"))
    parts = []
    r_masks = {l["key"]: l for l in refined if "_mask" in l}
    for row in table["layers"]:
        im = rgba(ROOT / "03_Assets/Layers" / row["file"])
        layer = {"im": im, "x": row["x"], "y": row["y"]}
        key = f"p:{row['num']:03d}"
        cut.add(key, im, row["x"], row["y"], 0.62)
        # Closed eyes and the open mouth were drawn by NB3 and the back of the
        # head comes from Flow's inner-hair texture: none is cut from the 28.
        src = "NB3" if row["subgroup"] in ("闭眼", "张口") else "Flow" if 101 <= row["num"] <= 103 else None
        parts.append({
            "key": key, "num": row["num"], "name": EN.name(row["name"]), "group": GROUPS.index(row["group"]),
            "sub": EN.SUBS[row["subgroup"]], "on": row["visible"], "from": None if src else parent_of(layer, r_masks),
            **({"src": src} if src else {}),
        })
        if row["visible"]:
            layer["key"] = key
    meta["parts"] = parts
    meta["groups"] = EN.GROUPS

    # Check: the visible parts in number order give back the 28-layer front.
    a = np.array(composite([{"im": rgba(ROOT / "03_Assets/Layers" / r["file"]), "x": r["x"], "y": r["y"]}
                            for r in table["layers"] if r["visible"]]))
    b = np.array(composite([l for l in refined if not l.get("bg")]))
    meta["check"] = {"partsVsRefinedPixels": int((np.abs(a.astype(int) - b.astype(int)).max(2) > 2).sum())}

    # 7. NB3 neck repair: head and fixed plates before and after, as in the record.
    view = (250, 290, 710, 750)  # head plate, 40 px margin around the 380² view
    head0 = composite([nodes[k] for k in ["4F", "4B", "3FF", "3FB", "3B", "2FF", "2FBF", "2FBB", "2BF"]])
    face1 = rgba(flow / "04_下颌补画试样/09_脸底含耳_收回下巴边线.png")
    head1 = composite([nodes[k] for k in ["4F", "4B", "3FF", "3FB", "3B", "2FF", "2FBF", "2FBB"]]
                      + [{"im": face1, "x": 314, "y": 160}])
    fix0 = composite([nodes["L1"], nodes["2BB"]])
    neck1 = rgba(flow / "04_下颌补画试样/10_颈肩_下颌补画.png")
    body1 = rgba(flow / "04_下颌补画试样/11_身体服装_移出下巴残线.png")
    fix1 = composite([{"im": body1, "x": 18, "y": 539}, {"im": neck1, "x": 343, "y": 510}])
    for key, im in [("n:head0", head0), ("n:head1", head1)]:
        cut.add(key, im.crop(view), view[0], view[1], 1)
    inner = (290, 330, 670, 710)
    for key, im in [("n:fix0", fix0), ("n:fix1", fix1)]:
        cut.add(key, im.crop(inner), inner[0], inner[1], 1)
    meta["neck"] = {"view": list(inner), "record": json.loads((flow / "04_下颌补画试样/原位与位移核查.json").read_text(encoding="utf-8"))["checks"]}
    for k in ("flowEdit", "sourceFile"):
        meta["neck"].pop(k, None)

    # 8. Figures: NB3 inputs and outputs, at display size.
    neck = proof / "02_精拆底稿/neck"
    fig.add("g:plate", Image.open(neck / "plate.png").convert("RGB"), 0, 0, 0.62)
    fig.add("g:guide", Image.open(neck / "Neck_shadow_edit_guide.png").convert("RGB"), 0, 0, 0.4)
    fig.add("g:nb3", Image.open(flow / "04_下颌补画试样/Flow_生成原图.jpg").convert("RGB"), 0, 0, 0.1875)
    mask = Image.open(neck / "mask.png").convert("L")
    # Only the pixels inside the hand-drawn mask were taken from NB3.
    paste = Image.new("RGBA", CANVAS)
    paste.alpha_composite(neck1, (343, 510))
    tint = Image.new("RGBA", CANVAS, (110, 230, 170, 110))
    paste.alpha_composite(Image.composite(tint, Image.new("RGBA", CANVAS), mask))
    region = (343, 470, 622, 700)
    fig.add("g:paste", flatten(paste.crop(region)), 0, 0, 1)
    # Only the 2 × 4 image grid; the poster labels the rows and columns.
    fig.add("g:jaw", Image.open(flow / "04_下颌补画试样/下巴线随脸移动_前后对照.png").convert("RGB").crop((16, 88, 1202, 442)), 0, 0, 1)

    back = proof / "02_精拆底稿/back"
    fig.add("g:backtex", Image.open(back / "后发_Flow原件.jpg").convert("RGB"), 0, 0, 0.21)
    matte = rgba(back / "matte.png")
    fig.add("g:matte", flatten(matte.crop((150, 40, 810, 700))), 0, 0, 0.6)
    # Lift the face away: hair and headwear only, with and without the new back.
    hair = [r for r in table["layers"] if r["visible"] and r["group"] in ("头发与头饰",)]
    backs = [r for r in table["layers"] if r["num"] in (101, 102, 103)]
    def flat(rows):
        return composite([{"im": rgba(ROOT / "03_Assets/Layers" / r["file"]), "x": r["x"], "y": r["y"]} for r in rows])
    crop = (200, 60, 760, 760)
    fig.add("g:back0", flatten(flat(hair).crop(crop)), 0, 0, 0.72)
    fig.add("g:back1", flatten(flat(hair + backs).crop(crop)), 0, 0, 0.72)

    face = proof / "02_精拆底稿/face"
    blink = Image.open(face / "闭眼结果.jpg").convert("RGB")
    mouth = Image.open(face / "口部结果.jpg").convert("RGB")
    fig.add("g:blinkref", blink.crop((180, 560, 1880, 1280)), 0, 0, 0.3)
    fig.add("g:mouthref", mouth.crop((540, 1180, 1520, 1700)), 0, 0, 0.36)
    visible = [r for r in table["layers"] if r["visible"]]
    shut = [r for r in table["layers"] if r["visible"] and not 40 <= r["num"] <= 53] + [r for r in table["layers"] if 36 <= r["num"] <= 39]
    shut.sort(key=lambda r: r["num"])
    opened = [r for r in table["layers"] if r["visible"] and r["num"] != 57] + [r for r in table["layers"] if 58 <= r["num"] <= 62]
    opened.sort(key=lambda r: r["num"])
    eye_box, mouth_box = (318, 360, 648, 470), (420, 470, 548, 530)
    for key, rows in [("open", visible), ("shut", shut)]:
        fig.add(f"g:eye-{key}", flatten(flat(rows).crop(eye_box)), 0, 0, 1.4)
    for key, rows in [("closed", visible), ("open", opened)]:
        fig.add(f"g:mouth-{key}", flatten(flat(rows).crop(mouth_box)), 0, 0, 2)

    sheet = cut.pack("RGBA")
    sheet.save(OUT / "layers.webp", "WEBP", quality=86, alpha_quality=90, method=6)
    figs = fig.pack("RGB")
    figs.save(OUT / "figures.webp", "WEBP", quality=84, method=6)
    meta["atlas"] = {"size": list(sheet.size), "items": cut.items}
    meta["figures"] = {"size": list(figs.size), "items": fig.items}
    text = json.dumps(meta, ensure_ascii=False, separators=(",", ":"))
    assert "flow.google" not in text and "http" not in text
    (OUT / "workflow.json").write_text(text, encoding="utf-8")
    qr_code(OUT / "qr.svg")
    nine_english(OUT / "nine.jpg")
    print("layers.webp", sheet.size, (OUT / "layers.webp").stat().st_size,
          "figures.webp", figs.size, (OUT / "figures.webp").stat().st_size, meta["check"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--flow", type=Path, required=True)
    parser.add_argument("--proof", type=Path, required=True)
    args = parser.parse_args()
    build(args.flow, args.proof)
