"""Offline browser verification for one rig or a directory tree of rigs."""

from __future__ import annotations

import argparse
import io
import json
import math
import re
import shutil
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import unquote, urlsplit

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageStat

_ORIGIN = "https://model.invalid"
_GRID = [(x, y) for y in (1, 0, -1) for x in (-1, 0, 1)]
_LABELS = (
    "UP LEFT",
    "UP",
    "UP RIGHT",
    "LEFT",
    "FRONT",
    "RIGHT",
    "DOWN LEFT",
    "DOWN",
    "DOWN RIGHT",
)
_CONTROLS = ("yaw", "pitch", "wind", "mouth", "blink")
_POSE = """options => {
    const state = window.Rig.pose(options);
    const canvas = document.querySelector("#stage canvas,canvas#stage");
    if (!canvas || !canvas.width || !canvas.height) throw Error("No stage canvas");
    const invalid = /\\b(NaN|Infinity)\\b/.test(document.body.innerText)
        || [...document.querySelectorAll('input[type=range]')].some(e => !Number.isFinite(e.valueAsNumber))
        || (state && typeof state === "object" && Object.values(state).some(
            value => typeof value === "number" && !Number.isFinite(value)));
    if (invalid || window.__nonFiniteRig) throw Error("Non-finite render data (NaN/Infinity)");
    return [canvas.width,canvas.height];
}"""
# NaN coordinates and buffer data can silently disappear without a JS error.
_MONITOR = """() => {
    const watch = (proto,key,arrays) => {
        if (!proto || !proto[key]) return;
        const method = proto[key];
        proto[key] = function(...args) {
            for (const v of args) {
                if (typeof v === 'number' && !Number.isFinite(v)) window.__nonFiniteRig = true;
                if (arrays && (v instanceof Float32Array || v instanceof Float64Array)) {
                    for(let i=0;i<v.length;i++) if (!Number.isFinite(v[i])) {
                        window.__nonFiniteRig = true; break;
                    }
                }
            }
            return method.apply(this,args);
        };
    };
    for (const proto of [window.WebGLRenderingContext?.prototype,window.WebGL2RenderingContext?.prototype])
        for(const key of ["bufferData","bufferSubData"]) watch(proto,key,true);
    for (const key of ["transform","setTransform","drawImage"])
        watch(window.CanvasRenderingContext2D?.prototype,key,false);
}"""


def _clean(error):
    text = str(error).splitlines()[0] if str(error) else type(error).__name__
    text = re.sub(
        r"(?:[a-z]+:/{1,3}|(?<!\w)/|[A-Z]:\\)\S+|data:[^\s]+", "…", text, flags=re.I
    )
    return text[:180]


def _difference(a, b):
    """Number of screen pixels differing by more than five levels in any channel."""
    if a.size != b.size:
        raise ValueError("画布显示尺寸在检查过程中发生变化")
    r, g, b = ImageChops.difference(a, b).split()
    return sum(ImageChops.lighter(ImageChops.lighter(r, g), b).histogram()[6:])


