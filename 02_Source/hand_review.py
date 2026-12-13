"""Offline contact sheets for hand decisions. Never writes the player or approvals."""

import argparse
from base64 import b64decode
import json
from pathlib import Path

import cv2
import numpy as np

import dance
import glove_pack
import hand_direct
import hand_select
from hand_quality import paths


def sheet(target, rows, labels):
    """Local-path contact sheet before sleeve clipping. Every row shares one frame."""
    w, h = 300, 260
    columns = len(labels)
    canvas = np.full((h * len(rows) + 44, w * columns, 3), (53, 44, 53), np.uint8)

    def label(text, origin):
        cv2.putText(canvas, text, origin, cv2.FONT_HERSHEY_SIMPLEX, .55,
                    (231, 217, 230), 1, cv2.LINE_AA)

    for j, text in enumerate(labels):
        label(text, (w * j + 12, 28))
    for i, (name, cels, render) in enumerate(rows):
        y = 44 + i * h
        data = [list(paths(cel)) for cel in cels]
        pts = np.concatenate([p for body, _, _ in data for p in body])
        scale = np.min((w - 36, h - 42) / np.maximum(np.ptp(pts, axis=0), 1))
        center = (pts.min(0) + pts.max(0)) / 2
        for j, groups in enumerate(data):
            tile = canvas[y:y + h, j * w:(j + 1) * w]
            tile[:] = (74, 65, 75) if (i + j) % 2 else (68, 59, 69)
            if render and j == columns - 1:
                src = cv2.imdecode(np.frombuffer(b64decode(render["png"]), np.uint8), -1)
                x0, y0, width, height = render["rect"]
                x1, y1 = (np.array([x0, y0]) - center) * scale + (w/2, h/2 + 10)
                transform = np.array([[width*scale/src.shape[1], 0, x1], [0, height*scale/src.shape[0], y1]])
                img = cv2.warpAffine(src, transform, (w, h))
                alpha = img[:, :, 3:] / 255.
                tile[:] = img[:, :, :3] * alpha + tile * (1 - alpha)
                label(name, (j * w + 12, y + 24))
                continue
            for k, group in enumerate(groups):
                if not group:
                    continue
                polys = [np.rint((p - center) * scale + (w / 2, h / 2 + 10)).astype(np.int32)
                         for p in group]
                if k != 2:
                    cv2.fillPoly(tile, polys, [(249, 250, 255), (165, 224, 255)][k], cv2.LINE_AA)
                color = [(59, 56, 98), (77, 121, 183), (103, 88, 135)][k]
                cv2.polylines(tile, polys, k != 2, color,
                              max(1, round((2, 1.26, 1.56)[k] * scale)), cv2.LINE_AA)
            label(name, (j * w + 12, y + 24))
    if not cv2.imwrite(str(target), canvas):
        raise OSError(target)


def review(folder, renderer=None, force=False):
    folder.mkdir(parents=True, exist_ok=True)
    with np.load(dance.DATA / "关节.npz") as joints:
        ref = dict(joints)
    hand = ref["hand"]
    _, arms = dance.retarget(ref, dance.torso_motion(ref)[0])
    source = dance.DATA / "手套.npz"
    flat = hand_select.evaluate(source, hand, ref["elbow"], arms)
    chosen = hand_select.evaluate(source, hand, ref["elbow"], arms, None, renderer)
    clips = chosen.report["clips"]
    if force and renderer is not None:
        forced = {k: "model" for k, c in clips.items() if c["name"] == "model-run"
                  and c["selected"] != "model" and c["reason"] != "2d-clip"}
        chosen = hand_select.evaluate(source, hand, ref["elbow"], arms,
                                      dict(signature=chosen.report["signature"], choices=forced), renderer)
        clips = chosen.report["clips"]
    original = hand_select.Selection(np.tile(np.eye(3), (len(hand), 2, 1, 1)), [False] * 2, {})
    frames = sorted({i for c in clips.values() for i in range(c["first"], c["last"] + 1)})

    def surfaces(plan):
        return [dict(zip(frames, inputs, strict=True))
                for inputs, _ in glove_pack.surfaces(source, arms, frames, plan, hand)]

    before, after = surfaces(original), surfaces(flat)
    columns = ("A  original 2D", "B  2D fixes", "C  selected")
    highlights = []
    for key, clip in clips.items():
        s = "RL".index(key.split(":")[-2])
        numbers = list(range(clip["first"], clip["last"] + 1))
        step = max(1, len(numbers) // 6)
        rows = []
        for n in sorted(set(numbers[::step]) | {clip.get("key", numbers[len(numbers)//2])}):
            row = [glove_pack._trace(before[s][n]), glove_pack._trace(after[s][n])]
            row.append(chosen.models[s, n][0] if (s, n) in chosen.models else row[1])
            rows.append((f"{'RL'[s]} {n}", row, chosen.renders.get((s, n))))
        sheet(folder / f"{key.replace(':', '-')}.png", rows, columns)
        if clip["name"] == "model-run":
            highlights.append(rows[len(rows) // 2])
        print(key, clip["selected"], clip["reason"], flush=True)
    if highlights:
        sheet(folder / "contacts.png", highlights, columns)
    (folder / "report.json").write_text(json.dumps(chosen.report, indent=2) + "\n", encoding="utf-8")
    # Reviewer overrides are explicit, never regenerated, and tied to this signature.
    template = dict(signature=chosen.report["signature"], choices={})
    (folder / "template.json").write_text(json.dumps(template, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=dance.here.parent / ".hand-review")
    parser.add_argument("--hand-model", type=Path)
    parser.add_argument("--hand-toon", action="store_true")
    parser.add_argument("--blender-python", type=Path)
    parser.add_argument("--force-model", action="store_true",
                        help="diagnostic: also show runs the gates rejected")
    args = parser.parse_args()
    if args.hand_toon and not args.hand_model:
        parser.error("--hand-toon requires --hand-model")
    if args.hand_model and not args.blender_python:
        parser.error("--hand-model requires --blender-python")
    renderer = None
    if args.hand_model:
        renderer = hand_direct.Renderer(args.hand_model, args.blender_python, dance.here.parent / ".hand-cache",
                                        toon=args.hand_toon)
    review(args.out, renderer, args.force_model)
