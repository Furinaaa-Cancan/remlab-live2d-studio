"""Fit a frontal portrait in drawing coordinates. No character IDs or reference poses."""

import math

import cv2
import numpy as np
from PIL import Image


def bounds(mask):
    return [int(v) for v in cv2.boundingRect(mask.astype("uint8"))]


def grow(mask, radius):
    size = int(round(radius)) * 2 + 1
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size))
    return cv2.dilate(mask.astype("uint8"), kernel).astype(bool)


def compose(size, layers, skip=()):
    out = Image.new("RGBA", size)
    for part in reversed(layers):
        if part["visible"] and part["kind"] not in skip:
            out.alpha_composite(part["image"], (part["x"], part["y"]))
    return out


def keyforms(w, h, face, eyes, head):
    """Nine samples of a convex face and shallower cranial shell, anchored to the neck."""
    x0, y0, fw, fh = face
    cx = x0 + fw / 2
    cy = np.mean([y + height * 0.5 for _, y, _, height in eyes])
    chin = y0 + fh
    hx, hy, hw, hh = head
    cols = 32
    rows = max(24, round(cols * h / w))
    y, x = np.mgrid[0 : h : complex(rows + 1), 0 : w : complex(cols + 1)]

    def smooth(t):
        t = np.clip(t, 0, 1)
        return t * t * (3 - 2 * t)

    xn, yn = (x - cx) / fw, (y - cy) / fh
    follow = smooth((chin + 0.39 * fh - y) / (0.58 * fh))
    follow *= smooth(
        (max(hw * 0.55, fw * 0.93) + 0.42 * fw - abs(x - cx)) / (0.48 * fw)
    )
    depth = np.exp(-1.72 * xn * xn - 1.1 * yn * yn)
    crown = smooth((cy - y) / max(cy - hy, 1))
    grid = []
    for pitch in (-1, 0, 1):
        for yaw in (-1, 0, 1):
            # Orthographic yaw foreshortens the far cheek. Pitch changes the visible
            # jaw height. The cross term makes the corners distinct from X + Y.
            dx = (
                fw
                * follow
                * (
                    yaw * (0.048 + 0.133 * depth + 0.026 * crown)
                    - 0.105 * xn * yaw * yaw
                    - 0.024 * yaw * pitch * yn
                )
            )
            dy = (
                fh
                * follow
                * (
                    -pitch * (0.047 + 0.084 * depth - 0.012 * crown)
                    - 0.069 * yn * pitch * pitch
                    - 0.024 * xn * yaw
                    + 0.042 * xn * yaw * pitch
                )
            )
            grid.append(np.stack([dx, dy], -1))
    grid = np.round(grid, 3)

    # Every bilinear mixture of a cell's corner displacements is safe if each
    # displacement gradient has operator norm < 1. Bound it by the Frobenius norm.
    def bound():
        du = np.linalg.norm(np.diff(grid, axis=2), axis=-1).max() * cols / w
        dv = np.linalg.norm(np.diff(grid, axis=1), axis=-1).max() * rows / h
        return math.hypot(du, dv)

    if bound() > 0.88:
        grid = np.round(grid * (0.88 / bound()), 3)
    return {
        "columns": cols,
        "rows": rows,
        "offsets": grid.reshape(9, -1).tolist(),
        "gradientBound": round(bound(), 5),
    }


