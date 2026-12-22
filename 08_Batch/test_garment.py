"""Run with python3 -m unittest -v test_garment. Never starts a segmentation job."""

from hashlib import sha256
from pathlib import Path
import unittest

import numpy as np
from PIL import Image

from batch import base_image
from garment import refine_garment
from rigging import compose, layers_for
from segment import load_cache


TRIAL = Path(__file__).resolve().parent / "Workshop" / "复现实验_01"


class GarmentTest(unittest.TestCase):
    def test_no_detectable_boundaries(self):
        flat = Image.new("RGBA", (100, 120), (86, 73, 81, 127))
        rig = {"face": (0, 0, 50, 60)}
        parts = [
            dict(
                name=name,
                kind="clothes",
                group="base",
                visible=True,
                x=0,
                y=0,
                image=flat,
            )
            for name in ("衣身", "衣领", "胸前蝴蝶结", "画面左 · 衣袖")
        ]
        output = refine_garment(parts, rig)
        self.assertEqual(output, parts)
        self.assertIsNot(output, parts)

    @unittest.skipUnless((TRIAL / "Inbox").is_dir(), "Local cached generation trial")
    def test_cached_trial_keeps_every_pixel(self):
        image = next((TRIAL / "Inbox").glob("[!._]*.png"))
        source, rgb, alpha, layers = base_image(image)
        key = sha256(str(rgb.size).encode() + rgb.tobytes()).hexdigest()
        masks = load_cache(rgb, TRIAL / "Output" / ".masks" / f"{key}.npz")
        self.assertIsNotNone(masks)
        texture = rgb if alpha.min() == 255 else source.convert("RGB")
        parts, rig = layers_for(texture, alpha, masks, layers)
        result = refine_garment(parts, rig)
        self.assertEqual(compose(source.size, result).tobytes(), source.tobytes())
        for binding in ("painted", "restored"):
            self.assertEqual(refine_garment(parts, dict(rig, binding=binding)), parts)

        names = [p["name"] for p in result if p["kind"] == "clothes"]
        for motif in (
            "结翼",
            "中央垂片",
            "袖褶",
            "袖身",
            "菱饰",
            "束腰金纹",
            "菱形宝石",
        ):
            self.assertTrue(any(motif in name for name in names), motif)
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(
            [id(p) for p in parts if p["kind"] != "clothes"],
            [id(p) for p in result if p["kind"] != "clothes"],
        )
        for piece in parts:
            if piece["kind"] != "clothes":
                continue
            pieces = refine_garment([piece], rig)
            # A normal composite could conceal two overlapping opaque cutouts.
            support = np.zeros(source.size[::-1], np.uint16)
            for child in pieces:
                x, y = child["x"], child["y"]
                pixels = np.asarray(child["image"])
                h, w = pixels.shape[:2]
                support[y : y + h, x : x + w] += pixels[:, :, 3] > 0
            self.assertLessEqual(support.max(), 1)
            self.assertEqual(
                compose(source.size, [piece]).tobytes(),
                compose(source.size, pieces).tobytes(),
            )


if __name__ == "__main__":
    unittest.main()
