"""将 Trackmaker 手势舞逐帧骨骼投影转给 960 px 立绘，打包可离线播放的分层预览。"""

import base64
import json
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter1d, maximum_filter1d

import arm_parts
import build
import glove_pack
import glove_turn
import hand_select
import spoken
import motion as m
from transfer import Rig, Pose

here = Path(__file__).resolve().parent
out = here.parent / "01_Player"
MEDIA = here.parent / "04_Media"
DATA = m.ASSETS / "Motion"
SOUND = m.ASSETS / "Audio" / "头好痒.m4a"
TARGET = out / "Motion.html"


def saturate(x):
    return np.clip(x, 0, 1)


def length(v):
    return np.linalg.norm(v, axis=-1, keepdims=True)


def smooth(x, radius=1.25):
    return gaussian_filter1d(x, radius, axis=0, mode="nearest")


def torso_motion(ref):
    """World motion of the collar and local bend at the chest and belt.

    x/y are absolute source-camera coordinates. The source framing moves
    with the dance. Retain that travel before normalizing joints to the neck.
    """
    neck, chest, waist, hip = [
        smooth(ref[k].astype(float), 1.45) for k in ("neck", "chest", "waist", "hip")
    ]
    across = smooth(ref["shoulder"][:, 0, :2] - ref["shoulder"][:, 1, :2], 1.75)
    shoulder = np.arctan2(across[:, 1], across[:, 0])
    lean = np.arctan2(neck[:, 0] - chest[:, 0], chest[:, 1] - neck[:, 1])
    yaw, _, roll = np.deg2rad(smooth(ref["torso_angles"], 1.5)).T
    # At the cross-body reach, the far shoulder projects behind the near
    # shoulder. Bound apparent 2D rotation while retaining the actual lean.
    angle = 0.183 * np.tanh(
        (0.41 * (shoulder - 0.027) + 0.30 * (lean - 0.041) + 0.42 * (roll - 0.02))
        / 0.183
    )
    scale = 1 + 0.044 * np.tanh((0.772 - neck[:, 2]) / 0.112)
    x = 171 * np.tanh((neck[:, 0] - 610) / 216)
    y = 66 * np.tanh((neck[:, 1] - 380) / 96)
    c, s = scale * np.cos(angle), scale * np.sin(angle)
    # A shared collar space for the head, both arms, sleeves and both gloves.
    frame = np.stack(
        [
            c,
            s,
            0 * c,
            -s,
            c,
            0 * c,
            483 + x - 483 * c + 641 * s,
            641 + y - 483 * s - 641 * c,
            1 + 0 * c,
        ],
        axis=-1,
    )
    # Retarget the projected middle and lower spine separately. Blend the
    # belt toward the pelvis and allow a small, damped delay on reversals.
    cx = 171 * np.tanh((chest[:, 0] - 602) / 216)
    cy = 59 * np.tanh((chest[:, 1] - 595) / 112)
    wx = 168 * np.tanh((0.74 * waist[:, 0] + 0.26 * hip[:, 0] - 597) / 222)
    wy = 52 * np.tanh((0.74 * waist[:, 1] + 0.26 * hip[:, 1] - 747) / 140)

    def bend(u, v, rest, width, height):
        dx = u - x + s * rest
        dy = v - y - (c - 1) * rest
        return width * np.tanh(dx / width), height * np.tanh(dy / height)

    chest_x, chest_y = bend(cx, cy, 157, 33, 18)
    waist_x, waist_y = bend(wx, wy, 335, 60, 31)
    spine = smooth(np.stack([chest_x, chest_y, waist_x, waist_y], axis=-1), 1.3)
    # Turn around the vertical axis changes the visible width of the bodice.
    turn = np.clip(yaw - 0.02, -0.39, 0.39)
    return frame, spine, angle, turn


