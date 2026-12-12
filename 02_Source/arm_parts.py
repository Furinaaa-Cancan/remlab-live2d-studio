"""Split the two sleeves from the layered artwork. L/R denote screen sides, as in wind.py."""

import numpy as np
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates
from PIL import Image

# Shoulder, frill, elbow, gold trim, wrist. The wrists extend past the old crop.
ANCHORS = {
    "L": ((302, 679), (276, 813), (272, 950), (133, 1136), (68, 1230)),
    "R": ((661, 679), (686, 813), (688, 950), (827, 1136), (892, 1230)),
}


def _merge(parts, ids, box=(0, 510, 960, 1200)):
    x, y, w, h = box
    layer = Image.new("RGBA", (w - x, h - y))
    for n in sorted(ids, reverse=True):
        im, u, v = parts[n]
        layer.alpha_composite(im, (u - x, v - y))
    return layer


def _mix(a, b, weight):
    return a + (b - a) * weight[..., None]


def _step(x, a=0, b=1):
    k = np.clip((x - a) / (b - a), 0, 1)
    return k * k * (3 - 2 * k)


def _rgba(px, opacity=1):
    px[..., 3] *= opacity
    return Image.fromarray(np.clip(px + 0.5, 0, 255).astype("uint8"))


def _skin(parts):
    # Layer 98 contains the old bodice seam and a few outlines from the
    # original resting arm. Reconstruct a continuous skin tone on both sides
    # before splitting the shoulder and torso, so neither keeps a second rim.
    skin = np.array(_merge(parts, (96, 97, 98)), dtype=np.float32)
    y, x = np.indices(skin.shape[:2], dtype=np.float32)
    y += 510
    q = np.minimum(x, 962 - x)
    patch = (
        _step(q, 299, 318)
        * _step(q, 393, 367)
        * _step(y, 663, 701)
        * _step(y, 803, 773)
    )
    # A soft crease under each arm stays behind the moving edge of the dress.
    fold = np.exp(-(((q - 329 - 0.27 * (y - 722)) / 10) ** 2 + ((y - 743) / 41) ** 2))
    blush = _step(y, 681, 781) * _step(q, 382, 320)
    color = [255, 235, 226] - (fold + 0.46 * blush)[..., None] * [4, 22, 21]
    skin[:, :, :3] = _mix(skin[:, :, :3], color, patch)
    return skin


def _bodice(parts):
    # The old sleeve hid the side seams. Recover a subpixel fabric edge from
    # the painted silhouette and taper it into the original ink at both ends.
    panel, x, y = parts[82]
    raw = np.array(panel, dtype=np.float32)
    rows, cols = np.indices(raw.shape[:2])
    side = np.minimum(cols + x, 962 - cols - x)
    rim = np.min(np.where(raw[:, :, 3] > 127, side, 480), axis=1)
    edge = gaussian_filter(rim.astype(float), 2.0)
    d = (side - edge[:, None] + 0.5) / np.hypot(1, np.gradient(edge))[:, None]
    h = y + rows
    band = _step(h, 740, 752) * _step(h, 870, 856) * _step(d, 4.5, 2.6)
    ink = _mix(np.array([146, 86, 78]), np.array([59, 41, 53]), _step(h, 765, 836))
    lining = _mix(np.array([254, 249, 248]), np.array([68, 53, 65]), _step(h, 820, 841))
    paint = _mix(ink, lining, _step(d, 1.0, 2.45))
    raw[:, :, :3] = _mix(raw[:, :, :3], paint, band)
    raw[:, :, 3] += (255 * _step(d, -0.55, 0.65) - raw[:, :, 3]) * band
    return _rgba(raw), x, y


def _body(art, make_texture, skin):
    # Preserve the centre of the original chest. Its sides overlap the
    # continuous shoulder surface underneath the bodice by 28 pixels.
    y, x = np.indices(skin.shape[:2], dtype=np.float32)
    center = _step(np.minimum(x, 963 - x), 344, 354)
    base = _merge(art.parts, (99, 100))
    base.alpha_composite(_rgba(skin.copy(), center))
    parts = {**art.parts, 82: _bodice(art.parts)}
    base.alpha_composite(_merge(parts, set(range(69, 94)) - {70, 83, 84, 87, 88}))
    x0, y0, x1, y1 = base.getbbox()
    buf, vec = make_texture(base.crop((x0, y0, x1, y1)), x0, y0 + 510, 7)
    # Preserve the neck retouch exactly, including its premultiplied edges.
    src, old = art.tex["body"]
    dx, dy = np.rint(vec[0, 0, :2] - old[0, 0, :2]).astype(int)
    buf[:82, 440 - x0 : 540 - x0] = src[dy : dy + 82, 440 - x0 + dx : 540 - x0 + dx]
    return buf, vec


