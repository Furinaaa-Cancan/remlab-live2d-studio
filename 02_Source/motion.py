"""Build the base textures and local deformation maps on a 960 × 1200 canvas."""

import json
import math
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter1d

cv2.setNumThreads(1)
ASSETS = Path(__file__).resolve().parent.parent / "03_Assets"
src = ASSETS / "Layers"
meta = json.loads((src / "图层与坐标.json").read_text(encoding="utf-8"))["layers"]

# Horizontal offset of the resting fringe in normalized head-turn units.
FRINGE_REST = -0.02309401872384341


def ramp(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def bump(x, a, b):
    return np.exp(-(((x - a) / b) ** 2))


def make_texture(image, x, y, step=9, sc=1):
    buf = np.asarray(image).astype(np.float32)
    buf[:, :, 3] /= 255
    buf[:, :, :3] *= buf[:, :, 3:4]
    buf = np.pad(buf, ((2, 2), (2, 2), (0, 0)), mode="constant")
    h, w = buf.shape[:2]
    u, v = np.meshgrid(
        np.linspace(0, w - 1, 1 + math.ceil((w - 1) / (step * sc))),
        np.linspace(0, h - 1, 1 + math.ceil((h - 1) / (step * sc))),
    )
    sx = x + (u - 1.5) / sc
    sy = y + (v - 1.5) / sc
    return (buf, np.stack((sx, sy, u, v), axis=-1))


class Assets:
    def __init__(self, back):
        self.parts = {}
        for layer in meta:
            # The drawing includes the two inner curls (101–102) and the
            # original nape (103). Use the continuous repainted base in motion.
            if layer["num"] > 100:
                continue
            self.parts[layer["num"]] = (
                Image.open(src / layer["file"]).convert("RGBA"),
                layer["x"],
                layer["y"],
            )
        self.parts[103] = (
            Image.open(ASSETS / "Rig" / back["file"]).convert("RGBA"),
            back["x"],
            back["y"],
        )
        self.tex = {}

        def merged(ids, reduce=None):
            im = Image.new("RGBA", (960, 1200))
            for j in sorted(ids, reverse=True):
                a, x, y = self.parts[j]
                if j in (30, 32) and reduce:
                    px = np.array(a)

                    # Root ribbons are painted into the nape locks too.
                    left = j == 30
                    yy, xx = np.indices(px.shape[:2])
                    edge = (
                        xx + x < 312 - (yy + y - 360) * 0.158
                        if left
                        else xx + x > 648 + (yy + y - 360) * 0.158
                    )
                    take = edge
                    if reduce == "red":
                        px[~take, 3] = 0
                    else:
                        px[take, 3] = 0
                    a = Image.fromarray(px)
                im.alpha_composite(a, (x, y))
            bb = im.getbbox()
            return (im.crop(bb), bb[0], bb[1])

        def add(name, ids, step=9, reduce=None):
            im, x, y = merged(ids, reduce)
            self.tex[name] = make_texture(im, x, y, step)
            return im, x, y

        add("lace", range(1, 12), 7)
        add("ribbon", [12, 13, 30, 32, 34, 35], 9, "red")
        bangs, hx, hy = add("bob", range(14, 26), 6)
        add("long", [26, 27, 28, 29], 8)
        add("nape", range(30, 34), 7, "hair")
        suit, bx, by = merged([n for n in range(69, 101) if n != 70])
        # Sample skin on both sides of the old static V contact. Carry the new
        # neck through that occlusion so the old line cannot remain on the torso.
        b = np.array(suit).copy()
        for x in range(443, 532):
            yc = int(563 - 0.36 * abs(x - 486))
            for y in range(yc - 5, yc + 5):
                a = (y - yc + 5) / 10
                b[y - by, x - bx] = np.rint(
                    (1 - a) * b[yc - 5 - by, x - bx].astype(float)
                    + a * b[yc + 5 - by, x - bx]
                )
        self.tex["body"] = make_texture(b, bx, by, 7)
        add("pendant", [70], 5)
        for s in (-1, 1):
            add(("ear", s), [67 if s < 0 else 68], 4)
            add(("brow", s), [54 if s < 0 else 55], 4)
        face, fx, fy = merged([65, 66])
        skin = np.array(face)
        # Use the ink line itself as the edge, excluding a sliver of the old neck matte.
        border = []
        for x in range(432, 539):
            col = skin[521 - fy :, x - fx, :]
            score = (235 - col[:, 1].astype(float)) * (col[:, 3].astype(float) / 255)
            i = score.argmax()
            w = np.maximum(0, score - 70)
            border.append((np.arange(len(w)) @ w) / max(0.1, w.sum()) + 521)
        border = gaussian_filter1d(border, 0.84)
        for i, x in enumerate(range(432, 539)):
            for y in range(529, fy + face.height):
                if y < border[i] + 0.28:
                    continue
                v = min(1, max(0, 1.57 + border[i] - y))
                skin[y - fy, x - fx, :3] = skin[round(border[i]) - fy, x - fx, :3]
                skin[y - fy, x - fx, 3] = min(skin[y - fy, x - fx, 3], round(255 * v))
        face = Image.fromarray(skin)
        self.tex["skin"] = make_texture(face, fx, fy, 5)
        add("blush", [63, 64], 6)
        add("nose", [56], 2)
        add("smile", [57], 3)
        # The fringe casts a moving narrow edge onto the forehead.
        alpha = np.zeros((1200, 960), np.uint8)
        alpha[hy : hy + bangs.height, hx : hx + bangs.width] = np.array(bangs)[:, :, 3]
        a = cv2.GaussianBlur(alpha, (0, 0), 3.6)
        yy, xx = np.indices((1200, 960))
        vis = (
            a
            * 0.15
            * ramp(yy, 290, 340)
            * (1 - ramp(yy, 449, 499))
            * ramp(xx, 303, 394)
            * (1 - ramp(xx, 578, 664))
        ).astype(np.uint8)
        sh = np.zeros((230, 390, 4), np.uint8)
        sh[:, :, :3] = [152, 67, 46]
        sh[:, :, 3] = vis[280:510, 285:675]
        self.tex["fhshade"] = make_texture(sh, 285, 280, 7)

    def open_eye(self, side):
        """Open resting eye. The web renderer handles live expressions and blinking."""
        i = 0 if side < 0 else 1
        x, y = (329 if i == 0 else 509), 372
        eye = Image.new("RGBA", (128, 84))
        for n in (
            52 + i,
            49 + 2 * i,
            48 + 2 * i,
            45 + 2 * i,
            44 + 2 * i,
            42 + i,
            40 + i,
        ):
            layer, u, v = self.parts[n]
            eye.alpha_composite(layer, (u - x, v - y))
        return x, y, np.asarray(eye)


class Motion:
    def to_head(self, x, y):
        return 483 + self.dx + x, 355 + self.dy + y

    def hair(self, x, y, kind):
        xx = x - 483
        yy = y - 355
        v = self.v
        if kind == "back":
            z = -11 - 24 * (xx / 152) ** 2 + 29 * ramp(y, 414, 526)
            X = xx * (0.8 + 0.2 * self.ct) + self.st * z
            Y = (
                yy * (0.6 + 0.4 * self.cp)
                - self.sp * (z + 28)
                + ramp(y, 390, 535) * (11 + 6 * v)
            )
        elif kind == "nape":
            z = -7 + 12 * ramp(y, 368, 521)
            X = xx * (0.8 + 0.2 * self.ct) + self.st * z
            Y = yy * (0.66 + 0.34 * self.cp) - self.sp * z + 4 * v
        else:
            # A continuous depth surface from the crown to the hair framing the face.
            depth = ramp(y, 104, 318)
            fringe = (1 - ramp(abs(xx), 54, 195)) * ramp(y, 200, 344)
            z = (
                32
                + 115 * depth
                - 116 * (xx / 215) ** 2 * depth
                + 13 * fringe
                - 41 * ramp(y, 400, 522)
            )
            z = np.maximum(-4, z)
            X = (
                xx * (1 - (1 - self.ct) * (0.33 + 0.67 * fringe))
                + self.st * z
                + 0.35 * yy * self.st * self.sp
            )
            X += fringe * 5.2 * (FRINGE_REST - self.u)
            Y = yy * (0.6 + 0.4 * self.cp) - self.sp * z + 0.4 * xx * self.st * self.sp
            Y += v * 9 * (1 - depth)
        return self.to_head(X, Y)

    def body(self, x, y):
        g = ramp(y, 526, 1060)
        X = x - 481
        shift = 3.0 * self.u * bump(x, 479, 144) * (1 - g)
        Y = y.copy()
        Y += X * 0.008 * self.u * (1 - g)
        shift += X * (-0.008 * self.u**2)
        socket = (1 - ramp(y, 508, 561)) * bump(x, 484, 110)
        # The top of the neck attaches under the skull, the collar remains at the sternum.
        Y -= 77 * socket
        shift += socket * (self.u * 39.5)
        return x + shift, Y
