"""Convert model binary fields, preserving all original float32 bits and RGBA bytes."""

import gzip
import json
import hashlib
import sys
from pathlib import Path
from base64 import b64decode, b64encode
from io import BytesIO
import numpy as np
from PIL import Image


def pack_layer(layer):
    nx, ny = layer["nx"], layer["ny"]
    for key, t in [("poses", "<i4"), ("field", "<i2")]:
        if key not in layer:
            continue
        a = np.frombuffer(b64decode(layer[key]), dtype=t).reshape(-1, ny, nx, 2)
        if key == "poses":
            a, order = np.unique(a, axis=0, return_inverse=True)
            layer["poseOrder"] = order.ravel().tolist()
        # Lossless modulo arithmetic over raw integer words, even for IEEE floats.
        b = a.transpose(0, 3, 1, 2).copy()
        b[:, :, 1:] -= b[:, :, :-1]
        b[:, :, :, 1:] -= b[:, :, :, :-1]
        raw = b.view("u1").reshape(-1, 4).T.tobytes() if key == "poses" else b.tobytes()
        layer[key] = b64encode(raw).decode()


def pack_glove(g):
    a = np.frombuffer(b64decode(g["xy"]), "<i2").copy()
    a[2:] -= a[:-2]
    g["xy"] = b64encode(a.view("u1").reshape(-1, 2).T.tobytes()).decode()


def pack_webp(layer):
    im = Image.open(BytesIO(b64decode(layer["image"].split(",")[1]))).convert("RGBA")
    f = BytesIO()
    im.save(f, "WEBP", lossless=True, exact=True, method=4)
    assert im.tobytes() == Image.open(f).convert("RGBA").tobytes()
    layer["image"] = "data:image/webp;base64," + b64encode(f.getvalue()).decode()


def pack(data):
    for layer in data["layers"]:
        pack_layer(layer)
        pack_webp(layer)
    for layer in data["reference"]["eyes"].values():
        pack_webp(layer)
    for g in data["gloves"]:
        pack_glove(g)
        pack_glove(g["cuff"])
    return data


def cover(player):
    # Render the real opening pose once. The runtime replaces it at Sand.ready.
    from playwright.sync_api import sync_playwright

    with (
        sync_playwright() as pw,
        pw.chromium.launch(args=["--enable-unsafe-swiftshader"]) as browser,
    ):
        page = browser.new_page(
            viewport={"width": 1440, "height": 900}, reduced_motion="reduce"
        )
        page.goto(player.as_uri())
        page.evaluate("Sand.ready")
        return page.evaluate("""()=>{
          const c=document.querySelector('#stage canvas'), out=document.createElement('canvas');
          out.width=792;out.height=920;
          Sand.close(false);
          const w=out.height*c.width/c.height;
          out.getContext('2d').drawImage(c,(out.width-w)/2,0,w,out.height);
          return out.toDataURL('image/webp',.85)
        }""")


def write_asset(folder, name, ext, data):
    digest = hashlib.sha256(data).hexdigest()[:16]
    path = folder / f"{name}-{digest}.{ext}"
    path.write_bytes(data)
    return path.name