def _shoulder(skin, make_texture):
    """An unclipped shoulder field. The shader joins its contour with the
    moving upper arm before inking, so there is no rotating cut edge."""
    src = np.pad(skin[:365, 106:858].astype(np.uint8), ((8, 0), (0, 0), (0, 0)))
    y, x = np.indices(src.shape[:2], dtype="float32")
    y += 502
    q = np.minimum(x + 106, 963 - x - 106)
    # The inside from the armpit to the chest remains body-relative.
    edge = np.interp(
        y,
        [620, 646, 664, 679, 701, 735, 757, 773, 792, 812],
        [244, 262, 271, 275, 286, 303, 318, 331, 346, 353],
    )
    # The arm matte has notches where the original bodice covered it.
    # Continue its inner edge below the shirt before taking the distance.
    under = (y > 672) & (y < 796) & (q > edge) & (q < 389)
    a = ((src[:, :, 3] > 127) | under) & (q > edge)
    d = distance_transform_edt(a) - distance_transform_edt(~a)
    d = gaussian_filter(d - 0.5 * np.sign(d), 1.22)
    # Extend uninked skin beneath the antialiased contour. Recover the
    # silhouette only once after smoothing the distance union at runtime.
    fill = (
        (d > 3.5) & (src[:, :, 3] > 245) & (src[:, :, 0] > 225) & (src[:, :, 1] > 177)
    )
    near = distance_transform_edt(~fill, return_distances=False, return_indices=True)
    rgba = src[tuple(near)]
    rgba[:, :, 3] = np.rint(np.clip(128 + d * 4, 32, 240)).astype("uint8")
    return make_texture(rgba, 106, 502, 6)


def _sleeve(raw, x, y):
    # Several tiny gaps under the cuff embroidery on #95 become visible when
    # the wrist flexes. Bridge only runs with opaque cloth on both sides.
    mid = raw[:, 2:-2]
    left, right = raw[:, :-4], raw[:, 4:]
    gaps = (
        (mid[..., 3] < 128)
        & (left[..., 3] > 238)
        & (right[..., 3] > 238)
        & (y[:, 2:-2] > 1090)
        & (y[:, 2:-2] < 1110)
    )
    mid[gaps] = (left[gaps] + right[gaps]) / 2
    # Uncover the black fabric where the waist, white skirt and cord formerly
    # cut into it. Sample parallel to the cloth, keeping the outer ink intact.
    edge = np.interp(
        y,
        (840, 868, 890, 923, 952, 979, 1002, 1025, 1047, 1084, 1115, 1165, 1200),
        (340, 346, 341, 335, 330, 325, 318, 308, 293, 261, 238, 206, 191),
    )
    d = edge - x
    # Sample inside the original contour to avoid copying the red skirt fringe.
    inside = np.minimum(
        edge - 11,
        np.interp(y, (915, 950, 966, 1010, 1040, 1115), (332, 324, 304, 302, 288, 222)),
    )
    cover = _step(x - inside, -4, 1) * _step(y, 918, 950)
    ref = raw[np.arange(len(raw))[:, None], np.rint(inside - 4).astype(int)]
    cloth = _mix(raw, ref, cover)
    cloth[..., :3] *= (1 - 0.48 * _step(d, 2.3, 0))[..., None]
    return _rgba(cloth, _step(d, -0.7, 0.7))


