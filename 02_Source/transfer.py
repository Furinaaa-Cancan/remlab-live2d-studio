"""Project layered Sandrone textures onto the nine registered views."""

import json

import cv2
import numpy as np
from scipy.ndimage import gaussian_filter
from scipy.interpolate import RegularGridInterpolator, PchipInterpolator

import headband
import jaw
import motion as m
from motion import ramp
from wind import collar_weight


class Registration:
    def __init__(self):
        folder = m.ASSETS / "Rig"
        self.reg = json.loads(
            (folder / "registration.json").read_text(encoding="utf-8")
        )
        self.keys = np.array(self.reg["poses"])
        if not np.array_equal(
            self.keys, [[x, y] for y in [30, 0, -30] for x in [-30, 0, 30]]
        ):
            raise ValueError("Unexpected pose order")
        # Offsets are already scaled for this face. Local polynomial coefficients
        # encode the eight feature motions in the coordinate systems of their boxes.
        with np.load(folder / "face.npz") as data:
            self.field = RegularGridInterpolator(
                (data["y"], data["x"]),
                data["offset"],
                bounds_error=False,
                fill_value=None,
            )
            self.fit = {name: data[name] for name in self.reg["parts"]}
        reg = np.array(self.reg["y"])
        self.register = PchipInterpolator(reg[:, 0], reg[:, 1:])

    def basis(self, x, y, name):
        a = [np.ones_like(x)]
        if name != "NoseCore":
            a.extend([x, y])
        if name.startswith("Ear"):
            a.extend([x * y, x * x, y * y])
        return np.stack(a, -1)

    def displacement(self, x, y, name):
        if name == "Head_face":
            ry, rxscale = self.register(y).transpose(2, 0, 1)
            rx = (x - self.reg["center"]) * rxscale
            d = self.field(np.stack((ry, rx), -1)).transpose(2, 0, 1, 3)
            # Stabilize the temples where this drawing tapers earlier than the source.
            u, v = (self.keys.T / 30)[:, :, None, None]
            jaw = ramp(y, 435, 553)
            d[..., 0] = d[..., 0] * (0.51 + 0.145 * jaw) + u * (6.2 + 6.2 * jaw)
            d[..., 1] = d[..., 1] * (0.68 + 0.115 * jaw) - v * (4.4 * ramp(y, 223, 404))
            # Avoid stretching the opaque edge paint unevenly between near and far cheeks.
            return d
        cx, cy, w, h = self.reg["parts"][name]
        a = self.basis((x - cx) / w, (y - cy) / h, name)
        return np.einsum("xyk,knd->nxyd", a, self.fit[name])

    def mesh(self, vec, name):
        xy = vec[:, :, :2]
        return xy + self.displacement(*np.moveaxis(xy, -1, 0), name)


class Pose(m.Motion):
    def __init__(self, u, v):
        self.u, self.v = float(u), float(v)
        self.dx = 3 * u
        self.dy = -2 * v
        self.st, self.ct = np.sin(0.313 * u), np.cos(0.313 * u)
        self.sp, self.cp = np.sin(0.176 * v), np.cos(0.176 * v)

    def hair(self, x, y, kind):
        if kind == "lace":
            return headband.arc(self, x, y)
        xx, yy = super().hair(x, y, kind)
        if kind == "back":
            # As the face turns, the far temple moves behind the bob. Keep
            # the reverse face tucked under it without widening the nape.
            side = (x - 481) * self.u
            edge = ramp(side, 50, 147)
            band = ramp(y, 257, 337) * (1 - ramp(y, 461, 513))
            xx += self.u * edge * band * 30
        if kind == "bob":
            ax, ay = headband.arc(self, x, y)
            follow = headband.link_to_hair(x, y)
            xx += follow * (ax - xx)
            yy += follow * (ay - yy)
        return xx, yy

    def body(self, x, y):
        X, Y = super().body(x, y)
        X -= 32 * self.u * (1 - ramp(y, 508, 561)) * m.bump(x, 484, 110)
        return X, Y

    def outfit(self, x, y):
        X, Y = self.body(x, y)
        w = collar_weight(x, y)
        return x + w * (X - x), y + w * (Y - y)

    def hanging(self, x, y, k):
        rest = 420 if k == "ribbon" else 455
        rx, ry = self.hair(
            x, np.full_like(y, rest), "lace" if k == "ribbon" else "nape"
        )
        bx, by = self.body(x, y)
        w = 1 - ramp(y, 430, 845)
        return bx + w * (rx - bx), by + w * (ry - rest - by + y)