def retarget(ref, frame):
    yaw, pitch, roll = smooth(ref["angles"], 1.12).T
    neck = ref["neck"][:, :2]
    sway = smooth((neck[:, 0] - 610) / 102, 2.1)
    bob = smooth((neck[:, 1] - 380) / 35, 1.65)
    x = 28 * np.tanh(((yaw - 12.3) * 1.92 + 4 * sway) / 29)
    y = 22 * np.tanh(((pitch + 0.4) * 4.2 - 6 * bob) / 22)
    tilt = np.deg2rad((roll - 6.65) * 0.96)
    tx = 9 * np.tanh(sway)
    ty = 8 * np.tanh(bob)
    pose = np.stack([x, y, tilt, tx, ty], -1)
    arms = []
    for s, key in enumerate(("R", "L")):
        sign = 1 - s * 2
        shoulder = np.array(arm_parts.ANCHORS[key][0], float)
        upper = ref["elbow"][:, s, :2] - ref["shoulder"][:, s, :2]
        local = ref["hand"][:, s, 0, :2] - neck
        z = ref["hand"][:, s, 0, 2:3]
        # Keep turns of the wrist relative to its own side, including
        # the cross-body sweep where the hands trade screen positions.
        wrist = np.array([483.0, 606.0]) + local * [1.14, 1.22]
        wrist[:, 0] += 32 * sign + tx + 60 * tilt
        wrist[:, 1] += ty
        wrist = smooth(wrist, 0.82)
        # Keep the sweep inside the wider portrait framing even where the
        # original camera had already lost the fingertips to the side.
        spread = wrist[:, 0] - 481
        wrist[:, 0] = 481 + np.sign(spread) * (
            np.minimum(abs(spread), 408)
            + 142 * np.tanh(np.maximum(abs(spread) - 408, 0) / 165)
        )
        reach = wrist - shoulder
        wrist = shoulder + reach * np.minimum(1, 593 / np.maximum(1, length(reach)))
        upper = smooth(upper, 1)
        ulen = length(upper)
        elbow = shoulder + upper / np.maximum(ulen, 1) * np.clip(ulen * 1.10, 167, 288)
        # Constrain the forearm projection by rotating the upper arm towards
        # the target on large reaches. Use the projected elbow for the bend side.
        delta = wrist - shoulder
        span = np.maximum(length(delta), 0.001)
        d = delta / span
        e = elbow - shoulder
        c = (length(e) ** 2 + span**2 - 365**2) / (2 * span)
        bend = e - (e * d).sum(-1, keepdims=True) * d
        hit = (
            shoulder
            + c * d
            + bend
            / np.maximum(length(bend), 0.01)
            * np.sqrt(np.maximum(0, length(e) ** 2 - c**2))
        )
        k = saturate((length(elbow - wrist) - 345) / 46)
        elbow = smooth(elbow + (hit - elbow) * k, 1.1)
        a = wrist - elbow
        # When a pointing arm is foreshortened, Cartesian interpolation can
        # flip the cuff through the elbow. Smooth the unwrapped bearing and
        # keep a visible, rounded cuff instead of a zero-length segment.
        angle = np.unwrap(np.arctan2(a[:, 1], a[:, 0]))
        size = length(a)
        turn = saturate((253 - size) / 115)
        theta = angle[:, None] + turn * (smooth(angle, 2.18) - angle)[:, None]
        unit = np.concatenate([np.cos(theta), np.sin(theta)], axis=1)
        offset = unit * (120 + np.logaddexp(0, (size - 120) / 14) * 14) - a
        elbow -= 0.25 * offset
        wrist += 0.75 * offset
        # Perspective is already present in projected glove vertices.
        scale = np.clip(0.93 + 0.60 * (z - 0.65), 0.67, 1.02)
        scale -= 0.04 * saturate((local[:, 1:2] - 220) / 100)
        # Use a less extreme perspective than the wide-angle source when
        # open hands approach the camera at the very edge of the frame.
        outside = saturate((abs(wrist[:, 0:1] - 481) - 345) / 161)
        scale *= 1 - 0.32 * outside * saturate((0.52 - z) / 0.16)
        edge = saturate((abs(wrist[:, 0:1] - 481) - 419) / 112) * saturate(
            (wrist[:, 1:2] - 600) / 230
        )
        shift = np.sign(wrist[:, 0:1] - 481) * 108 * edge
        elbow[:, 0:1] -= shift * 0.62
        wrist[:, 0:1] -= shift
        # Finger contact with the face is preserved at the original beats.
        arms.append(np.concatenate([elbow, wrist, scale, z], axis=1))
    arms = np.stack(arms, axis=1)
    # Keep the outer fingers inside the stage on the broadest lateral reach.
    # Move the elbow with the hand so the correction does not fold the sleeve.
    with np.load(DATA / "手套.npz") as mesh:
        relative = mesh["verts"][:, :, :, :2] - mesh["wrist"][:, :, None, :2]
    hand = arms[:, :, None, 2:4] + relative * arms[:, :, None, 4:5]
    xs = (
        hand[..., 0] * frame[:, None, None, 0]
        + hand[..., 1] * frame[:, None, None, 3]
        + frame[:, None, None, 6]
    )
    for side in (0, 1):
        left, right = xs[:, side].min(-1), xs[:, side].max(-1)
        travel = maximum_filter1d(np.maximum(0, -274 - left), 9) - maximum_filter1d(
            np.maximum(0, right - 1236), 9
        )
        travel = smooth(travel, 2.1)
        arms[:, side, 0] += travel * 0.53
        arms[:, side, 2] += travel
    return pose, arms


