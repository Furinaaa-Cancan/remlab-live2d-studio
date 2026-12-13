"""Offline privacy check for both packed camera players, with file-backed input."""

from playwright.sync_api import sync_playwright

from face_browser import PLAYER, launch, ready


AUDIT = """
const audit = window.previewAudit = {tracks: [], failures: new Set(), strokes: {}};
const devices = navigator.mediaDevices, get = devices.getUserMedia.bind(devices);
devices.getUserMedia = async options => {
    if (options.audio || !options.video) throw Error('Expected video only');
    const stream = await get(options);
    audit.tracks.push(...stream.getTracks());
    return stream;
};

// Check every frame, including camera startup and preview switches.
function inspect() {
    const video = document.getElementById('cam-video');
    if (video && (!video.hidden || video.closest('#cam-view') ||
                  getComputedStyle(video).display !== 'none'))
        audit.failures.add('unhidden or embedded cam-video');
    if (Array.from(document.querySelectorAll('video')).some(v => v.getClientRects().length))
        audit.failures.add('video in page layout');
    requestAnimationFrame(inspect);
}
requestAnimationFrame(inspect);

// Detection can consume the video. Neither preview may copy camera pixels.
const ctx = CanvasRenderingContext2D.prototype, draw = ctx.drawImage, stroke = ctx.stroke;
ctx.drawImage = function(source, ...args) {
    if (['cam-dots','fit-video'].includes(this.canvas.id) &&
        (source instanceof HTMLVideoElement || source instanceof ImageBitmap ||
         source instanceof HTMLCanvasElement || source instanceof VideoFrame))
        audit.failures.add(this.canvas.id + ' copied ' + source.constructor.name);
    return draw.call(this, source, ...args);
};
ctx.stroke = function(...args) {
    const id = this.canvas.id;
    if (id === 'cam-dots' || id === 'fit-video') audit.strokes[id] = (audit.strokes[id] || 0) + 1;
    return stroke.apply(this, args);
};
audit.outline = id => {
    const c = document.getElementById(id), w = c.width, h = c.height;
    if (!w || !h || !c.checkVisibility({opacityProperty:true, visibilityProperty:true})) return false;
    const data = c.getContext('2d').getImageData(0,0,w,h).data;
    let ink = 0;
    for (let i = 0; i < data.length; i += 4)
        if (data[i+3] > 64 && Math.max(data[i], data[i+1], data[i+2]) > 128) ink++;
    return ink > 60 && ink < w*h*.25;
};
"""


def outline(page, element):
    # Require a new contour after each switch, not a retained frame.
    before = page.evaluate("id => previewAudit.strokes[id] || 0", element)
    page.wait_for_function(
        """([id, n]) => Facecap.last()?.present &&
           previewAudit.strokes[id] > n && previewAudit.outline(id)""",
        arg=[element, before],
        timeout=20_000,
    )


def check(browser, name):
    errors = []
    with browser.new_context(
        viewport={"width": 1440, "height": 960}, offline=True, service_workers="block"
    ) as context:
        context.on("request", lambda r: errors.append("network request") if r.url.startswith("http") else None)
        page = context.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)[:180]))
        page.on("websocket", lambda _: errors.append("websocket"))
        page.add_init_script(AUDIT)
        page.goto((PLAYER / f"{name}.html").as_uri(), timeout=120_000)
        ready(page, "Facecap")
        assert page.locator("#cam-video").count() == 1
        assert page.evaluate("!previewAudit.tracks.length")
        page.click("#cam-toggle")
        page.wait_for_function("Facecap.running && Facecap.last()?.present", timeout=20_000)
        if name == "Handcap":
            page.wait_for_function("Handcap.ready", timeout=20_000)
        outline(page, "cam-dots")
        page.click("#fit-open")
        outline(page, "fit-video")
        page.click("#cam-show")
        assert page.is_hidden("#cam-dots")
        outline(page, "fit-video")
        page.click("#cam-show")
        outline(page, "cam-dots")
        outline(page, "fit-video")
        page.click("#fit-close")
        assert page.evaluate("""Facecap.running && !Facecap.mic.running &&
            previewAudit.tracks.length === 1 && previewAudit.tracks[0].readyState === 'live'""")
        page.click("#cam-toggle")
        page.wait_for_function("""!Facecap.running && !document.querySelector('#cam-video').srcObject &&
            previewAudit.tracks.every(t => t.readyState === 'ended')""")
        assert page.is_hidden("#cam-dots") and page.is_hidden("#fit-video")
        errors.extend(page.evaluate("Array.from(previewAudit.failures)"))
    assert not errors, (name, errors[:5])
    print(f"{name} skeleton previews, independent toggle and camera release passed.")


if __name__ == "__main__":
    with sync_playwright() as pw, launch(pw) as browser:
        for player in ("Facecap", "Handcap"):
            check(browser, player)
