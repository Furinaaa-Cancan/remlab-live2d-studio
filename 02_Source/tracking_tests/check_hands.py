"""Measure 2D errors against visible fingertips in the project's human reference.
Run from the repository root. No media is embedded in the test or sent off-device.
"""

import argparse
import base64
import csv
import hashlib
from pathlib import Path

import cv2
import numpy as np
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REFERENCE = ROOT.parent / "02_AI语音/B站创作/20261127_桑多涅_头好痒/参考/原片.mp4"
SHA = "857f006abf2a54b377c572ea54392483b935a878178490ddec523e6afa4043ff"
DIGITS = ["thumb", "index", "middle", "ring", "pinky"]


def read_labels():
    labels = {}
    with (HERE / "hand_tips.csv").open() as file:
        for row in csv.DictReader(file):
            hands = labels.setdefault(int(row["frame"]), {})
            tips = hands.setdefault(row["side"], [])
            tips.append((row["finger"], int(row["x"]), int(row["y"])))
    return labels


def replay(browser, path, delegate, assist, test_frames, player):
    page = browser.new_page()
    page.goto(player.resolve(strict=True).as_uri(), timeout=90000)
    actual = page.evaluate(
        """async delegate=>{
        window.engine=HandEngine.create();
        window.solver=HandTracking.create();
        window.withoutBody=HandTracking.create();
        const {delegate:backend}=await engine.load(delegate);
        window.runFrame=async ([source,i,assist,test])=>{
          const img=new Image();
          img.src='data:image/png;base64,'+source;
          await img.decode();
          const t=1+i*1000/60;
          const {candidates,ms}=await engine.detect(img,t,{assist});
          const {hands}=solver.update(candidates,t,img.width,img.height);
          const real=hands.filter(h=>!h.held);
          const ab=withoutBody.update(candidates.map(c=>({...c,body:null})),t,img.width,img.height);
          const comparison=ab.hands.filter(h=>!h.held).map(h=>({side:h.side,x:h.raw[0].x}));
          return {ms,n:real.length,hands:test?real:[],comparison:test?comparison:[]};
        };
        return backend;
    }""",
        delegate,
    )
    cap = cv2.VideoCapture(str(path))
    assert cap.isOpened() and abs(cap.get(cv2.CAP_PROP_FPS) - 60) < 0.01
    results = []
    challenges = {190, 207, 223, 244}
    for i in range(635):
        ok, frame = cap.read()
        assert ok and frame.shape == (720, 1280, 3), i
        ok, buf = cv2.imencode(".png", frame, [cv2.IMWRITE_PNG_COMPRESSION, 1])
        assert ok
        data = base64.b64encode(buf).decode("ascii")
        results.append(
            page.evaluate(
                "args=>runFrame(args)",
                [data, i, assist, i in test_frames or i in challenges],
            )
        )
    cap.release()
    page.close()
    print(
        f"{actual}, assist={assist}, {len(results)} frames, no-hand frame 30: {results[30]['n']} hands"
    )
    print(
        "Foreshortened index fingers (frame, detected hands, index marked open):",
        [
            (
                i,
                results[i]["n"],
                sum(h["fingers"][1]["state"] == "open" for h in results[i]["hands"]),
            )
            for i in sorted(challenges)
        ],
    )
    return results


def report(labels, results):
    # Match by image side, independently of anatomical handedness. When one
    # hand is missing, match that detection to the closer group of target tips.
    errors = {"raw": [], "points": []}
    counts = {"hands": 0, "extended": 0, "gesture": 0}
    sided = {"with_pose": 0, "without_pose": 0}
    for frame, expected in labels.items():
        found = sorted(results[frame]["hands"], key=lambda h: h["raw"][0]["x"])
        groups = [expected["left"], expected["right"]]
        if len(found) == 1:
            x = found[0]["raw"][0]["x"] * 1280
            groups = [min(groups, key=lambda g: abs(np.mean([p[1] for p in g]) - x))]
        # These specific manually labelled poses show a facing performer
        # with uncrossed arms. This mapping is only ground truth for scoring.
        for row in results[frame]["comparison"]:
            group = min(
                expected,
                key=lambda side: abs(
                    np.mean([p[1] for p in expected[side]]) - row["x"] * 1280
                ),
            )
            sided["without_pose"] += row["side"] == (
                "Right" if group == "left" else "Left"
            )
        for hand, tips in zip(found, groups):
            sided["with_pose"] += hand["side"] == (
                "Right" if tips is expected["left"] else "Left"
            )
            counts["hands"] += 1
            unordered = tips[0][0] == "unknown"
            ids = [1, 2] if unordered else [DIGITS.index(p[0]) for p in tips]
            target = np.array([p[1:] for p in tips])
            counts["extended"] += sum(
                hand["fingers"][j]["state"] == "open" for j in ids
            )
            counts["gesture"] += hand["instant"] == ("victory" if unordered else "palm")
            for key in errors:
                pts = [hand[key][4 * j + 4] for j in ids]
                pred = np.array([[p["x"] * 1280, p["y"] * 720] for p in pts])
                delta = np.linalg.norm(pred - target, axis=1)
                if unordered:
                    swapped = np.linalg.norm(pred[::-1] - target, axis=1)
                    if swapped.sum() < delta.sum():
                        delta = swapped
                errors[key].extend(delta)
        print(
            frame,
            [
                (h["side"], h["instant"], "extra" if h["extra"] else "main")
                for h in found
            ],
        )
    print("Correct arm assignments /10 in labelled poses", sided)
    print("Detected hands /10, extended fingers /32, instantaneous poses /10", counts)
    for key, e in errors.items():
        print(
            key,
            "measured",
            len(e),
            "within 20 px /32",
            sum(v <= 20 for v in e),
            "median/p90/max px",
            np.percentile(e, [50, 90, 100]).round(1) if e else "n/a",
        )
    print(
        "Inference median/p95 ms (first 5 excluded)",
        np.percentile([r["ms"] for r in results[5:]], [50, 95]).round(1),
    )
    assert len(results) == 635 and counts["hands"] > 0, "No hands in the reference clip"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", type=Path, default=REFERENCE)
    parser.add_argument("--player", type=Path, default=ROOT / "01_Player/HandTest.html")
    parser.add_argument("--cpu", action="store_true")
    parser.add_argument("--no-assist", action="store_true")
    args = parser.parse_args()
    if hashlib.sha256(args.video.read_bytes()).hexdigest() != SHA:
        raise ValueError("These labels require the unmodified reference clip.")
    labels = read_labels()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--use-angle=metal", "--enable-gpu"])
        result = replay(
            browser,
            args.video,
            "CPU" if args.cpu else "GPU",
            not args.no_assist,
            labels,
            args.player,
        )
        browser.close()
    report(labels, result)
