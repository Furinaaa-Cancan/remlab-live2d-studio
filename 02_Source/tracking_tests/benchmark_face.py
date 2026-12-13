"""Single-tab Chromium CPU usage. 100% = one logical CPU, including GPU-process CPU time."""

import argparse
from pathlib import Path
import time

from playwright.sync_api import sync_playwright

from face_browser import PLAYER, TOGGLE, launch, ready, start_camera


def measure(cdp, page, name, label):
    def snapshot():
        processes = cdp.send("SystemInfo.getProcessInfo")["processInfo"]
        cpu = {p["id"]: p["cpuTime"] for p in processes}
        frames = page.evaluate(f"[window.stageDraws, {name}.stats.frames]")
        return time.monotonic(), cpu, frames

    start, before, f0 = snapshot()
    page.wait_for_timeout(5000)
    end, after, f1 = snapshot()
    duration = end - start
    seconds = sum(after[k] - before[k] for k in before.keys() & after.keys())
    render, detect = [(a - b) / duration for a, b in zip(f1, f0)]
    print(f"{name:8} {label:12} CPU {100*seconds/duration:5.1f}%  "
          f"draw {render:4.1f} fps  detect {detect:4.1f} fps", flush=True)


def profile(pw, folder):
    with launch(pw) as browser:
        print(folder, browser.version, flush=True)
        cdp = browser.new_browser_cdp_session()
        for name, button in TOGGLE.items():
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            page.add_init_script("""{
                window.stageDraws = 0;
                const proto = WebGL2RenderingContext.prototype, clear = proto.clear;
                proto.clear = function(mask) {
                    if (this.canvas.closest?.('#stage')) window.stageDraws++;
                    return clear.call(this, mask);
                };
            }""")
            page.goto((folder / (name + ".html")).as_uri())
            ready(page, name)
            if name == "Facecap":
                page.wait_for_timeout(2000)
                measure(cdp, page, name, "idle")
            start_camera(page, name)
            measure(cdp, page, name, "tracking")
            if name == "Facecap":
                page.locator("#cam-show").click()
                measure(cdp, page, name, "no preview")
            page.locator(button).click()
            page.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folders", type=Path, nargs="*", default=[PLAYER])
    with sync_playwright() as pw:
        for folder in parser.parse_args().folders:
            profile(pw, folder.resolve())
