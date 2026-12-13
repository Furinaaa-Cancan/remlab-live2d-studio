"""Optional, take-specific LibHand color passes. Keep the matching paths for IK and cuffs."""

from base64 import b64encode
from hashlib import sha256
from inspect import getsource

import cv2
import numpy as np
from scipy.spatial.transform import Rotation

import glove_turn
import hand_direct
import hand_pose_library as poses
from hand_quality import paths

# Frames not listed here take the direct colour layer, whatever pose they show:
# - 119-145, the V sign (both hands): the reviewed 2D version is kept.
# - R 146-167, the elbow: its direct render closes the R152 gap that the 2D test requires open.
# - R 316-324, the palm turn (319 pinned): the 2D fix is kept.
HOLDS = {0: [(119, 145), (146, 167), (316, 324)], 1: [(119, 145)]}
FIST_KEY = 419
# These frames are sampled for an open web. A separated fist can close it.
SKIP_CURL = {(0, 195), (0, 375), (1, 383), (1, 428), (1, 429), (1, 430)}


def ink(data, k):
    """Use the visible normals and depth, not the smoothed paths, for the finished ink."""
    gold_coord, light, depth, alpha = cv2.split(data["beauty"][:, :, [2, 1, 0, 3]])
    scale = hand_direct.SCALE
    unit = scale / np.sqrt(k)
    body = (alpha > .5).astype(np.uint8)
    depth /= np.maximum(.01, alpha)
    trim = ((gold_coord > .78) & (gold_coord < 1.05)).astype(np.uint8)

    def disk(radius):
        return hand_direct._disk(max(1, round(radius * unit)))

    edge = cv2.morphologyEx(body, cv2.MORPH_GRADIENT, disk(1))
    trim_edge = cv2.morphologyEx(trim, cv2.MORPH_GRADIENT, disk(.55))
    jumps = cv2.morphologyEx(depth, cv2.MORPH_GRADIENT, hand_direct._disk(1))
    folds = (jumps > .055).astype(np.uint8) & cv2.erode(body, disk(.8))
    _, labels, stats, _ = cv2.connectedComponentsWithStats(cv2.dilate(folds, disk(.55)))
    lines = (labels != 0) & (stats[labels, cv2.CC_STAT_AREA] > 9 * unit**2)
    # BGRA. Keep transparent borders zero for compression and clean resampling.
    image = np.zeros((*body.shape, 4), np.uint8)
    image[body > 0] = [249, 250, 255, 255]
    image[(body > 0) & (cv2.GaussianBlur(light, (0, 0), unit) < .29)] = [234, 220, 233, 255]
    image[(body > 0) & (trim > 0)] = [165, 224, 255, 255]
    image[(body > 0) & (trim_edge > 0)] = [77, 121, 183, 255]
    image[lines] = [103, 88, 135, 255]
    image[edge > 0] = [59, 56, 98, 255]
    ok, png = cv2.imencode(".png", image, [cv2.IMWRITE_PNG_COMPRESSION, 9])
    if not ok:
        raise ValueError("Cannot encode glove")
    origin = np.array([hand_direct.LEFT, hand_direct.TOP]) + data["offset"] / scale
    return png, np.r_[origin, np.array(body.shape[::-1]) / scale]


def unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


# Same sleeve insertion as glove_pack.surfaces: the hidden rim sits this far
# along the forearm, in glove units, past the wrist.
SLEEVE = 49 / 346


