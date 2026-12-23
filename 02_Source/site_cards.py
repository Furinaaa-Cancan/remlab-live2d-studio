"""Draw the link previews and the browser icon used by site_capture.py.

Run with Pillow and Playwright Chromium installed after changing a player's
preview picture or the desktop icon. Overwrites three files in 03_Assets/Workflow.
"""
from base64 import b64encode
from io import BytesIO
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "03_Assets/Workflow"
CAST = {
    "sandrone": ("桑多涅", "Sandrone", "Live.webp", "#7d2437"),
    "columbina": ("哥伦比娅", "Columbina", "Columbina.webp", "#4b3a86"),
}
PAGE = """<!doctype html><meta charset=utf-8><style>*{{box-sizing:border-box;margin:0}}
body{{width:1200px;height:630px;overflow:hidden;position:relative;color:#fff;font-family:Inter,"Helvetica Neue","PingFang SC",sans-serif;background:radial-gradient(75% 95% at 80% 40%,{tone},#0f1723 78%) #0f1723}}
.grid{{position:absolute;inset:0;background:linear-gradient(#ffffff08 1px,transparent 1px) 0 0/36px 36px,linear-gradient(90deg,#ffffff08 1px,transparent 1px) 0 0/36px 36px}}
img{{position:absolute;right:20px;top:18px;height:800px;filter:drop-shadow(0 16px 40px #0008)}}
.t{{position:absolute;left:72px;top:0;height:618px;display:flex;flex-direction:column;justify-content:center;width:600px}}
.lab{{font:700 24px/1 Inter,"Helvetica Neue",sans-serif;color:#e9bd62;letter-spacing:.02em}}
h1{{font:700 92px/1.08 "PingFang SC",sans-serif;margin:26px 0 2px}}
.en{{font:600 38px/1.2 Inter,"Helvetica Neue",sans-serif;color:#ffffffc9}}
p{{font:500 30px/1.55 "PingFang SC",sans-serif;margin-top:34px;color:#fff}}
.bar{{position:absolute;left:0;right:0;bottom:0;height:12px;background:linear-gradient(90deg,#b93341 46%,#d9a441 46% 62%,#2084a8 62% 78%,#6a55c9 78%)}}
</style><div class=grid></div><img src="{img}"><div class=t><div class=lab>REM Lab · Live2D</div><h1>{zh}</h1><div class=en>{en}</div><p>一张立绘，拆成 103 个部件<br>开摄像头，跟着你的脸和手动</p></div><div class=bar></div>"""


def cards():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        tab = browser.new_page(viewport={"width": 1200, "height": 630})
        for key, (zh, en, file, tone) in CAST.items():
            img = "data:image/webp;base64," + b64encode((ROOT / "01_Player" / file).read_bytes()).decode()
            tab.set_content(PAGE.format(img=img, zh=zh, en=en, tone=tone))
            tab.wait_for_function("document.images[0].complete && document.images[0].naturalWidth > 0")
            card = Image.open(BytesIO(tab.screenshot())).convert("RGB")
            card.save(OUT / f"share-{key}.jpg", quality=86, optimize=True, progressive=True)
        browser.close()


def icon():
    art = Image.open(ROOT / "06_Desktop/assets/AppIcon.png").convert("RGBA")
    art = art.crop(art.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox())
    art = art.resize((180, 180), Image.LANCZOS).quantize(256, method=Image.Quantize.FASTOCTREE)
    art.save(OUT / "icon.png", optimize=True)


if __name__ == "__main__":
    cards()
    icon()
