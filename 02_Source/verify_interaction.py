"""Check portal play, two-handed posing, wind and pose thumbnails in Chromium."""

from playwright.sync_api import sync_playwright
from dance import out, DATA, retarget, torso_motion
import numpy as np


def check(browser, name, mobile):
    size = {"width": 390, "height": 844} if mobile else {"width": 1440, "height": 900}
    page = browser.new_page(viewport=size, has_touch=mobile, reduced_motion="reduce")
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto((out / name).as_uri())
    page.evaluate("Sand.ready")
    page.evaluate("Sand.play(false);Sand.pose(132);Sand.wind(150);Sand.pin(true)")
    page.wait_for_timeout(600)
    rect = page.locator("#stage canvas").bounding_box()
    wrists = np.array(page.evaluate("Sand.wrists()"))
    ref = np.load(DATA / "关节.npz")
    root = torso_motion(ref)[0]
    arms = retarget(ref, root)[1]
    # Inside the palm rather than on the hidden lower edge of the wrist.
    offset = (
        (ref["hand"][132, :, 9, :2] - ref["hand"][132, :, 0, :2])
        * arms[132, :, 4:5]
        * 0.60
    )
    offset = offset @ root[132].reshape(3, 3)[:2, :2] * rect["height"] / 1240
    palms = wrists * [rect["width"], rect["height"]] + [rect["x"], rect["y"]] + offset
    for pt in palms:
        assert page.evaluate(
            "([x,y])=>document.elementFromPoint(x,y)?.matches('#stage canvas')",
            pt.tolist(),
        ), (name, pt)
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    if mobile:
        cdp = page.context.new_cdp_session(page)

        def touch(event, points):
            cdp.send(
                "Input.dispatchTouchEvent",
                {
                    "type": "touch" + event,
                    "touchPoints": [
                        dict(id=i + 1, x=x, y=y) for i, (x, y) in enumerate(points)
                    ],
                },
            )

        touch("Start", palms)
        touch("Move", palms + [[6, -68], [46, -30]])
        page.wait_for_function("Sand.state().held")
        touch("End", [])
    else:
        for i, (x, y) in enumerate(palms):
            page.mouse.move(x, y)
            page.mouse.down()
            assert page.evaluate("Sand.state().held")
            page.mouse.move(x + (70 if i == 0 else 66), y - 111, steps=6)
            page.mouse.up()
    page.wait_for_function("Sand.state().fixed&&!Sand.state().held")
    target = np.array(page.evaluate("Sand.wrists()"))
    movement = np.linalg.norm(
        (target - wrists) * [rect["width"], rect["height"]], axis=1
    )
    assert np.min(movement) > 14, (name, mobile, movement, errors)
    assert page.evaluate("""async ()=>{
      const src=Sand.preview(495,'neutral'), im=new Image();
      im.src=src;await im.decode();
      return im.width===320&&im.height===256&&Sand.state().fixed&&Sand.state().frame===132
    }""")
    assert np.allclose(target, page.evaluate("Sand.wrists()"))
    page.evaluate("Sand.reset()")
    page.wait_for_function("!Sand.state().fixed")
    page.wait_for_timeout(430)
    assert np.allclose(wrists, page.evaluate("Sand.wrists()"))
    page.evaluate("Sand.pin(false);Sand.wind(0);Sand.play(true)")
    page.wait_for_function("Sand.state().frame!==132")
    page.evaluate("Sand.pose(419);Sand.face('jelly');Sand.wind(110);Sand.close(true)")
    assert page.evaluate(
        "Sand.state().wind===110&&Sand.state().frame===419&&Sand.state().face==='jelly'&&Sand.state().close"
    )
    assert not errors, errors
    print(name, size["width"], "OK", movement.round(1), flush=True)
    page.close()


def check_panel(browser):
    """Compare the actual WebGL canvas at one instant of a running dance."""
    page = browser.new_page(viewport={"width": 1366, "height": 768})
    page.goto((out / "index.html").as_uri())
    page.evaluate("Sand.ready")
    page.locator("#b-play").click()
    page.wait_for_function("Sand.state().playing && Sand.state().frame !== 132")
    for key in ("wind", "hair", "cloth"):
        field = page.locator(f'[data-parameter="{key}"] input[type=number]')
        field.fill("118")
        field.press("Enter")
        assert page.evaluate("k => Sand.state().params[k] === 118", key)
    button = page.locator("#b-calm")
    button.hover()
    page.mouse.down()
    assert page.evaluate("Sand.state().calm && Sand.state().playing")
    page.mouse.move(12, 12)
    page.mouse.up()
    assert page.evaluate("!Sand.state().calm && Sand.state().wind === 118")
    # All draws below run in a single task, so no clock, pose or gaze change
    # can be mistaken for a response to a slider.
    result = page.evaluate("""() => {
      const canvas=document.querySelector('#stage canvas');
      const draw=()=>{Sand.close(false);return canvas.toDataURL()};
      const base=draw();
      Sand.calm(true);
      const still=draw();
      Sand.calm(false);
      const restored=draw()===base;
      Sand.wind(0);
      const matches=draw()===still;
      Sand.wind(118);
      const changed=['hair','cloth','ribbon'].map(key=>{
        const previous=Sand.state().params[key];
        Sand.set(key,0);
        const different=draw()!==base;
        Sand.set(key,previous);
        return different;
      });
      return [base!==still,restored,matches,...changed];
    }""")
    assert all(result), result
    page.locator("#b-defaults").click()
    assert page.evaluate("Sand.controls.every(c=>Sand.state().params[c.key]===c.default)")
    print("Panel inputs, wind bypass and layer response OK", flush=True)
    page.close()


if __name__ == "__main__":
    with (
        sync_playwright() as pw,
        pw.chromium.launch(args=["--enable-unsafe-swiftshader"]) as browser,
    ):
        check_panel(browser)
        for name in ["Lookbook.html", "index.html"]:
            for mobile in [False, True]:
                check(browser, name, mobile)