def layers():
    rig = Rig()
    pieces = arm_parts.split(rig.art, m.make_texture)
    result = []
    for name, scope, tex, grid in rig.layers:
        if name == "上身":
            tex = pieces.pop(name)
            x, y = tex[1][:, :, 0], tex[1][:, :, 1]
            grid = np.stack(
                [np.stack(Pose.outfit(p, x, y), -1) for p in rig.poses]
            ).astype("<f4")
        if name in ("微笑", "眉R", "眉L"):
            is_mouth = name == "微笑"
            px, py = (8, 16) if is_mouth else (6, 12)
            buf, vec = tex
            x, y = vec[0, 0, :2] + 1.5
            rgba = buf[2:-2, 2:-2].copy()
            rgba[:, :, :3] /= np.maximum(0.00001, rgba[:, :, 3:])
            rgba[:, :, 3] *= 255
            expanded = np.pad(
                np.clip(rgba + 0.5, 0, 255).astype("uint8"),
                ((py, py), (px, px), (0, 0)),
            )
            tex = m.make_texture(expanded, x - px, y - py, 4)
            grid = rig.reg.mesh(
                tex[1], "MouthBase" if is_mouth else "Brow" + name[-1]
            ).astype("<f4")
        result.append((name, scope, tex, grid))
    for name, tex in pieces.items():
        grid = np.repeat(tex[1][None, :, :, :2], 9, axis=0).astype("<f4")
        result.append((name, "outfit", tex, grid))
    return [build.layer(*item) for item in result]


