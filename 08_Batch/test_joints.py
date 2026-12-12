"""Offline tests using the new illustration and its validated segmentation cache."""

from hashlib import sha256
from pathlib import Path
import unittest

import numpy as np

from batch import base_image
from garment import refine_garment
from hair_parts import refine_hair
from joints import repair_joints, _skin
from rigging import compose, layers_for
from segment import load_cache


TRIAL = Path(__file__).resolve().parent / "Workshop" / "复现实验_01"


def _gap(foreground, adjacent, shift, tolerance):
    """Translate a real cutout and count openings along the contacting edges."""
    direction = 1 if shift > 0 else -1
    edge = foreground & ~np.roll(foreground, direction, axis=0)
    edge &= np.logical_or.reduce(
        [np.roll(adjacent, direction * i, axis=0) for i in range(1, tolerance + 1)]
    )
    swept = np.logical_or.reduce(
        [np.roll(edge, direction * i, axis=0) for i in range(abs(shift))]
    )
    return swept & foreground & ~np.roll(foreground, shift, axis=0)


@unittest.skipUnless((TRIAL / "Inbox").is_dir(), "Local cached illustration trial")
class JointTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        image = next((TRIAL / "Inbox").glob("[!._]*.png"))
        source, rgb, alpha, layers = base_image(image)
        key = sha256(str(rgb.size).encode() + rgb.tobytes()).hexdigest()
        masks = load_cache(rgb, TRIAL / "Output" / ".masks" / f"{key}.npz")
        if masks is None:
            raise RuntimeError("This trial requires a validated mask cache")
        texture = rgb if alpha.min() == 255 else source.convert("RGB")
        parts, rig = layers_for(texture, alpha, masks, layers)
        cls.parts = refine_hair(refine_garment(parts, rig), rig)
        cls.result = repair_joints(cls.parts, rig)
        ids = {id(p) for p in cls.parts}
        cls.added = [p for p in cls.result if id(p) not in ids]
        cls.rig = rig
        cls.source = source

    def test_neutral_and_support(self):
        size = self.source.size
        self.assertEqual(compose(size, self.result).tobytes(), self.source.tobytes())
        self.assertEqual(len(self.added), 3)
        ids = {id(p) for p in self.added}
        self.assertEqual(
            [id(p) for p in self.result if id(p) not in ids], list(map(id, self.parts))
        )
        self.assertEqual(repair_joints(self.result, self.rig), self.result)
        opaque = np.zeros(size[::-1], bool)
        for part in self.result:
            x, y = part["x"], part["y"]
            alpha = np.asarray(part["image"])[:, :, 3]
            h, w = alpha.shape
            area = opaque[y : y + h, x : x + w]
            if id(part) in ids:
                self.assertTrue(area[alpha > 0].all())
            elif (
                part["visible"]
                and part["kind"] != "bg"
                and not part["name"].endswith("补片")
            ):
                area |= alpha == 255
        for part, key in zip(self.added, ("neck", "shoulderLeft", "shoulderRight")):
            self.assertEqual(part["group"], "base")
            self.assertEqual(
                np.count_nonzero(np.asarray(part["image"])[:, :, 3]),
                self.rig["repairs"][key],
            )

    def test_exposed_seams(self):
        size = self.source.size

        def solid(items):
            return np.asarray(compose(size, items))[:, :, 3] == 255

        face = solid([p for p in self.parts if p["kind"] == "face"])
        neck = solid([p for p in self.parts if p["kind"] == "neck"])
        sleeves = solid(
            [
                p
                for p in self.parts
                if p["kind"] == "clothes"
                and ("袖" in p["name"] or "肩部红饰" in p["name"])
            ]
        )
        scale = min(self.rig["face"][2:])
        _, skin = _skin(self.parts, (0, 0, *size), scale**2)
        reach = round(scale * 0.08)
        for gap, patches in (
            (_gap(face, neck, -round(0.11 * scale), 1), self.added[:1]),
            (_gap(sleeves, skin, reach, 5), self.added[1:]),
            (_gap(skin, sleeves, -reach, 5), self.added[1:]),
        ):
            self.assertGreater(gap.sum(), scale)
            self.assertTrue(solid(patches)[gap].all())

    def test_no_contacts(self):
        parts = [p for p in self.parts if p["kind"] not in ("skin", "neck", "body")]
        self.assertEqual(repair_joints(parts, self.rig), parts)
        self.assertEqual(
            repair_joints(self.parts, dict(self.rig, binding="painted")), self.parts
        )