def ear_attachment(tex, s):
    # The cropped ears include the former cheek's diagonal ink and black registration marks.
    # Extend interior UVs under the new cheek instead of exposing that old seam on a turn.
    buf, vec = tex
    src = buf[:, ::(-s)].copy()
    yy, xx = np.indices(src.shape[:2], dtype=np.float32)
    line = 14.7 + 0.412 * yy
    uv = np.minimum(xx, line)
    uv -= np.minimum(4, np.maximum(0, xx - line) * 0.25)
    ear = cv2.remap(src, uv, yy, cv2.INTER_LINEAR)
    ear *= (1 - ramp(xx - line, 7, 16))[:, :, None]
    ear *= ramp(yy, 4, 10)[:, :, None] * (1 - ramp(yy, 89, 94))[:, :, None]
    return ear[:, ::(-s)].copy(), vec


class Rig:
    def __init__(self):
        self.reg = reg = Registration()
        self.poses = [Pose(*q / 30) for q in reg.keys]
        self.art = a = m.Assets(reg.reg["back"])
        t = a.tex
        self.layers = []

        def add(name, scope, tex, fn):
            buf, vec = tex
            if isinstance(fn, str):
                grid = reg.mesh(vec, fn)
            elif callable(fn):
                grid = np.array(
                    [
                        np.stack(fn(p, vec[:, :, 0], vec[:, :, 1]), -1)
                        for p in self.poses
                    ]
                )
            else:
                grid = fn
            assert grid.shape == (9, *vec.shape[:2], 2) and np.isfinite(grid).all()
            # The four corner adjustments replace no axial key and vanish continuously on either axis.
            for tag, offset in reg.reg.get("cornerOffsets", {}).get(name, {}).items():
                grid[{"左上": 0, "右上": 2, "左下": 6, "右下": 8}[tag]] += np.array(
                    offset
                )
            self.layers.append((name, scope, tex, grid.astype("<f4")))

        add("缎带", "hair", t["ribbon"], lambda p, x, y: p.hanging(x, y, "ribbon"))
        # The internal curls (101/102) have cut outlines across the exposed
        # neck. Use the continuous underlayer and keep the inked nape above.
        add(
            "后发",
            "hair",
            m.make_texture(*a.parts[103], 7),
            lambda p, x, y: p.hair(x, y, "back"),
        )
        add("后颈短发", "hair", t["nape"], lambda p, x, y: p.hair(x, y, "nape"))
        add("上身", "outfit", t["body"], Pose.outfit)
        add("胸针", "outfit", t["pendant"], lambda p, x, y: (x, y))
        add("长发", "hair", t["long"], lambda p, x, y: p.hanging(x, y, "long"))
        for s, n in [(-1, "R"), (1, "L")]:
            add("耳" + n, "face", ear_attachment(t["ear", s], s), "Ear" + n + "_Base")
        _, vec = t["skin"]
        skin = reg.mesh(vec, "Head_face")
        alpha = t["skin"][0][:, :, 3]
        mask = (alpha > 0.42).astype(np.uint8)
        sdf = cv2.distanceTransform(mask, cv2.DIST_L2, 5) - cv2.distanceTransform(
            1 - mask, cv2.DIST_L2, 5
        )
        sdf = gaussian_filter(sdf, 3)
        sy, sx = np.gradient(sdf)
        uv = vec[:, :, 2:].astype(np.float32)

        def fetch(a):
            return cv2.remap(a.astype("float32"), uv, None, cv2.INTER_LINEAR)

        distance = fetch(sdf)
        normal = np.stack((fetch(sx), fetch(sy)), -1)
        # Locate the boundary for nearby texture samples, then extend its movement in the normal direction.
        foot = vec[:, :, :2] - normal * (10 * np.tanh(distance / 10))[:, :, None]
        edge = reg.displacement(foot[:, :, 0], foot[:, :, 1], "Head_face")
        weight = (1 - ramp(abs(distance), 1, 41))[:, :, None] * 0.75
        skin += weight * (edge - (skin - vec[:, :, :2]))
        skin = vec[:, :, :2] + gaussian_filter(skin - vec[:, :, :2], (0, 0.77, 0.77, 0))
        border = jaw.sculpt(skin, t["skin"], self.poses)
        plane, shadow = jaw.lighting(t["skin"], skin, border, self.poses)
        add("下颌投影", "face", *shadow)
        add("颏下", "face", *plane)
        add("脸部轮廓", "face", t["skin"], skin)
        add("腮红", "face", t["blush"], "Head_face")
        add("鼻尖", "face", t["nose"], "NoseCore")
        for side, n in [(-1, "R"), (1, "L")]:
            add("眉" + n, "face", t["brow", side], "Brow" + n)
            ex, ey, img = a.open_eye(side)
            add("眼" + n, "face", m.make_texture(img, ex, ey, 4), "Eye" + n + "_L01")
        add("微笑", "face", t["smile"], "MouthBase")
        add(
            "额前投影",
            "hair",
            t["fhshade"],
            lambda p, x, y: p.hair(x + 1, y + 4.5, "bob"),
        )
        add("刘海", "hair", t["bob"], lambda p, x, y: p.hair(x, y, "bob"))
        add("头饰", "hair", t["lace"], lambda p, x, y: p.hair(x, y, "lace"))