def _split_lining(trim, side):
    """Put the painted wine lining behind the moving arm, keeping the ink
    and the folded black lip on top. Both sleeves here face screen left."""
    # Trace the front lip of #87 / #88, including the small turned corner.
    if side == "L":
        xs = (212, 218, 225, 235, 244, 248, 249, 251, 255, 260, 266)
        ys = (712, 718, 724, 731.2, 736.5, 739.2, 743, 745, 747.6, 749, 749.8)
    else:
        xs = (208, 215, 222, 230, 238, 245, 247, 248, 251, 255, 263)
        ys = (714, 719.5, 726, 731.5, 736.2, 739.5, 740.8, 744, 747.5, 749.4, 750)
    front = trim[90:160, 200:290]
    y, x = np.indices(front.shape[:2], dtype=np.float32)
    d = y + 700 - np.interp(x + 200, xs, ys)

    # The original back rim ends abruptly at the resting skin contour.
    # Continue its arc into the arm's interior so a turn or a gust can
    # reveal more lining without revealing either end of the cutout.
    dx = np.maximum(x + 200 - 255, 0)
    coords = (y - dx * (0.23 + 0.0045 * dx), x - dx)
    back = np.stack(
        [map_coordinates(c, coords, order=1) for c in np.moveaxis(front, -1, 0)], -1
    )
    lining = np.zeros_like(trim)
    lining[90:160, 200:290] = back
    lining[90:160, 200:290, 3] *= _step(d, 5, 2)
    front[..., 3] *= _step(d, -0.8, 0.8)
    return _rgba(lining)


def _elbow(cloth, x, y, side):
    """Keep the painted folds on the moving forearm and one shared elbow radius."""
    shoulder, _, elbow, _, wrist = ANCHORS[side]
    flip = side == "R"
    ex, ey = 959 - elbow[0] if flip else elbow[0], elbow[1]
    dx, dy = x - ex, y - ey
    pixels = np.array(cloth, dtype=np.float32)

    def local(u, v):
        # Positive along the link towards the hand, positive across towards
        # the torso. Both arms are in left-sleeve coordinates at this point.
        length = np.hypot(u, v)
        u, v = u / length, v / length
        return u, v, u * dx + v * dy, v * dx - u * dy

    def sample(u, v, t, q):
        coords = (ey - 610 + v * t - u * q, ex + u * t + v * q)
        return np.stack(
            [
                map_coordinates(pixels[..., c], coords, order=1, mode="nearest")
                for c in range(3)
            ],
            -1,
        )

    def line(surface, d, ink=1):
        surface *= (1 - 0.56 * ink * _step(d, 2.35, 0.7))[..., None]
        return np.dstack((surface, 255 * _step(d, -0.7, 0.7)))

    # The two folds of the original drawing belong to the forearm. Continue
    # the uncreased fabric underneath, meeting the old upper sleeve under its frill.
    u, v, t, q = local((elbow[0] - shoulder[0]) * (-1 if flip else 1), ey - shoulder[1])
    f = _step(t, -18, -74)
    d = 56 + 2.75 * f - np.hypot(q - 3.65 * f, np.maximum(0, t))
    inside = np.clip(q, -50, 51)
    back = sample(u, v, np.minimum(-35 - 0.25 * t, -28), inside)
    upper_rgb = _mix(sample(u, v, t, inside), back, _step(t, -56, -20))
    upper = _rgba(_mix(pixels, line(upper_rgb, d), _step(t, -92, -80)))

    # Measure the original sleeve on cross sections perpendicular to the
    # forearm. Its centre drifts 21 px inward between elbow and embroidery.
    u, v, t, q = local(-abs(wrist[0] - elbow[0]), wrist[1] - ey)
    rows = np.arange(-18, 138, dtype=np.float32)[:, None]
    cols = np.arange(-90, 91, dtype=np.float32)[None, :]
    alpha = map_coordinates(
        pixels[..., 3],
        (ey - 610 + v * rows - u * cols, ex + u * rows + v * cols),
        order=1,
    )
    left = np.interp(t, rows[:, 0], np.argmax(alpha > 127, axis=1) - 90)
    right = np.interp(t, rows[:, 0], 90 - np.argmax(alpha[:, ::-1] > 127, axis=1))
    centre = 21.3 * _step(t, 0, 117)
    radius = 56 - 6.85 * _step(t, 0, 113)
    # Ease the silhouette across the two painted folds on the outside.
    rim = -1.5 * np.exp(-(((t - 68) / 6) ** 2)) + 0.8 * np.exp(-(((t - 54) / 7) ** 2))
    radius += rim * _step(q, 0, -40)
    d = radius - np.hypot(q - centre, np.minimum(0, t))
    norm = np.clip((q - centre) / radius, -1, 1)
    cross = (left + right) * 0.5 + (0.5 * (right - left) - 4.7) * norm
    shaft = sample(u, v, t, cross)
    plain = sample(0, 1, -36 - t * 0.21, np.clip(q, -44, 43))
    lining = _mix(plain, shaft, _step(t, -18, 0))
    # The two coincident caps have a single ink contour. Keep the underlying
    # line visible on the shared edge, but cover any intervening hair inside.
    cap = line(lining, d, _step(t, -31, -4))
    cap[..., 3] *= 1 - _step(t, -4, -24) * _step(d, 3.1, 1.1)
    lower = _mix(pixels, cap, _step(t, 136, 118))
    return upper, lower


