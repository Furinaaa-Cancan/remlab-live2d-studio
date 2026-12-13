"""Exercise a Pages build locally, including delayed, shared and retried assets."""

from collections import Counter
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys
from threading import Event, Thread

from playwright.sync_api import sync_playwright
from face_browser import launch


def check(dist):
    requests = Counter()
    portrait, body = Event(), Event()

    class Handler(SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            key = self.path.strip("/").split("-")[0]
            requests[key] += 1
            if key == "scene":
                portrait.wait(15)
            if key == "pose":
                body.wait(30)
            if key == "face" and requests[key] == 1:
                self.send_error(503)
                return
            super().do_GET()

    with ThreadingHTTPServer(
        ("127.0.0.1", 0), partial(Handler, directory=str(dist))
    ) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}/"
        try:
            with sync_playwright() as pw, launch(pw) as browser:
                page = browser.new_page(viewport={"width": 1440, "height": 930})
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.on(
                    "request",
                    lambda r: errors.append(r.url[:64])
                    if r.url.startswith("http") and not r.url.startswith(url)
                    else None,
                )
                page.goto(url, wait_until="domcontentloaded")
                page.wait_for_function(
                    "document.querySelector('#live-poster')?.naturalWidth>0"
                )
                assert not page.evaluate("!!window.Sand")
                assert "秒" in page.inner_text("#live-meter")
                assert requests["wasm"] == 0
                portrait.set()
                page.wait_for_function(
                    "window.Facecap&&!document.querySelector('#cam-toggle').disabled"
                )
                assert page.evaluate("""()=>{
                  const gl=document.querySelector('#stage canvas').getContext('webgl2');
                  const u=k=>gl.getUniform(gl.getParameter(gl.CURRENT_PROGRAM),
                    gl.getUniformLocation(gl.getParameter(gl.CURRENT_PROGRAM),k));
                  const r=u('root'), h=u('head');
                  return !document.getElementById('live-poster') && Sand.state().face==='neutral' &&
                    !Facecap.running && !Facecap.mic.running && !document.querySelector('#cam-video').srcObject &&
                    r[1]===0 && r[3]===0 && h[0]===1 && h[1]===0 && h[2]===0 && h[3]===0 &&
                    u('turn')===0 && u('factor').every(n=>n===0) && gl.getError()===0;
                }""")
                assert requests["hand"] == 0
                page.click("#cam-toggle")
                page.wait_for_function(
                    "Facecap.last()?.present && Facecap.stats.frames>=4"
                )
                assert not page.evaluate("!!Facecap.bodyStats.frames")
                body.set()
                page.wait_for_function(
                    "Handcap.ready && Facecap.bodyStats.frames>5 && Sand.bodyPose()?.confidence>.3"
                )
                page.click("#cam-toggle")
                page.wait_for_function(
                    "!Facecap.running&&!Handcap.ready&&!document.querySelector('#cam-video').srcObject"
                )
                for key in ["pose", "hand", "scene", "loader", "wasm", "bundle"]:
                    assert requests[key] == 1, requests
                assert requests["face"] == 2 and not errors, (requests, errors)
                assert page.locator("a[href='./layers/']").count() == 1
                print(
                    "Neutral portrait, early face capture, retry, shared assets and release passed."
                )
        finally:
            portrait.set()
            body.set()
            server.shutdown()


if __name__ == "__main__":
    check(Path(sys.argv[1]).resolve(strict=True))
