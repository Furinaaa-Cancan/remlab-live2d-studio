"""Run from any directory. Optionally pass the path to a second .y4m clip."""

import json
from pathlib import Path
import sys

from playwright.sync_api import sync_playwright

from face_browser import TOGGLE, VIDEO, face_page, launch, start_camera


def check_export(page, mode):
    page.locator("[data-mesh=all]").click()
    assert page.locator("#blend .row").count() == 51  # 52 scores minus _neutral
    assert "眼睑比" in page.locator("#geo").inner_text()
    with page.expect_download() as download:
        page.locator("#export").click()
    data = json.loads(Path(download.value.path()).read_text(encoding="utf-8"))
    assert data["stats"]["mode"] == mode and data["w"] > 0 and data["h"] > 0
    frames = data["frames"]
    stamps = [frame["t"] for frame in frames]
    assert stamps[0] == 0 and stamps[-1] <= 20_000
    assert all(a < b for a, b in zip(stamps, stamps[1:])), "Non-monotonic export"
    detected = [f for f in frames if f["lm"]]
    assert len(detected) >= 60 and len(detected) >= len(frames) * 0.7
    for frame in detected:
        assert len(frame["lm"]) == 478 * 3 and len(frame["m"]) == 16
        assert len(frame["bs"]) == 52 and "jawOpen" in dict(frame["bs"])
    print(f"  exported {len(frames)} frames, {len(detected)} with landmarks")


def check(page, name, mode):
    start_camera(page, name)
    # Ignore model startup and calibration. Average over three seconds to
    # avoid basing the result on a single one-second FPS counter update.
    start = page.evaluate(f"[performance.now(), {name}.stats.frames]")
    page.wait_for_function(
        f"performance.now() >= {start[0]} + 3000 && {name}.last()?.present",
        timeout=10_000,
    )
    now, stats, out = page.evaluate(f"[performance.now(), {name}.stats, {name}.last()]")
    fps = (stats["frames"] - start[1]) * 1000 / (now - start[0])
    print(f"  {stats['mode']} {stats['delegate']} {fps:.1f} fps, {stats['ms']:.1f} ms", flush=True)
    assert stats["mode"] == mode and stats["ms"] > 0, stats
    assert fps >= 27, f"{name} {mode} sustained only {fps:.1f} fps on a 30 fps clip"
    assert out["present"] and abs(out["yaw"]) <= 30 and 0 <= out["face"]["mouth"] <= 1
    if name == "FaceTest":
        check_export(page, mode)
    else:
        assert page.evaluate("Sand.state().tracking && Number.isFinite(Facecap.raw()?.jawOpen)")
    page.locator(TOGGLE[name]).click()
    assert not page.evaluate(f"{name}.running")
    if name == "Facecap":
        assert not page.evaluate("Sand.state().tracking")


if __name__ == "__main__":
    with sync_playwright() as pw:
        with launch(pw, sys.argv[1] if len(sys.argv) > 1 else VIDEO) as browser:
            for name in TOGGLE:
                for mode in ("worker", "main"):
                    with face_page(browser, name, mode) as page:
                        check(page, name, mode)
    print("Face recognition and export checks passed.")
