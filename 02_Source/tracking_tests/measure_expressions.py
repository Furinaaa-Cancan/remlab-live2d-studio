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


def measure(browser, url, name, out, *, check_brows=False):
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
    if check_brows:
        cases.extend(page.evaluate("ExpressionProbe.gentle"))
    rows = []
    for case in cases:
        data = page.evaluate("([key, tilt]) => replayCase(key, tilt)", [case, check_brows and case == "still"])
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


def check_brow_motion(metrics, runs):
    """Check noise and motion on the actual textures plus WebGL offsets."""
    failures = []
    for name, rows in runs.items():
        summary = {m["case"]: m for m in metrics if m["player"] == name}
        second = {r["case"]: r for r in rows if r["frame"] == 2}
        neutral = {r["frame"]: r for r in rows if r["case"] == "still"}
        ramp = [r for r in rows if r["case"] == "gentleRamp"]
        for side in "LR":
            # Tiny rotations used to roughly double the noise seen in the offset alone.
            key = "browY" + side
            sd = summary["noise"]["residualSd" + side]
            span = summary["still"]["span" + side]
            if not (sd < .017 and span < .001):
                failures.append(f"{name} {side} noise SD {sd:.5f}, resting range {span:.5f}")
            other = "R" if side == "L" else "L"
            peer = "browY" + other
            raised = [r for r in rows if r["case"] == "gentle" + side]
            follow = max(abs(r[peer] - neutral[r["frame"]][peer]) for r in raised)
            if follow > .008:
                failures.append(f"{name} gentle{side} moved the other brow {follow:.5f}")
            # A positive peak closure misses widening. Compare both eyes with
            # their own resting aperture at the same point in the draw cycle.
            for eye in ("eyeL", "eyeR"):
                drift = max(abs(r[eye] / neutral[r["frame"]][eye] - 1) for r in raised)
                if drift > .001:
                    failures.append(f"{name} gentle{side} changed {eye} by {drift:.3%}")
            for action in ("gentle" + side, "gentleBoth", "gentlePoints"):
                early = second["still"][key] - second[action][key]
                held = summary[action]["lift" + side]
                minimum = .03 if action == "gentle" + side else .05
                if not (early > .006 and held > minimum):
                    failures.append(f"{name} {action} {side} raised {early:.5f} / {held:.5f}")
            # The draw should keep rising as the tips cross into normal rotation.
            reversal = max(b[key] - a[key] for a, b in zip(ramp, ramp[1:]))
            if reversal > .005 or summary["gentleRamp"]["lift" + side] < .5:
                failures.append(f"{name} {side} uneven ramp, backward step {reversal:.5f}")
    if failures:
        raise AssertionError("\n".join(failures))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dist", type=Path)
    parser.add_argument("output", type=Path, help="New directory for measurements and stills")
    parser.add_argument("--channel", help="For example chrome for a local Chrome installation")
    parser.add_argument("--check-brows", action="store_true",
                        help="Also replay small raises and check rendered brow stability and response")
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
                    rows, summary = measure(browser, url, name, args.output, check_brows=args.check_brows)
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
    if args.check_brows:
        check_brow_motion(metrics, runs)


if __name__ == "__main__":
    main()