def seat(png, rect, arm):
    """Carry the rendered wrist into the sleeve along the forearm. Fingers stay put."""
    image = cv2.imdecode(np.asarray(png), cv2.IMREAD_UNCHANGED)
    x, y, width, height = np.asarray(rect, float)
    rows, cols = image.shape[:2]
    yy, xx = np.mgrid[0:rows, 0:cols]
    gx = x + (xx + .5) * width / cols
    gy = y + (yy + .5) * height / rows
    opaque = image[..., 3] > 127
    direction = np.asarray(arm[2:4], float) - np.asarray(arm[:2], float)
    length = np.linalg.norm(direction)
    if not opaque.any() or length < 1:
        return png, rect
    toward = -direction / length
    end = SLEEVE * length / float(arm[4])
    proj = gx * toward[0] + gy * toward[1]
    near = opaque & (gx * gx + gy * gy < 55 ** 2)
    if near.sum() < 30:
        near = opaque
    reach = float(proj[near].max())
    if reach >= end - 2:
        return png, np.asarray(rect, float)
    side = np.array([-toward[1], toward[0]])
    lat = gx * side[0] + gy * side[1]
    band = near & (proj > reach - 10)
    half = float(np.percentile(np.abs(lat[band]), 90)) if band.sum() >= 10 else 14.0
    half = float(np.clip(half, 8, 26))
    margin = half + 3
    cap = toward * end
    nx0, ny0 = min(x, cap[0] - margin), min(y, cap[1] - margin)
    nx1, ny1 = max(x + width, cap[0] + margin), max(y + height, cap[1] + margin)
    scale = cols / width
    canvas = np.zeros((int(np.ceil((ny1 - ny0) * scale)), int(np.ceil((nx1 - nx0) * scale)), 4), np.uint8)
    ox, oy = int(round((x - nx0) * scale)), int(round((y - ny0) * scale))
    canvas[oy:oy + rows, ox:ox + cols] = image

    def pt(along, across):
        point = toward * along + side * across
        return [int(round((point[0] - nx0) * scale)), int(round((point[1] - ny0) * scale))]

    cv2.fillConvexPoly(canvas, np.array([
        pt(reach - 1, -(half + 1.6)), pt(reach - 1, half + 1.6),
        pt(end, (half + 1.6) * .82), pt(end, -(half + 1.6) * .82)], np.int32), (59, 56, 98, 255))
    cv2.fillConvexPoly(canvas, np.array([
        pt(reach - 1, -half), pt(reach - 1, half),
        pt(end, half * .82), pt(end, -half * .82)], np.int32), (249, 250, 255, 255))
    canvas[oy:oy + rows, ox:ox + cols][opaque] = image[opaque]
    ok, encoded = cv2.imencode(".png", canvas, [cv2.IMWRITE_PNG_COMPRESSION, 9])
    if not ok:
        raise ValueError("Cannot encode seated glove")
    return encoded, np.array([nx0, ny0, canvas.shape[1] / scale, canvas.shape[0] / scale])


def _gold_axis(image, gx, gy, opaque):
    """Proximal axis of the gold band, pointing away from the palm. None if it is missing."""
    gold = (opaque
            & (np.abs(image[..., 0].astype(np.int16) - 165) < 45)
            & (np.abs(image[..., 1].astype(np.int16) - 224) < 45)
            & (image[..., 2] > 190))
    if int(gold.sum()) < 30:
        return None
    pts = np.stack([gx[gold], gy[gold]], 1)
    center = pts.mean(0)
    _, axes = np.linalg.eigh(np.cov(pts.T))
    axis = axes[:, 0]
    palm = np.array([gx[opaque].mean(), gy[opaque].mean()])
    if axis @ (center - palm) < 0:
        axis = -axis
    return axis