def layers_for(rgb, alpha, masks, original=None):
    """Return editable front-to-back layers, rig data and diagnostics."""
    pixels = np.asarray(rgb)
    w, h = rgb.size
    yy, xx = np.ogrid[:h, :w]
    cut = {k: v.astype(bool) for k, v in masks.items()}
    blank = np.zeros((h, w), bool)

    def mask(k):
        return cut.get(k, blank)

    face = bounds(mask("face"))
    fx, fy, fw, fh = face
    cx = fx + fw * 0.5
    chin = fy + fh
    if min(fw, fh) < 40 or not 0.36 < fw / fh < 2:
        raise ValueError("正面脸框过小或比例异常，请使用单人正面图")
    sides = [xx < cx, xx >= cx]
    names = ["画面左", "画面右"]
    transparent = alpha.min() < 255
    full = (alpha > 0) if transparent else grow(mask("full"), max(1, fw * 0.009))
    # A few disconnected ink pixels can fall just outside the person mask.
    # Bind them to the silhouette only if the source background is uniform.
    if not transparent:
        ext = pixels[~full]
        if ext.size and np.max(np.std(ext.astype(float), axis=0)) < 10:
            ground = np.median(ext, axis=0)
            ink = np.max(np.abs(pixels - ground), axis=2) > 12
            full |= ink & grow(full, max(3, 0.05 * fw))
    head = mask("head") & full
    hair = mask("hair") & full
    # Each original pixel belongs to one visible cutout. Fill is stored *behind*
    # the cutout, so it does not change the rest pose even by one RGB level.
    free = full.copy()
    parts = []
    warnings = []
    repairs = {}

    def put(name, kind, group, m, colors=pixels, opacity=alpha, visible=True):
        # Compute bounds from final 8-bit alpha. Antialiasing at a curve's
        # tangent can round an entire edge to zero, which PSD readers trim.
        m = m & (opacity > 0)
        x, y, bw, bh = bounds(m)
        if not bw or not bh:
            return
        roi = np.s_[y : y + bh, x : x + bw]
        rgba = np.empty((bh, bw, 4), np.uint8)
        rgba[:, :, :3] = colors[roi]
        rgba[:, :, 3] = np.where(m[roi], opacity[roi], 0)
        rgba[rgba[:, :, 3] == 0, :3] = 0
        parts.append(
            dict(
                name=name,
                kind=kind,
                group=group,
                x=x,
                y=y,
                visible=visible,
                image=Image.fromarray(rgba),
            )
        )

    def take(name, kind, group, m):
        m = m & free
        put(name, kind, group, m)
        free[m] = False
        return m

    # Prefer an actual eye matte when the source has an exported eye group.
    # A compound eyes+nose+mouth layer must pass the same locality check.
    eyes_mask = mask("eyes")
    if original:
        eye_alpha = np.zeros_like(alpha)
        for p in original:
            if p["kind"] != "eye" or not p["visible"]:
                continue
            x, y = p["x"], p["y"]
            a = np.asarray(p["image"].getchannel("A"))
            dest = eye_alpha[y : y + len(a), x : x + a.shape[1]]
            np.maximum(dest, a, out=dest)
        if (eye_alpha > 12).any() and eyes_mask.any():
            near = grow(eyes_mask, fw * 0.05)
            eyes_mask = eyes_mask | ((eye_alpha > 12) & near)
    occluded = blank.copy()
    eyes = []
    for i, side in enumerate(sides):
        visible = eyes_mask & side & full
        # Reject stray nose highlights while retaining the lid and nearby lashes.
        if visible.any():
            _, labels, stats, _ = cv2.connectedComponentsWithStats(
                grow(visible, 2).astype("uint8")
            )
            largest = 1 + int(np.argmax(stats[1:, 4]))
            visible &= labels == largest
        x0, y0, bw, bh = bounds(visible)
        if bw < fw * 0.105 or bh < fh * 0.025 or bh > fh * 0.44 or bw > fw * 0.64:
            raise ValueError("没有识别到两只睁开的眼睛，需检查遮挡、多人或闭眼原画")
        # Split only detected details. A flat eye has no painted, occluded
        # sclera; all its fragments share a deformation to avoid exposing holes.
        e = grow(visible, max(2, fw * 0.013)) & side & free
        group = "eye" + str(i)
        for key, label in (("pupil", "瞳孔"), ("iris", "虹膜"), ("lashes", "睫线")):
            detail = e & free & mask(key)
            ratio = detail.sum() / max(1, e.sum())
            if 0.009 < ratio < 0.60:
                take(names[i] + " · " + label, "eye", group, detail)
        take(names[i] + " · 眼部", "eye", group, e)
        eyes.append(bounds(e))
        occluded |= e
        # A tapered lash uses the original outer corners, local pigment and span.
        # Keep it as a hidden, independently editable pose in the PSD.
        left, top, bw, bh = eyes[-1]
        u = (xx - left) / bw
        v = yy - (top + bh * (0.63 - 0.17 * 4 * u * (1 - u)))
        edge = np.maximum(0, np.sin(np.clip(u, 0, 1) * np.pi)) ** 0.5
        thickness = max(1.45, bh * 0.047) * edge
        aa = np.clip(thickness + 0.5 - abs(v), 0, 1) * (u > 0) * (u < 1)
        ink = np.percentile(pixels[visible], 8, axis=0).astype(np.uint8)
        put(
            names[i] + " · 闭眼",
            "eye",
            "lid" + str(i),
            aa > 0,
            np.broadcast_to(ink, pixels.shape),
            np.round(aa * 255).astype("uint8"),
            False,
        )
    if (
        abs((eyes[0][1] + eyes[0][3] * 0.5) - (eyes[1][1] + eyes[1][3] * 0.5))
        > 0.22 * fh
    ):
        raise ValueError("双眼落差过大，无法可靠绑定")
    for i, side in enumerate(sides):
        m = mask("brows") & side & free
        if m.sum() > fw * 0.12:
            occluded |= take(names[i] + " · 眉", "brow", "brow", grow(m, 1) & side)
    mouth = mask("mouth")
    mx, my, mw, mh = bounds(mouth)
    if mw > fw * 0.055 and mh > 1 and mw < fw * 0.65:
        m = take("嘴形 · 原画", "mouth", "mouth", grow(mouth, 2))
        occluded |= m
        mouth_box = bounds(m)
        a = (xx - mx - mw * 0.5) / (mw * 0.41)
        b = (yy - my - mh * 0.6) / max(3, mw * 0.164)
        region = a * a + b * b
        cavity = np.where(
            (b > 0.18 + 0.20 * a * a)[:, :, None], [220, 122, 126], [102, 43, 55]
        ).astype(np.uint8)
        opacity = np.clip((1 - region) * max(3, mw * 0.08), 0, 1)
        put(
            "嘴形 · 内侧",
            "mouth",
            "cavity",
            region < 1,
            cavity,
            (opacity * 255).astype(np.uint8),
            False,
        )
    else:
        warnings.append("嘴部识别置信度不足，已关闭张嘴控制")
        mouth_box = None
    # Reconstruct only the missing part of the face. A wide exclusion margin
    # prevents eyelash colour dragging down the skin as the lid closes.
    skin = pixels.copy()
    for feature in [*eyes, *([mouth_box] if mouth_box else [])]:
        x0, y0, bw, bh = feature
        pad = max(3, int(fw * 0.03))
        roi = np.s_[
            max(0, y0 - pad) : min(h, y0 + bh + pad),
            max(0, x0 - pad) : min(w, x0 + bw + pad),
        ]
        local = occluded[roi]
        valid = mask("face")[roi] & ~grow(local, 1)
        colors = pixels[roi][valid]
        if colors.size:
            # Fill from robust local skin statistics instead of sampling the fringe.
            tone = np.median(colors, axis=0)
            allowed = valid & (
                np.linalg.norm(pixels[roi].astype(float) - tone, axis=2) < 38
            )
            if allowed.any():
                from scipy.ndimage import gaussian_filter

                weight = gaussian_filter(allowed.astype(float), max(2, bh * 0.21))
                for j in range(3):
                    num = gaussian_filter(
                        pixels[roi][:, :, j] * allowed.astype(float), max(2, bh * 0.21)
                    )
                    skin[roi][:, :, j][local] = (
                        (num + tone[j] * 0.0001) / (weight + 0.0001)
                    )[local].round()
    # At the temples eyelashes may cross into hair. Preserve the contour
    # by continuing adjacent pigment just at each outer corner.
    rim = np.zeros_like(alpha, dtype=float)
    for i, (left, top, bw, bh) in enumerate(eyes):
        u = (np.arange(bw) + 0.5) / bw
        distance = u if i == 0 else 1 - u
        rim[top : top + bh, left : left + bw] = np.clip(1.0 - distance / 0.17, 0, 1)
    edge = (rim > 0) & occluded
    if edge.any():
        under = cv2.inpaint(pixels, occluded.astype("uint8"), 3, cv2.INPAINT_NS)
        t = rim[edge, None]
        skin[edge] = np.round(under[edge] * t + skin[edge] * (1.0 - t))
    brow_area = grow(mask("brows"), 2) & occluded
    if brow_area.any():
        skin = cv2.inpaint(skin, brow_area.astype("uint8"), 3, cv2.INPAINT_TELEA)
    repairs["face"] = int(occluded.sum())
    put("五官下方 · 肤色补片", "face", "base", occluded, skin)
    # The long locks and ribbons have free ends. Their roots share the same
    # deformation as the head. Continue the cloth under them for lateral motion.
    # Assign ornaments before neighbouring hair. Categorise bows by their
    # position, retaining left/right attachments for a layered editor.
    take("发夹", "hat", "base", mask("clip"))
    bow = mask("bow")
    for i, side in enumerate(sides):
        take(
            names[i] + " · 发结",
            "hat",
            "base",
            bow
            & side
            & (abs(xx - cx) > 0.57 * fw)
            & (yy < chin + 0.32 * fh)
            & ~mask("ribbon"),
        )
    hanging = (hair | mask("ribbon")) & (yy > chin - 0.10 * fh) & free
    for i, side in enumerate(sides):
        take(names[i] + " · 垂带", "ribbon", "ribbon", hanging & side & mask("ribbon"))
        take(names[i] + " · 长发", "hair", "lock", hanging & side)
    accessory = mask("headdress") & head & ~mask("face")
    if accessory.sum() < head.sum() * 0.67:
        take("发饰", "hat", "base", accessory)
    fringe = mask("bang") & hair
    if not fringe.any():
        fringe = hair & (yy < fy + fh * 0.34) & (abs(xx - cx) < 0.56 * fw)
    for i, side in enumerate(sides):
        take(names[i] + " · 额发", "bangs", "base", fringe & side)
        take(names[i] + " · 侧发", "hair", "base", hair & side)
    take("脸与耳", "face", "base", mask("face"))
    take("头部轮廓", "hat", "base", head)

    def detail(name, region, kind="clothes"):
        # Ignore detector specks left behind by an overlapping foreground part.
        region = region & free
        if region.sum() >= max(16, fw * fh * 0.0008):
            return take(name, kind, "base", region)
        return blank

    torso = abs(xx - cx) < 0.62 * fw
    detail("胸前蝴蝶结", bow & torso & (yy > chin))
    detail("衣领", mask("collar"))
    detail("腰扣", mask("buckle"))
    detail("腰带", mask("belt"))
    detail("衣扣", mask("button") & torso)
    take("颈肩", "neck", "base", mask("neck"))
    anchors = []
    for i, side in enumerate(sides):
        hand = detail(names[i] + " · 手", mask("hands") & side, "skin")
        arm = detail(names[i] + " · 手臂", mask("arms") & side, "skin")
        anchor = hand if hand.any() else arm
        if anchor.any():
            x, y, bw, bh = bounds(anchor)
            anchors.append([x + bw / 2, y + bh * 0.5])
        else:
            anchors.append(None)
    cloth = mask("clothes")
    for i, side in enumerate(sides):
        detail(names[i] + " · 袖口", mask("cuff") & side)
        sleeve = mask("sleeve") & side
        if sleeve.any():
            detail(names[i] + " · 衣袖", sleeve)
        else:
            detail(names[i] + " · 衣袖外缘", cloth & side & (abs(xx - cx) > fw * 0.72))
    detail("裙摆", mask("skirt"))
    take("衣身", "clothes", "base", cloth)
    take("主体轮廓", "body", "base", free)

    if hanging.any():
        # Reconstruct fabric only on the interior side of a lock. Where a strand
        # hangs in open air the revealed pixels belong to the background.
        body = full & ~hanging
        gap = max(5, round(fw * 0.21))
        bridge = (
            cv2.morphologyEx(
                body.astype("uint8"), cv2.MORPH_CLOSE, np.ones((3, gap), np.uint8)
            )
            > 0
        )
        support = bridge & hanging
        # Test for actual fabric at the two ends of an occluded scanline.
        left = np.maximum.accumulate(body, axis=1)
        right = np.maximum.accumulate(body[:, ::-1], axis=1)[:, ::-1]
        support |= hanging & left & right & (abs(xx - cx) < 0.91 * fw)
        patch = cv2.inpaint(
            pixels, grow(hanging, 2).astype("uint8"), 5, cv2.INPAINT_TELEA
        )
        if original:
            # Prefer intact cloth already painted on a rear layer in the source.
            for p in reversed(original):
                if not p["visible"] or p["kind"] not in ("body", "clothes", "neck"):
                    continue
                x, y = p["x"], p["y"]
                tex = np.asarray(p["image"])
                dest = patch[y : y + len(tex), x : x + tex.shape[1]]
                good = tex[:, :, 3] > 240
                dest[good] = tex[:, :, :3][good]
        repairs["fabric"] = int(support.sum())
        put("发束下方 · 衣料补片", "body", "base", support, patch)
    if not transparent:
        bg = None
        for item in original or []:
            if (
                item["kind"] == "bg"
                and item["visible"]
                and item["image"].size == rgb.size
            ):
                bg = np.asarray(item["image"].convert("RGB")).copy()
                break
        if bg is None:
            # Estimate a clean plate at low resolution; keep all original exterior pixels.
            small = (max(16, w // 6), max(16, h // 6))
            miniature = cv2.resize(pixels, small, interpolation=cv2.INTER_AREA)
            missing = cv2.resize(
                grow(full, 7).astype("uint8"), small, interpolation=cv2.INTER_NEAREST
            )
            if missing.all():
                raise ValueError("没有背景参考，请提供带透明通道的原画")
            clean = cv2.inpaint(miniature, missing, 4, cv2.INPAINT_NS)
            bg = cv2.resize(clean, (w, h), interpolation=cv2.INTER_LINEAR)
        bg[~full] = pixels[~full]
        put("背景", "bg", "bg", np.ones_like(full), bg)
    if not any(anchors):
        warnings.append("未检出清晰手掌或前臂，保留原画范围，不生成手势舞")
    rig = {
        "canvas": [w, h],
        "face": face,
        "head": bounds(head),
        "eyes": eyes,
        "mouth": mouth_box,
        "anchors": anchors,
        "repairs": repairs,
        "warnings": warnings,
    }
    rig["mesh"] = keyforms(w, h, face, eyes, rig["head"])
    return parts, rig