def _finish_cuff(raw, t, s, y, side):
    """Continue the white silk and the rolled opening below the original y=1199."""
    # Coordinates t (across) and s (toward the hand) follow the original braid.
    # The two light tones and the wine lining are sampled from the exposed cuff.
    q = np.clip((t - 13) / 84, -1, 1)
    arc = np.sqrt(1 - q * q)
    lip = 99 - 11 * arc
    end = 99 + (15.5 - 5 * _step(t, -42, 0)) * arc
    edge = np.minimum(86.8 + 0.106 * s - side * 1.8 - t, t + 69)
    fold = np.exp(-(((t - 36 - 0.28 * (s - 45)) / 12) ** 2))
    shade = np.maximum(fold * _step(s, 105, 41), _step(t - 0.18 * s, 52, 79))
    shade = np.maximum(shade, 0.85 * _step(t, 69, 40) * _step(s, 69, 36))
    rgb = _mix(np.array([252, 246, 247]), np.array([222, 207, 223]), shade)
    lining = _mix(
        np.array([222, 209, 221]),
        np.array([104, 62, 65]),
        _step(53 - abs(t - 13), 0, 3),
    )
    rgb = _mix(rgb, lining, _step(s - lip, -1, 1))
    rgb = _mix(rgb, np.array([149, 111, 126]), _step(abs(s - lip), 1.6, 0.3))
    # Extend the gold piping along the far edge, finishing in a dark ink line.
    pipe = _step(edge, 9, 5) * _step(s, 102, 30)
    rgb = _mix(rgb, np.array([221, 169, 120]), pipe)
    rim = np.minimum(edge, end - s)
    rgb = _mix(rgb, np.array([68, 34, 35]), _step(rim, 2.7, 0.7))
    extension = np.dstack((rgb, 255 * _step(rim, -0.6, 0.6)))
    return _rgba(_mix(raw, extension, _step(y, 1195, 1199)))


def split(art, make_texture):
    """Return motion.make_texture pairs in working-canvas XY, with overlapping elbows."""
    skin = _skin(art.parts)
    result = {
        "上身": _body(art, make_texture, skin),
        "肩部": _shoulder(skin, make_texture),
    }
    y, x = np.indices((690, 384), dtype=np.float32)
    y += 610
    for i, side in enumerate(("L", "R")):
        # Work in the same local coordinates on both sides, sampling each arm's
        # own paint. The right shoulder is 4 px farther out than a true mirror.
        box = (576 if i else 0, 610, 960 if i else 384, 1300)

        def take(*ids):
            im = _merge(art.parts, ids, box)
            if i:
                im = im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            return np.array(im, dtype=np.float32)

        def add(name, im):
            if i:
                im = im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            bb = im.getbbox()
            result[name + side] = make_texture(
                im.crop(bb), box[0] + bb[0], 610 + bb[1], 5
            )

        _, _, _, gold, _ = ANCHORS[side]
        gx = 959 - gold[0] if i else gold[0]
        t = 0.82 * (x - gx) + 0.572 * (y - gold[1])
        s = -0.572 * (x - gx) + 0.82 * (y - gold[1])
        cuff = _finish_cuff(take(83 + i), t, s, y, i)
        cloth = _sleeve(take(94 + i), x + i, y)
        upper, lower = _elbow(cloth, x, y, side)
        trim = take(87 + i)
        add("上臂内衬", _split_lining(trim, side))
        edge = np.interp(
            y, (790, 805, 835, 855, 866, 873, 877), (333, 334, 339, 345, 351, 344, 335)
        )
        d = edge - x - 3 * i
        trim[..., :3] *= (1 - 0.52 * _step(d, 2.6, 0.5))[..., None]
        upper.alpha_composite(_rgba(trim, _step(d, -0.7, 0.7)))
        add("上臂", upper)
        add("宽袖", _rgba(lower, _step(s, 19, 10)))
        # Include the black inlay inside the gold diamond even at a bent wrist.
        inset = np.array(cloth, dtype=np.float32)
        backing = _rgba(inset, _step(s, -71, -48) * _step(s, 28, 14))
        backing.alpha_composite(cuff)
        add("袖口", backing)
    return result
