"""In-memory fixtures for hair segmentation, independent of the source portrait."""

import unittest

import numpy as np
from PIL import Image

from hair_parts import refine_hair
from rigging import compose


def part(mask, name="额发", kind="bangs", group="base"):
    rgba = np.zeros((*mask.shape, 4), np.uint8)
    rgba[mask] = (205, 158, 128, 245)
    return dict(
        name=name,
        kind=kind,
        group=group,
        visible=True,
        x=7,
        y=9,
        image=Image.fromarray(rgba),
    )


class HairTest(unittest.TestCase):
    def check_split(self, source):
        rig = {"face": [47, 71, 100, 100]}
        original = compose((200, 200), source)
        result = refine_hair(source, rig)
        self.assertEqual(compose((200, 200), result), original)
        self.assertEqual(compose((200, 200), source), original)
        for p in result:
            self.assertEqual(p["image"].getbbox(), (0, 0, *p["image"].size))
        return result

    def test_no_cut_without_evidence(self):
        flat = part(np.ones((80, 72), bool))
        self.assertEqual(self.check_split([flat]), [flat])

    def test_fork_follows_curved_ink(self):
        y, x = np.mgrid[:120, :90]
        line = 32 + np.rint(10 * np.sin(y / 21))
        lock = part((y < 52) | (abs(x - line) > 7))
        rgba = np.array(lock["image"])
        rgba[(y < 52) & (abs(x - line) <= 4), :3] = 46
        lock["image"] = Image.fromarray(rgba)
        main, branch = self.check_split([lock])
        self.assertEqual(main["group"], "base")
        self.assertEqual(branch["kind"], "bangs")
        pixels = np.asarray(branch["image"])[:, :, 3] > 0
        row_widths = pixels.sum(axis=1)
        self.assertGreater(int(row_widths.max() - row_widths.min()), 8)

    def test_ribbon_keeps_original_motion(self):
        y, x = np.mgrid[:100, :30]
        source = part((y < 35) | (y > 55), "垂带", "ribbon", "ribbon")
        result = self.check_split([source])
        self.assertEqual([p["group"] for p in result], ["ribbon", "ribbon"])

    def test_scallops_and_bows(self):
        y, x = np.mgrid[:165, :180]
        rgba = np.zeros((*x.shape, 4), np.uint8)
        arc = np.zeros_like(x, bool)
        for cx, cy in [(35, 69), (90, 46), (145, 69)]:
            arc |= (x - cx) ** 2 + (y - cy) ** 2 <= 35**2
        rgba[arc] = (232, 231, 230, 255)
        rgba[arc & (y >= 44) & (y < 50)] = (235, 170, 65, 255)
        for cx in (15, 165):
            rgba[(x - cx) ** 2 + (y - 115) ** 2 < 12**2] = (60, 50, 50, 255)
        hat = part(arc, "发饰", "hat")
        hat["image"] = Image.fromarray(rgba)
        result = self.check_split([hat])
        self.assertEqual(sum("金边" in p["name"] for p in result), 1)
        self.assertEqual(sum("发结" in p["name"] for p in result), 2)
        self.assertEqual(sum("花瓣" in p["name"] for p in result), 3)


if __name__ == "__main__":
    unittest.main()
