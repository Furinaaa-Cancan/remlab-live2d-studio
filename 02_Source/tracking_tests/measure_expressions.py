"""Replay synthetic landmarks against the two actual Pages players. No camera required."""

import argparse
import csv
import json
from base64 import b64decode
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent

# Expose a single synchronous frontal draw only in the test browser's HTML.
# Both callbacks call the shipping renderer. Freeze breath, head and body.
DRAWS = {
    "Sand": """window.probeDraw=()=>Sand.pose(0);""",
    "Columbina": """window.probeDraw=()=>{
      const p={...sample(0),tracked:true,body:null,yaw:0,pitch:0,roll:0,gx:0,gy:0,
        breath:0,wind:0,open:0,L:0,R:0,joy:0,brow:0,demoHands:null};
      stage.draw(frameFor(1/30,p));liveFace.finish();
    };""",
}


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def measure(browser, url, name, out):
    page = browser.new_page(viewport={"width": 1280, "height": 900}, reduced_motion="reduce")
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    def local(route):
        if not route.request.url.startswith(url):
            errors.append("External request")
            return route.abort()
        if route.request.resource_type != "document":
            return route.continue_()
        response = route.fetch()
        html = response.text()
        marker = f"window.{name}={{"
        if html.count(marker) != 1:
            raise ValueError(f"Unexpected {name} player entry")
        route.fulfill(response=response, body=html.replace(marker, DRAWS[name] + marker))

    page.route("**/*", local)
    page.goto(url + ("columbina/" if name == "Columbina" else ""))
    page.wait_for_function(f"window.{name} && window.LiveAssets")
    page.evaluate(f"{name}.ready")
    page.add_script_tag(path=str(HERE / "expression_probe.js"))
    calm = json.loads((HERE / "live_face_frames.json").read_text())["calm"]
    cases = page.evaluate((HERE / "expression_replay.js").read_text(), calm)
    rows = []
    for case in cases:
        data = page.evaluate("key => replayCase(key)", case)
        for tag, png in data["images"].items():
            (out / f"{name}-{tag}.png").write_bytes(b64decode(png.split(",")[1]))
        rows.extend(data["rows"])
        print(name, case, len(data["rows"]), flush=True)
    summary = page.evaluate("rows => ExpressionProbe.summarize(rows)", rows)
    page.close()
    if errors:
        raise AssertionError(errors[:3])
    return rows, summary


def write_table(path, rows):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dist", type=Path)
    parser.add_argument("output", type=Path, help="New directory for measurements and stills")
    parser.add_argument("--channel", help="For example chrome for a local Chrome installation")
    args = parser.parse_args()
    base = args.dist.resolve(strict=True)
    args.output.mkdir(parents=True)
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=str(base))) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(channel=args.channel)
                url = f"http://127.0.0.1:{server.server_port}/"
                print("Chromium", browser.version)
                runs, metrics = {}, []
                for name in DRAWS:
                    rows, summary = measure(browser, url, name, args.output)
                    write_table(args.output / f"{name}.csv", rows)
                    metrics.extend(dict(player=name, **r) for r in summary)
                    runs[name] = rows
                browser.close()
        finally:
            server.shutdown()
    for a, b in zip(runs["Sand"], runs["Columbina"], strict=True):
        for key in ("case", "frame", "input", "commandYL", "commandYR", "shutL", "shutR"):
            if a[key] != b[key]:
                raise AssertionError(f"Different {key} at {a['case']} frame {a['frame']}")
    write_table(args.output / "summary.csv", metrics)
    print("Paired measurements:", len(runs["Sand"]))


if __name__ == "__main__":
    main()
