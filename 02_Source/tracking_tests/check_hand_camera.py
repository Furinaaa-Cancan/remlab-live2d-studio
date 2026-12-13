"""Exercise the webcam button, live loop, export and stop with a fake device."""

import json
from pathlib import Path
import subprocess
import tempfile

import numpy as np
from playwright.sync_api import sync_playwright

from check_hands import REFERENCE, ROOT


def run(pw, clip):
    browser = pw.chromium.launch(
        args=[
            "--use-angle=metal",
            "--enable-gpu",
            "--use-fake-device-for-media-stream",
            "--use-fake-ui-for-media-stream",
            f"--use-file-for-fake-video-capture={clip}",
        ]
    )
    page = browser.new_page(accept_downloads=True)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on(
        "request",
        lambda req: errors.append(req.url[:100])
        if req.url.startswith("http")
        else None,
    )
    page.goto((ROOT / "01_Player/HandTest.html").as_uri())
    for width in (360, 390, 768, 826, 1024, 1440):
        page.set_viewport_size({"width": width, "height": 900})
        assert page.evaluate("document.documentElement.scrollWidth") == width
    for cpu in (False, True):
        page.locator("#cpu").set_checked(cpu)
        page.click("#start")
        page.wait_for_function("HandTest.stats.frames >= 5", timeout=30000)
        page.evaluate("window.testStream=document.getElementById('video').srcObject")
        page.wait_for_timeout(11000)
        delegate = page.evaluate("HandTest.stats.delegate")
        page.click("#start")
        assert page.evaluate(
            "testStream.getAudioTracks().length===0 && testStream.getVideoTracks().every(t=>t.readyState==='ended')"
        )
        with page.expect_download() as dl:
            page.click("#export")
        result = json.loads(dl.value.path().read_text())
        frames = result["frames"]
        assert result["width"] == 1280 and result["height"] == 720
        assert len(frames) > 60 and all(
            a["t"] < b["t"] for a, b in zip(frames, frames[1:])
        )
        hands = [h for f in frames for h in f["hands"] if not h["held"]]
        assert all(
            len(h["points"]) == len(h["world"]) == 21 and len(h["fingers"]) == 5
            for h in hands
        )
        assert any(sum(not h["held"] for h in f["hands"]) == 2 for f in frames)
        assert any(h["gesture"] == "palm" for h in hands)
        print(
            delegate,
            len(frames),
            "frames, fps",
            round((len(frames) - 1) * 1000 / (frames[-1]["t"] - frames[0]["t"]), 1),
            "median/p95 inference ms",
            np.percentile([f["ms"] for f in frames[5:]], [50, 95]).round(1),
        )
    assert not errors, errors
    browser.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory, sync_playwright() as pw:
        clip = Path(directory) / "camera.mjpeg"
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-i",
                str(REFERENCE),
                "-map",
                "0:v:0",
                "-vf",
                r"select=not(mod(n\,2)),setpts=N/30/TB",
                "-r",
                "30",
                "-pix_fmt",
                "yuvj420p",
                "-c:v",
                "mjpeg",
                "-q:v",
                "3",
                "-an",
                "-f",
                "mjpeg",
                str(clip),
            ],
            check=True,
        )
        run(pw, clip)