def publish_build(folder):
    here = Path(__file__).resolve().parent
    player = here.parent / "01_Player/index.html"
    page = player.read_text(encoding="utf-8")
    head, raw = page.split('<script id="model" type="application/json">')
    payload, scripts = raw.split("</script>", 1)
    dest = folder / "dist"
    dest.mkdir(parents=True, exist_ok=True)
    if any(dest.iterdir()):
        raise ValueError("Choose an empty output directory")
    model = pack(json.loads(payload))
    for i, item in enumerate([model, *model["lines"]]):
        src = b64decode(item["sound"].split(",")[1])
        item["sound"] = write_asset(dest, "audio" + str(i), "m4a", src)
    packed = gzip.compress(
        json.dumps(model, separators=(",", ":"), ensure_ascii=False).encode(),
        compresslevel=8,
        mtime=0,
    )
    url = write_asset(dest, "model", "bin", packed)
    prefix = "const model=JSON.parse($('#model').textContent);\n$('#model').remove();"
    assert scripts.count(prefix) == 1
    scripts = (
        scripts.replace(prefix, "")
        .replace(
            "el('#b-loading').remove();",
            "el('#poster').remove();el('#b-loading').remove();",
        )
        .replace(
            "audio=new Audio(model.sound);",
            "audio=new Audio();audio.preload='none';audio.src=model.sound;",
        )
    )
    runtime, tail = scripts.rsplit("</script>", 1)
    blocks = runtime.strip().split("</script>")
    assert len(blocks) == 2 and all(s.strip().startswith("<script>") for s in blocks)
    body = "\n".join(s.strip()[len("<script>") :] for s in blocks)
    # Switch the panel and poster with one explicit state. Chromium can leave
    # a sibling hidden after the loading element is removed across a container.
    ready = "el('#b-loading').remove();"
    assert body.count(ready) == 1 and head.count("<main>") == 1
    head = head.replace("<main>", "<main data-loading>")
    body = body.replace(ready, ready + "main.removeAttribute('data-loading');")
    boot = (here / "site_boot.js").read_text(encoding="utf-8")
    boot += (
        f"\nloadScene('{url}',{len(packed)}).then(model=>{{\n"
        + body
        + "\n}).catch(loadFailed);\n"
    )
    css = """<style>
#poster{height:100%;width:auto;position:absolute;left:50%;transform:translateX(-50%);pointer-events:none}
#b-loading{position:absolute;bottom:10px;justify-self:center;background:#172431dc;color:white;border-radius:18px;padding:6px 14px;white-space:nowrap;font:500 12px system-ui}
#b-loading button{color:white;text-decoration:underline;pointer-events:auto}
main:not([data-loading]) #poster{display:none}
main[data-loading] aside .scroll{visibility:hidden}
main[data-loading] aside{background:#fff}
.loading-info{display:none}
main[data-loading] .loading-info{display:block;padding:16px var(--gutter,22px);text-align:left;color:#4e5e6b;line-height:1.65;font-size:13px}
.loading-info b{color:#1b2833}
.usage-link{display:block;width:max-content;pointer-events:auto;color:#536573;font-size:12px;line-height:2.3;text-decoration:none}
.usage-link:is(:hover,:focus-visible){color:var(--accent);text-decoration:underline}
@container (max-width:480px){.usage-link{font-size:11px}}
</style>"""
    head = head.replace(
        "</head>",
        f'<link rel="icon" href="data:,"><link rel="preload" as="fetch" href="{url}" crossorigin>\n' + css + "</head>",
    )
    head = head.replace(
        "<canvas></canvas>",
        f'<img id="poster" alt="" src="{cover(player)}"><canvas></canvas>',
        1,
    )
    head = head.replace(
        '<div class="scroll">',
        '<div class="loading-info"><b>拖动白手套</b> 调整手势<br><b>拖动脸部</b> 改变朝向<br><b>按住无风</b> 对照发丝与衣摆</div><div class="scroll">',
        1,
    )
    # Keep the cover and the controls intact when the site links to the terms.
    voice = head.index('<button id="b-voice"')
    at = head.index("</button>", voice) + len("</button>")
    terms = (
        '<a class="usage-link" target="_blank" rel="noopener noreferrer" '
        'href="https://github.com/Furinaaa-Cancan/remlab-live2d-studio/blob/main/LICENSE.md" '
        'aria-label="查看 GitHub 源码和非商业使用许可">仅限非商用 ↗</a>'
    )
    head = head[:at] + terms + head[at:]
    html = head + '<script type="module">\n' + boot + "\n</script>" + tail
    (dest / "index.html").write_text(html, encoding="utf-8")
    config = folder / ".openai"
    config.mkdir(exist_ok=True)
    (config / "hosting.json").write_text(
        '{"static":{"directory":"dist","not_found_handling":"none"}}\n'
    )
    print(
        "HTML",
        len(html.encode()),
        "gzip",
        len(gzip.compress(html.encode())),
        "model",
        len(packed),
        flush=True,
    )


if __name__ == "__main__":
    publish_build(Path(sys.argv[1]).resolve())
