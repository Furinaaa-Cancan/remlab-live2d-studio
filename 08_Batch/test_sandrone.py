"""Run with python3 -m unittest -v test_sandrone from 08_Batch."""

import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image

import batch
from flow_ingest import write_psd
import sandrone


ART = sandrone.MASTER.parent
FLOW = Path(__file__).resolve().parent / "Workshop" / "Inbox" / "Flow 主图与双眼"


def identify(path):
    return sandrone.match_source(path, batch.base_image(path)[3])


def edit_pixel(image):
    r, *rest = image.getpixel((0, 0))
    image.putpixel((0, 0), (r ^ 1, *rest))


class SandroneTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))

    def test_approved_sources_under_other_filenames(self):
        for filename, label in (
            ("Portrait.png", "原画"),
            ("Flow-12.psd", "12 层"),
            ("Refined-28.psd", "28 层"),
        ):
            with self.subTest(source=filename):
                path = self.root / ("副本" + Path(filename).suffix)
                shutil.copyfile(ART / filename, path)
                self.assertIn(label, identify(path))

    def test_portrait_before_thumbnail(self):
        path = self.root / "Portrait.png"
        with Image.open(ART / path.name) as image:
            edit_pixel(image)
            image.save(path)
        self.assertIsNone(identify(path))

    def test_imported_stack_is_ordered_and_exact(self):
        path = ART / "Flow-12.psd"
        layers = batch.base_image(path)[3]
        part = layers[0]
        changed = part["image"].copy()
        edit_pixel(changed)
        for update in (dict(image=changed), dict(x=part["x"] + 1), dict(visible=False)):
            self.assertIsNone(
                sandrone.match_source(path, [dict(part, **update), *layers[1:]])
            )
        self.assertIsNone(sandrone.match_source(path, layers[::-1]))
        self.assertIsNone(sandrone.match_source(path, layers[:-1]))

    def test_extra_hidden_layer_and_identical_render(self):
        source, _, _, layers = batch.base_image(ART / "Refined-28.psd")
        path = self.root / "Refined-28.psd"
        write_psd(path, *source.size, [dict(layers[0], visible=False), *layers])
        for candidate in (path, sandrone.MASTER):
            render, _, _, original = batch.base_image(candidate)
            self.assertEqual(render.tobytes(), source.tobytes())
            self.assertIsNone(sandrone.match_source(candidate, original))

    def test_master_change_invalidates_cache_and_linkage(self):
        original_version = sandrone.master_version()
        self.assertEqual(original_version, batch.file_hash(sandrone.MASTER))
        other = self.root / "Sandrone.psd"
        with patch.object(sandrone, "MASTER", other):
            missing = sandrone.master_version()
            self.assertNotEqual(missing, original_version)
            self.assertIsNone(sandrone.match_source(ART / "Portrait.png", []))
            shutil.copyfile(ART / "Refined-28.psd", other)
            self.assertNotIn(sandrone.master_version(), (original_version, missing))
            self.assertIsNone(sandrone.match_source(ART / "Portrait.png", []))

    @unittest.skipUnless(FLOW.is_dir(), "Local Tabbit export is not checked into Git")
    def test_real_flow_and_files_outside_the_merged_stack(self):
        from flow_bridge import stage_export

        self.assertIn("15 层", identify(FLOW))
        for folder in ("actor", "eyes"):
            stage_export(FLOW / folder, self.root / folder)
        self.assertIn("12 层", identify(self.root / "actor"))
        sheet = self.root / "actor" / "原位.json"
        data = json.loads(sheet.read_text())
        # The 12-layer source eye is replaced during import. Its file and the
        # unscaled eye exports must still be verified even though neither renders.
        eye = data["frontToBack"][5]
        old = sheet.parent / eye["file"]
        eye["file"] = "任意名字.png"
        files = [old.rename(sheet.parent / eye["file"])]
        sheet.write_text(json.dumps(data))
        eyes = json.loads((self.root / "eyes" / "原位.json").read_text())
        files.append(self.root / "eyes" / eyes["frontToBack"][0]["nativeFile"])
        self.assertIn("15 层", identify(self.root))
        expected = batch.base_image(self.root)[0].tobytes()
        for path in files:
            raw = path.read_bytes()
            with Image.open(path) as image:
                altered = image.convert("RGBA")
            edit_pixel(altered)
            altered.save(path)
            render, _, _, original = batch.base_image(self.root)
            self.assertEqual(render.tobytes(), expected)
            self.assertIsNone(sandrone.match_source(self.root, original))
            path.write_bytes(raw)


if __name__ == "__main__":
    unittest.main()
