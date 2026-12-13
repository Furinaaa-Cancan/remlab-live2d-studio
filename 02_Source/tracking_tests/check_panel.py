"""Check Facecap's original sensitivity controls alongside the expanded panel."""

from playwright.sync_api import sync_playwright

from face_browser import face_page, launch, ready, start_camera


def check(page):
    start_camera(page, "Facecap")
    panel = page.locator("#cam-tune")
    panel.locator("summary").click()
    head = panel.locator("[data-key=head]")
    smooth = panel.locator("[data-key=smooth]")
    enhanced = panel.locator("[data-key=enhanced]")
    head.fill("1.5")
    smooth.fill("2")
    enhanced.uncheck()
    tune = page.evaluate("Facecap.tune")
    assert tune["head"] == 1.5 and tune["smooth"] == 2 and not tune["enhanced"]
    assert page.evaluate("Sand.state().tracking")
    assert tune == page.evaluate("JSON.parse(localStorage.getItem('sandrone-facecap-tune'))")

    enhanced.check()
    head.dblclick()
    smooth.dblclick()
    reset = page.evaluate("Facecap.tune")
    assert reset["head"] == reset["smooth"] == 1 and reset["enhanced"]
    page.locator("#cam-toggle").click()
    page.reload(timeout=120_000)
    ready(page, "Facecap")
    assert page.evaluate("Facecap.tune") == reset
    assert head.input_value() == smooth.input_value() == "1" and enhanced.is_checked()
    if not panel.evaluate("el => el.open"):
        panel.locator("summary").click()
    assert panel.evaluate("el => el.scrollWidth <= el.clientWidth")
    panel.locator("#micToggle").click()
    page.wait_for_function("Facecap.mic.running", timeout=8000)
    page.set_viewport_size({"width": 390, "height": 844})
    page.wait_for_function("!Facecap.mic.running", timeout=3000)
    assert page.locator("#cam button:visible").all_text_contents() == ["开启摄像头"]


if __name__ == "__main__":
    with sync_playwright() as pw:
        with launch(pw) as browser:
            with face_page(browser, "Facecap", height=900) as page:
                check(page)
    print("Sensitivity, algorithm switch and double-click reset checks passed.")
