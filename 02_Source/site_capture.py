"""Export the one-pose Sandrone player and the two-character Pages site."""

import argparse
import gzip
import struct
from base64 import b64decode, b64encode
from hashlib import sha256
import json
from functools import lru_cache
from pathlib import Path
import re

from arm_constraints import wire_arm
from columbina_body import wire_body
from columbina_gloves import wire_gloves
from columbina_mouth import mend_smile, wire_mouth
from live_capture import hand_layer, wire_columbina
from live_face import face_pack, face_style, head_pack, mood_files, wire_columbina_face, wire_live_face
from panel_unify import (camera_card, columbina_layer, panel_script, panel_style, sand_poses,
                         wire_columbina_panel, wire_sandrone_panel)
from site_workflow import workflow_section

ROOT = Path(__file__).resolve().parent.parent
LIVE = ROOT / "01_Player/Live.html"
COLUMBINA = ROOT / "01_Player/Columbina.html"
POSTER = LIVE.with_suffix(".webp")
MODEL = '<script id="model" type="application/json">'
SITE = "https://furinaaa-cancan.github.io/remlab-live2d-studio/"
RUNTIME_PATH = "/npm/@mediapipe/tasks-vision@0.10.35/"
# The public vendor files at this commit match the original .task archives.
MODEL_PATH = ("/gh/Furinaaa-Cancan/remlab-live2d-studio@"
              "7192fd274e16d074d8379eb6a2b06fa76af0c687/03_Assets/Vendor/mediapipe/")
VISION_PATHS = {
    "bundle": RUNTIME_PATH + "vision_bundle.mjs",
    "loader": RUNTIME_PATH + "wasm/vision_wasm_internal.js",
    "wasm": RUNTIME_PATH + "wasm/vision_wasm_internal.wasm",
    "face": MODEL_PATH + "face_landmarker.task",
    "hand": MODEL_PATH + "hand_landmarker.task",
    "pose": MODEL_PATH + "pose_landmarker_full.task",
}
ART = ROOT / "03_Assets/Workflow"
VISION = re.compile(
    r'<script id="mp-([a-z]+)" type="application/octet-stream">([A-Za-z0-9+/=]+)</script>'
)
# Each portrait comes from that player's own opening frame.
ROSTER = {
    LIVE: ("桑多涅", "Sandrone", "", (240, 225, 560, 545)),
    COLUMBINA: ("哥伦比娅", "Columbina", "columbina/", (240, 200, 700, 660)),
}


def head_tags(page, root, write, title, summary, path="", card=None):
    """Name the page, and give browsers an icon and shared links a picture."""
    name = re.compile(r"<title>[^<]*</title>")
    if len(name.findall(page)) != 1:
        raise ValueError("Expected one page title")
    icon = root + write("icon", (ART / "icon.png").read_bytes(), "png")
    tags = (f'<title>{title}</title>\n<meta name="description" content="{summary}">\n'
            f'<link rel="icon" type="image/png" href="{icon}"><link rel="apple-touch-icon" href="{icon}">\n')
    if card:
        picture = SITE + write(f"share-{card}", (ART / f"share-{card}.jpg").read_bytes(), "jpg")
        tags += (f'<link rel="canonical" href="{SITE}{path}">\n<meta property="og:type" content="website">\n'
                 f'<meta property="og:site_name" content="REM Lab">\n<meta property="og:title" content="{title}">\n'
                 f'<meta property="og:description" content="{summary}">\n<meta property="og:url" content="{SITE}{path}">\n'
                 f'<meta property="og:image" content="{picture}">\n<meta property="og:image:width" content="1200">\n'
                 f'<meta property="og:image:height" content="630">\n<meta name="twitter:card" content="summary_large_image">\n')
    return name.sub(lambda _: tags, page, count=1)


