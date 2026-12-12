"""Prepare offline hand candidates without modifying the player or approvals."""

import argparse
import json
from pathlib import Path

import cv2
import numpy as np

import dance
import glove_pack
import glove_render
import hand_select
from hand_quality import paths, silhouette_delta


def sheet(target, rows):
    """Contact sheet of local paths before sleeve clipping. Same camera per row."""
    w, h = 320, 260
    labels = ("A  Original pose", "B  Mapped", "C  Cycles + ink")
    columns = len(rows[0][1])
    canvas = np.full((h * len(rows) + 44, w * columns, 3), (53, 44, 53), np.uint8)

    def label(text, origin):
        cv2.putText(canvas, text, origin, cv2.FONT_HERSHEY_SIMPLEX, .59,
                    (231, 217, 230), 1, cv2.LINE_AA)

    for j in range(columns):
        label(labels[j], (w * j + 16, 28))
    for i, (name, cels) in enumerate(rows):
        y = 44 + i * h
        data = [list(paths(cel)) for cel in cels]
        pts = np.concatenate([p for body, _, _ in data for p in body])
        scale = np.min((w - 36, h - 42) / np.maximum(np.ptp(pts, axis=0), 1))
        center = (pts.min(0) + pts.max(0)) / 2
        for j, groups in enumerate(data):
            x = j * w
            tile = canvas[y:y + h, x:x + w]
            tile[:] = (74, 65, 75) if (i + j) % 2 else (68, 59, 69)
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
            label(name, (x + 12, y + 24))
    if not cv2.imwrite(str(target), canvas):
        raise OSError(target)


def review(folder, python=None):
    folder.mkdir(parents=True, exist_ok=True)
    with np.load(dance.DATA / "关节.npz") as joints:
        ref = dict(joints)
    hand = ref["hand"]
    _, arms = dance.retarget(ref, dance.torso_motion(ref)[0])
    source = dance.DATA / "手套.npz"
    auto = hand_select.evaluate(source, hand, ref["elbow"], arms)
    report = auto.report
    signature, clips = report["signature"], report["clips"]
    original = hand_select.Selection(np.tile(np.eye(3), (len(hand), 2, 1, 1)), [False] * 2, {})
    choices = {k: "mapped" for k, c in clips.items() if c["mapped"] is not None}
    mapped = hand_select.evaluate(source, hand, ref["elbow"], arms,
                                  dict(signature=signature, choices=choices))
    # Only prepare surfaces for the review set, never render all 1,270 images.
    frames = sorted({i for c in clips.values() for i in range(c["first"], c["last"] + 1)})

    def projections(plan):
        return [dict(zip(frames, inputs, strict=True))
                for inputs, _ in glove_pack.surfaces(source, arms, frames, plan, hand)]

    before, after = projections(original), projections(mapped)
    highlights = []
    for key, clip in clips.items():
        s = "RL".index(key[0])
        tag = key.replace(":", "-")
        numbers = range(clip["first"], clip["last"] + 1)
        rows = [(f"{key[0]} {n}", [glove_pack._trace(before[s][n])]) for n in numbers]
        if clip["mapped"] is not None:
            for n, (_, row) in zip(numbers, rows):
                row.append(glove_pack._trace(after[s][n]))
        if python and clip["render_candidate"]:
            rasters = [glove_pack._raster(after[s][n], sampling=1.5) for n in numbers]
            rendered = glove_render.render(python, rasters)
            deltas, cache = {}, {}
            for n, (_, row), image in zip(numbers, rows, rendered, strict=True):
                cel = glove_pack._trace(after[s][n], image, sampling=1.5)
                deltas[n] = silhouette_delta(row[1], cel)
                row.append(cel)
                cache[str(n)] = cel
            clip["silhouette"] = deltas
            if all(d["safe"] for d in deltas.values()):
                target = folder / f"{tag}.npz"
                np.savez_compressed(target, **cache)
                clip["approval"] = hand_select.cache_token(signature, key, target.read_bytes())
            else:
                clip["rejected"] = [n for n, d in deltas.items() if not d["safe"]]
            highlights.append(rows[clip["key"] - clip["first"]])
        sheet(folder / f"{tag}.png", rows)
        print(key, clip["reason"], "rejected:", clip.get("rejected", []), flush=True)
    if highlights:
        sheet(folder / "contacts.png", highlights)
    (folder / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    # A rerun must not replace the artist's choices or renew stale approvals.
    template = dict(signature=signature, choices={})
    (folder / "template.json").write_text(json.dumps(template, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=dance.here.parent / ".hand-review")
    parser.add_argument("--blender-python", type=Path, help="Python executable with bpy 4.5")
    args = parser.parse_args()
    review(args.out, args.blender_python)
