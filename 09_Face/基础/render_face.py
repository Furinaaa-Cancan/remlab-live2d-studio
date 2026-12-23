"""从现有 Facecap 播放器离线导出正脸静帧，不启动相机。

python3 -B 工程/render_face.py 输入.json 输出目录 [--expressions 工程/expressions.js]
输入为 [{"id":"001", "face":{"blink":1}, "yaw":0, "pitch":0, "roll":0,
         "gazeX":0, "gazeY":0}]。头姿（度）及视线（播放器百分比）缺省为零。
"""
import argparse
import base64
import hashlib
import json
import math
import os
from pathlib import Path
import re
import struct

from playwright.sync_api import sync_playwright

TRIAL = Path(__file__).resolve().parent
REPO = Path(os.environ.get("REMLAB_REPO") or TRIAL.parents[1])
RUNTIME = Path(os.environ.get("FACE_BASE_RUN") or TRIAL / "_运行")
# 接的是 2026-12-13 本地打包的播放器，不在仓库里，见 09_Face/README.md
PLAYER = Path(os.environ.get("FACE_PLAYER") or RUNTIME / "播放器.html")
SIZE = 1280
POSE_KEYS = ("yaw", "pitch", "roll", "gazeX", "gazeY")


def external(folder):
    folder = folder.resolve()
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def environment():
    temp = str(external(RUNTIME / "tmp"))
    os.environ.update(TMPDIR=temp, TMP=temp, TEMP=temp, PYTHONDONTWRITEBYTECODE="1")


def player(expressions):
    # 只取 JSON 模型和第一个渲染脚本。后面的界面、摄像头、MediaPipe 不加载。
    text = PLAYER.read_text(encoding="utf-8")
    start = text.index('<script id="model" type="application/json">')
    end = text.index("</script>", text.index("<script>", start))
    html = text[start:end]

    def replace_once(old, new):
        nonlocal html
        if html.count(old) != 1:
            raise RuntimeError(f"Facecap 脚本定位失败 {old[:64]}")
        html = html.replace(old, new, 1)

    # 当前独立页面的内嵌版缺少 restLip，与 02_Source 不是相同文本。
    start = html.index("const Expressions = (() => {")
    block = html[start:html.index("\n})();", start) + len("\n})();")]
    digest = hashlib.sha256(block.encode()).hexdigest()
    if digest != "7647b8d5032a222b9bfddbc3cc9743a0a0f45e38f35c5e48083bb66a78c269e3":
        raise RuntimeError("Facecap 内嵌表情模块已变化，请核对注入位置")
    source = expressions.read_text(encoding="utf-8")
    if not re.search(r"\bconst\s+Expressions\s*=", source) or "</script" in source.lower():
        raise ValueError(f"需要完整的 Expressions 源码 {expressions}")
    replace_once(block, source)

    # 第 331 帧双手放低，躯干近乎竖直。只解一次静风平衡，停止 tick 和自动缩放。
    start = html.index(" if(stage)sizeStage();else ui();")
    replace_once(html[start:html.index("\n}", start)], """
 ready=true;
 playing=false;
 calm=true;
 index=331;
 tracked={yaw:0,pitch:0,roll:0,gazeX:0,gazeY:0,face:{}};
 setPoseDrive(index);
 window.exportFace = sample => {
   window.Sand.track(sample);
   trackGaze=[sample.gazeX,sample.gazeY];
   render(index,'live',true);
   if(gl.isContextLost()||gl.getError()!==gl.NO_ERROR)throw Error('WebGL 导出失败');
   return canvas.toDataURL('image/png');
 };
""")
    replace_once("crop=[(near?faceX:481)-ratio*h/2,near?faceY-344:1130-h,ratio*h,h];",
                 "crop=[faceX-350,faceY-445,700,700];")
    replace_once("if(stage)gl.clearColor(0,0,0,0);else gl.clearColor(", "gl.clearColor(")
    return (f'<!doctype html><meta charset="utf-8"><div id="stage">'
            f'<canvas width="{SIZE}" height="{SIZE}"></canvas></div>' + html + "</script>")


def samples(path):
    entries = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(entries, list) or not entries:
        raise ValueError("输入应为非空数组")
    seen = set()
    for item in entries:
        name = str(item["id"])
        if not re.fullmatch(r"[\w.-]+", name) or name.casefold() in seen:
            raise ValueError(f"文件名无效或重复 {name}")
        seen.add(name.casefold())
        pose = {k: item.get(k, 0) for k in POSE_KEYS}
        face = item["face"]
        if not isinstance(face, dict) or any(
                type(v) not in (int, float) or not math.isfinite(v)
                for v in (*pose.values(), *face.values())):
            raise ValueError(f"{name} 的姿态和表情通道须为有限数值")
        yield name, {**pose, "face": face}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--expressions", type=Path, default=REPO / "02_Source/expressions.js")
    args = parser.parse_args()
    entries = list(samples(args.input))
    environment()
    out = external(args.output)
    html = player(args.expressions)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=[
            "--enable-unsafe-swiftshader", "--use-angle=swiftshader",
            "--disable-background-networking", "--disable-gpu-shader-disk-cache",
            f"--disk-cache-dir={RUNTIME / 'cache' / 'face-export'}",
        ])
        try:
            page = browser.new_page(offline=True)
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.set_content(html, wait_until="domcontentloaded", timeout=60000)
            if errors:
                raise RuntimeError(errors[0])
            page.evaluate("() => window.Sand.ready")
            for name, sample in entries:
                data = page.evaluate("sample => window.exportFace(sample)", sample)
                png = base64.b64decode(data.removeprefix("data:image/png;base64,"), validate=True)
                if png[:8] != b"\x89PNG\r\n\x1a\n" or struct.unpack(">II", png[16:24]) != (SIZE, SIZE):
                    raise RuntimeError(f"{name} PNG 尺寸异常")
                target = out / f"{name}.png"
                if target.is_symlink():
                    raise ValueError(f"拒绝写入符号链接 {target}")
                target.write_bytes(png)
        finally:
            browser.close()
    print(f"{len(entries)} 张 {SIZE}×{SIZE} PNG 已写入 {out}")


if __name__ == "__main__":
    main()