def _save(path, write):
    with NamedTemporaryFile(dir=path.parent, delete=False) as f:
        temp = Path(f.name)
    try:
        write(temp)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def _board(frames, target):
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 15)
    except OSError:
        font = ImageFont.load_default(size=15)
    w, h, gap = 360, 428, 10
    board = Image.new("RGB", (3 * w + 4 * gap, 3 * h + 4 * gap), "#101923")
    draw = ImageDraw.Draw(board)
    for i, key in enumerate(_GRID):
        x, y = gap + (i % 3) * (w + gap), gap + (i // 3) * (h + gap)
        im = frames.get(key)
        color = "#74edd0" if key == (0, 0) else "#d3dce6"
        draw.rectangle((x, y, x + w - 1, y + h - 1), fill="#1e2936")
        if im is not None:
            tile = im.copy()
            tile.thumbnail((w, h - 32), Image.Resampling.LANCZOS)
            board.paste(
                tile, (x + (w - tile.width) // 2, y + (h - 32 - tile.height) // 2)
            )
        else:
            color = "#ff9e94"
            draw.text(
                (x + w // 2, y + h // 2), "NO FRAME", font=font, fill=color, anchor="mm"
            )
        draw.text((x + 12, y + h - 16), _LABELS[i], font=font, fill=color, anchor="lm")
        draw.text(
            (x + w - 12, y + h - 16),
            f"X {key[0]:+d}   Y {key[1]:+d}",
            font=font,
            fill=color,
            anchor="rm",
        )
    _save(target, lambda dest: board.save(dest, "JPEG", quality=93, subsampling=0))


def _resolution(meta):
    size = meta.get("canvas", meta)
    if isinstance(size, dict):
        size = [
            size.get("width", size.get("w", size.get("W"))),
            size.get("height", size.get("h", size.get("H"))),
        ]
    if (
        isinstance(size, list)
        and len(size) == 2
        and all(isinstance(i, int) and i > 0 for i in size)
    ):
        return size
    return None


def _number(token):
    value = float(token)
    if not math.isfinite(value):
        raise ValueError("rig.json 含有非有限数值")
    return value


def _serve(route, root):
    url = urlsplit(route.request.url)
    if (
        url.scheme != "https"
        or url.netloc != "model.invalid"
        or route.request.method != "GET"
    ):
        route.abort()
        return
    path = (root / unquote(url.path).lstrip("/")).resolve()
    if path.is_relative_to(root) and path.is_file():
        route.fulfill(path=path)
    elif url.path == "/favicon.ico":
        route.fulfill(status=204)
    else:
        route.fulfill(status=404, body="Local resource not found")


class Inspector:
    """Reuse one headless browser with a new isolated offline context per model."""

    def __init__(self):
        self._engine = None
        self._browser = None

    def __enter__(self):
        return self

    def close(self):
        try:
            if self._browser:
                self._browser.close()
        finally:
            if self._engine:
                self._engine.stop()
            self._engine = self._browser = None

    def __exit__(self, *exc):
        self.close()

    def _launch(self):
        if self._browser and self._browser.is_connected():
            return self._browser
        from playwright.sync_api import sync_playwright

        if not self._engine:
            self._engine = sync_playwright().start()
        chromium = self._engine.chromium
        try:
            self._browser = chromium.launch(headless=True)
        except Exception:
            binary = shutil.which("chromium") or shutil.which("google-chrome")
            opts = {"executable_path": binary} if binary else {"channel": "chrome"}
            self._browser = chromium.launch(headless=True, **opts)
        return self._browser

    def check(self, folder: Path) -> dict:
        root = Path(folder).resolve()
        frames = {}
        result = dict(
            ok=False,
            errors=[],
            warnings=[],
            size=None,
            poses=[],
            effects={},
            controls={},
            qa="QA.jpg",
        )
        errors = result["errors"]

        def error(message):
            message = _clean(message)
            if message not in errors and len(errors) < 12:
                errors.append(message)

        if not root.is_dir():
            error("模型目录不存在")
            return result
        try:
            data = json.loads(
                (root / "rig.json").read_text(encoding="utf-8-sig"),
                parse_float=_number,
                parse_constant=_number,
            )
            expected = _resolution(data)
            has_mouth = data.get("mouth") is not None
            if not has_mouth:
                result["warnings"].append("缺少嘴部锚点，已跳过口型画面和对应滑块检查")
            del data
            context = self._launch().new_context(
                viewport={"width": 1440, "height": 960},
                device_scale_factor=1,
                service_workers="block",
            )
            try:
                context.route("**/*", lambda route: _serve(route, root))
                if hasattr(context, "route_web_socket"):
                    context.route_web_socket("**/*", lambda socket: socket.close())
                page = context.new_page()
                page.set_default_timeout(6500)
                page.on("pageerror", lambda exc: error(f"JS {exc}"))
                page.on(
                    "console",
                    lambda msg: error(f"Console {msg.text}")
                    if msg.type == "error"
                    else None,
                )
                page.on("dialog", lambda dialog: dialog.dismiss())
                page.add_init_script("(" + _MONITOR + ")()")
                page.goto(
                    _ORIGIN + "/index.html",
                    wait_until="domcontentloaded",
                    timeout=15000,
                )
                page.wait_for_function(
                    "() => window.Rig && window.Rig.ready && typeof Rig.pose==='function'"
                )
                page.evaluate("""() => Promise.race([Promise.resolve(Rig.ready).then(()=>true),
                     new Promise((_,reject)=>setTimeout(()=>reject(Error('Rig.ready timeout')),20000))])""")
                self._render(page, expected, frames, result, error, has_mouth)
            finally:
                context.close()
        except Exception as exc:
            error(exc)
        _board(frames, root / "QA.jpg")
        result["ok"] = not errors and len(frames) == 9
        content = (
            json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
        )
        _save(
            root / "browser-check.json",
            lambda dest: dest.write_text(content, encoding="utf-8"),
        )
        return result

    def _render(self, page, expected, frames, result, error, has_mouth):
        canvas = page.locator("#stage canvas,canvas#stage").first
        page.add_style_tag(content="#stage header { visibility: hidden !important; }")

        def shot():
            data = canvas.screenshot(type="png", scale="css", timeout=5000)
            return Image.open(io.BytesIO(data)).convert("RGB")

        def pose(**options):
            dims = page.evaluate(
                _POSE, dict(x=0, y=0, blink=0, mouth=0, wind=0, time=1) | options
            )
            if result["size"] is None:
                result["size"] = dims
                if expected and expected != dims:
                    result["warnings"].append(f"画布 {dims} 与模型标注 {expected} 不同")
                if min(dims) < 32 or (
                    expected
                    and abs(dims[0] * expected[1] / (dims[1] * expected[0]) - 1) > 0.02
                ):
                    error("画布分辨率过低或比例不符")
            elif dims != result["size"]:
                error("画布像素尺寸不稳定")
            return shot()

        for x, y in _GRID:
            im = frames[x, y] = pose(x=x, y=y)
            if max(ImageStat.Stat(im).stddev) < 1:
                error(f"方向 {x},{y} 无画面")
        neutral = frames[0, 0]
        result["displaySize"] = list(neutral.size)
        area = neutral.width * neutral.height
        if min(neutral.size) < 32:
            error("画布显示尺寸过小")
        for x, y in _GRID:
            pixels = _difference(neutral, frames[x, y])
            result["poses"].append(dict(x=x, y=y, changed=pixels))
            if (x or y) and pixels < max(8, area // 25000):
                error(f"方向 {x},{y} 与正面无明显差别")
        for x, y in _GRID:
            for neighbor in ((x + 1, y), (x, y + 1)):
                if (
                    neighbor in frames
                    and _difference(frames[x, y], frames[neighbor]) < 8
                ):
                    error(f"相邻方向 {(x, y)} 与 {neighbor} 未区分")
        for axis, a, b in (("yaw", (-1, 0), (1, 0)), ("pitch", (0, -1), (0, 1))):
            if _difference(frames[a], frames[b]) < 8:
                error(f"{axis} 正负方向相同")
        for key in ("blink", "mouth", "wind"):
            if key == "mouth" and not has_mouth:
                result["effects"][key] = None
                continue
            count = _difference(neutral, pose(**{key: 1}))
            result["effects"][key] = count
            if count < 4:
                error(f"{key} 未见变化")
            elif count < max(10, area // 10000):
                result["warnings"].append(f"{key} 变化较小，共 {count} 个显示像素")
        if _difference(neutral, pose()) > max(12, area // 10000):
            error("正面重复渲染不一致，自动动画可能未锁定")
        self._controls(page, canvas, shot, result, error, has_mouth)
        page.evaluate(_POSE, {})

    @staticmethod
    def _controls(page, canvas, shot, result, error, has_mouth):
        controls = result["controls"]

        def drag(x, y, dx, dy):
            page.mouse.move(x, y)
            page.mouse.down()
            try:
                page.mouse.move(x + dx, y + dy, steps=5)
            finally:
                page.mouse.up()

        canvas.scroll_into_view_if_needed()
        box = canvas.bounding_box()
        if box:
            first = shot()
            angles = page.locator("#yaw,#pitch")
            prev = angles.evaluate_all("(els) => els.map(e=>e.valueAsNumber)")
            drag(
                box["x"] + box["width"] * 0.49,
                box["y"] + box["height"] * 0.5,
                box["width"] * 0.23,
                -box["height"] * 0.21,
            )
            controls["drag"] = _difference(first, shot()) >= 8
            if controls["drag"] and prev == angles.evaluate_all(
                "(els) => els.map(e=>e.valueAsNumber)"
            ):
                result["warnings"].append("拖动画布后，角度未同步到滑块")
        if not controls.get("drag"):
            error("画布拖动未带动画面")
        page.evaluate(_POSE, {})
        for name in _CONTROLS:
            if name == "mouth" and not has_mouth:
                controls[name] = None
                continue
            slider = page.locator("#" + name)
            if (
                slider.count() != 1
                or slider.get_attribute("type") != "range"
                or not slider.is_visible()
                or not slider.is_enabled()
            ):
                error(f"滑块 {name} 不可操作")
                controls[name] = False
                continue
            slider.scroll_into_view_if_needed()
            box = slider.bounding_box()
            before = slider.input_value()
            fraction = slider.evaluate(
                "s => (s.valueAsNumber-Number(s.min||0))/(Number(s.max||100)-Number(s.min||0))"
            )
            if (
                not box
                or not isinstance(fraction, (float, int))
                or not math.isfinite(fraction)
            ):
                error(f"滑块 {name} 数值范围无效")
                controls[name] = False
                continue
            im = shot() if name in ("yaw", "pitch") else None
            # Avoid the exact end points: the pointer must land on the control.
            start = min(0.96, max(0.04, fraction))
            drag(
                box["x"] + box["width"] * start,
                box["y"] + box["height"] / 2,
                box["width"] * ((0.85 if fraction < 0.5 else 0.15) - start),
                0,
            )
            controls[name] = slider.input_value() != before
            if not controls[name]:
                error(f"滑块 {name} 拖动无效")
            elif im is not None and _difference(im, shot()) < 8:
                error(f"滑块 {name} 未带动画面")
                controls[name] = False


def main():
    parser = argparse.ArgumentParser(
        description="离线检查一组模型的九向画面、表情和交互"
    )
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    folders = sorted(
        p.parent
        for p in args.path.rglob("rig.json")
        if p.is_file() and (p.parent / "index.html").is_file()
    )
    if not folders:
        parser.error("未找到同时含有 rig.json 和 index.html 的模型目录")
    failures = 0
    with Inspector() as inspector:
        for i, folder in enumerate(folders, 1):
            report = inspector.check(folder)
            failures += int(not report["ok"])
            print(
                json.dumps(
                    dict(
                        model=i,
                        ok=report["ok"],
                        errors=report["errors"],
                        warnings=report["warnings"],
                    ),
                    ensure_ascii=False,
                ),
                flush=True,
            )
    return int(failures != 0)


if __name__ == "__main__":
    raise SystemExit(main())
