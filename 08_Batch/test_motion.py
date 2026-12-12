"""PORTRAIT_PLAYER=/path/to/index.html python3 -m unittest -v test_motion

Use Chromium's actual pointer events and screen pixels, never Rig.pose or a
replacement renderer. The Playwright clock samples the unmodified RAF loop
at matched times, so breathing cannot masquerade as wind or blinking.
"""

import base64
from datetime import datetime, timedelta, timezone
import io
from itertools import combinations
import json
import os
from pathlib import Path
import unittest

from PIL import Image, ImageChops, ImageFilter
from playwright.sync_api import sync_playwright

from inspect_rig import _difference


PLAYER = os.environ.get("PORTRAIT_PLAYER")
START = datetime(2026, 1, 1, tzinfo=timezone.utc)


def masks(model):
    """Label visible lower locks and clothing from the model's own PNG alpha."""
    width, height = model["canvas"]
    owner = Image.new("L", (width, height))
    for layer in reversed(model["layers"]):
        group = layer["group"]
        if not layer.get("visible", True) or group == "hidden":
            continue
        if group == "lock":
            label = 1
        elif group == "ribbon":
            label = 2
        elif layer.get("kind") in ("clothes", "body"):
            label = 3
        else:
            label = 0
        encoded = layer["src"].removeprefix("data:image/png;base64,")
        with Image.open(
            io.BytesIO(base64.b64decode(encoded, validate=True)), formats=("PNG",)
        ) as im:
            alpha = (
                im.convert("RGBA").getchannel("A").point(lambda v: 255 if v > 63 else 0)
            )
        x, y = layer["x"], layer["y"]
        owner.paste(label, (x, y, x + alpha.width, y + alpha.height), alpha)
    _, fy, fw, fh = model["face"]
    chin = fy + fh
    hair = owner.point(lambda n: 255 if n == 1 else 0)
    hair.paste(0, (0, 0, width, round(chin + 0.25 * (height - chin))))
    hem = owner.point(lambda n: 255 if n == 3 else 0)
    hem.paste(0, (0, 0, width, round(chin + 0.63 * (height - chin))))
    # Omit the band swept by dangling strands/ribbons from the clothing sample.
    loose = owner.point(lambda n: 255 if n in (1, 2) else 0)
    swept = loose.filter(ImageFilter.BoxBlur(round(fw * 0.16))).point(
        lambda n: 255 if n else 0
    )
    return hair, ImageChops.subtract(hem, swept)


def changed(a, b, mask):
    scaled = mask.resize(a.size, Image.Resampling.NEAREST)
    blank = Image.new("RGB", a.size)
    return _difference(
        Image.composite(a, blank, scaled), Image.composite(b, blank, scaled)
    )


def count_pixels(mask, screen):
    return mask.resize(screen.size, Image.Resampling.NEAREST).histogram()[255]


