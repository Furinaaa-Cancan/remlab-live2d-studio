"""Embed the offline Motion player into both layouts."""

from pathlib import Path

HERE = Path(__file__).resolve().parent.parent / "01_Player"
PLAYER = HERE / "Motion.html"


def build():
    source = PLAYER.read_text(encoding="utf-8")
    payload = source[source.index('<script id="model"') : source.rindex("</script>")]
    start = "<script>\n'use strict';"
    if payload.count(start) != 1:
        raise ValueError("Missing or duplicate player script in Motion.html")
    runtime = (
        payload.replace(start, "<script>\n(()=>{\n'use strict';") + "\n})();\n</script>"
    )
    for name, filename in (("Studio", "index.html"), ("Lookbook", "Lookbook.html")):
        page = (HERE / "templates" / f"{name}.html").read_text(encoding="utf-8")
        if page.count("<!--RUNTIME-->") != 1:
            raise ValueError(f"Expected a single runtime slot in {name}.html")
        target = HERE / filename
        target.write_text(
            page.replace("<!--RUNTIME-->", runtime), encoding="utf-8", newline="\n"
        )
        print(target.name, target.stat().st_size)


if __name__ == "__main__":
    build()
