"""Exercise the actual controls and media streams on each standalone page."""

from statistics import mean

from playwright.sync_api import sync_playwright

from face_browser import TOGGLE, face_page, launch, ready, start_camera


def editor(page, name, key):
    if name == "Facecap":
        page.locator("#curveSelect").select_option(key)
    box = page.locator(f"[data-curve={key}]")
    canvas = box.locator("canvas")
    canvas.scroll_into_view_if_needed()
    # A blank canvas has nonzero dimensions too. Look for the red curve itself.
    page.wait_for_function("""cv => {
        if (cv.width < 100 || cv.height < 60) return false;
        const d = cv.getContext('2d').getImageData(0, 0, cv.width, cv.height).data;
        let colored = 0;
        for (let i = 0; i < d.length; i += 4)
            if (d[i] - d[i+1] > 60 && d[i+3] > 120) colored++;
        return colored > 50;
    }""", arg=canvas.element_handle(), timeout=5000)
    rect = canvas.bounding_box()

    def point(x, y):
        return (rect["x"] + 10 + x * (rect["width"] - 20),
                rect["y"] + 10 + (1 - y) * (rect["height"] - 20))

    return box, point


def check_idle(page, name):
    defaults = page.evaluate(f"{name}.tune.curves")
    for key in ("mouth", "blink", "gaze", "yaw", "pitch", "roll"):
        box, point = editor(page, name, key)
        points = f"{name}.tune.curves.{key}"
        page.mouse.click(*point(.7, .2))
        assert page.evaluate(points + ".length") == len(defaults[key]) + 1, key
        page.mouse.click(*point(.7, .2), button="right")
        assert page.evaluate(points) == defaults[key], key
        if key in ("yaw", "pitch", "roll"):
            page.mouse.click(*point(0, 0), button="right")
            assert page.evaluate(points) == defaults[key], "Head origin must stay locked"
        box.locator("input").fill("1.5")
        assert page.evaluate(f"{name}.tune.chSmooth.{key}") == 1.5
        if key != "gaze":
            page.mouse.click(*point(.7, .2))
            box.locator("button").click()
            assert page.evaluate(points) == defaults[key]
            assert page.evaluate(f"{name}.tune.chSmooth.{key}") == 1
    page.locator("[data-key=sync]").fill("1")
    page.locator("[data-key=assist]").uncheck()
    assert page.evaluate(f"{name}.tune.sync === 1 && !{name}.tune.assist")
    assert not page.evaluate(f"{name}.running || {name}.mic.running")


def samples(page, name, count):
    # Record only distinct, detected video frames. Evaluate the unedited curve
    # on those exact inputs to avoid comparing different speech segments.
    rows = page.evaluate("""async ([name, count]) => {
        const app = window[name], rows = [], until = performance.now() + 10000;
        const baseline = Tracking.responseCurve(Tracking.DEFAULTS.curves.mouth);
        let frame = app.stats.frames;
        while (rows.length < count && performance.now() < until) {
            await new Promise(resolve => setTimeout(resolve, 12));
            if (app.stats.frames === frame || !app.last()?.present) continue;
            frame = app.stats.frames;
            const d = app.debug();
            rows.push({mouth:app.last().face.mouth, target:d.target.mouth,
                baseline:baseline(d.curveIn.mouth), wink:d.target.wink,
                db:app.mic.db, level:d.mic.level, fresh:d.mic.fresh});
        }
        return rows;
    }""", [name, count])
    assert len(rows) == count and all(r["wink"] == 0 for r in rows), "Missing frames or wink at sync=1"
    return rows


def check_live_curve(page, name):
    box, point = editor(page, name, "mouth")
    page.mouse.move(*point(.5, .5))
    page.mouse.down()
    page.mouse.move(*point(.3, .8), steps=6)
    page.mouse.up()
    x, y = page.evaluate(f"{name}.tune.curves.mouth[2]")
    assert abs(x - .3) < .02 and abs(y - .8) < .02, (x, y)
    rows = samples(page, name, 90)
    baseline = mean(r["baseline"] for r in rows)
    edited = mean(r["target"] for r in rows)
    output = mean(r["mouth"] for r in rows)
    print(f"  same input, mouth target {baseline:.3f} -> {edited:.3f}, output {output:.3f}", flush=True)
    assert edited > baseline + .05, "Dragging the point did not increase the mouth target"
    assert output > .05 and abs(output - edited) < .1, "Mouth output did not follow the edited target"
    box.locator("button").click()
    assert all(abs(r["target"] - r["baseline"]) < 1e-6 for r in samples(page, name, 8))


