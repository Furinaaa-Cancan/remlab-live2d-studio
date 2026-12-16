"""Pack the accepted Columbina v10 artwork, Flow captures and PSD layers.

    python3 -B 02_Source/columbina_poster_assets.py <哥伦比娅_人物设定>

Inputs stay outside the repository. All lists are in front-to-back order.
Only the public layer names, lineage, positions and sprite sheet are shipped.
"""

import argparse
import hashlib
import json
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image

import workflow_en as EN
from workflow_assets import Atlas, CANVAS, OUT, on_canvas, rgba


FLOW = {
    "L3": "Head & hair", "L2": "Costume & shoulders", "L1": "Feather headdress",
    "BG": "Background", "3F": "Face & front hair", "3B": "Back hair",
    "3FF": "Face & short hair", "3FB": "Long hair & ribbons",
    "3FFF": "Bangs & curls", "3FFB": "Face & inner hair",
    "3FFBF": "Face & side locks", "3FFBB": "Short inner hair",
    "3FFBFF": "Face", "3FFBFB": "Side locks", "3FFBFFF": "Features",
    "3FFBFFB": "Face base", "3FFBFFFF": "Eyes", "3FFBFFFB": "Brows, mouth, nose & blush",
    "2F": "Outer costume", "2B": "Inner dress & shoulders",
}

# Filenames in the accepted 20-layer stack bear the original layer numbers.
# The jacket and dress were extracted together from L2 in the eighth snapshot.
REFINED = [
    ("Bangs & curls", "3FFF"), ("Lash lines", "3FFBFFFF"), ("Highlights", "3FFBFFFF"),
    ("Iris & pupil", "3FFBFFFF"), ("Eye whites", "3FFBFFFF"), ("Brows", "3FFBFFFB"),
    ("Smile", "3FFBFFFB"), ("Nose", "3FFBFFFB"), ("Blush", "3FFBFFFB"),
    ("Face base", "3FFBFFB"), ("Side locks", "3FFBFB"), ("Short inner hair", "3FFBB"),
    ("Long hair & ribbons", "3FB"), ("Back hair", "3B"), ("Feathers & jewellery", "L2"),
    ("Outer sleeves", "L2"), ("Dress & straps", "L2"), ("Neck & shoulders", "L2"),
    ("Feather headdress", "L1"), ("Warm white background", "BG"),
]
PATCHES = {"NB3_上颈": ("n:neck", "Upper neck"), "NB3_后发": ("n:hair", "Back hair behind cheeks")}

SUBGROUPS = {
    "01": (0, "Bangs & curls"), "02": (1, "Closed eyes"), "03": (1, "Open eyes"),
    "04": (1, "Brows"), "05 表情/合口": (1, "Closed mouth"), "05 表情/张口": (1, "Open mouth"),
    "06": (1, "Face"), "07": (0, "Inner hair"), "08": (0, "Long hair & ribbons"),
    "09": (2, "Feathers & jewellery"), "10": (2, "Outer sleeves"), "11": (2, "Dress"),
    "12": (3, "Neck & shoulders"), "13": (3, "Back hair"), "14": (0, "Feather headdress"),
    "15": (3, "Back of head"),
}


def pair(name):
    return ["Left · " + name, "Right · " + name]


# Viewer-relative names in PSD order, including the nine hidden replacements.
PART_NAMES = [
    "Rose streak", *pair("Fine fringe"), "Left centre fringe", "Overlapping centre fringe",
    *pair("Upturned tip"), *pair("Flyaway by ear"), *pair("Curl behind ear"),
    *pair("Cheek curl"), "Crown & inner curve",
    "Left · Closed lashes", "Left · Lid crease", "Right · Closed lashes", "Right · Lid crease",
    *pair("Upper lashes"), *pair("Lower lashes"), *pair("Highlight"), *pair("Pupil"),
    *pair("Iris"), *pair("Eye white"), *pair("Brow"), "Smile", "Upper lip", "Lower lip",
    "Upper teeth", "Tongue", "Mouth interior", "Nose tip", *pair("Blush"), "Face & jawline",
    *pair("Side lock"), "Inner roots", *pair("Diamond clasp"), *pair("Diagonal ribbon"),
    *pair("Wraparound ribbon"), *pair("Flared tip"), *pair("Long front lock"), "Shared roots",
    "Golden crescent", "Four-point pendant", "Three blue beads", "Round moonstone", "Gold leaf setting",
    *pair("Shoulder sapphire"), *pair("Long inner plume"), *pair("Hanging feather"),
    *pair("Hanging ribbon"), *pair("Blue satin trim"), *pair("White sleeve feather"),
    *pair("Star-patterned veil"), *pair("Folded shoulder edge"), *pair("Gold piping"),
    *pair("Pleated sleeve & lining"), *pair("Crossed strap"), "Moon motif & gold trim",
    *pair("White side panel"), "Upper neck under jaw", "Neck, shoulders & upper arms",
    "Back hair behind cheeks", *pair("Inward curl"), "Crown & back roots",
    *pair("Upper plume"), *pair("Middle plume"), *pair("Lower plume"), *pair("Covert feather"),
    *pair("Tail feather"), "Continuous back hair",
]


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def checked_image(path, digest):
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Source checksum mismatch: {path.name}")
    return rgba(path)


