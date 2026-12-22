"""Build self-contained animated portraits from an inbox. One serial worker per batch."""

from __future__ import annotations

import argparse
import base64
from contextlib import ExitStack
from hashlib import sha256
import html
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile, TemporaryDirectory
from time import monotonic
from urllib.parse import quote


HERE = Path(__file__).resolve().parent
IMAGES = {".png", ".jpg", ".jpeg", ".webp"}
SOURCES = IMAGES | {".psd", ".psb"}
LAYOUTS = ("原位.json", "图层与坐标.json", "layout.json")


def has_layout(path):
    return not path.is_symlink() and any(
        (path / name).is_file() and not (path / name).is_symlink() for name in LAYOUTS
    )


def discover(root: Path) -> list[Path]:
    return sorted(
        p
        for p in root.iterdir()
        if not p.name.startswith(".")
        and not p.is_symlink()
        and (
            (p.is_file() and p.suffix.lower() in SOURCES)
            or (p.is_dir() and (has_layout(p) or has_layout(p / "actor")))
        )
    )


def input_files(path: Path) -> list[Path]:
    if path.is_file():
        return [path]
    return sorted(
        (
            p
            for p in path.rglob("*")
            if not any(s.startswith(".") for s in p.relative_to(path).parts)
            and p.suffix.lower() in SOURCES | {".json"}
            and not p.is_symlink()
            and p.is_file()
        ),
        key=lambda p: str(p.relative_to(path)),
    )


def file_hash(path):
    h = sha256()
    with path.open("rb") as stream:
        for buf in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(buf)
    return h.hexdigest()


def signature(path: Path) -> str:
    if path.is_file():
        return file_hash(path)
    h = sha256()
    for file in input_files(path):
        h.update(str(file.relative_to(path)).encode() + b"\0")
        h.update(bytes.fromhex(file_hash(file)))
    return h.hexdigest()


def build_version():
    from sandrone import master_version

    h = sha256(bytes.fromhex(master_version()))
    for name in (
        "batch.py",
        "rigging.py",
        "native_layers.py",
        "eye_parts.py",
        "hair_parts.py",
        "garment.py",
        "joints.py",
        "reproduction.py",
        "nb_nape.py",
        "nb_neck.py",
        "nb_expressions.py",
        "sandrone.py",
        "layer_sheet.py",
        "flow_ingest.py",
        "player.html",
        "segment.py",
        "inspect_rig.py",
    ):
        h.update(bytes.fromhex(file_hash(HERE / name)))
    return h.hexdigest()[:16]


def save_text(path, text):
    with NamedTemporaryFile(
        "w", encoding="utf-8", dir=path.parent, delete=False
    ) as tmp:
        tmp.write(text)
    Path(tmp.name).replace(path)


def save_json(path, obj):
    save_text(
        path, json.dumps(obj, ensure_ascii=False, allow_nan=False, indent=2) + "\n"
    )


def base_image(path):
    import numpy as np
    from PIL import Image, ImageOps
    from flow_ingest import load_flow
    from rigging import compose

    original = []
    if path.is_dir() and any(p.is_symlink() for p in path.rglob("*")):
        raise ValueError("请直接放入原始分件，不要在分层目录内使用符号链接")
    if path.is_dir() and (path / "case.json").is_file():
        from reproduction import load_case

        w, h, original = load_case(path)
        source, rgb, alpha, _ = base_image(path / "portrait.png")
        if (w, h) != source.size:
            raise ValueError("Flow 与原图的工作画布不一致")
        return source, rgb, alpha, original
    if path.is_file() and path.suffix.lower() in IMAGES:
        with Image.open(path) as im:
            if getattr(im, "n_frames", 1) != 1:
                raise ValueError("请提供单帧立绘")
            source = ImageOps.exif_transpose(im).convert("RGBA")
            source.thumbnail((960, 1200), Image.Resampling.LANCZOS)
    else:
        eyes = path / "eyes" if path.is_dir() and (path / "eyes").is_dir() else None
        base = path / "actor" if path.is_dir() and has_layout(path / "actor") else path
        w, h, original = load_flow(base, eyes)
        if w * h > 16_000_000:
            raise ValueError("分层画布超过 1600 万像素，请等比缩小后重试")
        source = compose((w, h), original)
    if min(source.size) < 160:
        raise ValueError("图像太小，短边至少需要 160 像素")
    alpha = np.asarray(source.getchannel("A"))
    rgb = Image.new("RGB", source.size, (247, 248, 249))
    rgb.paste(source, mask=source.getchannel("A"))
    # Keep original unassociated RGB even for translucent pixels in the PSD.
    return source, rgb, alpha, original


