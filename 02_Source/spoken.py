"""Package short dialogue takes with their audio-relative lip tracks."""

import base64
import json

from visemes import analyze


def pack(folder):
    lines = json.loads((folder / "lines.json").read_text(encoding="utf-8"))
    for line in lines:
        source = folder / line.pop("file")
        line["sound"] = (
            "data:audio/mp4;base64," + base64.b64encode(source.read_bytes()).decode()
        )
        line["lips"] = analyze(source)
    return lines
