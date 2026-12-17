"""Shared offline Playwright setup for the two standalone face pages."""

from contextlib import contextmanager
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
PLAYER = HERE.parents[1] / "01_Player"
VIDEO = HERE / "video" / "face_test.y4m"
AUDIO = HERE / "video" / "face_test.wav"
TOGGLE = {"FaceTest": "#toggle", "Facecap": "#cam-toggle"}


def launch(pw, clip=VIDEO, *, synthetic=False):
    args = ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"]
    if synthetic:
        # Chromium's own test pattern and tone need no recordings or devices.
        return pw.chromium.launch(args=args)
    clip = Path(clip).resolve()
    # Fail before launching if either simulated input is absent or malformed.
    for path, header in ((clip, b"YUV4MPEG2 "), (AUDIO, b"RIFF")):
        with path.open("rb") as source:
            if source.read(len(header)) != header:
                raise ValueError(f"Invalid fake device input: {path}")
    return pw.chromium.launch(args=[
        *(["--use-angle=metal", "--enable-gpu"] if sys.platform == "darwin" else []),
        *args,
        f"--use-file-for-fake-video-capture={clip}",
        f"--use-file-for-fake-audio-capture={AUDIO}",
    ])


def ready(page, name):
    page.locator(TOGGLE[name] + ":enabled").wait_for(timeout=120_000)
    if name == "Facecap":
        page.evaluate("Sand.ready")
    assert not page.evaluate(f"{name}.running"), f"{name} started camera without a click"


@contextmanager
def face_page(browser, name, mode="worker", height=1000):
    page = browser.new_page(viewport={"width": 1440, "height": height}, accept_downloads=True)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    def console(message):
        if message.type == "error" and "Created TensorFlow Lite XNNPACK delegate" not in message.text:
            errors.append(message.text[:400])

    page.on("console", console)
    url = (PLAYER / f"{name}.html").as_uri()
    print(f"Testing {name} ({mode})", flush=True)
    try:
        page.goto(url + ("?facecap=main" if mode == "main" else ""), timeout=120_000)
        ready(page, name)
        assert page.evaluate(f"{name}.stats.mode") == mode, f"{name} did not load {mode}"
        yield page
    finally:
        page.close()
        if errors:
            raise AssertionError(f"{name} {mode} browser errors: {errors[:3]}")


def start_camera(page, name):
    page.locator(TOGGLE[name]).click()
    page.wait_for_function(
        f"{name}.running && {name}.stats.frames >= 60 && {name}.last()?.present",
        timeout=20_000,
    )