def package(*, decisions=None, report=None, base=None, renderer=None):
    with np.load(DATA / "关节.npz") as joints:
        ref = dict(joints)
    frame, spine, roll, turn = torso_motion(ref)
    pose, arms = retarget(ref, frame)
    # Head rotation was measured in camera space. Remove its inherited
    # parent rotation here so a lean does not rotate the face twice.
    pose[:, 2] -= 0.82 * roll
    assert len(pose) == 635 and np.isfinite(arms).all()
    if base is not None and (base["root"] != frame.round(8).tolist()
                             or base["arms"] != arms.round(4).tolist()):
        raise ValueError("Hand-only rebuild needs identical body and wrist tracks")
    # Keep the packed palm bearing aligned with the rotated glove.
    hand = ref["hand"]
    path = DATA / "手套.npz"
    selection = hand_select.evaluate(
        path, hand, ref["elbow"], arms,
        json.loads(decisions.read_text(encoding="utf-8")) if decisions else None,
        renderer,
    )
    palms = glove_turn.palm_offsets(hand, selection.turns)
    gloves = glove_pack.pack(path, arms, selection=selection, hand=hand)
    if report is not None:
        report.parent.mkdir(exist_ok=True, parents=True)
        report.write_text(json.dumps(selection.report, indent=2) + "\n", encoding="utf-8")
    angles = np.arctan2(palms[..., 1], palms[..., 0]).round(5).tolist()
    if base is not None:
        # A platform-dependent audio decoder must not alter the lip tracks
        # while reviewing hands. Keep every other model field byte-equivalent.
        return dict(base, palmAngles=angles, gloves=gloves)
    expr = {
        name: ref[name].astype(float).round(5).tolist()
        for name in "blink pout mouth smile laugh wow brow_up brow_worry cheek lidup u".split()
    }
    expr["eyes"] = {
        str(int(part["num"])): {
            "x": part["x"],
            "y": part["y"],
            "image": build.encode_png((m.src / part["file"]).read_bytes()),
        }
        for part in m.meta
        if 36 <= int(part["num"]) <= 53 or 58 <= int(part["num"]) <= 62
    }
    return dict(
        palmAngles=angles,
        layers=layers(),
        poses=pose.round(6).tolist(),
        root=frame.round(8).tolist(),
        spine=spine.round(5).tolist(),
        turn=turn.round(6).tolist(),
        arms=arms.round(4).tolist(),
        anchors=[arm_parts.ANCHORS[k] for k in ("R", "L")],
        reference=expr,
        gloves=gloves,
        lines=spoken.pack(m.ASSETS / "Voice"),
        sound="data:audio/mp4;base64," + base64.b64encode(SOUND.read_bytes()).decode(),
    )


def write(model, target=TARGET):
    scripts = [
        (here / f).read_text(encoding="utf-8")
        for f in (
            "springs.js",
            "expressions.js",
            "speech.js",
            "gloves.js",
            "elbow.js",
            "hands_drag.js",
            "mesh.js",
            "airflow.js",
            "hair_contact.js",
            "dance.js",
        )
    ]
    page = (
        (here / "dance.html")
        .read_text(encoding="utf-8")
        .replace("/*SCRIPTS*/", "\n".join(scripts))
    )
    content = json.dumps(
        model, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    ).replace("<", "\\u003c")
    target.parent.mkdir(exist_ok=True, parents=True)
    target.write_text(
        page.replace("__MODEL__", content), encoding="utf-8", newline="\n"
    )
    print(target.name, target.stat().st_size, flush=True)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--hands-only", action="store_true", help="reuse the current non-hand tracks")
    parser.add_argument("--hand-report", type=Path, help="write offline per-clip diagnostics")
    parser.add_argument("--hand-decisions", type=Path, help="reviewed signature and choices JSON")
    parser.add_argument("--hand-model", type=Path, help="rigged hand .blend for per-frame 3D fists (needs --blender-python)")
    parser.add_argument("--hand-toon", action="store_true", help="keep direct LibHand color on selected elbow and fist clips")
    parser.add_argument("--blender-python", type=Path, help="Python with bpy 4.5, used offline to render the fists")
    args = parser.parse_args()
    if args.hand_toon and not args.hand_model:
        parser.error("--hand-toon requires --hand-model")
    if args.hand_model and not args.blender_python:
        parser.error("--hand-model requires --blender-python")
    base = None
    if args.hands_only:
        from compare_hands import model

        base = model(TARGET.read_text(encoding="utf-8"))
    renderer = None
    if args.hand_model:
        import hand_direct

        renderer = hand_direct.Renderer(args.hand_model, args.blender_python, here.parent / ".hand-cache",
                                        toon=args.hand_toon)
    write(package(decisions=args.hand_decisions, report=args.hand_report, base=base, renderer=renderer))
