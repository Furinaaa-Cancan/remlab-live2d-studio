"""Eye algorithm tests using only synthetic in-memory, disjoint samples."""

import unittest

import numpy as np
from PIL import Image

from eye_parts import refine_eyes
from rigging import compose


def samples():
    # A blue elliptical iris with a small enclosed reflection. Two pale
    # regions beneath an arched dark stroke share the same source layer.
    y, x = np.ogrid[:48, :96]
    r = ((x - 48) / 18) ** 2 + ((y - 26) / 17) ** 2
    center = 7 + 18 * ((x - 48) / 48) ** 2
    line = abs(y - center) < 3
    visible = ((x - 48) / 47) ** 2 + ((y - 24) / 22) ** 2 < 1
    iris = (r < 1) & ~line
    pupil = (r < 0.12) & iris
    colors = np.zeros((48, 96, 4), np.uint8)
    colors[visible] = (245, 215, 190, 255)
    colors[visible & (y > center) & (y < 36)] = (243, 245, 247, 210)
    colors[line] = (72, 40, 31, 255)
    colors[line & (y < center)] = (48, 27, 20, 255)
    colors[iris] = (40, 78, 165, 255)
    colors[pupil] = (31, 41, 51, 255)
    colors[(x - 42) ** 2 + (y - 21) ** 2 <= 8] = (248, 249, 250, 255)
    areas = [
        ("瞳孔", pupil),
        ("虹膜", iris & ~pupil),
        ("睫线", line),
        ("眼部", visible & ~iris & ~line),
    ]
    parts = []
    for name, area in areas:
        pixels = colors.copy()
        pixels[~area] = 0
        parts.append(
            dict(
                name=name,
                image=Image.fromarray(pixels),
                x=4,
                y=6,
                kind="eye",
                group="eye0",
                visible=True,
            )
        )
    lid = Image.new("RGBA", (80, 3), (60, 30, 30, 255))
    parts.append(
        dict(
            name="闭眼", image=lid, x=12, y=28, kind="eye", group="lid0", visible=False
        )
    )
    return parts, {"eyes": [[4, 6, 96, 48]]}


class EyeTest(unittest.TestCase):
    def test_registered_samples_and_hidden_lid(self):
        parts, rig = samples()
        before = compose((110, 60), parts)
        refined = refine_eyes(parts, rig)
        self.assertEqual(compose((110, 60), refined), before)
        self.assertEqual(compose((110, 60), parts), before)
        self.assertEqual(len(refined), len(parts) + 2)
        self.assertEqual({p["group"] for p in refined if p["visible"]}, {"eye0"})
        self.assertEqual(sum("高光" in p["name"] for p in refined), 1)
        self.assertEqual(sum("眼白" in p["name"] for p in refined), 1)
        lid = refined[-1]
        self.assertFalse(lid["visible"])
        self.assertEqual(lid["group"], "lid0")
        self.assertGreater(lid["image"].height, parts[-1]["image"].height)
        self.assertEqual(refine_eyes(refined, rig), refined)

    def test_rejects_ambiguous_or_overlapping_layers(self):
        parts, rig = samples()
        for source in (parts[2:], [*parts[:1], *parts], [*parts[:2], parts[-1]]):
            with self.subTest(names=[p["name"] for p in source]):
                self.assertEqual(refine_eyes(source, rig), source)

    def test_preserves_custom_closed_pose(self):
        parts, rig = samples()
        parts[-1]["image"].putpixel((0, 0), (84, 52, 42, 255))
        self.assertIs(refine_eyes(parts, rig)[-1], parts[-1])


if __name__ == "__main__":
    unittest.main()