@unittest.skipUnless(PLAYER, "Set PORTRAIT_PLAYER to an offline batch index.html")
class MotionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(PLAYER).expanduser().resolve(strict=True)
        cls.url = path.as_uri()
        payload = (
            path.read_text(encoding="utf-8")
            .split('<script id="model" type="application/json">', 1)[1]
            .split("</script>", 1)[0]
        )
        cls.model = json.loads(payload)
        cls.hair, cls.hem = masks(cls.model)
        engine = sync_playwright().start()
        cls.addClassCleanup(engine.stop)
        cls.browser = engine.chromium.launch(headless=True)
        cls.addClassCleanup(cls.browser.close)
        print(
            f"\n{cls.model['title']} · {len(cls.model['layers'])} 层 · 屏幕像素差阈值 RGB 任一通道 > 5",
            flush=True,
        )

    def player(self, mobile=False):
        page = self.browser.new_page(
            viewport=dict(width=390, height=844)
            if mobile
            else dict(width=1360, height=900),
            is_mobile=mobile,
            has_touch=mobile,
            device_scale_factor=1,
            service_workers="block",
        )
        errors = []
        self.addCleanup(self.assertFalse, errors)
        self.addCleanup(page.close)
        page.on("pageerror", lambda error: errors.append(str(error)[:150]))

        def local_only(route):
            if route.request.url == self.url:
                route.continue_()
            else:
                errors.append("模型请求了额外资源")
                route.abort()

        page.route("**/*", local_only)
        page.set_default_timeout(8000)
        page.clock.install(time=START)
        page.clock.pause_at(START + timedelta(seconds=1))
        page.goto(self.url)
        page.evaluate("() => window.Rig.ready")
        return page

    @staticmethod
    def shot(page):
        png = page.locator("#stage canvas").screenshot(scale="css", timeout=6000)
        return Image.open(io.BytesIO(png)).convert("RGB")

    @staticmethod
    def angles(page):
        return page.locator("#yaw,#pitch").evaluate_all(
            "els=>els.map(e=>e.valueAsNumber)"
        )

    def test_nine_views(self):
        page = self.player()
        page.locator("#wind").press("Home")
        neutral = self.shot(page)
        views = page.locator("#views button")
        self.assertEqual(views.count(), 9)
        poses = []
        for i in range(9):
            views.nth(i).click()
            self.assertEqual(self.angles(page), [(i % 3 - 1) * 30, (1 - i // 3) * 30])
            poses.append(self.shot(page))
        minimum = min(_difference(a, b) for a, b in combinations(poses, 2))
        center = _difference(neutral, poses[4])
        print(f"九向 · 36 对最小变化 {minimum:,} px，正面残差 {center} px", flush=True)
        self.assertGreater(minimum, 8)
        self.assertLessEqual(center, 12)

    def test_drag_and_release(self):
        page = self.player()
        page.locator("#wind").press("Home")
        neutral = self.shot(page)
        box = page.locator("#stage canvas").bounding_box()
        width, height = self.model["canvas"]
        fx, fy, fw, fh = self.model["face"]
        x = box["x"] + (fx + fw * 0.5) * box["width"] / width
        y = box["y"] + (fy + fh * 0.5) * box["height"] / height
        dx = min(fw * 0.6 * box["width"] / width, box["x"] + box["width"] - x - 3)
        dy = min(fh * 0.35 * box["height"] / height, y - box["y"] - 3)
        mouse = page.mouse
        mouse.move(x, y)
        mouse.down()
        try:
            # Advance the animation between real pointer events so that motion
            # during the drag and the free response after release stay distinct.
            for step in range(1, 7):
                page.clock.run_for(16)
                mouse.move(x + dx * step / 6, y - dy * step / 6)
            angles = self.angles(page)
            held = self.shot(page)
        finally:
            mouse.up()
        drag_pixels = _difference(neutral, held)
        samples = []
        for ms in (96, 160, 1056, 160):
            page.clock.run_for(ms)
            samples.append(self.shot(page))
        end = self.angles(page)
        early = changed(*samples[:2], self.hair)
        late = changed(*samples[2:], self.hair)
        page.locator("#reset").click()
        self.assertEqual(self.angles(page), [0, 0])
        page.locator("#wind").press("Home")
        residual = _difference(neutral, self.shot(page))
        print(
            f"拖脸 · {angles}° → 松手 1.47 s {end}°，变化 {drag_pixels:,} px；"
            f"垂发等间隔变化 {early:,} → {late:,} px，复位残差 {residual} px",
            flush=True,
        )
        self.assertTrue(all(n > 0 for n in angles))
        self.assertGreater(drag_pixels, neutral.width * neutral.height * 0.002)
        self.assertLessEqual(residual, 12)
        if self.hair.getbbox():
            self.assertGreater(early, 8, "松手后垂发没有继续运动")
            self.assertLess(late, early * 0.6, "垂发回摆未明显衰减")

    def series(self, control=None):
        page = self.player()
        page.locator("#wind").press("Home")
        if control == "wind":
            page.locator("#wind").press("End")
            self.assertEqual(page.locator("#wind").input_value(), "150")
        if control == "blink":
            page.locator("#wink").click()
        samples = []
        for ms in (112, 240, 480):
            page.clock.run_for(ms)
            samples.append(self.shot(page))
        return samples

    def test_blink_and_wind(self):
        quiet = self.series()
        blink = self.series("blink")
        w, h = self.model["canvas"]
        for i, (x, y, width, height) in enumerate(self.model["eyes"]):
            with self.subTest(eye=i):
                area = Image.new("L", (w, h))
                area.paste(255, (x, y, x + width, y + height))
                peak = changed(quiet[0], blink[0], area)
                residual = changed(quiet[-1], blink[-1], area)
                print(
                    f"眼 {i + 1} · 眨眼变化 {peak:,} px，睁眼残差 {residual} px",
                    flush=True,
                )
                self.assertGreater(peak, max(8, count_pixels(area, quiet[0]) * 0.03))
                self.assertLess(residual, max(8, peak * 0.1))
        wind = self.series("wind")
        for name, mask in (("垂发", self.hair), ("下摆", self.hem)):
            with self.subTest(region=name):
                area = count_pixels(mask, wind[0])
                if area < 40:
                    self.skipTest(f"{name}未找到足够可见像素")
                vs_still = [
                    changed(a, b, mask) for a, b in zip(quiet, wind, strict=True)
                ]
                live = changed(wind[1], wind[2], mask)
                control = changed(quiet[1], quiet[2], mask)
                print(
                    f"风力 150% · {name} {area:,} px，较无风 {vs_still} px，"
                    f"帧间变化 {live:,} px（无风 {control:,} px）",
                    flush=True,
                )
                self.assertGreater(max(vs_still), max(8, area * 0.003))
                self.assertGreater(live, control + max(8, area * 0.001))

    def test_mobile(self):
        page = self.player(mobile=True)
        for width in (390, 320):
            with self.subTest(width=width):
                page.set_viewport_size(dict(width=width, height=844))
                view = page.locator("#views button").nth(8)
                view.tap()
                self.assertEqual(self.angles(page), [30, -30])
                page.locator("#wink").tap()
                page.locator("#wind").scroll_into_view_if_needed()
                overflow = page.evaluate("""()=>Math.max(document.body.scrollWidth-innerWidth,
                    ...[...document.querySelectorAll('main,aside,.viewer,footer,#views,.control')].map(
                       n=>n.scrollWidth-n.clientWidth))""")
                page.locator("#reset").tap()
                self.assertEqual(self.angles(page), [0, 0])
                print(f"手机 · {width} × 844，水平溢出 {overflow} px", flush=True)
                self.assertLessEqual(overflow, 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
