"""Register a fresh portrait + measured Flow planes and NB3 plates in an isolated job."""

import argparse
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image
from batch import file_hash, save_json, signature
from flow_bridge import stage_export
from flow_extract import validate_name
from flow_ingest import _read_manifest, _read_layers
from rigging import compose


def load_case(folder):
    spec = json.loads((folder / "case.json").read_text(encoding="utf8"))
    if spec["assets"] != {
        p: signature(folder / p) for p in ("actor", "detail", "补画", "portrait.png")
    }:
        raise ValueError("分件、参考原画或修补资料变更，请重新打包")

    def raw(dir_name):
        base, data, canvas, rows = _read_manifest(folder / dir_name)
        parts, boxes = _read_layers(base, data, canvas, rows)
        return canvas, parts, boxes, rows

    size, parts, boxes, rows = raw("actor")
    crop, detail, _, _ = raw("detail")
    slot = spec["plane"] - 1
    if slot < 0 or slot >= len(parts):
        raise ValueError("主图层号越界")
    x, y, w, h = boxes[slot]
    if tuple(crop) != (w, h):
        raise ValueError("二次拆分的画布需与主图中被拆层尺寸一致")
    for part in detail:
        part["x"] += x
        part["y"] += y
    split = parts[:slot] + detail + parts[slot + 1 :]
    # Keep raw copies intact. The labels apply only to these registered copies.
    for key, idx in spec["roles"].items():
        if type(idx) is not int or not 1 <= idx <= len(split):
            raise ValueError("指定的分件编号无效")
        tag, label = {
            "sclera": ("eye", "眼白"),
            "iris": ("eye", "虹膜"),
            "lash": ("eye", "睫线"),
            "brow": ("brow", "眉"),
            "lip": ("mouth", "鼻与嘴"),
            "cheek": ("face", "腮红"),
            "face": ("face", "脸底"),
            "dress": ("clothes", "胸衣和裙摆"),
            "torso": ("body", "肩袖和衣身"),
            "bands": ("hat", "头饰"),
            "bang": ("bangs", "刘海"),
            "hair": ("hair", "长发"),
        }[key]
        part = split[idx - 1]
        part.update(name="Flow · " + label, kind=tag)
    for j, p in enumerate(split):
        if p["kind"] == "bg" and j != len(split) - 1:
            p["kind"] = "other"
    return *size, split


def package(source, actor, detail, plane, roles, patches, inbox, name):
    validate_name(name)
    inbox.mkdir(exist_ok=True, parents=True)
    final = inbox / name
    if final.exists() or final.is_symlink():
        raise ValueError("目录已存在，请换一个实验名称")
    with TemporaryDirectory(dir=inbox, prefix=".assemble-") as temp:
        stage = Path(temp) / "case"
        stage.mkdir()
        with Image.open(source) as im:
            if im.format != "PNG" or getattr(im, "n_frames", 1) != 1:
                raise ValueError("原图需要单帧 PNG")
            im.verify()
        shutil.copyfile(source, stage / "portrait.png")
        for path, dest in ((actor, "actor"), (detail, "detail")):
            stage_export(path, stage / dest)
        (stage / "补画").mkdir()
        if patches:
            for sub in ("表情", "颈底", "后发"):
                d = patches / sub
                if not d.is_dir():
                    continue
                out = stage / "补画" / sub
                out.mkdir()
                for f in d.iterdir():
                    if f.name.startswith(".") or f.is_symlink() or not f.is_file():
                        continue
                    if f.suffix.lower() in (".json", ".png", ".jpg", ".jpeg"):
                        shutil.copyfile(f, out / f.name)
                if sub != "后发":
                    meta = json.loads(
                        (out / "reference.json").read_text(encoding="utf8")
                    )
                    if meta["sourceSha256"] != file_hash(source):
                        raise ValueError(f"{sub}参考图来源错误")
        base, _, _, rows = _read_manifest(actor)
        if not 1 <= plane <= len(rows):
            raise ValueError("主图层号越界")
        if len(set(roles.values())) != len(roles):
            raise ValueError("不能给同一层指定两个用途")
        save_json(
            stage / "case.json",
            dict(
                plane=plane,
                roles=roles,
                actorCount=len(rows),
                detailCount=len(_read_manifest(detail)[3]),
                splitSource=file_hash(stage / "actor" / rows[plane - 1]["file"]),
                assets={
                    p: signature(stage / p)
                    for p in ("actor", "detail", "补画", "portrait.png")
                },
            ),
        )
        w, h, layers = load_case(stage)
        stage.rename(final)
        print(final.name, f"{w}×{h}", len(layers), "个原位分件")


