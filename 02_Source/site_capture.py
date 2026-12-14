"""Export a one-pose offline capture player and a same-origin Pages build."""

import argparse
import gzip
import struct
from base64 import b64decode, b64encode
from hashlib import sha256
import json
from pathlib import Path
import re

from site_workflow import workflow_section

ROOT = Path(__file__).resolve().parent.parent
LIVE = ROOT / "01_Player/Live.html"
POSTER = LIVE.with_suffix(".webp")
MODEL = '<script id="model" type="application/json">'
VISION = re.compile(
    r'<script id="mp-([a-z]+)" type="application/octet-stream">([A-Za-z0-9+/=]+)</script>'
)
# Homepage character roster, shown in place of the name title. The entry
# without "href" is the character on this page; give another character its
# own page and add it here with that link. "crop" is the head square in the
# 800 x 1024 opening frame.
ROSTER = [{"name": "桑多涅", "en": "Sandrone", "crop": (240, 225, 560, 545)}]


def roster_html():
    from io import BytesIO
    from PIL import Image

    items = []
    for who in ROSTER:
        frame = Image.open(POSTER).convert("RGBA").crop(who["crop"])
        head = Image.new("RGBA", frame.size, (238, 242, 245, 255))
        head.alpha_composite(frame)
        f = BytesIO()
        head.convert("RGB").resize((112, 112), Image.LANCZOS).save(f, "WEBP", quality=88)
        img = (
            f'<img src="data:image/webp;base64,{b64encode(f.getvalue()).decode()}" '
            f'alt="" width="56" height="56">'
        )
        label = f'{who["name"]} · {who["en"]}'
        if "href" in who:
            items.append(
                f'<a class="roster-item" href="{who["href"]}" title="切换到{label}" '
                f'aria-label="切换到{label}">{img}</a>'
            )
        else:
            items.append(
                f'<span class="roster-item" aria-current="page" title="当前角色：{label}" '
                f'role="img" aria-label="当前角色：{label}">{img}</span>'
            )
    items.append(
        '<span class="roster-item roster-soon" title="更多角色制作中" role="img" '
        'aria-label="更多角色制作中"><svg viewBox="0 0 24 24" aria-hidden="true">'
        '<path d="M12 5v14M5 12h14"/></svg></span>'
    )
    return (
        '<nav id="roster" aria-label="切换角色"><span class="roster-label">角色</span>'
        + "".join(items)
        + "</nav>"
    )


def homepage_top(page):
    """Swap the name title for the roster and move the voice button right."""
    title = re.compile(
        r'(<div class="identity quiet">)\s*<h1>[^<]*</h1>\s*<div class="logo">[^<]*</div>\s*'
        r'(<button id="b-voice".*?</button>)\s*(</div>)',
        re.S,
    )
    found = title.findall(page)
    if len(found) != 1:
        raise ValueError("Unexpected title block")
    voice = found[0][1]
    page = title.sub(lambda m: m[1] + roster_html() + m[3], page, count=1)
    utility = '<div class="utility">'
    if page.count(utility) != 1:
        raise ValueError("Missing utility bar")
    return page.replace(utility, utility + "\n     " + voice, 1)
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


# Mesh vertices are stored on a 1/256 pixel grid. The largest error is
# 1/512 pixel, and equal vertices in different layers stay equal.
POSE_SCALE = 256


def scene_webp(layer):
    """Lossy colour with lossless alpha for the layer textures.

    The textures are half of the first download. Quality 95 keeps the colour
    within a few levels and leaves every edge and every hole exactly as drawn.
    """
    from io import BytesIO
    from PIL import Image

    im = Image.open(BytesIO(b64decode(layer["image"].split(",")[1]))).convert("RGBA")
    f = BytesIO()
    im.save(f, "WEBP", quality=95, alpha_quality=100, method=6, exact=True)
    back = Image.open(BytesIO(f.getvalue())).convert("RGBA")
    if back.getchannel("A").tobytes() != im.getchannel("A").tobytes():
        raise ValueError("Texture alpha must survive unchanged")
    layer["image"] = "data:image/webp;base64," + b64encode(f.getvalue()).decode()


def scene_bytes(model):
    """2D deltas on quantised mesh vertices and on signed displacements."""
    import numpy as np
    from site_build import pack_webp

    grids = bytearray()
    for layer in model["layers"]:
        scene_webp(layer)
        for key, dtype in (("poses", "<u4"), ("field", "<u2")):
            if key not in layer:
                continue
            shape = (-1, layer["ny"], layer["nx"], 2)
            origin = np.frombuffer(b64decode(layer[key]), dtype).reshape(shape)
            if key == "poses":
                origin, order = np.unique(origin, axis=0, return_inverse=True)
                layer["poseOrder"] = order.ravel().tolist()
                vertices = origin.view("<f4").astype(np.float64)
                if not np.isfinite(vertices).all():
                    raise ValueError("Mesh vertices must be finite")
                origin = np.round(vertices * POSE_SCALE).astype("<i4").view("<u4")
                layer["poseScale"] = POSE_SCALE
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
    page = homepage_top(page)
    page = page.replace(
        '<div class="portrait">',
        """<div class="portrait">
    <div id="live-meter" class="quiet"><span>正在加载角色</span>
    <progress value="0" max="100" aria-label="下载进度"></progress></div>""",
        1,
    )
    links = """<nav class="live-links" aria-label="项目链接">
      <a href="#workflow">制作流程 ↓</a>
      <a href="#vision">识别算法 ↓</a>
      <a href="./layers/" target="_blank" rel="noopener">分层浏览 ↗</a>
      <a href="https://github.com/Furinaaa-Cancan/remlab-live2d-studio" target="_blank" rel="noopener">GitHub ↗</a>
      <a href="https://github.com/Furinaaa-Cancan/remlab-live2d-studio/blob/main/LICENSE.md"
         target="_blank" rel="noopener">仅限非商用 ↗</a></nav>"""
    # Start the portrait's download from <head>; the boot script, at the end
    # of a 700 KB page, picks up the same response.
    preload = (
        f'<link rel="preload" href="{assets["scene"][0]}" as="fetch" '
        'crossorigin fetchpriority="high">'
    )
    css = preload + """<link rel="icon" href="data:,"><style>
.live-links{display:flex;align-items:center;gap:14px;padding:14px var(--gutter);flex-wrap:wrap}
.live-links a{color:var(--muted);font-size:12px;text-decoration:none;line-height:2}
.live-links a:hover,.live-links a:focus-visible{color:var(--accent);text-decoration:underline}
</style>"""
    footer = "  </div>\n </aside>"
    if page.count(footer) != 1:
        raise ValueError("Missing controls footer")
    page = page.replace(footer, links + "\n" + footer).replace(
        "</head>", css + "</head>"
    )
    if page.count("</main>") != 1:
        raise ValueError("Missing player end")
    page = page.replace("</main>", "</main>\n" + workflow_section(write), 1)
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