def check_audio(page, name):
    for key, value in {"threshold": -42, "boost": 2, "release": 90}.items():
        page.locator(f"[data-mic={key}]").fill(str(value))
        assert page.evaluate(f"{name}.mic.settings.{key}") == value
    source = page.locator("[data-key=mouthSource]")
    assert source.input_value() == "camera"
    page.locator("#micToggle").click()
    page.wait_for_function(f"{name}.mic.running && {name}.debug().mic.fresh", timeout=8000)
    for mode in ("mix", "mic"):
        if mode == "mic":
            source.select_option(mode)
        assert source.input_value() == mode and page.evaluate(f"{name}.tune.mouthSource") == mode
        rows = samples(page, name, 60)
        assert "dB" in page.locator("#micInfo").inner_text()
        assert all(r["fresh"] for r in rows)
        assert max(r["db"] for r in rows) - min(r["db"] for r in rows) > 3
        for row in rows:
            level = row["level"]
            expected = level if mode == "mic" else max(level, (row["baseline"] - .45) / .55)
            assert abs(row["target"] - expected) < 1e-6, (mode, row)
        mouth = [r["mouth"] for r in rows]
        print(f"  {mode} mouth {min(mouth):.3f}–{max(mouth):.3f}", flush=True)
        assert max(mouth) - min(mouth) > .03 and max(r["level"] for r in rows) > .1


def check_release(page, name):
    # A manual stop should clear the last sample before the next video frame.
    assert page.evaluate("testTracks.map(t => t.kind).sort()") == ["audio", "video"]
    page.locator("#micToggle").click()
    assert page.evaluate(f"{name}.running && !{name}.debug().mic.fresh")
    assert page.evaluate("testTracks[1].readyState === 'ended'")
    assert all(abs(r["target"] - r["baseline"]) < 1e-6 for r in samples(page, name, 8))
    page.locator("#micToggle").click()
    page.wait_for_function(f"{name}.mic.running && {name}.debug().mic.fresh", timeout=8000)
    # Exercise visibilitychange with both streams active, then pagehide with audio only.
    page.evaluate("""() => {
        Object.defineProperty(document, 'hidden', {configurable:true, value:true});
        document.dispatchEvent(new Event('visibilitychange'));
        delete document.hidden;
    }""")
    assert not page.evaluate(f"{name}.running || {name}.mic.running")
    assert page.evaluate("testTracks.every(t => t.readyState === 'ended')")
    page.locator("#micToggle").click()
    page.wait_for_function(f"{name}.mic.running && {name}.mic.db > -90", timeout=8000)
    assert page.evaluate("testTracks.length === 4 && testTracks[3].readyState === 'live'")
    page.evaluate("window.dispatchEvent(new PageTransitionEvent('pagehide'))")
    assert not page.evaluate(f"{name}.mic.running")
    assert page.evaluate("testTracks.every(t => t.readyState === 'ended')")
    assert page.locator("#micToggle").get_attribute("aria-pressed") == "false"


def check(page, name):
    # Retain the tracks Chromium actually returned, not just the app's flags.
    page.evaluate("""() => {
        window.testTracks = [];
        const devices = navigator.mediaDevices, get = devices.getUserMedia.bind(devices);
        devices.getUserMedia = async constraints => {
            const stream = await get(constraints);
            testTracks.push(...stream.getTracks());
            return stream;
        };
    }""")
    if name == "Facecap":
        page.locator("#cam-tune summary").click()
    check_idle(page, name)
    start_camera(page, name)
    check_live_curve(page, name)
    check_audio(page, name)
    check_release(page, name)
    _, point = editor(page, name, "gaze")
    page.mouse.click(*point(.7, .2))
    expected = page.evaluate(f"{name}.tune")
    assert expected["chSmooth"]["gaze"] == 1.5 and expected["mouthSource"] == "mic"
    assert expected == page.evaluate("JSON.parse(localStorage.getItem('sandrone-facecap-tune'))")
    page.reload(timeout=120_000)
    ready(page, name)
    assert page.evaluate(f"{name}.tune") == expected
    assert page.locator("[data-key=mouthSource]").input_value() == "mic"
    assert not page.locator("[data-key=assist]").is_checked()
    assert not page.evaluate(f"{name}.mic.running || {name}.mic.pending")
    print("  hidden tracks released, settings restored, devices off", flush=True)


if __name__ == "__main__":
    with sync_playwright() as pw:
        with launch(pw) as browser:
            for name in TOGGLE:
                with face_page(browser, name, height=1550) as page:
                    check(page, name)
    print("Curve, eye sync and microphone checks passed.")