def aim(png, rect, arm):
    """Turn the whole glove about the wrist until the band follows the forearm.

    Nearest-neighbour, so the flat ink colours stay exact. The angle is 0 when
    the band is already within 8 degrees of the arm. Fingers turn with the wrist.
    """
    image = cv2.imdecode(np.asarray(png), cv2.IMREAD_UNCHANGED)
    x, y, width, height = np.asarray(rect, float)
    rows, cols = image.shape[:2]
    yy, xx = np.mgrid[0:rows, 0:cols]
    gx = x + (xx + .5) * width / cols
    gy = y + (yy + .5) * height / rows
    opaque = image[..., 3] > 127
    direction = np.asarray(arm[2:4], float) - np.asarray(arm[:2], float)
    length = np.linalg.norm(direction)
    axis = _gold_axis(image, gx, gy, opaque) if opaque.any() and length >= 1 else None
    if axis is None:
        return png, np.asarray(rect, float), 0.0
    toward = -direction / length

    def signed(vector):
        return float(np.arctan2(vector[0] * toward[1] - vector[1] * toward[0], vector @ toward))

    angle = signed(axis)
    if abs(angle) > np.pi / 2:
        angle = signed(-axis)
    if abs(angle) < np.radians(8):
        return png, np.asarray(rect, float), 0.0
    ca, sa = np.cos(angle), np.sin(angle)
    corners = np.array([[x, y], [x + width, y], [x + width, y + height], [x, y + height]])
    turned = corners @ np.array([[ca, sa], [-sa, ca]])
    lo, hi = turned.min(0) - 4, turned.max(0) + 4
    scale = cols / width
    cw, ch = int(np.ceil((hi[0] - lo[0]) * scale)), int(np.ceil((hi[1] - lo[1]) * scale))
    qy, qx = np.mgrid[0:ch, 0:cw]
    q = np.stack([lo[0] + (qx + .5) / scale, lo[1] + (qy + .5) / scale], -1)
    back = np.stack([ca * q[..., 0] + sa * q[..., 1], -sa * q[..., 0] + ca * q[..., 1]], -1)
    sampled = cv2.remap(
        image,
        ((back[..., 0] - x) * scale - .5).astype(np.float32),
        ((back[..., 1] - y) * scale - .5).astype(np.float32),
        cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT)
    ok, encoded = cv2.imencode(".png", sampled, [cv2.IMWRITE_PNG_COMPRESSION, 9])
    if not ok:
        raise ValueError("Cannot encode aimed glove")
    return encoded, np.array([lo[0], lo[1], cw / scale, ch / scale]), angle


def _rotate_buf(buf, groups, angle):
    """Rotate path coordinates about the wrist. `groups` is 3 for a cel and 1 for a cuff."""
    data = np.array(buf, dtype="<i2", copy=True)
    ca, sa = np.cos(angle), np.sin(angle)
    i = 0
    for _ in range(groups):
        count = int(data[i])
        i += 1
        for _ in range(count):
            n = int(data[i])
            i += 1
            pts = data[i:i + 2 * n].reshape(n, 2).astype(float)
            xy = np.stack([ca * pts[:, 0] - sa * pts[:, 1], sa * pts[:, 0] + ca * pts[:, 1]], 1)
            data[i:i + 2 * n] = np.rint(xy).astype("<i2").ravel()
            i += 2 * n
    if i != len(data):
        raise ValueError("Hand path does not match its group count")
    return data


def curl_fingers(job):
    """Put the 419 fist's separated bends on this frame's camera, so the creases draw."""
    keep = {k: job[k] for k in ("align", "focal", "shift", "wrist", "light")}
    fist_pose(job, FIST_KEY, [0, 0, 0, 1], 0, 0, 1)
    job.update(keep)