def flow_id(name):
    if name == "Background":
        return "BG"
    code = name.removeprefix("Layer ").replace(" · Front", "F").replace(" · Back", "B")
    return "L" + code if len(code) == 1 else code


def fkey(code):
    return "BG" if code == "BG" else "f:" + code


def flow_layers(folder, layers):
    """All eight splits have direct snapshots, including intermediate parents."""
    pos, rounds, prev = {}, [], []
    for i in range(1, 10):
        path = folder / f"主图{i:02d}"
        rows = read(path / "原位.json")["frontToBack"]
        order = [flow_id(r["name"]) for r in rows]
        if prev:
            parent, = set(prev) - set(order)
            a, b = [k for k in order if k not in prev]
            idx = prev.index(parent)
            assert order == prev[:idx] + [a, b] + prev[idx + 1:]
            rounds.append([parent, a, b])
        else:
            first = order
        for code, row in zip(order, rows):
            if code in pos:
                continue
            assert row["scale"] == row["opacity"] == 100
            im = rgba(path / row["file"])
            im.info.clear()  # The JPEG background's file metadata differs from its PNG copy.
            x, y = row["x"], row["y"]
            layers[fkey(code)] = dict(im=im, x=x, y=y)
            pos[code] = [x, y, *im.size]
        prev = order
    assert set(pos) == set(FLOW)
    return dict(names=FLOW, composite=[], first=first, rounds=rounds, order12=order, pos=pos)


def accepted_layers(path, table, layers, aliases):
    """Use the approved display order. The rear hair goes behind the neck."""
    rows = {r["name"]: r for r in table["frontToBack"]}
    rows.update(table["patch_files"])
    refined, eyes, origins = [], [], {}
    for label in table["orderedWithNB3"]:
        row = rows[label]
        sheet = checked_image(path / row["file"], row["sha256"])
        assert sheet.size == CANVAS
        if label in PATCHES:
            key, name = PATCHES[label]
            src, parent = "NB3", None
            # Both accepted patches are padded to the full canvas.
            x, y, right, bottom = sheet.getbbox()
        else:
            number = int(row["file"][:2])
            name, source = REFINED[number - 1]
            src, parent = "Flow", fkey(source)
            key = "BG" if number == 20 else f"r:{number:02d}"
            x, y = row["source_xy"]
            w, h = row["crop"]
            right, bottom = x + w, y + h
            if 2 <= number <= 5:
                eyes.append(dict(name=name, native=row["native"], at=[x, y], size=[w, h]))
                aliases[f"e:{number - 1}"] = key
                aliases[f"t:e{number - 1}"] = key
        layer = dict(im=sheet.crop((x, y, right, bottom)), x=x, y=y)
        if src == "Flow" and row["source"].startswith("主图09/"):
            # Identical leaves are shared by the Flow and detail views.
            assert layer == layers[parent]
            if key != parent:
                aliases[key] = parent
        layers[key] = layer
        origins[row["file"]] = key
        refined.append(dict(key=key, name=name, bg=key == "BG", src=src, **{"from": parent}))
    return refined, eyes, origins


def psd_layers(folder, layers, origins):
    table = read(folder / "分层清单.json")
    assert (table["width"], table["height"]) == CANVAS
    rows = table["frontToBack"]
    assert len(rows) == len(PART_NAMES) + 1 == 104
    parts = []
    for num, row in enumerate(rows, 1):
        assert int(row["name"][:3]) == num
        im = rgba(folder / row["file"])
        assert im.size == (row["width"], row["height"]) and im.getbbox()
        layer = dict(im=im, x=row["x"], y=row["y"])
        if num == 104:
            assert layer == layers["BG"] and row["visible"]
            continue
        key = f"p:{num:03d}"
        layers[key] = layer
        code = row["group"][:2]
        group, sub = SUBGROUPS[row["group"] if code == "05" else code]
        source = row["source"][0]
        parent = None if source.startswith("NB3/") else origins[source]
        part = {"key": key, "num": num, "name": PART_NAMES[num - 1], "group": group,
                "sub": sub, "on": row["visible"], "variant": row["variant"], "from": parent}
        if any(s.startswith("NB3") for s in row["source"]):
            part["src"] = "NB3"
        parts.append(part)
    assert [p["num"] for p in parts if not p["on"]] == [15, 16, 17, 18, 34, 35, 36, 37, 38]
    return parts


