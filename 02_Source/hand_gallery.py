"""Contact sheet of every gesture, captured from the real player: Cancan's original, the 2D fix and now.

Builds two local A/B pages with compare_hands (never touching 01_Player), poses the same frame
in each, and cuts the hand-centred crops. Needs the browser tools of verify_hand_compare.
"""

import argparse
from base64 import b64decode
from pathlib import Path
from tempfile import TemporaryDirectory

import cv2
import numpy as np
from playwright.sync_api import sync_playwright

import compare_hands

BASE = compare_hands.BASE  # Cancan's tip this branch started from
PLAIN_2D = "c02f17b"  # this branch with only the 2D repairs

# (gesture, frame, hand) with hand 0 = R and 1 = L. Covers every shape the take uses,
# each repaired clip, the ending fists and the fingertip frame reported as truncated.
FRAMES = (
    ("open", 60, 0), ("open", 300, 1), ("point", 220, 0), ("point", 200, 1), ("gap", 195, 0),
    ("v", 132, 0), ("v", 132, 1), ("elbow", 153, 0), ("elbow", 153, 1), ("face", 319, 0),
    ("face", 320, 0), ("face", 319, 1), ("fist", 2, 0), ("fist", 3, 1), ("fist", 288, 0),
    ("fist", 378, 1), ("fist", 415, 0), ("fist", 419, 0), ("fist", 419, 1), ("fist", 423, 1),
    ("gap", 428, 1), ("fist", 462, 0), ("end-fist", 588, 0), ("end-fist", 590, 1), ("tips", 69, 0),
)
TILE, GAP, HEAD, ZOOM = 260, 4, 52, .72  # ZOOM: share of each square pane kept around the hand
COLORS = ((89, 68, 55), (105, 84, 100), (89, 92, 23))


def capture(page, target, frames):
    """frames: [(name, n, hand)]. -> {(n, hand): [left crop, right crop]} as BGR squares."""
    page.goto(target.as_uri())
    page.evaluate("Sand.ready")
    page.wait_for_selector("#ab-prev:enabled")
    page.evaluate("Sand.calm(true)")
    canvas = page.locator("#stage canvas")
    found = {}
    for _, n, hand in frames:
        # Pose twice, letting layout settle: the first draw after a view change can use a stale canvas size.
        for _ in range(2):
            png = canvas.evaluate("""(c,[n,side])=>{
                document.querySelector('#stage').dataset.hand=String(side);
                Sand.pose(n);
                return c.toDataURL().split(',')[1];
            }""", [n, hand])
            page.wait_for_timeout(60)
        image = cv2.imdecode(np.frombuffer(b64decode(png), np.uint8), cv2.IMREAD_UNCHANGED)
        alpha = image[:, :, 3:] / 255.0
        image = (image[:, :, :3] * alpha + np.array([242, 238, 233]) * (1 - alpha)).astype(np.uint8)
        height, width = image.shape[:2]
        half = width // 2
        side = round(min(height, half) * ZOOM)
        top, left = (height - side) // 2, (half - side) // 2
        found[n, hand] = [cv2.resize(image[top:top + side, k * half + left:k * half + left + side],
                                     (TILE, TILE), interpolation=cv2.INTER_AREA) for k in (0, 1)]
    return found


def label(canvas, text, origin, scale=.5, color=(255, 255, 255)):
    cv2.putText(canvas, text, origin, cv2.FONT_HERSHEY_SIMPLEX, scale, color, 1, cv2.LINE_AA)


def sheet(columns, frames, titles, rows=None):
    rows = rows or (len(frames) + 1) // 2
    panel = len(titles) * (TILE + GAP) - GAP
    width = 2 * panel + 24
    height = HEAD + rows * (TILE + GAP) + 34
    canvas = np.full((height, width, 3), (245, 248, 249), np.uint8)
    for p in range(2):
        x0 = p * (panel + 24)
        for c, text in enumerate(titles):
            x = x0 + c * (TILE + GAP)
            cv2.rectangle(canvas, (x, 6), (x + TILE - 1, HEAD - 6), COLORS[c % len(COLORS)], -1)
            label(canvas, text, (x + 8, 33), .52)
    for i, (name, n, hand) in enumerate(frames):
        p, row = divmod(i, rows)
        x0, y = p * (panel + 24), HEAD + row * (TILE + GAP)
        for c, crop in enumerate(columns[n, hand]):
            canvas[y:y + TILE, x0 + c * (TILE + GAP):x0 + c * (TILE + GAP) + TILE] = crop
        text = f"{name} {n} {'RL'[hand]}"
        cv2.rectangle(canvas, (x0 + 4, y + 4), (x0 + 14 + 9 * len(text), y + 28), (74, 51, 40), -1)
        label(canvas, text, (x0 + 9, y + 21), .5)
    label(canvas, "Same frame, wrist and framing per row. LibHand 3D Hand Model, Marin Saric, CC BY 3.0.",
          (8, height - 12), .45, (70, 70, 70))
    return canvas


def gallery(base=BASE, plain=PLAIN_2D, frames=FRAMES):
    with TemporaryDirectory(prefix="hand-gallery-") as tmp, sync_playwright() as pw, \
            pw.chromium.launch(args=["--enable-unsafe-swiftshader"]) as browser:
        pages = {}
        for key, rev in (("base", base), ("plain", plain)):
            target = Path(tmp) / f"{key}.html"
            compare_hands.build(rev, "base", target)
            page = browser.new_page(viewport={"width": 1400, "height": 760}, reduced_motion="reduce")
            pages[key] = capture(page, target, frames)
        columns = {k: [pages["base"][k][0], pages["plain"][k][0], pages["base"][k][1]] for k in pages["base"]}
    return sheet(columns, frames, (f"A original {base}", f"B 2D fix {plain}", "C current"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default=BASE)
    parser.add_argument("--plain", default=PLAIN_2D, help="revision with only the 2D repairs")
    parser.add_argument("--out", type=Path, default=compare_hands.ROOT / ".hand-review" / "gallery.png")
    args = parser.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    image = gallery(args.base, args.plain)
    cv2.imwrite(str(args.out), image, [cv2.IMWRITE_JPEG_QUALITY, 88] if args.out.suffix in (".jpg", ".jpeg") else [])
    print(args.out, image.shape)