def fill_occlusions(parts, rig, original):
    """Use registered clean paint under visible pixels. Do not repaint the neutral pose."""
    size = tuple(rig["canvas"])
    layers = list(parts)

    def surface(kind):
        return np.asarray(compose(size, [p for p in original if p["name"] in kind]))

    def coords(layer):
        x, y = layer["x"], layer["y"]
        w, h = layer["image"].size
        return np.s_[y : y + h, x : x + w]

    fills = {}
    for name, selected, tag in (
        ("发束下方 · 衣料补片", ("Flow · 胸衣和裙摆", "Flow · 肩袖和衣身"), "fabric"),
        ("五官下方 · 肤色补片", ("Flow · 脸底",), "skin"),
    ):
        backing = surface(selected)
        for i, p in enumerate(layers):
            if p["name"] != name:
                continue
            region = backing[coords(p)]
            image = np.array(p["image"])
            ok = (image[:, :, 3] == 255) & (region[:, :, 3] >= 247)
            if tag == "skin":
                ok &= (
                    np.max(
                        np.abs(image[:, :, :3].astype(int) - region[:, :, :3]), axis=-1
                    )
                    < 22
                )
            image[ok, :3] = region[ok, :3]
            layers[i] = dict(p, image=Image.fromarray(image))
            fills[tag] = int(ok.sum())

    whites = surface(("Flow · 眼白",))
    for side in range(2):
        group = f"eye{side}"
        # Iris and highlights are sampled from the new illustration. The clean
        # white under it only appears when the iris moves inside the aperture.
        moving = [
            i
            for i, p in enumerate(layers)
            if p["group"] == group
            and any(k in p["name"] for k in ("虹膜", "瞳孔", "高光"))
        ]
        if not moving:
            continue
        coverage = (
            np.asarray(compose(size, [layers[i] for i in moving]))[:, :, 3] == 255
        )
        valid = coverage & (whites[:, :, 3] > 224) & (whites[:, :, 0] > 140)
        if valid.sum() < 0.68 * coverage.sum():
            continue
        patch = np.zeros_like(whites)
        patch[valid, :3] = whites[valid, :3]
        patch[valid, 3] = 255
        patch = Image.fromarray(patch)
        box = patch.getbbox()
        if not box:
            continue
        fills[f"sclera{side}"] = int(valid.sum())
        last = max(i for i, p in enumerate(layers) if p["group"] == group)
        for i in moving:
            layers[i] = dict(layers[i], group=f"iris{side}")
        layers.insert(
            last + 1,
            dict(
                name=("画面左", "画面右")[side] + " · Flow 眼白底",
                kind="eye",
                group=group,
                visible=True,
                x=box[0],
                y=box[1],
                image=patch.crop(box),
            ),
        )
    rig["flowFills"] = fills
    return layers


def refine(parts, rig, original, case):
    from garment import refine_garment
    from hair_parts import refine_hair
    from eye_parts import refine_eyes
    from joints import repair_joints

    history = {"initial": len(parts)}
    for name, fn in (
        ("hair", refine_hair),
        ("eyes", refine_eyes),
        ("clothes", refine_garment),
        ("joints", repair_joints),
    ):
        parts = fn(parts, rig)
        history[name] = len(parts)
    if case:
        from nb_neck import apply_neck
        from nb_expressions import apply_expressions
        from nb_nape import PLATE, apply_nape

        source = json.loads((case / "case.json").read_text(encoding="utf8"))
        rig["flowSource"] = source
        root = case / "补画"
        parts = fill_occlusions(parts, rig, original)
        history["flow"] = len(parts)
        if (root / "颈底").is_dir():
            parts = apply_neck(parts, rig, root / "颈底")
        if (root / "表情").is_dir():
            parts = apply_expressions(parts, rig, root / "表情")
        if (root / "后发").is_dir():
            parts = apply_nape(parts, rig, root / "后发")
            rig["napeSource"] = file_hash(root / "后发" / PLATE)
        history["paint"] = len(parts)
    rig["stages"] = history
    return parts


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    for key in ("source", "actor", "detail", "inbox"):
        ap.add_argument("--" + key, type=Path, required=True)
    ap.add_argument("--patches", type=Path)
    ap.add_argument(
        "--plane",
        type=int,
        required=True,
        help="One-based plane used for the second extraction",
    )
    ap.add_argument(
        "--roles",
        type=json.loads,
        required=True,
        help="JSON map of role to 1-based index after registration",
    )
    ap.add_argument("--name", required=True)
    package(**vars(ap.parse_args()))
