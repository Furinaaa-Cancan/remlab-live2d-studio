"""Rest-space skinning for the hair and the stitched costume, in working-canvas pixels."""

import numpy as np


def ramp(t, a, b):
    z = np.clip((t - a) / (b - a), 0, 1)
    return z * z * (3 - 2 * z)


def hinge(y, a, b, soft=46):
    """Integrated joint weight. Consecutive links share the tangent at each bend."""

    def slope(r):
        return 0.5 * (r + np.sqrt(r * r + soft * soft))

    return (slope(y - a) - slope(y - b)) / (b - a)


def collar_weight(x, y):
    # Pin the clasp and the diamond-shaped cutout under the pendant, including
    # its surrounding mesh vertices. Keep the neck attachment above y=561 free.
    d = np.hypot(x - 486, 6) + np.hypot(y - 655, 6)
    return 1 - ramp(y, 561, 598) * (1 - ramp(d, 75, 130))


def modes(name, vec):
    x, y = vec[:, :, 0], vec[:, :, 1]
    if name == "额前投影":
        x, y = x + 1, y + 4.5
    dx = x - 482
    radius = abs(dx)
    tables = {}

    def influence(id, h=0, v=0):
        z = np.broadcast_arrays(h, v, x)
        value = np.stack(z[:2], -1)
        if id in tables:
            tables[id] += value
        else:
            tables[id] = value

    def zone(cx, cy, rx, ry):
        return np.exp(-(((x - cx) / rx) ** 4) - ((y - cy) / ry) ** 4)

    def bend(id, travel, vertical, slope, shortening):
        # The longitudinal displacement is the second-order shortening of a
        # turning link. This keeps the tips from stretching as the hair swings out.
        influence(id, travel, -travel * slope)
        influence(id + "Y", 0, vertical)
        influence(id + "Lift", 0, -travel * shortening)

    if name == "上身":
        weight = ramp(y, 548, 701)
        quiet = 1 - 0.34 * ramp(y, 795, 1020)
        breath = weight * np.exp(-(((y - 735) / 256) ** 2))
        influence("breath", dx * 0.0105 * breath, -5.7 * breath)
        influence("turn", weight * quiet * 9.5, weight * dx * 0.012)
        influence("rise", 0, -weight * quiet * 3.5)
        influence("sway", weight * quiet * 4.8, dx * 0.006 * weight)

        # Neck bow, chest bow and the lower apron have different attachment points.
        wings = zone(486, 620, 78, 42) * ramp(abs(x - 486), 8, 48)
        influence("knot", 4.7 * wings, -0.084 * (x - 486) * wings)
        influence("knotY", 0, 5 * wings)
        frill = zone(482, 787, 95, 82)
        leaf = frill * ramp(abs(y - 779) + 0.55 * radius, 15, 77)
        influence("ruffle", (y - 774) * 0.132 * frill, -dx * 0.11 * leaf)
        influence("ruffleY", 0, leaf * 6.8)
        hem = ramp(y, 1030, 1194) * (1 - ramp(radius, 140, 288))
        influence("apron", hem * 16, -hem * dx * 0.026)
        influence("apronY", 0, hem * 6)
    if name == "后发":
        w = ramp(y, 320, 546)
        bend("rear", 7.7 * w, 3.2 * w, dx * 0.001, 0.027)
    if name in ("刘海", "额前投影"):
        # Successive fringe locks bend by different amounts but have a common hairline.
        root = ramp(y, 212, 405)
        center = (1 - ramp(radius, 85, 139)) * root
        accent = 1 + 0.145 * np.cos((x - 476) / 13) + 0.08 * np.sin((x - 407) / 28)
        bend("fringe", center * (10.2 * accent), center * 3.5, dx * 0.003, 0.036)
    for sign, s in [(-1, "L"), (1, "R")]:
        # Extend left-right blending across transparent spans as well, so
        # even triangles between the two long locks stay oriented.
        gap = 306 if name in ("缎带", "长发") else 73
        half = ramp(sign * dx, -gap, gap)
        if name in ("刘海", "额前投影"):
            # Fringe, cheek locks, outer flyaways and turned-up ends.
            inner = ramp(radius, 60, 128) * (1 - ramp(radius, 135, 189))
            outer = ramp(radius, 127, 205)
            ends = ramp(y, 455, 546)
            bend(
                "temple" + s,
                half * inner * root * (1 - 0.5 * ends) * 7.6,
                half * inner * root * 3.5,
                sign * 0.17,
                0.044,
            )
            # At the clip a loose outer strand and the black bow must travel together.
            pin = ramp(radius, 168, 222) * (1 - ramp(y, 438, 518))
            lock = (
                half
                * outer
                * (0.59 * ramp(y, 300, 510) + 0.41 * ramp(y, 395, 552))
                * (1 - 0.43 * ends)
                * (1 - pin)
            )
            bend("flock" + s, lock * 17.5, lock * 5.4, sign * 0.18, 0.048)
            tied = half * ramp(radius, 210, 269) * ramp(y, 282, 441) * pin
            bend("bow" + s, tied * 6.9, tied * 2.4, sign * 0.32, 0.041)
            curl = half * ends
            bend("curl" + s, curl * 18.1, curl * 6.2, sign * 0.32, 0.07)
        if name == "后颈短发":
            w = half * ramp(y, 406, 558)
            bend("curl" + s, w * 13, w * 5.9, sign * 0.24, 0.065)
        if name == "头饰":
            # The comb stays pinned, only the black bow ends and fabric scallops yield.
            w = half * ramp(radius, 210, 269) * ramp(y, 282, 441)
            bend("bow" + s, w * 6.9, w * 2.4, sign * 0.32, 0.041)
        if name in ("长发", "缎带"):
            ribbon = name == "缎带"
            if ribbon:
                chain = [
                    ("tape", 432, 657, 29.0),
                    ("tail", 657, 893, 37.0),
                    ("tassel", 893, 1120, 46.0),
                ]
                influence("bow" + s, half * 4.1 * (1 - ramp(y, 430, 600)))
            else:
                chain = [
                    ("lock", 501, 712, 27.0),
                    ("mid", 712, 956, 33.0),
                    ("end", 956, 1194, 41.0),
                ]
                follow = half * ramp(y, 466, 560) * (1 - ramp(y, 545, 728))
                influence("curl" + s, follow * 4.3, follow * 1.2)
            # Both layers catch the same ripple. The heavy lock responds later
            # and less. Keep the wave below the tie or ear and shorten the
            # vertical projection by half the mean squared slope.
            amplitude, top, lag = (23, 474, 0) if ribbon else (13, 555, 1.18)
            k = 2 * np.pi / 674
            envelope = ramp(y, top, top + 510)
            wave = half * envelope * amplitude
            phase = (y - 710) * k + lag
            for key, q in (("", np.cos(phase)), ("Y", -np.sin(phase))):
                influence("flutter" + s + key, wave * q, -sign * 0.12 * wave * q)
            length = np.zeros_like(y)
            energy = (envelope[:-1] ** 2 + envelope[1:] ** 2) * 0.5
            length[1:] = np.cumsum(energy * np.diff(y, axis=0), axis=0)
            influence(
                "flutter" + s + "Lift", 0, -half * length * (amplitude * k) ** 2 / 4
            )
            for j, (id, top, bottom, amount) in enumerate(chain):
                q = half * hinge(y, top, bottom, 42) * ramp(y, top - 68, top + 75)
                if j == 2 and not ribbon:
                    # The outer loop is free to travel further than the inner tail.
                    q = q * (0.86 + 0.30 * ramp(radius, 229, 317))
                sweep = (0.12 if ribbon else [0.19, 0.27, -0.10][j]) * sign
                bend(
                    id + s,
                    q * amount,
                    q * (2.8 + j * 0.32),
                    sweep,
                    amount / (2 * (bottom - top)),
                )
        if name == "上身":
            # Large sleeve, cuff and scalloped upper trim carry their own spring down each arm.
            off = sign * dx
            arm = ramp(
                off,
                113 + 0.15 * np.maximum(y - 885, 0),
                237 + 0.46 * np.maximum(y - 885, 0),
            )
            sleeve = arm * ramp(y, 706, 1051)
            wrist = arm * ramp(y, 879, 1180)
            bend("sleeve" + s, sleeve * 12.8, sleeve * 8.4, sign * 0.19, 0.036)
            bend("cuff" + s, wrist * 19.5, wrist * 7.2, sign * 0.28, 0.049)
            flounce = zone(482 + sign * 248, 808, 96, 79) * ramp(off, 164, 284)
            influence("frill" + s, flounce * 8.1, -flounce * sign * 6.1)
            influence("frill" + s + "Y", 0, flounce * 6.8)
            collar = zone(486 + sign * 78, 645, 55, 63) * ramp(off, 30, 110)
            influence("collar" + s, collar * 5, -collar * sign * 5.6)
            influence("collar" + s + "Y", 0, collar * 3.6)
            skirt = half * (1 - arm) * ramp(y, 957, 1170) * ramp(off, 62, 172)
            influence("skirt" + s, skirt * 17, -sign * skirt * 6.5)
            influence("skirt" + s + "Y", 0, skirt * 6.1)
            # On the split outfit the overskirt and white pleats share a mesh.
            # Start below the waist clasp and run the folds out to the silhouette.
            flare = half * ramp(y, 924, 1128)
            edge = ramp(off, 74, 191)
            pleat = flare * (1 + 0.15 * np.sin((off - 12 - (y - 924) * 0.24) / 24))
            influence("pleat" + s, pleat * (9 + edge * 8), -sign * flare * edge * 6)
            influence("pleat" + s + "Y", 0, pleat * (6 + edge * 4))
    if name == "上身":
        free = collar_weight(x, y)[:, :, None]
        for field in tables.values():
            field *= free
    # Store displacement bases at 1/512 px. Use identical weights in JS and offline.
    return {
        k: np.rint(a * 512).astype("<i2")
        for k, a in tables.items()
        if np.max(abs(a)) > 0.005
    }
