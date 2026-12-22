"""Offline Flow regressions. Run python3 -m unittest -v test_flow from 08_Batch."""

import base64
from contextlib import redirect_stdout
from io import BytesIO, StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image

import batch
import flow_bridge
import flow_extract
from flow_ingest import load_flow


ART = Path(__file__).resolve().parent.parent / "05_Artwork"
TOOL_URL = "https://example.invalid/tool/private"


def export(dest, canvas, layers):
    """Feed real PNG bytes and display geometry into the offline export writer."""
    rows = []
    for part in layers:
        image = part["image"]
        data = BytesIO()
        image.save(data, "PNG")
        rows.append(
            dict(
                name=part["name"],
                x=part["x"],
                y=part["y"],
                opacity=100,
                native=list(image.size),
                display=list(part.get("display", image.size)),
                data="data:image/png;base64,"
                + base64.b64encode(data.getvalue()).decode(),
            )
        )
    flow_extract.store(dict(url=TOOL_URL, canvas=canvas, frontToBack=rows), dest)
    return json.loads((dest / "原位.json").read_text(encoding="utf-8"))


class FlowTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.jobs = self.root / "jobs.json"
        self.inbox = self.root / "Inbox"

    def deliver(self, jobs, expected):
        batch.save_json(self.jobs, jobs)
        output = StringIO()
        with redirect_stdout(output):
            code = flow_bridge.main(
                ["--jobs", str(self.jobs), "--inbox", str(self.inbox)]
            )
        events = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertEqual([e["state"] for e in events], [*expected, "summary"], events)
        summary = events[-1]
        self.assertEqual(summary["total"], len(jobs))
        for state in ("failed", "delivered", "unchanged", "conflict"):
            self.assertEqual(summary[state], expected.count(state))
        self.assertEqual(code, int("failed" in expected or "conflict" in expected))
        self.assertFalse(any(self.inbox.glob(".flow-*")))
        return events[:-1]

    def test_registered_sandrone_eyes(self):
        w, h, actor = load_flow(ART / "Flow-12.psd")
        self.assertEqual((w, h, len(actor)), (960, 1200, 12))
        idx = next(i for i, layer in enumerate(actor) if layer["name"] == "双眼")
        original = actor[idx]
        main = export(self.root / "main", [w, h], actor)
        _, _, refined = load_flow(ART / "Refined-28.psd")
        eyes = [p for p in refined if p["kind"] == "eye"]
        self.assertEqual(len(eyes), 10)
        child = export(self.root / "detail", [w, h], eyes)
        filename = main["frontToBack"][idx]["file"]
        child.update(
            source="main/" + filename,
            sourcePosition=[original["x"], original["y"]],
            sourceSize=original["image"].size,
        )
        batch.save_json(self.root / "detail" / "原位.json", child)
        job = dict(name="桑多涅", actor="main", eyes="detail")
        (result,) = self.deliver([job], ["delivered"])
        self.assertEqual(result["layers"], 21)
        target = self.inbox / job["name"]
        self.assertEqual(batch.discover(self.inbox), [target])
        for part, source in (("actor", "main"), ("eyes", "detail")):
            raw = self.root / source / "原位.json"
            self.assertIn(TOOL_URL, raw.read_text(encoding="utf-8"))
            text = (target / part / "原位.json").read_text(encoding="utf-8")
            self.assertNotIn(TOOL_URL, text)
            manifest = json.loads(text)
            self.assertNotIn("url", manifest)
            if part == "eyes":
                self.assertEqual(manifest["source"], filename)

        width, height, merged = load_flow(target / "actor", target / "eyes")
        self.assertEqual((width, height), (w, h))
        expected = actor[:idx] + eyes + actor[idx + 1 :]
        for got, want in zip(merged, expected, strict=True):
            with self.subTest(layer=want["name"]):
                for key in ("name", "x", "y", "visible", "kind"):
                    self.assertEqual(got[key], want[key])
                self.assertEqual(got["image"], want["image"], "RGBA pixels changed")

    def test_crop_offsets_failure_isolation_and_repeat(self):
        # The eye plane was displayed at half the source resolution. Both children
        # have local display offsets. Trimming the left one adds (1, 2) more.
        rgba = Image.new("RGBA", (14, 9))
        rgba.paste("blue", (1, 2, 12, 8))
        main = export(
            self.root / "main",
            [200, 200],
            [
                dict(
                    name="双眼",
                    x=41,
                    y=59,
                    image=Image.new("RGBA", (120, 40), "white"),
                    display=(60, 20),
                ),
                dict(
                    name="背景", x=0, y=0, image=Image.new("RGBA", (200, 200), "black")
                ),
            ],
        )
        children = [
            dict(name="左眼", x=3, y=4, image=rgba),
            dict(name="右眼", x=37, y=5, image=Image.new("RGBA", (9, 7), "red")),
        ]
        export(self.root / "eyes", [60, 20], children)
        export(self.root / "mismatch", [61, 20], children)
        job = dict(name="角色", actor="main", eyes="eyes")
        bad = dict(job, name="错位", eyes="mismatch")
        self.deliver([bad, job], ["failed", "delivered"])
        target = self.inbox / job["name"]
        self.assertEqual(list(self.inbox.iterdir()), [target])
        native = main["frontToBack"][0]["nativeFile"]
        self.assertEqual(
            (target / "actor" / native).read_bytes(),
            (self.root / "main" / native).read_bytes(),
        )
        image, _, _, layers = batch.base_image(target)
        self.assertEqual(
            [(p["name"], p["x"], p["y"]) for p in layers],
            [("左眼", 45, 65), ("右眼", 78, 64), ("背景", 0, 0)],
        )
        self.assertEqual(image.getpixel((45, 65)), (0, 0, 255, 255))
        self.assertEqual(image.getpixel((78, 64)), (255, 0, 0, 255))
        self.assertEqual(image.getpixel((44, 65)), (0, 0, 0, 255))

        before = batch.signature(target)
        # The same export from a different tool URL must still be reusable.
        main["url"] = TOOL_URL + "-copy"
        batch.save_json(self.root / "main" / "原位.json", main)
        self.deliver([job], ["unchanged"])
        self.deliver([dict(name=job["name"], actor="main")], ["conflict"])
        self.assertEqual(batch.signature(target), before)

    def test_queue_stops_before_opening_browser_without_approval(self):
        batch.save_json(
            self.jobs,
            [
                dict(
                    name="sample",
                    tab=1,
                    image=str(ART / "Portrait.png"),
                    split=["双眼"],
                )
            ],
        )
        out = self.root / "exports"
        args = ["queue", "--jobs", str(self.jobs), "--out", str(out), "--execute"]
        with patch.object(flow_extract, "Session") as session:
            for flags in (
                ["--max-actions", "2"],
                ["--accept-credits"],
                ["--accept-credits", "--max-actions", "1"],
            ):
                with self.subTest(flags=flags), self.assertRaises(flow_extract.Blocked):
                    flow_extract.main(args + flags)
            session.assert_not_called()
        self.assertFalse(out.exists())


if __name__ == "__main__":
    unittest.main()
