"""Exercise the offline comparison using the project's existing Playwright tools."""

from base64 import b64decode

import cv2
import numpy as np
from playwright.sync_api import sync_playwright

from compare_hands import ROOT


def verify(page):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto((ROOT / "01_Player" / "HandCompare.html").as_uri())
    page.evaluate("Sand.ready")
    page.wait_for_selector("#ab-prev:enabled")
    page.evaluate("Sand.calm(true)")
    page.locator('[data-view="0"]').click()
    canvas = page.locator("#stage canvas")
    assert canvas.count() == 1

    def check(frame, changed):
        # Read the even-width WebGL buffer before CSS scaling or compositing.
        png = canvas.evaluate("""(c,n)=>{
            Sand.pose(n);
            return c.toDataURL().split(',')[1];
        }""", frame)
        page.wait_for_function(
            """n=> +document.querySelector('#ab-frame').value===n &&
              +document.querySelector('#b-timeline').value===n""", arg=frame
        )
        image = cv2.imdecode(np.frombuffer(b64decode(png), np.uint8), cv2.IMREAD_COLOR)
        left, right = np.hsplit(image, 2)
        delta = cv2.absdiff(left, right)
        count = np.count_nonzero(delta.max(axis=2) > 10)
        print(f"Frame {frame}: {count} different pixels")
        # Rasterizing the same geometry at different viewport origins can
        # round a few antialiased edge samples differently.
        assert count > 40 if changed else count < 20

    check(118, False)
    check(132, True)
    check(153, True)
    check(419, True)
    check(195, True)
    check(318, True)
    check(319, False)
    check(320, True)
    check(60, False)
    check(588, True)
    page.locator('[data-view="1"]').click()
    check(590, True)
    check(132, True)
    check(153, True)
    check(419, True)
    check(428, True)
    page.locator("#ab-next").click()
    assert page.evaluate("Sand.state().frame") == 429
    page.keyboard.press("ArrowLeft")
    assert page.evaluate("Sand.state().frame") == 428
    page.locator('[data-at="319"]').click()
    assert page.locator("#stage").get_attribute("data-hand") == "0"
    rect = canvas.bounding_box()
    for column in (0.25, 0.75):
        x = rect["x"] + column * rect["width"]
        y = rect["y"] + rect["height"] / 2
        page.mouse.move(x, y)
        page.mouse.down()
        assert page.evaluate("Sand.state().held")
        page.mouse.move(x + 20, y + 10)
        page.mouse.up()
        page.evaluate("Sand.pose(319)")
    page.locator("#b-audio").click()
    page.locator("#b-speed").click()
    page.locator("#b-play").click()
    page.wait_for_function("Sand.state().frame>323")
    assert page.evaluate("""()=>{
        const v=Sand.state();
        return v.playing && v.sound && v.rate===.5 &&
          v.frame===+document.querySelector('#ab-frame').value &&
          v.frame===+document.querySelector('#b-timeline').value;
    }""")
    page.locator("#b-timeline").evaluate("""bar=>{
        bar.value=132;bar.dispatchEvent(new Event('input'));
    }""")
    page.wait_for_function("!Sand.state().playing && Sand.state().frame===132")
    assert not errors, errors


if __name__ == "__main__":
    with sync_playwright() as pw, pw.chromium.launch(
        args=["--enable-unsafe-swiftshader"]
    ) as browser:
        verify(browser.new_page(viewport={"width": 1440, "height": 900}, reduced_motion="reduce"))
