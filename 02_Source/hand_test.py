"""Build only the offline camera hand tracker, independently of the face player."""

from base64 import b64encode
from pathlib import Path

SOURCE = Path(__file__).resolve().parent
PLAYER = SOURCE.parent / "01_Player"
VENDOR = SOURCE.parent / "03_Assets/Vendor/mediapipe"


def inline_models(page, *, hands=True):
    """Use identical hand and body models in both offline players."""
    for tag, filename in [
        ("__MP_HAND__", "hand_landmarker.task"),
        ("__MP_POSE__", "pose_landmarker_full.task"),
    ]:
        if tag == "__MP_HAND__" and not hands:
            continue
        assert page.count(tag) == 1
        page = page.replace(tag, b64encode((VENDOR / filename).read_bytes()).decode())
    return page


def build():
    page = (PLAYER / "templates/HandTest.html").read_text(encoding="utf-8")
    for tag, filename in [
        ("__SOLVER__", "hand_tracking.js"),
        ("__ENGINE__", "hand_engine.js"),
    ]:
        code = (SOURCE / filename).read_text(encoding="utf-8")
        assert page.count(tag) == 1 and "</script" not in code
        page = page.replace(tag, code)
    for tag, filename in [
        ("__MP_BUNDLE__", "vision_bundle.mjs"),
        ("__MP_LOADER__", "vision_wasm_internal.js"),
        ("__MP_WASM__", "vision_wasm_internal.wasm"),
    ]:
        assert page.count(tag) == 1
        page = page.replace(tag, b64encode((VENDOR / filename).read_bytes()).decode())
    page = inline_models(page)
    target = PLAYER / "HandTest.html"
    target.write_text(page, encoding="utf-8", newline="\n")
    print(target.name, target.stat().st_size)


if __name__ == "__main__":
    build()
