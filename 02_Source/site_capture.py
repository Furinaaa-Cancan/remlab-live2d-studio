"""Export a one-pose offline capture player and a same-origin Pages build."""

import argparse
from base64 import b64decode, b64encode
from hashlib import sha256
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent.parent
LIVE = ROOT / "01_Player/Live.html"
MODEL = '<script id="model" type="application/json">'
VISION = re.compile(
    r'<script id="mp-([a-z]+)" type="application/octet-stream">([A-Za-z0-9+/=]+)</script>'
)


def export():
    """Retain the calibrated standing pose and its two matching glove cels."""
    page = (ROOT / "01_Player/Handcap.html").read_text(encoding="utf-8")
    head, raw = page.split(MODEL)
    payload, tail = raw.split("</script>", 1)
    model = json.loads(payload)
    n = len(model["poses"]) - 1
    for name in ("palmAngles", "poses", "root", "spine", "turn", "arms"):
        model[name] = [model[name][n]]
    for key, values in model["reference"].items():
        if key != "eyes":
            model["reference"][key] = [values[n]]
    for glove in model["gloves"]:
        for part in (glove, glove["cuff"]):
            start, end = part["starts"][n : n + 2]
            data = b64decode(part["xy"])[2 * start : 2 * end]
            part["starts"] = [0, end - start]
            part["xy"] = b64encode(data).decode()
    payload = json.dumps(model, separators=(",", ":"), ensure_ascii=False)
    page = head + MODEL + payload + "</script>" + tail
    validate(page)
    LIVE.write_text(page, encoding="utf-8", newline="\n")
    print(LIVE.name, LIVE.stat().st_size)


def validate(page):
    model = json.loads(page.split(MODEL)[1].split("</script>", 1)[0])
    if "sound" in model or len(model["poses"]) != 1 or "gloveRig" not in model:
        raise ValueError("Only the single-pose capture model may be released")
    if "trackmaker" in page.lower() or 'id="b-timeline"' in page:
        raise ValueError("Unexpected dance controls")
    if page.count("data:audio/") != len(model["lines"]):
        raise ValueError("Only the character's spoken lines are expected")


def publish(dest):
    """Keep the site separate from the local dance player and the media archive."""
    if dest.exists() and any(dest.iterdir()):
        raise ValueError("Use an empty destination")
    dest.mkdir(parents=True, exist_ok=True)
    source = LIVE.read_text(encoding="utf-8")
    validate(source)
    assets = set()

    def external(match):
        key, encoded = match.groups()
        data = b64decode(encoded, validate=True)
        filename = f"{key}-{sha256(data).hexdigest()[:16]}.bin"
        (dest / filename).write_bytes(data)
        assets.add(key)
        return f'<script id="mp-{key}" type="application/octet-stream" data-src="{filename}"></script>'

    page = VISION.sub(external, source)
    if assets != {"bundle", "loader", "wasm", "pose", "hand", "face"}:
        raise ValueError(f"Unexpected vision assets: {assets}")
    links = """<nav class="live-links" aria-label="项目链接">
      <a href="./layers/" target="_blank" rel="noopener">分层浏览 ↗</a>
      <a href="https://github.com/Furinaaa-Cancan/sandrone-live2d" target="_blank" rel="noopener">GitHub ↗</a>
      <a href="https://github.com/Furinaaa-Cancan/sandrone-live2d/blob/main/LICENSE.md"
         target="_blank" rel="noopener">仅限非商用 ↗</a></nav>"""
    css = """<link rel="icon" href="data:,"><style>
.live-links{display:flex;align-items:center;gap:14px;padding:14px var(--gutter);flex-wrap:wrap}
.live-links a{color:var(--muted);font-size:12px;text-decoration:none;line-height:2}
.live-links a:hover,.live-links a:focus-visible{color:var(--accent);text-decoration:underline}
</style>"""
    footer = "  </div>\n </aside>"
    if page.count(footer) != 1:
        raise ValueError("Missing controls footer")
    page = page.replace(footer, links + "\n" + footer).replace("</head>", css + "</head>")
    (dest / "index.html").write_text(page, encoding="utf-8", newline="\n")
    layers = (ROOT / "05_Artwork/Layers.html").read_bytes()
    if b"data:audio/" in layers or b"<audio" in layers:
        raise ValueError("Unexpected audio in layer viewer")
    (dest / "layers").mkdir()
    (dest / "layers/index.html").write_bytes(layers)
    print("Capture and layers:", len(assets), "same-origin recognition assets")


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