def missing_page(root, write):
    """GitHub Pages serves this for any unknown address, so links are absolute."""
    page = """<!doctype html>
<html lang="zh-Hans"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title></title>
<style>*{box-sizing:border-box}body{margin:0;min-height:100vh;display:grid;place-items:center;padding:24px;background:#0f1723;color:#fff;font:16px/1.7 system-ui,"PingFang SC",sans-serif;text-align:center}
b{color:#e9bd62}h1{font-size:30px;line-height:1.3;margin:10px 0 6px}p{margin:0 0 26px;color:#b8c3cf}
nav{display:flex;flex-wrap:wrap;justify-content:center;gap:10px}a{color:#fff;text-decoration:none;border:1px solid #ffffff40;border-radius:6px;padding:10px 18px}
a:hover,a:focus-visible{background:#b93341;border-color:#b93341}</style></head>
<body><main><b>REM Lab</b><h1>这一页不在了</h1><p>This page has moved or never existed.</p>
<nav><a href="ROOT">桑多涅 Sandrone</a><a href="ROOTcolumbina/">哥伦比娅 Columbina</a><a href="ROOT#workflow">制作流程 Poster</a><a href="ROOTlayers/">分层浏览 Layers</a></nav></main></body></html>
"""
    return head_tags(page.replace("ROOT", root), root, write, "找不到页面 · REM Lab", "这一页不在了。")


def layer_viewer(viewer):
    """Swap the embedded PNG parts for lossless WebP, a third smaller."""
    from io import BytesIO
    from PIL import Image

    def shrink(match):
        before = Image.open(BytesIO(b64decode(match[1])))
        f = BytesIO()
        before.convert("RGBA").save(f, "WEBP", lossless=True, exact=True, method=4)
        if Image.open(f).convert("RGBA").tobytes() != before.convert("RGBA").tobytes():
            raise ValueError("Layer pixels must survive unchanged")
        return "data:image/webp;base64," + b64encode(f.getvalue()).decode()

    return re.sub(r"data:image/png;base64,([A-Za-z0-9+/=]+)", shrink, viewer)


