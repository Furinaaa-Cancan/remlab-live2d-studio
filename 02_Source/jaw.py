"""Fit the painted jawline in material coordinates. Units are pixels in the 960px working canvas."""

import numpy as np
from scipy.interpolate import PchipInterpolator, RegularGridInterpolator
from scipy.ndimage import gaussian_filter1d

TIP = 486.0
# Material-space profiles indexed by cheek (-1 exposed, 1 receding) and pitch.
# Neutral uses the original ink without any deformation.
# Height, rounding radius, slope, quadratic and outer-cheek rise.
PROFILES = {
    (0, 1): (534.5, 11, 0.224, 2.2, 4.3),
    (-1, 1): (535, 11, 0.185, 2.3, 4.7),
    (1, 1): (535, 8, 0.285, 3.4, 4.8),
    (-1, 0): (563, 10, 0.307, 1.4, 3.0),
    (1, 0): (563, 10, 0.545, 2.9, 4.0),
    (0, -1): (578.4, 13, 0.435, 2.4, 4.5),
    (-1, -1): (578, 12, 0.355, 2.0, 4.5),
    (1, -1): (578, 11, 0.52, 3.3, 5.0),
}


def ease(x, lo, hi):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def boundary(texture):
    # Bottom alpha crossing at sub-pixel resolution, excluding the transparent pad.
    buf, vec = texture
    a = buf[:, :, 3]
    yy = np.where(a >= 0.5, np.arange(len(a))[:, None], 0).max(0)
    xx = np.arange(a.shape[1])
    t = (a[yy, xx] - 0.5) / np.maximum(1e-4, a[yy, xx] - a[yy + 1, xx])
    sx = vec[0, 0, 0] + xx
    sy = vec[0, 0, 1] + yy + np.clip(t, 0, 1)
    return PchipInterpolator(sx, gaussian_filter1d(sy, 1.1))


def projected(vec, grid, x, y):
    return RegularGridInterpolator(
        (vec[:, 0, 1], vec[0, :, 0]), grid.transpose(1, 2, 0, 3)
    )(np.stack([y, x], -1)).transpose(1, 0, 2)


def sculpt(skin, tex, poses):
    _, vec = tex
    border = boundary(tex)
    x = vec[0, :, 0]
    y = vec[:, 0, 1]
    edge = projected(vec, skin, x, border(x).clip(y.min(), y.max()))
    falloff = ease(y[:, None], 417, 508)
    r = abs(x - TIP)
    t = r / 80
    spread = ease(r, 52, 90)
    for k, pose in enumerate(poses):
        u, v = pose.u, pose.v
        if not (u or v):
            continue
        # Round the central V with a common tangent. Use different curvature
        # on the two sides, joining the painted cheek above the jaw angle.
        side = np.where(x < TIP, -u, u)
        lift = max(0, v)
        # A lifted cheek joins the unmodified upper face farther from the tip.
        active = 1 - ease(r, 76 + 15 * lift, 110 + 14 * lift)
        target = np.empty_like(x)
        for s in np.unique(side):
            height, radius, slope, q, outer = PROFILES[int(s), int(v)]
            rise = slope * (np.hypot(r, radius) - radius) + q * t**2 + outer * t**5
            target[side == s] = height - rise[side == s]
        delta = (target - edge[k, :, 1]) * active
        delta = (1 - spread) * gaussian_filter1d(
            delta, 0.64
        ) + spread * gaussian_filter1d(delta, 2.40)
        skin[k, :, :, 1] += delta * falloff
        shift = {-1: -4.2, 0: -2.8, 1: -3.5}[v]
        skin[k, :, :, 0] += shift * u * np.exp(-((r / 62) ** 2)) * falloff
    return border


def material(tex, ncols, nrows):
    # Procedural premultiplied strip for the triangle rasterizer and WebGL.
    b = tex.astype("float32")
    h, w = b.shape[:2]
    b[:, :, :3] *= b[:, :, 3:]
    uv = np.stack(
        np.meshgrid(np.linspace(0, w - 1, ncols), np.linspace(0, h - 1, nrows)), -1
    )
    return b, np.concatenate((uv, uv), -1)


def lighting(tex, skin, border, poses):
    """Keep both the warm reflected light and the contact shadow on the neck."""
    _, vec = tex
    material_x = np.linspace(TIP - 112, TIP + 112, 97)
    curves = projected(vec, skin, material_x, border(material_x))
    underside = []
    neck = []
    for pose, curve in zip(poses, curves):
        u, v = pose.u, pose.v
        x0, y0 = curve.T
        lower = PchipInterpolator(x0, gaussian_filter1d(y0, 1))
        lift = max(0, v)
        # At positive pitch, expose only a soft reflected tone beneath the
        # original ink. A second opaque silhouette would read as a second chin.
        offset = u * (4 + lift)
        x = np.linspace(444, 529, 87) + offset
        edge = lower(x)
        strip_y = np.linspace(edge - 6, edge - 1 + 9 * lift, 8)
        underside.append(np.stack((np.broadcast_to(x, strip_y.shape), strip_y), -1))
        xn = np.linspace(444, 529, 37) + offset
        contour = gaussian_filter1d(lower(xn), 2.1)
        depth = 19 + 6 * lift - 4 * max(0, -v)
        shade_y = np.linspace(contour - 5, gaussian_filter1d(contour, 4) + depth, 12)
        neck.append(np.stack((np.broadcast_to(xn, shade_y.shape), shade_y), -1))
    t, z = np.meshgrid(np.linspace(-1, 1, 320), np.linspace(0, 1, 72))

    def rgba(light, dark, weight, alpha):
        col = np.array(light) + (np.array(dark) - np.array(light)) * weight[:, :, None]
        return np.dstack((col, alpha))

    margin = 1 - ease(abs(t), 0.72, 1)
    surface = rgba(
        [249, 196, 174],
        [235, 161, 140],
        z,
        0.38 * ease(z, 0, 0.28) * (1 - ease(z, 0.36, 1)) * margin,
    )
    contact = rgba(
        [177, 84, 65],
        [136, 56, 52],
        1 - z,
        0.26 * (1 - ease(z, 0.14, 1)) * ease(z, 0, 0.14) * margin,
    )
    return (material(surface, 87, 8), np.asarray(underside)), (
        material(contact, 37, 12),
        np.asarray(neck),
    )