def fist_pose(job, n, arm, palm, key_palm, amount):
    """The approved preview's lens, palm framing and finger bends, eased in rotation space."""
    side = job["side"]
    ex, ey, wx, wy = arm[:4]
    forearm = np.degrees(np.arctan2(wx - ex, ey - wy))
    roll = forearm + np.clip((palm - forearm) * .47, -14, 14)
    yaw, pitch = np.radians([(10 if side else 14) + .12 * (palm - key_palm),
                             (15 if side else 11) + .5 * (419 - n)])
    eye = np.array([-np.sin(pitch), -np.sin(yaw)*np.cos(pitch), -np.cos(yaw)*np.cos(pitch)])
    right = unit(np.cross([-1, 0, 0], eye))
    axes = np.stack([right, np.cross(eye, right), eye])
    target = Rotation.from_euler("z", -roll if side else roll, degrees=True).as_matrix() @ axes
    initial = np.array(job["align"])
    delta = Rotation.from_matrix(target @ initial.T).as_rotvec()
    job["align"] = (Rotation.from_rotvec(delta * amount).as_matrix() @ initial).tolist()
    # Vary inverse focal length, keeping the wrist at (0, 0) throughout the lens change.
    f0 = job["focal"]
    focal = 1 / ((1 - amount) / f0 + amount / (85 * 640 / 36))
    offset = np.array(job["shift"]) * (1 - amount)
    distance = focal * ((1 - amount) * (-job["wrist"][2] / f0) + amount / 48)
    job.update(focal=focal, shift=offset.tolist(), wrist=[*(offset * distance / focal), -distance],
               light=((1 - amount) * np.array(job["light"]) + amount * np.array([-.62, .26, -.74])).tolist(),
               opposition=np.radians(30) * amount)

    # LibHand axes. Thumb first, then MCP flexion, PIP/DIP bends and spread.
    guides = [[[-.42, -.46, -.84], [-.72, .60, -.47], [-.42, .92, .1]]]
    for a, b, c, lean in [(69, 85, 60, -3.8), (73, 85, 60, -.3),
                           (74, 82, 55, 3.5), (74, 85, 50, 11.8)]:
        flex = np.radians(np.array([a, a+b, a+b+c]) - .065 * (n - 419)**2)
        dirs = np.stack([-np.cos(flex), np.zeros(3), -np.sin(flex)], axis=1)
        guides.append(Rotation.from_euler("x", lean, degrees=True).apply(dirs))
    src = np.asarray(job["guide"]).reshape(-1, 3)
    dst = unit(np.asarray(guides).reshape(-1, 3))
    cross = np.cross(src, dst)
    sine = np.linalg.norm(cross, axis=1, keepdims=True)
    angle = np.arctan2(sine, np.sum(src * dst, axis=1, keepdims=True))
    turn = Rotation.from_rotvec(cross * angle * amount / np.maximum(sine, 1e-12))
    job["guide"] = turn.apply(src).reshape(5, 3, 3).tolist()


GAP = 50  # enclosed background (glove units squared) the 2D cel keeps open


def _holes(mask):
    """Background enclosed by the silhouette, in pixels."""
    fill = np.pad(mask.astype(np.uint8), 1)
    cv2.floodFill(fill, None, (0, 0), 2)
    return int(np.count_nonzero(fill == 0))


def _vector_holes(cel, scale=3):
    """Enclosed background of a vector cel, rasterised at the same scale as the render."""
    polys = list(paths(cel))[0]
    if not polys:
        return 0.
    pts = np.concatenate(polys)
    lo, hi = pts.min(0) - 1, pts.max(0) + 1
    mask = np.zeros(np.ceil((hi - lo) * scale).astype(int)[::-1], np.uint8)
    for poly in polys:  # even-odd, as the player fills it
        part = np.zeros_like(mask)
        cv2.fillPoly(part, [np.rint((poly - lo) * scale).astype(np.int32)], 1)
        mask ^= part
    return _holes(mask) / scale**2


