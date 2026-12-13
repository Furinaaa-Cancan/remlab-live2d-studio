"""Embed the offline Motion player into both layouts."""

from pathlib import Path

HERE = Path(__file__).resolve().parent.parent / "01_Player"
PLAYER = HERE / "Motion.html"


def runtime(source):
    payload = source[source.index('<script id="model"') : source.rindex("</script>")]
    start = "<script>\n'use strict';"
    if payload.count(start) != 1:
        raise ValueError("Missing or duplicate player script in Motion.html")
    return (
        payload.replace(start, "<script>\n(()=>{\n'use strict';") + "\n})();\n</script>"
    )


def build(*, hands=False, face_only=False):
    from restitch import compose

    # The camera players share facial bindings. Keep them out of the
    # regular layouts and rebuild each player directly from its sources.
    def layout(name, code):
        page = (HERE / "templates" / f"{name}.html").read_text(encoding="utf-8")
        if hands:
            start = page.index('  <div class="player quiet">')
            page = page[:start] + page[page.index(" </section>", start):]
        if page.count("<!--RUNTIME-->") != 1:
            raise ValueError(f"Expected a single runtime slot in {name}.html")
        return page.replace("<!--RUNTIME-->", code)

    if not (hands or face_only):
        regular = runtime(PLAYER.read_text(encoding="utf-8"))
        for name, filename in (("Studio", "index.html"), ("Lookbook", "Lookbook.html")):
            target = HERE / filename
            target.write_text(layout(name, regular), encoding="utf-8", newline="\n")
            print(target.name, target.stat().st_size)
    live = runtime(compose(live_hands=hands, live_face=True))
    facecap(layout("Studio", live), hands=hands)


VENDOR = HERE.parent / "03_Assets/Vendor/mediapipe"
# The standing frame shown while the camera drives the face.
REST_FRAME = 634


def inline_face(text):
    """Inline the tracker, device engine, shared settings panel and MediaPipe bytes."""
    from base64 import b64encode

    for key, file in (
        ("__TRACKING__", "tracking.js"),
        ("__ENGINE__", "face_engine.js"),
        ("__UI__", "face_ui.js"),
        ("__UI_STYLE__", "face_ui.css"),
    ):
        code = (HERE.parent / "02_Source" / file).read_text(encoding="utf-8")
        assert text.count(key) == 1 and "</script" not in code and "</style" not in code, key
        text = text.replace(key, code)
    for key, file in (
        ("__MP_BUNDLE__", "vision_bundle.mjs"),
        ("__MP_LOADER__", "vision_wasm_internal.js"),
        ("__MP_WASM__", "vision_wasm_internal.wasm"),
        ("__MP_FACE__", "face_landmarker.task"),
    ):
        assert text.count(key) == 1, key
        text = text.replace(key, b64encode((VENDOR / file).read_bytes()).decode())
    return text


def hand_layer():
    part = (HERE / "templates" / "Handcap.part.html").read_text(encoding="utf-8")
    for key, file in (
        ("__HAND_ENGINE__", "hand_engine.js"),
        ("__HAND_TRACKING__", "hand_tracking.js"),
        ("__HAND_CAPTURE__", "hand_capture.js"),
    ):
        code = (HERE.parent / "02_Source" / file).read_text(encoding="utf-8")
        assert part.count(key) == 1 and "</script" not in code
        part = part.replace(key, code)
    return part


def facecap(studio, *, hands=False):
    """Studio plus the camera face-tracking layer, MediaPipe inlined."""
    from hand_test import inline_models

    part = (HERE / "templates" / "Facecap.part.html").read_text(encoding="utf-8")
    for marker, file in (("__CALIBRATION__", "face_calibration.js"),
                         ("__FACE_PROFILE__", "face_profile.js"),
                         ("__FIT_UI__", "face_fit_ui.js"), ("__FIT_STYLE__", "face_fit.css")):
        assert part.count(marker) == 1
        part = part.replace(marker, (HERE.parent / "02_Source" / file).read_text(encoding="utf-8"))
    part = inline_face(part.replace("__REST_FRAME__", str(REST_FRAME)))
    if hands:
        part += "\n" + hand_layer()
    part = inline_models(part, hands=hands)
    assert studio.count("</body>") == 1 and studio.count("<title>") == 1
    page = studio.replace("</body>", part + "\n</body>").replace(
        "<title>桑多涅 · 模型参数</title>", "<title>桑多涅 · 面捕</title>"
    )
    if hands:
        page = page.replace("<title>桑多涅 · 面捕</title>", "<title>桑多涅 · 面捕与手捕</title>")
    target = HERE / ("Handcap.html" if hands else "Facecap.html")
    target.write_text(page, encoding="utf-8", newline="\n")
    print(target.name, target.stat().st_size)
    if not hands:
        facetest()


def facetest():
    """Stand-alone face-recognition check page (no character), for testing the camera tracking."""
    page = inline_face((HERE / "templates" / "FaceTest.html").read_text(encoding="utf-8"))
    target = HERE / "FaceTest.html"
    target.write_text(page, encoding="utf-8", newline="\n")
    print(target.name, target.stat().st_size)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--hands", action="store_true", help="Only build Handcap.html")
    group.add_argument("--face", action="store_true", help="Build Facecap and FaceTest")
    args = parser.parse_args()
    build(hands=args.hands, face_only=args.face)
