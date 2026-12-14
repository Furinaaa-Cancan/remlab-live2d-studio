"""Export a one-pose offline capture player and a same-origin Pages build."""

import argparse
import gzip
import struct
from base64 import b64decode, b64encode
from hashlib import sha256
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent.parent
LIVE = ROOT / "01_Player/Live.html"
POSTER = LIVE.with_suffix(".webp")
MODEL = '<script id="model" type="application/json">'
VISION = re.compile(
    r'<script id="mp-([a-z]+)" type="application/octet-stream">([A-Za-z0-9+/=]+)</script>'
)
FIGURE = ROOT / "00_Start/Figures/Vision.jpg"
VISION_CSS = """body{overflow-x:hidden;overflow-y:auto}
html{scroll-behavior:smooth}
#vision{background:#fbfaf5;border-top:1px solid #101d2914;padding:clamp(36px,7vw,84px) 0 clamp(40px,6vw,72px)}
.vision-wrap{max-width:1040px;margin:0 auto;padding:0 clamp(16px,4vw,32px)}
.vision-kicker{margin:0;color:var(--accent);font-size:13px;letter-spacing:.08em}
#vision h2{margin:6px 0 12px;font-size:clamp(24px,3.4vw,34px);line-height:1.25;font-weight:700}
.vision-lead{margin:0 0 24px;max-width:46em;color:var(--muted);font-size:15px;line-height:1.8}
.vision-figure{display:block;border-radius:10px;overflow:hidden;box-shadow:0 1px 3px #19283214,0 8px 30px #1928320f;background:#fbfaf5}
.vision-figure img{display:block;width:100%;height:auto}
.vision-notes{list-style:none;margin:26px 0 0;padding:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:14px 28px}
.vision-notes li{font-size:14px;line-height:1.75;color:var(--ink)}
.vision-notes b{display:inline-block;min-width:1.4em;color:var(--accent);font-size:15px}
.vision-foot{margin:26px 0 0;color:var(--muted);font-size:13px;line-height:1.8}
.vision-foot a{color:var(--accent)}
"""
VISION_NOTES = (
    ("a", "识别流程", "面部、手部和姿态三个模型在浏览器里运行，经个人校准和 One Euro 滤波后驱动角色。"),
    ("b", "面部", "478 个关键点换算成左右眼、左右眉、两侧嘴角和唇部开合 7 个通道，角色上 70 个对应点贴着五官图层。"),
    ("c", "手指", "每只手 21 个点，按掌面算出每节手指的弯曲。图中食指中节从 26.6° 弯到 90.1° 再松开。"),
    ("d", "接触与遮挡", "指尖贴脸时同侧眼睛眯起、腮红加深；手绕到脑后时手臂画到前发和脸后面；合十时两手沿掌缘对齐。"),
    ("e", "上半身", "左边身体固定，右边按双肩和髋部跟随，一起移动、倾斜和缩放。"),
    ("f", "袖子与长发", "举手、垂手和摆臂时，袖子与长发按肘高和手腕方向重排前后。"),
)


