"""Exercise the deployed entry offline, including a same-length corrupt response."""

from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from zipfile import ZipFile

from playwright.sync_api import sync_playwright

SITE = "https://furinaaa-cancan.github.io/remlab-live2d-studio/"


def check(browser, dist):
    portable = dist / "REM-Lab.html"
    edge = "https://fast.example.test/"
    cases = [(role, None) for role in ("", "columbina/")]
    if portable.exists():
        with ZipFile(dist / "REM-Lab.zip") as archive:
            assert archive.read("REM-Lab.html") == portable.read_bytes()
        cases += [(role, source) for source in (portable.as_uri(), edge) for role in ("", "columbina/")]
    for role, launcher in cases:
        root = dist / role
        landing = (root / "index.html").read_text(encoding="utf-8")
        if 'const entry={"site":' not in landing:
            # The previous step keeps the already-tested full player if a
            # future source edit no longer matches a tracked CDN pack.
            assert "const files=" in landing and "window.LiveAssets=" in landing
            print(f"Full player retained for {role or 'root'}")
            continue
        config = json.loads(re.search(r'const entry=(\{"site":.+\});', landing)[1])
        packed = (root / config["local"]).read_bytes()
        faults, local, cdn = [], [], []
        page = browser.new_page(service_workers="block", viewport={"width": 1440, "height": 930})
        page.on("pageerror", lambda error: faults.append(str(error)))

        def serve(route):
            url = route.request.url
            if url.startswith("file:") and url.split("?")[0] == portable.as_uri():
                return route.continue_()
            if url.split("?")[0] == edge:
                return route.fulfill(path=portable, content_type="text/html; charset=utf-8")
            if url in {"https://" + domain + config["path"]
                       for domain in ["cdn.jsdmirror.com", "cdn.jsdelivr.net"]}:
                cdn.append(url)
                # Both CDN copies for the second player fail verification.
                data = packed if not role else bytes([packed[0] ^ 1]) + packed[1:]
                return route.fulfill(body=data, headers={"Access-Control-Allow-Origin": "*"})
            if url == SITE + role:
                return route.fulfill(body=landing, content_type="text/html; charset=utf-8")
            if url == SITE + role + Path(config["local"]).name:
                local.append(url)
                return route.fulfill(body=packed, headers={"Access-Control-Allow-Origin": "*"})
            if url.startswith(SITE + "icon-"):
                return route.fulfill(path=dist / url.split("/")[-1])
            faults.append("Unexpected startup request: " + url[:120])
            route.abort()

        # A parsed document or the static portrait is not an interactive frame.
        page.add_init_script("""for (const type of [WebGLRenderingContext,WebGL2RenderingContext]){
          const draw=type.prototype.drawElements;
          type.prototype.drawElements=function(...args){
            const result=draw.apply(this,args);
            if(!window.stageDrawn && this.canvas.closest?.('#stage'))window.stageDrawn=true;
            return result;
          };
        }""")
        page.route("**/*", serve)
        url = launcher + ("?role=columbina" if role else "") if launcher else SITE + role
        page.goto(url, wait_until="domcontentloaded")
        page.wait_for_function("""window.stageDrawn && window.LiveAssets && !document.querySelector('main[data-loading]') &&
            document.querySelector('#cam-toggle:enabled') && (window.Sand || window.Columbina)""", timeout=60_000)
        canvas = page.locator("#stage canvas").first
        # Observe capture synchronously on the real pointer-down event.
        # Some headless compositors release the pointer before the next CDP call.
        page.bring_to_front()
        canvas.hover()
        canvas.evaluate("""canvas => {
          window.gesture=[];
          for(const name of ['pointerdown','pointermove','lostpointercapture','pointercancel']){
            document.addEventListener(name, e=>{
              if(e.isTrusted && (e.buttons || name!=='pointermove')){
                gesture.push([name,e.target===canvas,e.target.tagName,canvas.hasPointerCapture(e.pointerId)]);
              }
            });
          }
        }""")
        bounds = canvas.bounding_box()
        x, y = bounds["x"] + bounds["width"] / 2, bounds["y"] + bounds["height"] * .32
        page.mouse.move(x, y)
        page.mouse.down()
        page.mouse.move(x + 30, y + 8, steps=3)
        page.mouse.up()
        events = page.evaluate("window.gesture")
        assert any(e[0] == "pointerdown" and e[1] and e[3] for e in events), (role, events, faults)
        assert any(e[0] == "pointermove" and e[1] for e in events), (role, events, faults)
        assert cdn and len(local) == int(bool(role)), (cdn, local)
        assert not page.evaluate("!!document.querySelector('.preview video')?.srcObject")
        if launcher:
            other = launcher + ("" if role else "?role=columbina")
            assert page.evaluate("document.querySelector('#roster a').href") == other
            assert page.evaluate("document.baseURI") == SITE + role
            assert page.evaluate("document.querySelector('.live-links a').href") == url + "#workflow"
            assert page.evaluate("window.isSecureContext && !!navigator.mediaDevices")
        assert not faults, faults
        page.close()
        label = "HTTPS launcher" if launcher == edge else "launcher" if launcher else "entry"
        print(f"Verified {role or 'root'} {label}, {len(local)} origin fallback(s)")

    check_worker(browser, dist)


def check_worker(browser, dist):
    """Use a real localhost origin. A Playwright route cannot install a worker."""
    with TemporaryDirectory(dir=dist.parent) as temp:
        www = Path(temp)
        (www / "launch.html").write_text("<title>Registration</title>")
        (www / "index.html").write_text("<title>Network</title>")
        (www / "entry-worker.js").write_bytes((dist / "entry-worker.js").read_bytes())

        class Handler(SimpleHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def __init__(self, *args):
                super().__init__(*args, directory=str(www))

        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            page = browser.new_page()
            root = f"http://127.0.0.1:{server.server_port}/"
            try:
                page.goto(root + "launch.html")
                page.evaluate("""async () => {
                  await navigator.serviceWorker.register('./entry-worker.js');
                  await navigator.serviceWorker.ready;
                }""")
                page.wait_for_function("!!navigator.serviceWorker.controller", timeout=10000)
                for path in ("", "columbina/", "index.html", "columbina/index.html"):
                    response = page.goto(root + path, wait_until="commit")
                    expected = (dist / path.removesuffix("index.html") / "index.html").read_bytes()
                    assert response.from_service_worker == (b'const entry={"site":' in expected), path
                    if response.from_service_worker:
                        assert response.body() == expected
                for path in ("?fresh=1", "launch.html"):
                    assert not page.goto(root + path).from_service_worker
                print("Verified warm navigation for both pages and origin bypass")
            finally:
                page.close()
                server.shutdown()
                thread.join()


if __name__ == "__main__":
    with sync_playwright() as pw, pw.chromium.launch(
            args=["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"]) as browser:
        check(browser, Path(sys.argv[1]))
