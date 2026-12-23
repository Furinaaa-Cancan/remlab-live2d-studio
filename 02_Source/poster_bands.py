"""Export the shared README poster bands from a site_capture.py --dist build.

Run with Python, Pillow and Playwright Chromium installed. Write Banner.jpg for the
write-ups and Page/{01–12}.jpg for the READMEs. Leave the Lab footers intact.
"""

import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
import re
from threading import Thread

from PIL import Image
from playwright.sync_api import sync_playwright

WIDTH = 1200
DPR = 2


class Assets(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def poster_html(dist):
    """Keep the page's base styles and the published poster, excluding the player."""
    html = (dist / "index.html").read_text(encoding="utf-8")
    start = html.index('<section id="workflow"')
    opening = html.rindex("<style>", 0, start)
    end = html.index("</script>", html.index("<script>", start)) + len("</script>")
    head = re.sub(r'<link rel="preload"[^>]*>', "", html[:html.index("</head>")])
    return head + "</head><body>" + html[opening:end] + "</body></html>"


def fit(page):
    height = page.locator("#workflow").evaluate("el => Math.ceil(el.getBoundingClientRect().height)")
    page.set_viewport_size({"width": WIDTH, "height": height})


def prepare(page, origin):
    # Freeze the clock so the two WebGL stages finish their staggered tweens
    # together. Reduced motion stops the site's automatic stage changes.
    page.clock.install(time=0)
    page.clock.pause_at(60)
    page.goto(origin)
    page.wait_for_selector("#workflow:not(.wf-wait)", state="attached")
    page.add_style_tag(content="""
        #workflow * {animation: none !important; transition: none !important}
        .wf-play, .wf-hint, .wf-tip {display: none !important}
    """)
    page.evaluate("""async () => {
        const board = document.querySelector('#workflow');
        const assets = [board.dataset.atlas, board.dataset.figures].map(src => {
            const img = new Image();
            img.src = src;
            return img;
        });
        for (const video of board.querySelectorAll('video')) {
            // Figure 24 already shows a still under its player.
            if (!video.dataset.poster) continue;
            const still = new Image();
            still.className = video.className;
            still.src = video.poster || video.dataset.poster;
            video.replaceWith(still);
        }
        for (const img of board.querySelectorAll('img')) {
            img.loading = 'eager';
            assets.push(img);
        }
        await Promise.all([document.fonts.ready, ...assets.map(async img => {
            try { await img.decode(); }
            catch { throw Error('Cannot decode poster image: ' + img.src.slice(0, 120)); }
        })]);
        [...board.querySelectorAll('#wf-hero-scrub button')]
            .find(b => b.textContent.endsWith('103+1')).click();
        board.querySelector('#wf-rounds button:last-child').click();
        board.querySelector('.wf-presets button[data-p="0,-20"]').click();
        board.querySelector('#wf-chips button[data-key="r:26"]').click();
    }""")
    # All IntersectionObservers must see their figures before advancing time.
    fit(page)
    page.wait_for_selector("#wf-s6b.in", state="attached")
    # Headless Chromium has no H.264, so the two players settle on their stills.
    page.wait_for_function("""() => ['wf-run', 'wf-act'].every(id => {
        const box = document.getElementById(id);
        return box.querySelector('output').textContent === 'Still picture' || box.classList.contains('live');
    }) && document.querySelector('#wf-solve .now').getAttribute('d')
       && document.querySelector('#wf-hold svg') && document.querySelector('#wf-springs svg')""")
    # The figures drawn above made the poster taller.
    fit(page)
    page.clock.fast_forward(3000)
    page.evaluate("""() => {
        for (const [id, value] of Object.entries({
            'wf-hero-n': '103+1', 'wf-flow-sel': 'Manual order fix',
            'wf-off': '(0, -20)', 'wf-split-n': '31',
        })) {
            if (document.getElementById(id).textContent !== value) throw Error(id);
        }
        for (const id of ['wf-hero', 'wf-split']) {
            const canvas = document.querySelector('#' + id + ' canvas.wf-gl');
            if (!canvas || canvas.getContext('webgl2').isContextLost()) throw Error(id);
        }
    }""")


def bands(page):
    # Share one rounded cut per row gap, so adjacent images have no overlap.
    cuts = page.evaluate("""() => {
        const grid = document.querySelector('.wf-grid');
        const halfGap = Math.ceil(parseFloat(getComputedStyle(grid).rowGap) / 2);
        const cuts = [['01', 0]];
        for (const [name, id] of [['02','wf-part-1'], ['03','wf-s1'], ['04','wf-s3'], ['05','wf-s5'],
                                  ['06','wf-s6b'], ['07','wf-part-2'], ['08','wf-hands'], ['09','wf-part-3'],
                                  ['10','wf-face'], ['11','wf-results'], ['12','wf-part-4']]) {
            const row = document.getElementById(id);
            cuts.push([name, Math.round(row.getBoundingClientRect().top - halfGap)]);
        }
        cuts.push([null, Math.round(document.querySelector('#workflow').getBoundingClientRect().bottom)]);
        return cuts;
    }""")
    result = {}
    for (name, top), (_, bottom) in zip(cuts, cuts[1:]):
        clip = {"x": 0, "y": top, "width": WIDTH, "height": bottom - top}
        png = page.screenshot(clip=clip)
        with Image.open(BytesIO(png)) as image:
            size = (WIDTH * DPR, DPR * (bottom - top))
            if image.size != size:
                raise ValueError(f"{name}.jpg expected {size}, got {image.size}")
            encoded = BytesIO()
            image.convert("RGB").save(encoded, "JPEG", quality=84, progressive=True)
            result[name + ".jpg"] = encoded.getvalue()
            print(f"{name}.jpg  {size[0]} × {size[1]}")
    return result


def export(dist, out):
    html = poster_html(dist)
    handler = partial(Assets, directory=dist)
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server, sync_playwright() as pw, \
            pw.chromium.launch(args=["--js-flags=--random-seed=1"]) as browser:
        origin = f"http://127.0.0.1:{server.server_port}/"
        page = browser.new_page(viewport={"width": WIDTH, "height": 900}, device_scale_factor=DPR,
                                reduced_motion="reduce", service_workers="block")

        def local_only(route):
            url = route.request.url
            if url == origin:
                route.fulfill(content_type="text/html; charset=utf-8", body=html)
            elif url.startswith(origin):
                route.continue_()
            else:
                route.abort()

        page.route("**/*", local_only)
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            prepare(page, origin)
            images = bands(page)
            banner = page.locator(".wf-banner").screenshot(type="jpeg", quality=91)
        finally:
            server.shutdown()
        if errors:
            raise RuntimeError(errors[0])
    (out / "Page").mkdir(parents=True, exist_ok=True)
    (out / "Banner.jpg").write_bytes(banner)
    for name, image in images.items():
        (out / "Page" / name).write_bytes(image)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    export(args.dist, args.out)