def vision_section(write):
    """The tracking figure below the player, served as a lazy WebP with the full JPEG linked."""
    import io
    from PIL import Image

    full = FIGURE.read_bytes()
    with Image.open(io.BytesIO(full)) as im:
        width, height = im.size
        small = im.convert("RGB").resize((width // 2, round(height / 2)), Image.LANCZOS)
        buf = io.BytesIO()
        small.save(buf, "WEBP", quality=86, method=6)
    big = write("vision", full, "jpg")
    web = write("vision", buf.getvalue(), "webp")
    notes = "\n".join(
        f"    <li><b>{k}</b>{title}　{text}</li>" for k, title, text in VISION_NOTES
    )
    return f"""<section id="vision" aria-labelledby="vision-title">
 <div class="vision-wrap">
  <p class="vision-kicker">实时识别算法</p>
  <h2 id="vision-title">从摄像头关键点到角色</h2>
  <p class="vision-lead">识别全部在你的浏览器里完成，摄像头画面不会上传。下面每一格都截自项目的检查视频，用的是已录好的关键点回放，不含真人画面。点图可以看原尺寸。</p>
  <a class="vision-figure" href="{big}" target="_blank" rel="noopener"><img src="{web}"
    srcset="{web} {width // 2}w, {big} {width}w" sizes="(max-width:1104px) 100vw, 1040px"
    width="{width}" height="{height}" loading="lazy" decoding="async"
    alt="实时识别算法组图：识别流程、面部七个表情通道、食指关节角度、贴脸与脑后遮挡、上半身跟随、袖子与长发的前后关系"></a>
  <ol class="vision-notes">
{notes}
  </ol>
  <p class="vision-foot">在 M4 Pro 上用 720p、30 fps 的模拟输入测得面捕和手捕约 30 次/秒、姿态约 29 次/秒、绘制约 60 帧/秒。单目摄像头只能估计深度和接触，手悬在脸前也可能被当成贴脸。
  <a href="https://github.com/Furinaaa-Cancan/remlab-live2d-studio#实时识别算法" target="_blank" rel="noopener">GitHub 上的完整说明 ↗</a>　<a href="#">回到角色 ↑</a></p>
 </div>
</section>"""


def export():
    """Retain the calibrated standing pose and its two matching glove cels."""
    page = (ROOT / "01_Player/Handcap.html").read_text(encoding="utf-8")
    head, raw = page.split(MODEL)
    payload, tail = raw.split("</script>", 1)
    model = json.loads(payload)
    n = len(model["poses"]) - 1
    for name in ("palmAngles", "poses", "root", "spine", "turn", "arms"):
        model[name] = [model[name][n]]
    # Retain the standing rig and framing, not the last performed expression
    # or its head tilt. Place the collar on the centre line of the stage.
    a, b = model["root"][0][:2]
    scale = (a * a + b * b) ** 0.5
    model["root"] = [
        [scale, 0, 0, 0, scale, 0, 481 - scale * 483, 641 - scale * 641, 1]
    ]
    model["poses"] = [[0, 0, 0, 0, 0]]
    model["spine"] = [[0, 0, 0, 0]]
    model["turn"] = [0]
    for key in model["reference"]:
        if key != "eyes":
            model["reference"][key] = [0]
    for glove in model["gloves"]:
        for part in (glove, glove["cuff"]):
            start, end = part["starts"][n : n + 2]
            data = b64decode(part["xy"])[2 * start : 2 * end]
            part["starts"] = [0, end - start]
            part["xy"] = b64encode(data).decode()
        # Optional colour renders are keyed by frame. Keep only the retained
        # frame, as frame 0; without one, drop the renders and their credit.
        render = glove.pop("renders", {}).get(str(n))
        if render:
            glove["renders"] = {"0": render}
        else:
            glove.pop("credit", None)
    payload = json.dumps(model, separators=(",", ":"), ensure_ascii=False)
    page = head + MODEL + payload + "</script>" + tail
    validate(page)
    LIVE.write_text(page, encoding="utf-8", newline="\n")
    # Render the same neutral rig used on the first interactive frame.
    from playwright.sync_api import sync_playwright

    with (
        sync_playwright() as pw,
        pw.chromium.launch(
            args=[
                "--use-angle=metal",
                "--enable-gpu",
                "--use-fake-device-for-media-stream",
                "--use-fake-ui-for-media-stream",
            ]
        ) as browser,
    ):
        tab = browser.new_page(viewport={"width": 1440, "height": 1040}, offline=True)
        tab.goto(LIVE.as_uri())
        tab.evaluate("Sand.ready")
        poster = tab.evaluate("""()=>{
          const src=document.querySelector('#stage canvas'),dst=document.createElement('canvas');
          dst.width=800;dst.height=1024;
          const width=src.width*dst.height/src.height;
          Sand.close(false);
          dst.getContext('2d').drawImage(src,(dst.width-width)/2,0,width,dst.height);
          return dst.toDataURL('image/webp',.88).split(',')[1];
        }""")
    POSTER.write_bytes(b64decode(poster))
    print(LIVE.name, LIVE.stat().st_size, POSTER.name, POSTER.stat().st_size)


def validate(page):
    model = json.loads(page.split(MODEL)[1].split("</script>", 1)[0])
    if "sound" in model or len(model["poses"]) != 1 or "gloveRig" not in model:
        raise ValueError("Only the single-pose capture model may be released")
    if any(set(g.get("renders", {})) - {"0"} for g in model["gloves"]):
        raise ValueError("Only the released frame's glove render may be kept")
    if "trackmaker" in page.lower() or 'id="b-timeline"' in page:
        raise ValueError("Unexpected dance controls")
    if page.count("data:audio/") != len(model["lines"]):
        raise ValueError("Only the character's spoken lines are expected")


def scene_bytes(model):
    """Lossless 2D deltas on mesh bit patterns, including floating point data."""
    import numpy as np
    from site_build import pack_webp

    grids = bytearray()
    for layer in model["layers"]:
        pack_webp(layer)
        for key, dtype in (("poses", "<u4"), ("field", "<u2")):
            if key not in layer:
                continue
            shape = (-1, layer["ny"], layer["nx"], 2)
            origin = np.frombuffer(b64decode(layer[key]), dtype).reshape(shape)
            if key == "poses":
                origin, order = np.unique(origin, axis=0, return_inverse=True)
                layer["poseOrder"] = order.ravel().tolist()
            # Separate X and Y, then the byte planes, before compression.
            values = origin.transpose(0, 3, 1, 2).copy()
            values[:, :, 1:] -= values[:, :, :-1]
            values[:, :, :, 1:] -= values[:, :, :, :-1]
            layer[key] = [len(grids), values.size]
            grids.extend(values.view("u1").reshape(-1, values.itemsize).T.tobytes())
    for eye in model["reference"]["eyes"].values():
        pack_webp(eye)
    meta = json.dumps(model, ensure_ascii=False, separators=(",", ":")).encode()
    return gzip.compress(
        struct.pack("<I", len(grids)) + grids + meta, compresslevel=8, mtime=0
    )


def publish(dest):
    """Keep the site separate from the local dance player and the media archive."""
    if dest.exists() and any(dest.iterdir()):
        raise ValueError("Use an empty destination")
    dest.mkdir(parents=True, exist_ok=True)
    source = LIVE.read_text(encoding="utf-8")
    validate(source)
    assets = {}

    def write(key, data, extension="bin"):
        filename = f"{key}-{sha256(data).hexdigest()[:16]}.{extension}"
        (dest / filename).write_bytes(data)
        return filename

    def external(match):
        key, encoded = match.groups()
        data = b64decode(encoded, validate=True)
        assets["mp-" + key] = [write(key, data), len(data)]
        return f'<script id="mp-{key}" type="application/octet-stream" data-src="{assets["mp-" + key][0]}"></script>'

    page = VISION.sub(external, source)
    if len(assets) != 6:
        raise ValueError("Unexpected vision assets")
    head, raw = page.split(MODEL)
    payload, tail = raw.split("</script>", 1)
    model = json.loads(payload)
    for i, line in enumerate(model["lines"]):
        line["sound"] = write(f"line{i}", b64decode(line["sound"].split(",")[1]), "m4a")
    scene = scene_bytes(model)
    assets["scene"] = [write("scene", scene), len(scene)]
    # Defer the original scripts as one unit. The module runs after all
    # classic scripts, including Handcap's registration, just as offline.
    code = re.compile(r'<script( type="module")?>(.*?)</script>', re.S)
    classic, modules = [], []

    def collect(match):
        (modules if match[1] else classic).append(match[2])
        return ""

    page = head + code.sub(collect, tail)
    if len(classic) != 4 or len(modules) != 1:
        raise ValueError("Unexpected player scripts")
    start = "const model=JSON.parse($('#model').textContent);\n$('#model').remove();"
    if classic[0].count(start) != 1:
        raise ValueError("Missing model entry")
    classic[0] = classic[0].replace(start, "const model=scene;")
    runtime = "\n".join(classic + modules)
    for begin, end, replacement in (
        (
            "const str=atob(layer.poses)",
            "const {nx,ny,scope}=layer;",
            "const data=layer.poses;",
        ),
        (
            "const str=atob(layer.field)",
            "const z=new Float32Array",
            "const raw=layer.field;",
        ),
    ):
        if runtime.count(begin) != 1:
            raise ValueError(f"Unexpected mesh decoder: {begin}")
        start = runtime.index(begin)
        runtime = (
            runtime[:start] + replacement + "\n" + runtime[runtime.index(end, start) :]
        )
    boot = Path(__file__).with_name("capture_boot.js").read_text(encoding="utf-8")
    boot = boot.replace("__MANIFEST__", json.dumps(assets, separators=(",", ":")))
    boot = boot.replace("/*PLAYER*/", runtime)
    page = page.replace(
        "</body>", '<script type="module">\n' + boot + "\n</script>\n</body>"
    )
    poster = b64encode(POSTER.read_bytes()).decode()
    page = page.replace("<main>", "<main data-loading>", 1)
    page = page.replace(
        "<canvas></canvas>",
        f'<img id="live-poster" alt="" fetchpriority="high" src="data:image/webp;base64,{poster}"><canvas></canvas>',
        1,
    )
    page = page.replace('id="b-loading"', 'id="b-loading" hidden', 1)
    page = page.replace(
        '<div class="portrait">',
        """<div class="portrait">
    <div id="live-meter" class="quiet"><span>正在加载角色</span>
    <progress value="0" max="100" aria-label="下载进度"></progress></div>""",
        1,
    )
    links = """<nav class="live-links" aria-label="项目链接">
      <a href="#vision">识别算法 ↓</a>
      <a href="./layers/" target="_blank" rel="noopener">分层浏览 ↗</a>
      <a href="https://github.com/Furinaaa-Cancan/remlab-live2d-studio" target="_blank" rel="noopener">GitHub ↗</a>
      <a href="https://github.com/Furinaaa-Cancan/remlab-live2d-studio/blob/main/LICENSE.md"
         target="_blank" rel="noopener">仅限非商用 ↗</a></nav>"""
    css = """<link rel="icon" href="data:,"><style>
.live-links{display:flex;align-items:center;gap:14px;padding:14px var(--gutter);flex-wrap:wrap}
.live-links a{color:var(--muted);font-size:12px;text-decoration:none;line-height:2}
.live-links a:hover,.live-links a:focus-visible{color:var(--accent);text-decoration:underline}
""" + VISION_CSS + """</style>"""
    footer = "  </div>\n </aside>"
    if page.count(footer) != 1:
        raise ValueError("Missing controls footer")
    page = page.replace(footer, links + "\n" + footer).replace(
        "</head>", css + "</head>"
    )
    if page.count("</main>") != 1:
        raise ValueError("Missing player end")
    page = page.replace("</main>", "</main>\n" + vision_section(write), 1)
    style = Path(__file__).with_name("capture_boot.css").read_text(encoding="utf-8")
    page = page.replace("</head>", "<style>" + style + "</style></head>", 1)
    (dest / "index.html").write_text(page, encoding="utf-8", newline="\n")
    layers = (ROOT / "05_Artwork/Layers.html").read_bytes()
    if b"data:audio/" in layers or b"<audio" in layers:
        raise ValueError("Unexpected audio in layer viewer")
    (dest / "layers").mkdir()
    (dest / "layers/index.html").write_bytes(layers)
    print("Homepage", len(page.encode()), "scene", len(scene), "bytes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group(required=True)
    options.add_argument("--export", action="store_true")
    options.add_argument("--dist", type=Path)
    args = parser.parse_args()
    if args.export:
        export()
    else:
        publish(args.dist)