def apply(selection, renderer, hand, arms, choices, path):
    """Only style selected Trackmaker segments. Never undo an explicit 2D rollback."""
    # Job parameters already encode all camera and pose changes.
    token = sha256(getsource(ink).encode()).hexdigest()
    xyz = glove_turn._camera(hand)
    palms = glove_turn.palm_offsets(hand, selection.turns)
    angles = np.degrees(np.arctan2(palms[..., 1], palms[..., 0])) + 90
    clips = selection.report["clips"]
    # A closed fist outside the 419 ease still needs those separated bends, or the
    # fingers fuse and the creases never draw. The camera stays this frame's own.
    ratios = poses.extension(xyz)
    closed = (ratios.max(-1) <= .8) & (ratios.mean(-1) <= .7)
    runs, jobs, scales = [], [], []
    curls, curl_scales = [], []
    for side in (0, 1):
        for first, last in _runs(side, len(hand)):
            run = []
            for n in range(first, last + 1):
                job = hand_direct.params(xyz[n, side], selection.turns[n, side], hand[n, side, 0], side)
                job["toon"] = token
                phase = np.interp(n, [402, 417, 420, 428], [0, 1, 1, 0])
                if phase > 0:
                    fist_pose(job, n, arms[n, side], angles[n, side], angles[FIST_KEY, side],
                              .5 - .5 * np.cos(phase * np.pi))
                elif closed[n, side] and (side, n) not in SKIP_CURL:
                    curled = dict(job)
                    curl_fingers(curled)
                    curls.append((("curl", side, n), curled))
                    curl_scales.append(arms[n, side, 4])
                run.append(((side, n), job))
                scales.append(arms[n, side, 4])
            runs.append((side, first, last, run))
            jobs.extend(run)
    # One Blender session for every run. Cached frames are not rendered again.
    print(f"hand-toon: {len(curls)} closed fists re-posed for finger lines", flush=True)
    layers = renderer.render(jobs + curls, scales + curl_scales, strict=False)
    # A direct render may close a finger gap that the 2D cel keeps open. Keep those frames 2D.
    import glove_pack  # lazy: glove_pack imports hand_select

    frames = sorted({key[1] for key in layers if len(key) == 2})
    twod = [dict(zip(frames, inputs, strict=True))
            for inputs, _ in glove_pack.surfaces(path, arms, frames, selection, hand)]
    closed = {"RL"[side]: [] for side in (0, 1)}
    posed = {key: layer for key, layer in layers.items() if len(key) == 2}
    for (side, n), layer in sorted(posed.items(), key=lambda item: item[0][::-1]):
        alpha = cv2.imdecode(layer["png"], cv2.IMREAD_UNCHANGED)[..., 3] > 127
        if _holes(alpha) / 9 >= GAP and _vector_holes(glove_pack._trace(twod[side][n])) < GAP:
            closed["RL"[side]].append(n)
            del layers[side, n]
    selection.report["toon_gap_closed"] = closed
    for side, first, last, _ in runs:
        # Frames whose hand leaves the render frame, or that were refused above, keep the 2D cel.
        for group in _groups([n for n in range(first, last + 1) if (side, n) in layers]):
            label = "RL"[side]
            key = f"toon:{label}:{group[0]}-{group[-1]}"
            span = slice(group[0], group[-1] + 1)
            joints = hand[span, side]
            target = (joints - joints[:, :1]).astype(float)
            glove_turn.rotate(target, joints[:, 0], selection.turns[span, side])
            picked = [(side, int(n)) for n in group]
            found = [layers[idx] for idx in picked]
            residual = [hand_direct.reprojection(layer["joints"], ref[1:, :2])
                        for layer, ref in zip(found, target, strict=True)]
            automatic = "toon" if np.median(residual) <= hand_direct.MAX_RESIDUAL else "base"
            mode = choices.pop(key, automatic)
            if mode not in ("base", "toon"):
                raise ValueError(f"No {mode} candidate for {key}")
            clips[key] = dict(
                name="toon", first=int(group[0]), last=int(group[-1]), selected=mode,
                automatic=automatic, review=True, reason="fit" if automatic == "toon" else "poor-fit",
                residual=dict(median=round(float(np.median(residual)), 4), max=round(max(residual), 4)),
                intersections_peak=max(int(layer["collisions"]) for layer in found))
            if mode == "base":
                continue
            for idx, layer in zip(picked, found, strict=True):
                # The fit gate stays on the mocap pose. A separated fist only replaces the picture.
                shown = layers.get(("curl", *idx), layer)
                arm = arms[idx[1], idx[0]]
                png, rect, angle = aim(shown["png"], shown["rect"], arm)
                cel, cuff = shown["cel"], shown["cuff"]
                if angle:
                    cel, cuff = _rotate_buf(cel, 3, angle), _rotate_buf(cuff, 1, angle)
                png, rect = seat(png, rect, arm)
                selection.models[idx] = cel, cuff
                selection.renders[idx] = dict(rect=np.asarray(rect, float).tolist(),
                                              png=b64encode(np.asarray(png)).decode("ascii"))


def _groups(frames):
    """Split sorted frame numbers at every gap."""
    frames = np.asarray(frames, int)
    for group in np.split(frames, np.flatnonzero(np.diff(frames) > 1) + 1):
        if len(group):
            yield group


def _runs(side, count):
    """Contiguous frames that are not held back for this hand."""
    held = np.zeros(count, bool)
    for first, last in HOLDS[side]:
        held[first:last + 1] = True
    free = np.flatnonzero(~held)
    for group in _groups(free):
        yield int(group[0]), int(group[-1])
