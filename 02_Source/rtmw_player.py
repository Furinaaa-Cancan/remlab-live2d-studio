"""Add the optional RTMW3D-L worker to a built Handcap page, entirely offline."""

import argparse
from base64 import b64encode
from hashlib import sha256
from pathlib import Path

SOURCE = Path(__file__).resolve().parent
PLAYER = SOURCE.parent / "01_Player/Handcap.html"

# Pin the unmodified Microsoft runtime, separate from community model exports.
ASSETS = {
    "lib": (
        "ort.all.min.mjs",
        "a2030ec9a95584a3773d889dd2514ce42e5dcd0e6dfb8cf0c9b2e5647f1d7607",
    ),
    "glue": (
        "ort-wasm-simd-threaded.jsep.mjs",
        "3ee381d20a80f51a788a1c4a5872f6f1d047538dd4342f4af00062de5f9ea4c6",
    ),
    "wasm": (
        "ort-wasm-simd-threaded.jsep.wasm",
        "78feeeb3d08f6bcee94d938ed322f69073bb8076b5f9d34697a574ffba8deb48",
    ),
    "model": (
        "rtmw3d-l-fp16.onnx",
        "964b2f7679073542a3bb85b9346bbb8c836e3a1f9d4e8a6130cf1bd144970252",
    ),
}


def build(folder):
    assets = folder / "assets"
    page = PLAYER.read_text(encoding="utf-8")
    engine = (SOURCE / "rtmw_arm.js").read_text(encoding="utf-8")
    for old, new in (
        ("const HandEngine=(()=>{", "const MediaPipeHandEngine=(()=>{"),
        ("桑多涅 · 面捕与手捕</title>", "桑多涅 · RTMW3D-L 联动实验</title>"),
        ("开启摄像头后，正对镜头举手", "RTMW3D-L · 请用支持 WebGPU 的 Chrome"),
        ("载入双手识别…", "载入 RTMW3D-L 与双手识别…"),
        ("手捕启动失败，面捕仍可用", "请使用支持 WebGPU 半精度的 Chrome，或打开标准版"),
        ("show(note,prompt+", "show(note,'RTMW3D · '+prompt+"),
        ("window.Handcap=(()=>{", engine + "\nwindow.Handcap=(()=>{"),
    ):
        if page.count(old) != 1:
            raise ValueError(
                f"Rebuild Handcap first. Missing or duplicate marker {old}"
            )
        page = page.replace(old, new)
    notes = (
        "OpenMMLab RTMW3D-L FP16, Apache-2.0. Export from "
        "https://huggingface.co/RabbitDaisuke/rtmw3d-webgpu-onnx at "
        "2fc6f257743eb890a340a50bbaa3e46c5a313e83. "
        "Microsoft ONNX Runtime Web 1.27.0 upstream, MIT.\n"
    )
    notes += "\n".join(
        (assets / name).read_text(encoding="utf-8")
        for name in ("rt-license", "ms-license", "ms-notices")
    )
    page, end = page.rsplit("</body>", 1)
    target = folder / "HandcapRTMW3D.html"
    temp = target.with_suffix(".html.tmp")
    try:
        with temp.open("w", encoding="utf-8") as output:
            output.write(page)
            for key, (filename, digest) in ASSETS.items():
                data = (assets / filename).read_bytes()
                if sha256(data).hexdigest() != digest:
                    raise ValueError(f"Unexpected SHA-256 for {filename}")
                output.write(f'<script id="rt-{key}" type="application/octet-stream">')
                output.write(b64encode(data).decode())
                output.write("</script>\n")
            output.write('<script type="text/plain" id="rt-licenses">')
            output.write(notes.replace("</script", r"<\/script"))
            output.write("</script>\n</body>" + end)
        temp.replace(target)
    finally:
        temp.unlink(missing_ok=True)
    print(target, target.stat().st_size)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "folder", type=Path, help="Evaluation folder with an assets subdirectory"
    )
    build(parser.parse_args().folder)
