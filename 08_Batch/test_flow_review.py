"""Flow triage regression tests using synthetic registered pixels and local masks."""

from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from PIL import Image

from flow_review import review
from segment import _save


class FlowReviewTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.source = self.root / "Inbox" / "new.png"
        self.source.parent.mkdir()
        y, x = np.mgrid[:280, :240]
        head = (x >= 28) & (x < 212) & (y > 33) & (y < 194)
        face = head & (x >= 56) & (x < 184) & (y > 64)
        either = abs(abs(x - 120) - 30)
        eyes = (either <= 18) & (y >= 101) & (y < 124)
        iris = eyes & (either < 9) & (y > 106)
        self.lash = eyes & (y <= 106)
        self.white = eyes & ~(iris | self.lash)
        clothes = y >= 196
        self.masks = dict(
            head=head,
            face=face,
            full=clothes | head,
            eyes=eyes,
            iris=iris,
            brows=(either < 18) & (y >= 82) & (y < 87),
            mouth=(abs(x - 120) < 15) & (y >= 158) & (y < 163),
            hair=head & ~face,
            bang=head & (y < 56),
            clothes=clothes,
            sleeve=clothes & (abs(x - 120) > 75),
        )
        # Unique high frequencies allow recovery of an unnamed crop offset.
        self.rgb = np.random.default_rng(72).integers(
            180, 226, size=(*x.shape, 3), dtype=np.uint8
        )
        self.rgb[self.lash] = (51, 25, 22)
        self.rgb[iris] = (55, 62, 147)
        self.rgb[self.white] = (245, 245, 245)
        src = Image.fromarray(self.rgb)
        src.save(self.source)
        key = sha256(str(src.size).encode() + src.tobytes()).hexdigest()
        self.cache = self.root / "Output" / ".masks" / (key + ".npz")
        _save(
            src, self.cache, {k: 255 * m.astype("uint8") for k, m in self.masks.items()}
        )

    def export(self, entries, box=(0, 0, 240, 280)):
        x, y, w, h = box
        roi = np.s_[y : y + h, x : x + w]
        folder = self.root / "Flow" / "anonymous"
        folder.mkdir(parents=True, exist_ok=True)
        rows = []
        for n, (name, mask) in enumerate(
            [*entries, ("底图", np.ones(self.rgb.shape[:2], bool))]
        ):
            im = Image.fromarray(self.rgb[roi])
            im.putalpha(Image.fromarray(mask[roi].astype("uint8") * 255))
            filename = f"{n}.png"
            im.save(folder / filename)
            rows.append(dict(name=name, file=filename, x=0, y=0, size=[w, h]))
        manifest = dict(
            canvas=[w, h], url="https://example.invalid/private", frontToBack=rows
        )
        (folder / "原位.json").write_text(json.dumps(manifest), encoding="utf-8")
        return folder

    def test_swapped_names_and_fully_covered_duplicate(self):
        m = self.masks
        for face, cloth in (("Layer 2", "Layer 3"), ("Layer 3", "Layer 2")):
            with self.subTest(head=face):
                folder = self.export(
                    [(cloth, m["clothes"]), (face, m["head"]), ("副本", m["head"])]
                )
                q = review(self.source, folder)
                self.assertEqual(q["action"], "split")
                self.assertEqual([c["name"] for c in q["candidates"]], [face, cloth])
                self.assertNotIn("example.invalid", json.dumps(q))

    def test_hair_with_visible_fringe(self):
        q = review(self.source, self.export([("独立发区", self.masks["hair"])]))
        self.assertEqual(q["candidates"][0]["label"], "额发与其余头发")

    def test_use_untrimmed_file_for_new_pass(self):
        folder = self.export([("脸", self.masks["face"])])
        q = review(self.source, folder, self.cache)
        self.assertEqual(q["action"], "new_extract")
        self.assertEqual(q["candidates"][0]["rect"], [0, 0, 240, 280])

    def test_recover_crop_offset_and_stop_after_eye_separation(self):
        box = (39, 42, 158, 168)
        iris = self.masks["iris"]
        folder = self.export([("轮廓", self.lash), ("待拆", iris | self.white)], box)
        q = review(self.source, folder, self.cache.parent)
        self.assertEqual(q["origin"], list(box[:2]))
        self.assertEqual(q["candidates"][0]["name"], "待拆")
        folder = self.export([("A", self.lash), ("B", iris), ("C", self.white)], box)
        q = review(self.source, folder)
        self.assertEqual(q["action"], "done")
        self.assertEqual(
            [row["label"] for row in q["layers"][:3]], ["睫线", "虹膜", "眼白"]
        )

    def test_ambiguity_and_missing_cache_do_not_guess(self):
        left = np.arange(240) < 120
        head = self.masks["head"]
        folder = self.export([("左", head & left), ("右", head & ~left)])
        self.assertEqual(review(self.source, folder)["action"], "review")
        missing = self.root / "missing.npz"
        self.assertEqual(review(self.source, folder, missing)["action"], "review")
        self.assertFalse(missing.exists())


if __name__ == "__main__":
    unittest.main()
