"""Offline camera to WebGL regression, with hand capture switched off."""

from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

import cv2
from playwright.sync_api import sync_playwright

from check_hands import REFERENCE
from check_skeleton_preview import AUDIT, outline
from face_browser import PLAYER, launch, ready


def make_clip(path):
    # Frame 30 is frontal with both shoulders and no hands. Pan a 960x720
    # crop within its original pixels, keeping scale, tilt and face fixed.
    cap = cv2.VideoCapture(str(REFERENCE.resolve(strict=True)))
    try:
        cap.set(cv2.CAP_PROP_POS_FRAMES, 30)
        frames = []
        for i in range(30, 65):
            ok, frame = cap.read()
            assert ok and frame.shape == (720, 1280, 3), i
            frames.append(frame)
    finally:
        cap.release()
    with path.open("wb") as output:
        output.write(b"YUV4MPEG2 W640 H480 F30:1 Ip A1:1 C420jpeg\n")
        for i in range(420):
            t = i / 30
            # Hold centre for two seconds, right, left, then centre again.
            pan = min(1, max(0, (t - 2) / .8)) - 2 * min(1, max(0, (t - 4) / 1.4))
            pan += min(1, max(0, (t - 7.2) / .8))
            left = 160 - round(120 * pan)
            # Finish with the actual 60 fps shoulder tilt, holding frame 64.
            source = frames[min(34, max(0, 2 * (i - 300)))]
            crop = cv2.resize(source[:, left:left + 960], (640, 480), interpolation=cv2.INTER_AREA)
            output.write(b"FRAME\n")
            output.write(cv2.cvtColor(crop, cv2.COLOR_BGR2YUV_I420))


PROBE = """
() => {
    Sand.pose(634);
    Sand.close(false);
    const video = document.getElementById('cam-video');
    const gl = document.querySelector('#stage canvas').getContext('webgl2');
    const program = gl.getParameter(gl.CURRENT_PROGRAM);
    const root = gl.getUniformLocation(program, 'root'), crop = gl.getUniformLocation(program, 'crop');
    function read() {
        const m = [...gl.getUniform(program, root)], c = gl.getUniform(program, crop);
        // The collar is the rotation pivot. Matrix translation alone also
        // contains a compensating term when the character rolls or scales.
        const world = 483*m[0] + 641*m[3] + m[6];
        return {world, screen:(world-c[0])/c[2], angle:Math.atan2(m[1],m[0]), m};
    }
    const rows = [], rest = read();
    window.torsoTest = {read, rows, rest};
    let previous = 0;
    function tick() {
        const frame = Facecap.stats.frames;
        if (Facecap.running && frame !== previous) {
            previous = frame;
            const {world,screen,angle} = read();
            // The controller returns null when disabled or still calibrating.
            const pose = Sand.bodyPose();
            rows.push({t:video.currentTime, world, screen, angle, bodyFrames:Facecap.bodyStats.frames,
                       x:pose?.x ?? 0, confidence:pose?.confidence ?? 0});
        }
        requestAnimationFrame(tick);
    }
    tick();
}
"""


def verify(name, rows, rest):
    def window(start, end):
        samples = [r for r in rows if start <= r["t"] < end]
        assert len(samples) >= 3, (name, "too few frames", start, len(samples))
        return {k: median(r[k] for r in samples) for k in samples[0]}

    centre, right, left = window(1.35, 2), window(3.35, 4), window(5.9, 6.5)
    shifts = [p["world"] - centre["world"] for p in (right, left)]
    # Raw camera motion is mirrored for the performer. A stationary root
    # with changing head angles or an equal camera pan must fail this test.
    assert shifts[0] < -35 and shifts[1] > 35, (name, "root motion", shifts)
    assert right["screen"] < centre["screen"] - .012 < centre["screen"] + .012 < left["screen"]
    assert right["x"] < -35 and left["x"] > 35 and min(right["confidence"], left["confidence"]) > .35
    disabled, neutral, tilted = window(6.95, 7.2), window(9.4, 10), window(11.45, 12.1)
    assert disabled["confidence"] == 0 and abs(disabled["world"] - rest["world"]) < 2, (name, disabled)
    assert len({r["bodyFrames"] for r in rows if 7.1 <= r["t"] <= 7.95}) == 1, name
    assert abs(neutral["world"] - rest["world"]) < 15, (name, neutral)
    roll = tilted["angle"] - neutral["angle"]
    assert roll < -.035, (name, "shoulder roll", roll)
    live = [r["t"] for r in rows if 1 <= r["t"] <= 12]
    gap = max(b - a for a, b in zip(live, live[1:]))
    assert len(live) > 11 * 6 and gap < .7, (name, "stalled", len(live), gap)
    # Face frames also let us inspect the period with torso tracking off.
    # Use the separate pose counter for actual body inference throughput.
    rates = []
    for start, end in ((1.0, 6.4), (8.5, 12.0)):
        run = [r for r in rows if start <= r["t"] <= end]
        rates.append((run[-1]["bodyFrames"] - run[0]["bodyFrames"]) / (run[-1]["t"] - run[0]["t"]))
    assert min(rates) > 6, (name, rates)
    print(f"{name} collar {shifts[0]:+.1f}/{shifts[1]:+.1f}, tilt {roll:+.3f} rad, "
          f"torso {rates[0]:.1f}/{rates[1]:.1f} Hz, largest probe gap {gap:.2f}s, camera released.")


def check(browser, name):
    errors = []
    with browser.new_context(viewport={"width": 1440, "height": 960}, offline=True) as context:
        page = context.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)[:180]))
        page.add_init_script(AUDIT)
        page.goto((PLAYER / f"{name}.html").as_uri(), timeout=120_000)
        ready(page, "Facecap")
        if name == "Handcap":
            page.click("#hand-toggle")
            assert page.get_attribute("#hand-toggle", "aria-pressed") == "false"
        page.evaluate(PROBE)
        page.click("#cam-toggle")
        outline(page, "cam-dots")

        def until(t):
            page.wait_for_function("t => torsoTest.rows.at(-1)?.t >= t", arg=t, timeout=15_000)

        until(6.5)
        assert page.locator('#body-toggle[aria-pressed="true"]').count() == 1, name
        page.click("#body-toggle")
        until(8.1)
        assert page.get_attribute("#body-toggle", "aria-pressed") == "false"
        page.click("#body-toggle")
        until(12.1)
        if name == "Handcap":
            assert page.evaluate("!Handcap.ready && !Sand.handJoints(0) && !Sand.handJoints(1)")
        page.click("#cam-toggle")
        page.wait_for_function("""!Facecap.running && !document.querySelector('#cam-video').srcObject &&
            previewAudit.tracks.length === 1 && previewAudit.tracks[0].readyState === 'ended' &&
            torsoTest.read().m.every((v,i) => Math.abs(v - torsoTest.rest.m[i]) < 1e-4)""", timeout=4000)
        errors.extend(page.evaluate("Array.from(previewAudit.failures)"))
        assert not errors, (name, errors[:4])
        verify(name, *page.evaluate("[torsoTest.rows, torsoTest.rest]"))


if __name__ == "__main__":
    with TemporaryDirectory() as temp:
        clip = Path(temp) / "torso.y4m"
        make_clip(clip)
        with sync_playwright() as pw, launch(pw, clip) as browser:
            for player in ("Facecap", "Handcap"):
                check(browser, player)