def assemble(layers, keys):
    result = Image.new("RGBA", CANVAS)
    for key in reversed(keys):
        item = layers[key]
        result.alpha_composite(item["im"], (item["x"], item["y"]))
    return result


def build(folder):
    flow_dir = folder / "05_v10_拆层补画验收"
    accepted = flow_dir / "验收件"
    detail = folder / "06_v10_百层精拆"
    table = read(accepted / "原位.json")
    portrait = checked_image(folder / "01_原画/哥伦比娅_正面半身_v10_原设羽袖.png", table["checks"]["v10"])
    layers = {"portrait": dict(im=portrait.resize(CANVAS, Image.Resampling.LANCZOS), x=0, y=0)}
    aliases = {}
    flow = flow_layers(flow_dir, layers)
    refined, eyes, origins = accepted_layers(accepted, table, layers, aliases)
    parts = psd_layers(detail, layers, origins)
    twelve = [fkey(k) for k in flow["order12"]]
    i = twelve.index("f:3FFBFFFF")
    stages = dict(portrait=["portrait"], first=[fkey(k) for k in flow["first"]], order12=twelve,
                  eyes15=twelve[:i] + ["e:1", "e:2", "e:3", "e:4"] + twelve[i + 1:],
                  flow20=[r["key"] for r in refined if r["src"] == "Flow"],
                  patched22=[r["key"] for r in refined],
                  front=[p["key"] for p in parts if p["on"]] + ["BG"])
    for key, source in aliases.items():
        layers[key] = layers[source]
    for stage, file in [("order12", "主图12"), ("eyes15", "双眼回贴15"), ("flow20", "二拆20_补前"),
                        ("patched22", "二拆20")]:
        assert assemble(layers, stages[stage]) == rgba(accepted / f"{file}.png"), stage
    front = rgba(detail / "正面.png")
    assert assemble(layers, stages["front"]) == front == rgba(accepted / "二拆20.png")

    cut = Atlas(3584, pad=3)
    for key, layer in layers.items():
        if key in aliases:
            continue
        scale = 0.6 if key.startswith(("f:", "r:")) and layer["im"].width > 310 else 1
        cut.add(key, layer["im"], layer["x"], layer["y"], scale)
        if key.startswith("f:"):
            cut.add("t:" + key[2:], on_canvas(layer), 0, 0, 0.12)
    sheet = cut.pack("RGBA")
    for key, source in aliases.items():
        cut.items[key] = cut.items[source]
    assert max(sheet.size) <= 4096, sheet.size
    bg = np.asarray(layers["BG"]["im"])[:, :, :3].mean((0, 1)).round().astype(int)
    meta = dict(canvas=CANVAS, bg="#%02x%02x%02x" % tuple(bg), sourceSize=portrait.size, groups=EN.GROUPS,
                flow=flow, eyes=eyes, refined=refined, parts=parts, stages=stages, check={"partsVsRefinedPixels": 0},
                atlas=dict(size=sheet.size, items=cut.items))
    raw = json.dumps(meta, ensure_ascii=False, separators=(",", ":"))
    assert "http" not in raw and "flow.google" not in raw
    buf = BytesIO()
    sheet.save(buf, "WEBP", quality=90, alpha_quality=100, method=6)
    decoded = Image.open(buf).convert("RGBA")
    assert np.array_equal(np.asarray(decoded)[:, :, 3], np.asarray(sheet)[:, :, 3])
    proof = {}
    for key in stages["front"]:
        it = cut.items[key]
        x, y, w, h = it["a"]
        proof[key] = dict(im=decoded.crop((x, y, x + w, y + h)), x=it["x"], y=it["y"])
    delta = np.abs(np.asarray(assemble(proof, stages["front"]), dtype=int) - np.asarray(front))
    print(f"{sheet.size} · {len(buf.getbuffer())} bytes · RGB MAE {delta[:, :, :3].mean():.3f}")
    (OUT / "columbina.webp").write_bytes(buf.getvalue())
    (OUT / "columbina.json").write_text(raw, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("character", type=Path)
    build(parser.parse_args().character)