def materialize(
    folder, title, source, rgb, alpha, original, masks, progress, provenance, case=None
):
    import numpy as np
    from flow_ingest import write_psd, load_flow
    from rigging import layers_for, compose
    from native_layers import bind_native
    from layer_sheet import write_sheet
    from sandrone import MASTER

    w, h = rgb.size
    texture = rgb if alpha.min() == 255 else source.convert("RGB")
    # For a reproduction keep the source ink and reserve Flow textures for
    # newly exposed areas. A generated crop cannot replace neutral pixels.
    parts, rig = layers_for(texture, alpha, masks, None if case else original)
    native = bind_native(original, rig)
    rig["binding"] = "painted" if native is not None else "automatic"
    rig["sourceMatch"] = provenance
    if original and native is None:
        write_psd(folder / "input.psd", w, h, original)
    # Never swap in different artwork. An exact, unmodified source stack AND
    # a pixel-identical composite are both required to reuse painted occlusions.
    if provenance and len(original) in (15, 28):
        mw, mh, master = load_flow(MASTER)
        if (w, h) == (mw, mh) and np.array_equal(compose((w, h), master), source):
            native = bind_native(master, rig)
            if native is not None:
                rig["binding"] = "restored"
    if native is not None:
        parts = native
        rig["repairs"] = {}
    else:
        from reproduction import refine

        progress("细分发束、眼部和衣料，检查颈肩衔接")
        parts = refine(parts, rig, original, case)
    if rig["binding"] == "restored":
        progress("原位核对通过，复用桑多涅已有补画")
        rig["summary"] = f"{len(original)} 层原位一致，复用已有 104 层精修稿"
    elif rig["binding"] == "painted":
        rig["summary"] = "保留原生分层和已绘表情"
    else:
        rig["summary"] = "自动拆分与遮挡修补"
        if case:
            rig["summary"] = "Flow 分件与原画重组"
            if any(k in rig for k in ("neckSource", "expressionSource", "napeSource")):
                rig["summary"] += " · NB3 局部补画"
    check = compose(rgb.size, parts)
    diff = np.any(np.asarray(check) != np.asarray(source), axis=-1) & (alpha > 0)
    if diff.any() or not np.array_equal(np.asarray(check.getchannel("A")), alpha):
        raise ValueError(f"中性位复合不同，差异像素 {int(diff.sum())}")
    rig.update(title=title, neutralDiff=0, inputLayers=len(original))
    # The stage edge uses the same colour as the portrait background.
    edges = np.asarray(rgb)[: max(1, h // 3), [0, -1], :].reshape(-1, 3)
    color = np.median(edges, axis=0).astype(int)
    if np.mean(color) < 184 or np.max(np.std(edges.astype(float), axis=0)) > 22:
        color = (233, 239, 241)
    rig["bg"] = "#%02x%02x%02x" % tuple(color)
    save_json(folder / "rig.json", rig)
    rgb.save(folder / "preview.png")
    progress("写入透明分件和可编辑 PSD")
    write_psd(folder / "artwork.psd", w, h, parts)
    # Verify independently editable textures, including hidden poses.
    rw, rh, reread = load_flow(folder / "artwork.psd")
    assert (rw, rh, len(reread)) == (w, h, len(parts)), "PSD 回读尺寸不一致"
    for before, after in zip(parts, reread, strict=True):
        if any(
            before[k] != after[k] for k in ["x", "y", "visible", "name"]
        ) or not np.array_equal(before["image"], after["image"]):
            raise ValueError(f"PSD 回读不一致 {before['name']}")
    path = folder / "layers"
    path.mkdir()
    rows = []
    for i, p in enumerate(parts, 1):
        record = {k: v for k, v in p.items() if k != "image"}
        dest = path / f"{i:03d}_{p['group']}.png"
        p["image"].save(dest)
        rows.append(
            dict(record, file=dest.relative_to(path).as_posix(), size=p["image"].size)
        )
    save_json(path / "layout.json", dict(canvas=[w, h], layers=rows))
    write_sheet(folder, title)
    rig["layers"] = [
        dict(
            row,
            w=row["size"][0],
            h=row["size"][1],
            src="data:image/png;base64,"
            + base64.b64encode((path / row["file"]).read_bytes()).decode(),
        )
        for row in rows
    ]
    payload = json.dumps(
        rig, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    ).replace("<", "\\u003c")
    save_text(
        folder / "index.html",
        (HERE / "player.html").read_text(encoding="utf8").replace("__RIG__", payload),
    )
    return dict(
        layers=len(parts),
        binding=rig["binding"],
        summary=rig["summary"],
        sourceMatch=provenance,
        sourceLayers=len(original),
        warnings=rig["warnings"],
        canvas=rig["canvas"],
        neutralDiff=0,
        repairs=rig["repairs"],
    )


def cached_output(folder, signature, version):
    try:
        data = json.loads((folder / "complete.json").read_text(encoding="utf8"))
        if data["signature"] != signature or data["version"] != version:
            return False
        checks = data["files"]
        if not {
            "preview.png",
            "QA.jpg",
            "index.html",
            "artwork.psd",
            "browser-check.json",
            "rig.json",
            "layers/layout.json",
            "layers.html",
        }.issubset(checks):
            return False
        return all(
            (folder / name).resolve().is_relative_to(folder.resolve())
            and file_hash(folder / name) == digest
            for name, digest in checks.items()
        )
    except (OSError, KeyError, ValueError, TypeError):
        return False


def catalog(out, jobs):
    rows = []
    for item in jobs:
        title = html.escape(item["name"])
        if item["state"] == "done":
            base = quote(item["folder"])
            rows.append(
                f'<article><a href="{base}/index.html"><img src="{base}/preview.png" alt=""><h2>{title}</h2></a>'
                f'<p>{item["layers"]} 层 · <a href="{base}/layers.html">看分件</a> · <a href="{base}/QA.jpg">九向检查</a> · <a href="{base}/artwork.psd">下载 PSD</a></p></article>'
            )
        else:
            rows.append(
                f"<article><h2>{title}</h2><p>{html.escape(item['message'])}</p></article>"
            )
    save_text(
        out / "index.html",
        """<!doctype html><html lang="zh-Hans"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>模型库</title>
<style>body{margin:5vw;font:15px system-ui;color:#192931;background:#edf2f2}h1{font-size:30px}h2{font-size:18px;overflow-wrap:anywhere}main{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(266px,100%),1fr));gap:24px}article{background:white;padding:15px;border-radius:16px}img{width:100%;height:310px;object-fit:contain;border-radius:9px;background:#f6f8f9}a{text-decoration:none;color:#145950}a:hover{text-decoration:underline}p{color:#52646d}</style>
<h1>模型库</h1><p>点击立绘打开互动模型</p><main>"""
        + "".join(rows)
        + "</main></html>",
    )


def run(inbox, out, skip_failed=False):
    from PIL import UnidentifiedImageError
    from sandrone import match_source
    from segment import segment, load_cache
    from inspect_rig import Inspector

    inbox, out = inbox.resolve(), out.resolve()
    if inbox == out or inbox.is_relative_to(out) or out.is_relative_to(inbox):
        raise ValueError("请分开输入和输出目录")
    files = discover(inbox)
    out.mkdir(parents=True, exist_ok=True)
    cache = out / ".masks"
    cache.mkdir(exist_ok=True)
    version = build_version()
    report = out / "report.json"
    prev = {}
    if report.exists():
        prev = {
            j["source"]: j
            for j in json.loads(report.read_text(encoding="utf8"))["jobs"]
        }
    jobs = []

    def record():
        # Preserve the last completed rows if this worker is interrupted
        # before reaching later tasks. The next run rechecks every digest.
        rows = [
            prev.get(j["source"], j) if j["state"] == "pending" else j for j in jobs
        ]
        save_json(report, dict(version=version, jobs=rows))

    for path in files:
        jobs.append(
            dict(
                id=sha256(path.name.encode()).hexdigest()[:12],
                name=path.stem if path.is_file() else path.name,
                source=path.name,
                state="pending",
                message="等待处理",
                folder="",
                layers=0,
                warnings=[],
            )
        )
    record()
    with ExitStack() as stack:
        browser = None
        for path, j in zip(files, jobs, strict=True):
            started = monotonic()

            def progress(message):
                j.update(state="running", message=message)
                record()
                print(f"[{path.name}] {message}", flush=True)

            try:
                sig = signature(path)
                j.update(signature=sig, version=version)
                old = prev.get(path.name, {})
                if old.get("signature") == sig and old.get("version") == version:
                    if skip_failed and old["state"] == "failed":
                        j.update(old)
                        continue
                    if (
                        old["state"] == "done"
                        and Path(old["folder"]).name == old["folder"]
                        and cached_output(out / old["folder"], sig, version)
                    ):
                        j.update(
                            old, reused=True, message=old["summary"] + " · 复用成品"
                        )
                        continue
                base = (
                    re.sub(r"[^\w.-]", "_", j["name"])[:40]
                    + "-"
                    + j["id"][:6]
                    + "-"
                    + sig[:8]
                )
                progress("读取分层与画布")
                source, rgb, alpha, layers = base_image(path)
                key = sha256(str(rgb.size).encode() + rgb.tobytes()).hexdigest()
                entry = cache / (key + ".npz")
                masks = load_cache(rgb, entry)
                j["maskCache"] = masks is not None
                if masks is None:
                    progress("离线识别五官、头发与衣料")
                    masks = segment(rgb, entry)
                progress("拆件、补画和九向绑定")
                with TemporaryDirectory(dir=out, prefix=".build-") as temp:
                    folder = Path(temp) / "model"
                    folder.mkdir()
                    j.update(
                        materialize(
                            folder,
                            j["name"],
                            source,
                            rgb,
                            alpha,
                            layers,
                            masks,
                            progress,
                            match_source(path, layers),
                            path
                            if path.is_dir() and (path / "case.json").is_file()
                            else None,
                        )
                    )
                    progress("检查九向、表情、鼠标与风动")
                    if browser is None:
                        browser = stack.enter_context(Inspector())
                    result = browser.check(folder)
                    if not result["ok"]:
                        raise ValueError(
                            "浏览器验收失败 " + " / ".join(result["errors"])[:320]
                        )
                    j["warnings"].extend(result.get("warnings", []))
                    if signature(path) != sig:
                        raise ValueError("制作期间源文件发生变化，请重试")
                    checksums = {
                        p.relative_to(folder).as_posix(): file_hash(p)
                        for p in folder.rglob("*")
                        if p.is_file() and not p.name.startswith(".")
                    }
                    save_json(
                        folder / "complete.json",
                        dict(signature=sig, version=version, files=checksums),
                    )
                    dest = out / base
                    n = 1
                    while dest.exists():
                        n += 1
                        dest = out / (base + "-" + str(n))
                    folder.rename(dest)
                    j.update(
                        folder=dest.name,
                        state="done",
                        message=j["summary"] + " · 已通过检查",
                        reused=False,
                    )
            except UnidentifiedImageError:
                j.update(
                    state="failed",
                    message="读不到图像，请检查文件是否完整或重新导出 PNG",
                )
            except Exception as exc:
                j.update(
                    state="failed",
                    message=(str(exc).strip() or type(exc).__name__)[:420],
                )
            finally:
                if not j.get("reused") and not (
                    skip_failed and j["state"] == "failed" and j.get("seconds")
                ):
                    j["seconds"] = round(monotonic() - started, 2)
                record()
                print(j["source"], j["state"], j["message"], j["seconds"], flush=True)
    catalog(out, jobs)
    return 1 if any(j["state"] == "failed" for j in jobs) else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inbox", type=Path)
    parser.add_argument("-o", "--out", type=Path, required=True)
    parser.add_argument(
        "--skip-failed",
        action="store_true",
        help="Do not retry failed items with identical inputs",
    )
    args = parser.parse_args()
    raise SystemExit(run(args.inbox, args.out, args.skip_failed))
