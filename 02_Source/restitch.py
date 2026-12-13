"""Rebuild 01_Player/Motion.html from the current JS sources, reusing the
model already packed in it. Use after editing only *.js or dance.html;
run dance.py for any asset change. Then run portal.py."""

from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = HERE.parent / "01_Player/Motion.html"
SCRIPTS = (
    "springs.js",
    "expressions.js",
    "speech.js",
    "gloves.js",
    "elbow.js",
    "hands_drag.js",
    "mesh.js",
    "airflow.js",
    "hair_contact.js",
    "dance.js",
)


def compose(target=TARGET, *, live_hands=False, live_face=False):
    old = target.read_text(encoding="utf-8")
    head = '<script id="model" type="application/json">'
    start = old.index(head) + len(head)
    model = old[start : old.index("</script>", start)]
    scripts = SCRIPTS
    if live_face or live_hands:
        scripts = ("face_surface.js", "torso_tracking.js", *scripts)
    if live_hands:
        import json

        import glove_rig

        scripts = ("glove_skin.js", "palm_contact.js", "live_gloves.js", *scripts)
        data = json.loads(model)
        data["gloveRig"] = glove_rig.build()
        data.pop("sound", None)
        model = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    page = (HERE / "dance.html").read_text(encoding="utf-8")
    assert page.count("__MODEL__") == 1 and page.count("/*SCRIPTS*/") == 1
    scripts = "\n".join((HERE / f).read_text(encoding="utf-8") for f in scripts)
    # Replace the model last: the JSON may itself contain the script marker.
    return page.replace("/*SCRIPTS*/", scripts).replace("__MODEL__", model)


def restitch(target=TARGET):
    out = compose(target)
    target.write_text(out, encoding="utf-8", newline="\n")
    print(target.name, target.stat().st_size)


if __name__ == "__main__":
    restitch()