def roster_html(current, root):
    from io import BytesIO
    from PIL import Image

    items = []
    for player, (name, en, href, crop) in ROSTER.items():
        frame = Image.open(player.with_suffix(".webp")).convert("RGBA").crop(crop)
        head = Image.new("RGBA", frame.size, (238, 242, 245, 255))
        head.alpha_composite(frame)
        f = BytesIO()
        head.convert("RGB").resize((112, 112), Image.LANCZOS).save(f, "WEBP", quality=88)
        img = (
            f'<img src="data:image/webp;base64,{b64encode(f.getvalue()).decode()}" '
            f'alt="" width="56" height="56">'
        )
        img += f'<span class="roster-name">{name}</span>'
        label = f"{name} · {en}"
        if player != current:
            items.append(
                f'<a class="roster-item" href="{root}{href}" title="切换到{label}" '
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


def homepage_top(page, player, root):
    """Keep camera controls next to the roster and the voice button on the right."""
    title = re.compile(
        r'(<div class="identity quiet">)\s*<h1>[^<]*</h1>\s*<div class="logo">[^<]*</div>'
    )
    voice = re.compile(r'<button id="b-voice".*?</button>', re.S)
    utility = '<div class="utility">'
    buttons = voice.findall(page)
    if len(buttons) != 1 or len(title.findall(page)) != 1 or page.count(utility) != 1:
        raise ValueError(f"Unexpected {player.name} title or controls")
    page = title.sub(lambda m: m[1] + roster_html(player, root), page, count=1)
    page = voice.sub("", page, count=1)
    return page.replace(utility, utility + "\n     " + buttons[0], 1)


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


def scene_webp(image, quality=95, exact=True):
    """Compress only the published colour channels, retaining size and exact alpha."""
    from io import BytesIO
    from PIL import Image

    im = Image.open(BytesIO(b64decode(image.split(",")[1]))).convert("RGBA")
    f = BytesIO()
    im.save(f, "WEBP", quality=quality, alpha_quality=100, method=6, exact=exact)
    back = Image.open(BytesIO(f.getvalue())).convert("RGBA")
    if back.getchannel("A").tobytes() != im.getchannel("A").tobytes():
        raise ValueError("Texture alpha must survive unchanged")
    return f.getvalue()


def pack_grid(grids, layer, key, raw):
    """Separate byte planes of 2D deltas, shared by both player formats."""
    import numpy as np

    shape = (-1, layer["ny"], layer["nx"], 2)
    origin = np.frombuffer(raw, "<u4" if key == "poses" else "<u2").reshape(shape)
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
    # ZigZag keeps both small positive and negative deltas in the low byte.
    # The high byte planes then compress as long runs of zeroes.
    signed = values.view(f"<i{values.itemsize}")
    values = (signed << 1) ^ (signed >> (8 * values.itemsize - 1))
    layer[key] = [len(grids), values.size]
    grids.extend(values.view("u1").reshape(-1, values.itemsize).T.tobytes())


def scene_bytes(model):
    from site_build import pack_webp

    grids = bytearray()
    for layer in model["layers"]:
        data = scene_webp(layer["image"])
        layer["image"] = "data:image/webp;base64," + b64encode(data).decode()
        for key in ("poses", "field"):
            if key in layer:
                pack_grid(grids, layer, key, b64decode(layer[key]))
    for eye in model["reference"]["eyes"].values():
        pack_webp(eye)
    return scene_archive(grids, model)


def scene_archive(grids, model):
    meta = json.dumps(model, ensure_ascii=False, separators=(",", ":")).encode()
    return gzip.compress(
        struct.pack("<I", len(grids)) + grids + meta, compresslevel=8, mtime=0
    )


def sandrone_page(page, write):
    head, raw = page.split(MODEL)
    payload, tail = raw.split("</script>", 1)
    model = json.loads(payload)
    for i, line in enumerate(model["lines"]):
        line["sound"] = write(f"line{i}", b64decode(line["sound"].split(",")[1]), "m4a")
    scene = scene_bytes(model)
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
    if 'window.Handcap=' not in classic[3]:
        raise ValueError("Missing Sandrone hand controller")
    classic[3] = hand_layer().split("<script>", 1)[1].split("</script>", 1)[0]
    # The packed player supplies the graphics and the calibrated rest frame.
    # Both current camera controllers must use the same worker lifecycle.
    engine = classic[2].index("const FaceEngine=(()=>{")
    end = classic[2].index("\n})();", engine) + len("\n})();")
    classic[2] = (classic[2][:engine] + Path(__file__).with_name("face_engine.js").read_text(encoding="utf-8")
                  + classic[2][end:])
    rest = re.search(r"const REST_FRAME=(\d+);", modules[0])
    if not rest or classic[0].count("requestAnimationFrame(tick)") != 2:
        raise ValueError("Unexpected Sandrone stage or rest frame")
    template = (ROOT / "01_Player/templates/Facecap.part.html").read_text(encoding="utf-8")
    controller = template.split('<script type="module">', 1)[1].split('</script>', 1)[0]
    modules[0] = controller.replace("__REST_FRAME__", rest[1])
    classic[0] = classic[0].replace("requestAnimationFrame(tick)", "requestStage(tick)")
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
    # Eye painters use six of the same images as the stage. Start both sets
    # of decodes together, keep their texture uploads on the main thread,
    # and check WebGL once for the whole batch instead of per texture.
    for old, new in (
        ("async function loadTexture(src){\n const image=new Image();image.src=src;await image.decode();",
         """const decodedImages=new Map();
function decodeImage(src){
 if(!decodedImages.has(src)){
   const image=new Image();image.src=src;
   decodedImages.set(src,image.decode().then(()=>image));
 }
 return decodedImages.get(src);
}
async function loadTexture(src){
 const image=await decodeImage(src);"""),
        ("""  async function decode(src) {
    const image = new Image();
    image.src = src; await image.decode();
    return image;
  }""", "  const decode=decodeImage;"),
        (" if(gl.getError()!==gl.NO_ERROR)throw Error('载入图层失败 · '+layer.name);", ""),
        (""" const layers=await Promise.all(model.layers.map(data=>loadLayer(data)));
 for(const l of layers)byName.set(l.name,l);
 face=await Expressions.create(gl,model.layers,model.reference);""",
         """ const [layers,expressions]=await Promise.all([
   Promise.all(model.layers.map(data=>loadLayer(data))),
   Expressions.create(gl,model.layers,model.reference)
 ]).finally(()=>decodedImages.clear());
 if(gl.getError()!==gl.NO_ERROR)throw Error('载入角色纹理失败');
 for(const l of layers)byName.set(l.name,l);
 face=expressions;"""),
    ):
        if runtime.count(old) != 1:
            raise ValueError(f"Unexpected Sandrone texture setup: {old[:40]}")
        runtime = runtime.replace(old, new)
    return page, runtime, scene


def columbina_scene(model):
    """Pack the approved mesh, hand samples and full-resolution texture library."""
    import numpy as np

    # The rig always hides these painted sleeves in favour of the moving ones.
    # Keep the shoulder and chest layers that anchor the animated clothes.
    layers = model["frontToBack"]
    hidden = {76, 77, 80, 81}
    if not hidden.issubset(l["id"] for l in layers):
        raise ValueError("Unexpected static sleeves")
    layers[:] = [l for l in layers if l["id"] not in hidden]
    grids = bytearray()
    for layer in layers:
        if layer.get("fixed"):
            continue
        pack_grid(grids, layer, "poses", b"".join(map(b64decode, layer["poses"])))
        if layer.get("drives"):
            fields = [b64decode(d.pop("field")) for d in layer["drives"]]
            pack_grid(grids, layer, "field", b"".join(fields))

    # Each hand coordinate is recorded to three decimal places. Delta across
    # frames before gzip so replay keeps all 635 frames at original precision.
    sand = model["sand"]
    keys = np.asarray(sand.pop("handKeys"))
    fixed = np.rint(keys * 1000).astype("<i4")
    if keys.shape != (635, 2, 21, 3) or not np.array_equal(fixed / 1000, keys):
        raise ValueError("Unexpected hand trajectory")
    fixed[1:] -= fixed[:-1]
    sand["tracks"] = [len(grids), fixed.size]
    grids.extend(fixed.view("u1").reshape(-1, 4).T.tobytes())

    # Several arm meshes share exactly the same original pixels. Store one
    # WebP per distinct source, with a byte range into the binary section.
    textures = {}
    for layer in layers + model["armArt"]:
        image = layer["image"]
        if image not in textures:
            quality = 94 if layer.get("bone") == "head" else 90
            webp = scene_webp(image, quality, exact=False)
            textures[image] = [len(grids), len(webp)]
            grids.extend(webp)
        layer["image"] = textures[image]
    return scene_archive(grids, model)


def bind_columbina_scene(runtime):
    """Use decoded typed arrays and share GPU textures across matching meshes."""
    def replace(old, new):
        nonlocal runtime
        if runtime.count(old) != 1:
            raise ValueError(f"Unexpected Columbina renderer: {old[:44]}")
        runtime = runtime.replace(old, new)

    def block(first, last, new):
        i = runtime.index(first)
        replace(runtime[i:runtime.index(last, i)], new)

    replace("  for(const id of [76,77,80,81])pose.frame[namesById.get(id)].opacity=0;", "")
    block(" const keys=poses.map(p=>{", " if(keys.some(", " const keys=poses;\n")
    block("  if(typeof field==='string'){", "  if(!field||", "")
    block(" const keys=face.poses.map(raw=>{", "  return Float32Array.from({length:points.length",
          " const keys=face.poses.map(pos=>{\n")
    block(" const sample=NineGrid.bind(r.poses.map(", " return {sample,l,points:",
          " const sample=NineGrid.bind(r.poses);\n")

    # Start all distinct decodes together. This also avoids a fresh base64
    # string, data URL, mip chain and GPU upload per duplicate arm texture.
    replace(" async function load(src){", """ const textures=new Map();
 async function texture(blob){
  const img=new Image(),url=URL.createObjectURL(blob);
  try{img.src=url;await img.decode()}finally{URL.revokeObjectURL(url)}
  return {img};
 }
 async function load(src){""")
    block("  if(!/^data:image", "  const w=img.naturalWidth", """  if(!textures.has(L.image))textures.set(L.image,texture(L.image));
  const entry=await textures.get(L.image),{img}=entry;
""")
    replace("), tex=gl.createTexture();", ");\n  if(!entry.tex){\n   const tex=entry.tex=gl.createTexture();")
    replace("  layers.set(name,{name,tex,mesh:grid(", """  }
  layers.set(name,{name,tex:entry.tex,mesh:grid(""")
    replace("  if(gl.getError()!==gl.NO_ERROR)throw Error(name+' 上传纹理失败');", "")
    replace("   try{for(const l of model.frontToBack)await load(l)}",
            """   try{
    await Promise.all(model.frontToBack.map(load));
    if(gl.getError()!==gl.NO_ERROR)throw Error('上传角色纹理失败');
   }""")
    replace("   catch(error){close();throw error}", "   catch(error){close();throw error}finally{textures.clear()}")
    return runtime


def columbina_page(page):
    """Use the standalone rig with a smaller, web-only scene archive."""
    scripts = re.findall(r"<script>(.*?)</script>", page, re.S)
    if len(scripts) != 3 or "data:audio/" in page or "<audio" in page:
        raise ValueError("Unexpected Columbina scripts or audio")
    marker = "(()=>{const model="
    if not scripts[1].startswith(marker):
        raise ValueError("Missing Columbina model")
    payload, tail = scripts[1][len(marker):].split(";\n", 1)
    model = json.loads(payload)
    if not all(model.get(k) for k in ("frontToBack", "armArt", "gloveRig", "sand")):
        raise ValueError("Incomplete Columbina model")
    mend_smile(model["frontToBack"])
    scene = columbina_scene(model)
    scripts[1] = marker + "scene;\n" + tail
    # Her canvas fills the stage like Sandrone's; the crop follows its ratio
    # (wire_columbina_panel), so hands are not cut off at the portrait's sides.
    rule = "#stage canvas{width:auto;aspect-ratio:47/62;inset:0 auto 0 50%;transform:translateX(-50%)}\n"
    if page.count(rule) != 1:
        raise ValueError("Unexpected Columbina canvas style")
    page = page.replace(rule, "")
    return re.sub(r"<script>.*?</script>", "", page, flags=re.S), "\n;\n".join(scripts), scene


@lru_cache(maxsize=1)
def expression_packs():
    return {"expression": face_pack(LIVE.read_text(encoding="utf-8")), "head3d": head_pack()}


def player_page(player, write, workflow, mood):
    root = "../" if player == COLUMBINA else "./"
    source = player.read_text(encoding="utf-8")
    assets = {}
    mirrors = {}

    def chunks(key, data, step=3 * 1024 * 1024):
        blocks = [data[i:i + step] for i in range(0, len(data), step)]
        return [[root + write(key, block), len(block)] for block in blocks]

    def external(match):
        key, encoded = match.groups()
        data = b64decode(encoded, validate=True)
        # Mirrors return the unmodified archive, not the shuffled Pages blocks.
        mirrors["mp-" + key] = [VISION_PATHS[key], b64encode(sha256(data).digest()).decode()]
        # The .task archives contain mostly half-precision weights. Group the
        # two byte planes so HTTP gzip can compress the repeated high bytes.
        if key in ("hand", "pose", "face"):
            data = data[1::2] + data[::2]
        # Split only the three large binaries. The original bytes are joined
        # before worker transfer. HTTP compression stays the CDN's job.
        parts = assets["mp-" + key] = (
            chunks(key, data) if key in ("wasm", "pose", "hand") else chunks(key, data, len(data)))
        return f'<script id="mp-{key}" type="application/octet-stream" data-src="{parts[0][0]}"></script>'

    # Both players embed identical MediaPipe resources. Publish one copy and
    # let the browser reuse the same content-addressed URLs across switches.
    page = VISION.sub(external, source)
    if len(assets) != 6:
        raise ValueError("Unexpected vision assets")
    if player == COLUMBINA:
        page, runtime, scene = columbina_page(page)
        runtime = wire_mouth(wire_gloves(bind_columbina_scene(wire_columbina(wire_body(runtime)))))
        if runtime.count("raf=requestAnimationFrame(animate)") != 2:
            raise ValueError("Unexpected Columbina animation loop")
        runtime = runtime.replace("raf=requestAnimationFrame(animate)", "requestStage(animate)")
        runtime = runtime.replace("let stage,rig, raf=0, t=0", "let stage,rig, t=0")
        runtime = runtime.replace("cancelAnimationFrame(raf)", "cancelStage()")
        workflow = workflow.replace('="./', '="../')
        key = "columbina"
    else:
        validate(page)
        page, runtime, scene = sandrone_page(camera_card(page, "音视频只在本机处理，不会上传。").replace(
            # Short enough for one line of the card beside the body's state.
            "'<b>校准中</b>：正对屏幕、自然表情'", "'<b>校准中</b>，正对屏幕'"), write)
        key = "scene"
    runtime = wire_arm(runtime, player == COLUMBINA)
    # Same camera card, hand bar and 手部与动作 layout on both characters.
    if player == COLUMBINA:
        layer_style, layer_markup, layer_code = columbina_layer()
        runtime = wire_columbina_face(wire_columbina_panel(runtime)) + "\n" + layer_code
    else:
        live_model = json.loads(LIVE.read_text(encoding="utf-8").split(MODEL)[1].split("</script>", 1)[0])
        runtime = wire_sandrone_panel(runtime, sand_poses(COLUMBINA.read_text(encoding="utf-8"), live_model))
        runtime = wire_live_face(runtime)
    # The same files for both players: solver, painters and the 3D head.
    for name, data in {**expression_packs(), **mood}.items():
        assets[name] = chunks(name, data)
    assets["scene"] = [[root + write(key, scene), len(scene)]]
    # Match the studio controls before the standalone runtime builds its groups.
    # The camera / pose logic and slider event handlers still belong to each rig.
    if player == COLUMBINA:
        for before, after in (
            ("block.open=false;summary.textContent=info.group;", "block.open=groups.size<2;summary.textContent=info.group;"),
            ("let current=3,expanded;", "let current=0,expanded;"),
            ("summary.textContent=active?'动作捕捉':'动作定格';", "summary.textContent=active?'动作捕捉':'手部与动作';"),
        ):
            if runtime.count(before) != 1:
                raise ValueError(f"Unexpected player panel option: {before}")
            runtime = runtime.replace(before, after)
        page = page.replace("穿衣验收", "模型参数")
    else:
        runtime = runtime.replace("handGroup.querySelector('summary').textContent='手部跟随';",
                                  "handGroup.querySelector('summary').textContent='手部与动作';")
    page = page.replace("<summary>动作定格</summary>", "<summary>手部与动作</summary>")
    page = page.replace('id="b-return">双手复位', 'id="b-return">姿态复位')
    page = page.replace('id="b-pin" aria-pressed="false">松手定格', 'id="b-pin" aria-pressed="false">松手保留位置')
    boot = Path(__file__).with_name("capture_boot.js").read_text(encoding="utf-8")
    boot = boot.replace("__MANIFEST__", json.dumps(assets, separators=(",", ":")))
    boot = boot.replace("__MIRRORS__", json.dumps(mirrors, separators=(",", ":")))
    boot = boot.replace("__PUBLIC_SITE__", json.dumps(SITE))
    boot = boot.replace("/*PLAYER*/", runtime).replace("/*PANEL*/", panel_script())
    if player == COLUMBINA:
        page = page.replace("</head>", "<style>" + layer_style + "</style></head>", 1)
        page = page.replace("</body>", layer_markup + "\n</body>", 1)
    page = page.replace(
        "</body>", '<script type="module">\n' + boot + "\n</script>\n</body>"
    )
    poster = b64encode(player.with_suffix(".webp").read_bytes()).decode()
    page = page.replace("<main>", f'<main data-loading data-player="{player.stem.lower()}">', 1)
    page = page.replace(
        '<div id="stage">',
        f'<div id="stage"><img id="live-poster" alt="" fetchpriority="high" src="data:image/webp;base64,{poster}">',
        1,
    )
    page = page.replace('id="b-loading"', 'id="b-loading" hidden', 1)
    page = homepage_top(page, player, root)
    page = page.replace(
        '<div class="portrait">',
        """<div class="portrait">
    <div id="live-meter" class="quiet"><span>正在加载角色</span>
    <progress value="0" max="100" aria-label="下载进度"></progress></div>""",
        1,
    )
    links = f"""<nav class="live-links" aria-label="项目链接">
      <a href="#workflow">制作流程 ↓</a>
      <a href="#vision">识别算法 ↓</a>
      <a href="#wf-hands">手与手臂 ↓</a>
      <a href="{root}layers/{'Columbina.html' if player == COLUMBINA else ''}" target="_blank" rel="noopener">分层浏览 ↗</a>
      <a href="https://github.com/Furinaaa-Cancan/remlab-live2d-studio" target="_blank" rel="noopener">GitHub ↗</a>
      <a href="https://github.com/Furinaaa-Cancan/remlab-live2d-studio/blob/main/LICENSE.md"
         target="_blank" rel="noopener">仅限非商用 ↗</a></nav>"""
    # Start the portrait download in <head> before reading the workflow poster.
    preload = (
        f'<link rel="preload" href="{assets["scene"][0][0]}" as="fetch" '
        'crossorigin fetchpriority="high">'
    )
    page = page.replace('<meta charset="utf-8">', '<meta charset="utf-8">' + preload, 1)
    # Below the scrolling controls, so the way to the poster is always in view.
    footer = "  </div>\n </aside>"
    if page.count(footer) != 1:
        raise ValueError("Missing controls footer")
    page = page.replace(footer, "  </div>\n" + links + "\n </aside>")
    if page.count("</main>") != 1:
        raise ValueError("Missing player end")
    page = page.replace("</main>", "</main>\n" + workflow, 1)
    style = Path(__file__).with_name("capture_boot.css").read_text(encoding="utf-8")
    style += face_style()
    page = page.replace("</head>", "<style>" + style + panel_style() + "</style></head>", 1)
    print(player.stem, len(page.encode()), "scene", len(scene), "bytes")
    return page


def publish(dest, mood=None):
    """Keep the site separate from the local dance player and the media archive.

    `mood` is a local folder with the mood model, for trying it out. Its terms
    allow research only, so the public site is built without it.
    """
    mood = mood_files(mood) if mood else {}
    if dest.exists() and any(dest.iterdir()):
        raise ValueError("Use an empty destination")
    dest.mkdir(parents=True, exist_ok=True)

    def write(key, data, extension="bin"):
        filename = f"{key}-{sha256(data).hexdigest()[:16]}.{extension}"
        if not (dest / filename).exists():
            (dest / filename).write_bytes(data)
        return filename

    workflow = workflow_section(lambda *args: "./" + write(*args))
    for player, (name, en, path, _) in ROSTER.items():
        target = dest / path
        target.mkdir(exist_ok=True)
        page = player_page(player, write, workflow, mood)
        page = head_tags(page, "../" if path else "./", write, f"{name} · REM Lab Live2D",
                         f"{name}（{en}）：一张立绘拆成 103 个部件，在浏览器里跟着你的脸、手和上半身动。识别只在本机进行。",
                         path, player.stem.lower().replace("live", "sandrone"))
        (target / "index.html").write_text(page, encoding="utf-8", newline="\n")
    (dest / "layers").mkdir()
    for file, page, name in (("Layers.html", "index.html", "桑多涅"), ("Columbina.html", "Columbina.html", "哥伦比娅")):
        viewer = (ROOT / "05_Artwork" / file).read_text(encoding="utf-8")
        if "data:audio/" in viewer or "<audio" in viewer:
            raise ValueError("Unexpected audio in layer viewer")
        viewer = head_tags(layer_viewer(viewer), "../", write, f"{name} · 分层浏览 · REM Lab",
                           f"逐层查看{name}的 103 个透明部件和背景。")
        (dest / "layers" / page).write_text(viewer.replace('href="./Layers.html"', 'href="./"'), encoding="utf-8", newline="\n")
    (dest / "404.html").write_text(missing_page(SITE, write), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group(required=True)
    options.add_argument("--export", action="store_true")
    options.add_argument("--dist", type=Path)
    parser.add_argument("--mood", type=Path, help="Add the mood model from this folder. For local trials only.")
    args = parser.parse_args()
    if args.export:
        export()
    else:
        publish(args.dist, args.mood)
