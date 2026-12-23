"""Pack the pictures and recorded readings behind the poster's system figures.

Run once on the machine that holds the recordings; the results live in
03_Assets/Workflow, so building the site does not need any of the inputs.

    python3 workflow_system.py RAW

RAW holds the captures: `hero5.png` (Figure 2 at the 103-part stage),
`p_sand.png` and `p_colu.png` (the two live pages), `portrait.png`
(05_Artwork), `qa1.jpg` (a check sheet from 08_Batch), `k21.9.png`, `k25.6.png`,
`k52.6.png` (desktop app), `laugh.png` and `story-0.png` (frames of the
two recordings), and in the
parent folder `face.mp4`, `story.mp4`, `wind.mp4`, `readings.json`.

`face.mp4` replays one recorded run of the face algorithm. The performer is a
rendered GNM head, so no photograph of a person appears. Each frame shows the
head with the 478 landmarks MediaPipe found on it, the head rebuilt from the
solved actions, and Sandrone. `readings.json` holds the 22 readings and the
emotions of the same run, the solver steps of one frame, and the anger readings
for a flash and a held scowl.
"""

import json
import subprocess
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "03_Assets/Workflow"

def save(im, name, width=None, quality=86):
    im = im.convert("RGB")
    if width and im.width > width:
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    im.save(OUT / f"{name}.webp", "WEBP", quality=quality, method=6)
    print(name, im.size, (OUT / f"{name}.webp").stat().st_size // 1024, "KB")


def square(im, box, size=640):
    return im.convert("RGB").crop(box).resize((size, size), Image.LANCZOS)


def main(raw):
    raw = Path(raw)
    # Figure 1: one square per stage.
    portrait = Image.open(raw / "portrait.png")
    w = portrait.width
    save(square(portrait, (0, 0, w, w)), "sys-1", quality=88)

    hero = Image.open(raw / "hero5.png")
    k = hero.width / 1500
    save(square(hero, tuple(round(v * k) for v in (478, 50, 1118, 690))), "sys-2", quality=88)

    nine = Image.open(OUT / "nine.jpg")
    sheet = Image.new("RGB", (642, 642), "white")
    for r in range(3):
        for c in range(3):
            cell = nine.crop((c * 640 + 158, r * 360 + 2, c * 640 + 514, r * 360 + 358))
            # The view name is printed in the corner of each source cell.
            cell.paste(cell.getpixel((60, 4)), (0, 0, 62, 62))
            sheet.paste(cell.resize((212, 212), Image.LANCZOS), (c * 215, r * 215))
    save(sheet, "sys-3")

    frame = Image.open(raw / "laugh.png").convert("RGB")
    s = frame.height
    half = Image.new("RGB", (s, s))
    half.paste(frame.crop((0, 0, s // 2, s)), (0, 0))
    half.paste(frame.crop((2 * s + s // 2, 0, 3 * s, s)), (s // 2, 0))
    save(half, "sys-4", quality=88)

    # Stills under the two recordings, shown until the video is ready.
    for n in range(3):
        save(frame.crop((n * s, 0, (n + 1) * s, s)), f"face-{n + 1}", 520)
    save(Image.open(raw / "story-0.png"), "story-0", 1100)
    save(Image.open(raw / "wind-0.png"), "wind-0", 1500)

    desk = Image.open(raw / "k21.9.png")
    save(square(desk, (1370, 0, 3226, 1856)), "sys-5")

    # Desktop app, cut above the film's subtitle.
    save(desk.crop((0, 0, 3840, 1856)), "desk-panel", 1400)
    save(Image.open(raw / "k25.6.png").crop((700, 0, 3540, 1856)), "desk-columbina", 1000)
    save(Image.open(raw / "k52.6.png"), "desk-corner", 1200)

    # Check sheet of one automatic job from the batch workshop.
    # Head and shoulders of each pose; the caption explains the order.
    check = Image.open(raw / "qa1.jpg").convert("RGB")
    w, h = check.width / 3, check.height / 3
    sheet = Image.new("RGB", (1008, 756), "white")
    for i in range(9):
        c, r = i % 3, i // 3
        x, y = c * w + w * .1, r * h + h * .03
        cell = check.crop((round(x), round(y), round(x + w * .8), round(y + w * .6)))
        sheet.paste(cell.resize((332, 249), Image.LANCZOS), (c * 338, r * 253 + 1))
    save(sheet, "batch-sheet")

    # The two live pages.
    save(Image.open(raw / "p_sand.png"), "panel-sandrone", 1400)
    save(Image.open(raw / "p_colu.png"), "panel-columbina", 1400)

    # The tracking figure, one strip per panel. The headings are set in HTML.
    vision = Image.open(ROOT / "00_Start/Figures/Vision.jpg")
    u = vision.width / 900
    for key, top, bottom in (("b", 268, 434), ("c", 489, 659), ("d", 712.6, 900), ("e", 953.4, 1138), ("f", 1193, 1396)):
        save(vision.crop(tuple(round(v * u) for v in (28.6, top, 871.4, bottom))), f"track-{key}", 1400)

    for name, crop, width, crf in (("face", "null", 1560, 27), ("story", "null", 1100, 26),
                                   ("wind", "crop=iw:ih-62:0:62", 1500, 28)):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw.parent / f"{name}.mp4"),
                        "-vf", f"{crop},scale={width}:-2:flags=lanczos", "-c:v", "libx264", "-preset", "slow",
                        "-crf", str(crf), "-pix_fmt", "yuv420p", "-g", "30", "-an",
                        "-movflags", "+faststart", str(OUT / f"{name}.mp4")], check=True)
        print(name, (OUT / f"{name}.mp4").stat().st_size // 1024, "KB")

    data = json.loads((raw.parent / "readings.json").read_text(encoding="utf-8"))
    (OUT / "readings.json").write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1])
