"""Exercise stalled and interrupted starts with Chromium's fake audio input only."""

from playwright.sync_api import sync_playwright

from face_browser import face_page, launch


def failures(page):
    button = page.locator("#micToggle")
    info = page.locator("#micInfo")
    page.evaluate("""() => {
        const devices = navigator.mediaDevices, get = devices.getUserMedia.bind(devices);
        window.ctxs = [];
        window.AudioContext = class extends AudioContext {
            constructor() { super(); ctxs.push(this); }
            get state() { return window.stall && super.state !== 'closed' ? 'suspended' : super.state; }
            resume() { return window.stall ? new Promise(() => {}) : super.resume(); }
        };
        devices.getUserMedia = async constraints => {
            if (!constraints.audio || constraints.video) throw Error('Expected audio only');
            if (window.failure) throw new DOMException('Input unavailable', window.failure);
            if (window.hold) await new Promise(resolve => window.grant = resolve);
            const stream = await get(constraints);
            window.track = stream.getAudioTracks()[0];
            return stream;
        };
    }""")

    # Cancel while the permission prompt is open, then grant after cancellation.
    page.evaluate("window.hold = true")
    button.click()
    assert page.evaluate("FaceTest.mic.pending && !FaceTest.mic.running")
    assert button.inner_text() == "取消开启"
    button.click()
    page.evaluate("hold = false; grant()")
    page.wait_for_function("window.track?.readyState === 'ended'", timeout=5000)
    assert page.evaluate("ctxs[0].state === 'closed' && FaceTest.tune.mouthSource === 'camera'")

    for error in ("NotAllowedError", "AbortError"):
        page.evaluate("name => window.failure = name", error)
        button.click()
        page.wait_for_function("!FaceTest.mic.pending")
        assert not page.evaluate("FaceTest.mic.running")
        assert button.inner_text() == "开启麦克风"
        assert ("权限" if error == "NotAllowedError" else "无法开启") in info.inner_text()

    # Even if capture succeeds, a suspended context must not count as running.
    page.evaluate("window.failure = null; window.stall = true")
    button.click()
    page.wait_for_function("window.track.readyState === 'live'", timeout=5000)
    assert page.evaluate("FaceTest.mic.pending && !FaceTest.mic.running")
    page.wait_for_function("!FaceTest.mic.pending", timeout=20_000)
    assert "超时" in info.inner_text()
    assert page.evaluate("track.readyState === 'ended' && ctxs.every(c => c.state === 'closed')")

    # A retry must work without a reload. Also handle loss of the active device.
    page.evaluate("window.stall = false")
    button.click()
    page.wait_for_function("FaceTest.mic.running && FaceTest.mic.db > -100", timeout=5000)
    assert page.evaluate("FaceTest.tune.mouthSource === 'mix'")
    page.evaluate("track.dispatchEvent(new Event('ended'))")
    assert "断开" in info.inner_text()
    assert page.evaluate("!FaceTest.mic.running && track.readyState === 'ended'")


if __name__ == "__main__":
    with sync_playwright() as pw, launch(pw) as browser, face_page(browser, "FaceTest") as page:
        failures(page)
    print("Microphone cancellation, late grant, denial, timeout, retry and disconnect OK")
