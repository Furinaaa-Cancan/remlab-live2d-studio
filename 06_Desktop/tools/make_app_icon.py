"""Build assets/AppIcon.icns from a transparent capture of the character.

    python3 tools/make_app_icon.py <capture.png>

The capture is the self-check's capture.png (window 600×480 at 2×, pose
"比 V"). Her head is cut out of it and set on a macOS-style rounded square.
Needs Pillow and the system's iconutil.
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent.parent
S = 1024                    # canvas
BOX = (100, 100, 924, 924)  # the rounded square inside the macOS icon grid
RADIUS = 185


def rounded(size, box, radius):
    mask = Image.new('L', size, 0)
    ImageDraw.Draw(mask).rounded_rectangle(box, radius, fill=255)
    return mask


def build(capture):
    art = Image.open(capture).convert('RGBA')
    w, h = art.size
    # Head and shoulders: the face sits a little above the window centre.
    side = round(h * 0.66)
    cx, cy = w // 2, round(h * 0.40)
    head = art.crop((cx - side // 2, cy - side // 2, cx + side // 2, cy + side // 2)).resize((860, 860), Image.LANCZOS)

    icon = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    # Drop shadow under the square.
    shadow = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    shadow.putalpha(rounded((S, S), (BOX[0], BOX[1] + 14, BOX[2], BOX[3] + 14), RADIUS).point(lambda v: v * 0.35))
    icon = Image.alpha_composite(icon, shadow.filter(ImageFilter.GaussianBlur(18)))

    # Night-blue gradient with a soft light behind her head.
    plate = Image.new('RGBA', (S, S))
    top, bottom = (54, 66, 104), (20, 24, 40)
    for y in range(S):
        t = y / (S - 1)
        plate.paste(tuple(round(a + (b - a) * t) for a, b in zip(top, bottom)) + (255,), (0, y, S, y + 1))
    glow = Image.new('L', (S, S), 0)
    ImageDraw.Draw(glow).ellipse((210, 150, 814, 754), fill=120)
    plate = Image.composite(Image.new('RGBA', (S, S), (238, 214, 170, 255)), plate, glow.filter(ImageFilter.GaussianBlur(120)))
    plate.alpha_composite(head, (82, 120))
    mask = rounded((S, S), BOX, RADIUS)
    plate.putalpha(ImageChops.multiply(plate.getchannel('A'), mask))
    icon = Image.alpha_composite(icon, plate)

    # Thin gold rim.
    rim = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(rim).rounded_rectangle(BOX, RADIUS, outline=(214, 178, 104, 230), width=6)
    return Image.alpha_composite(icon, rim)


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    icon = build(sys.argv[1])
    out = HERE / 'assets'
    icon.save(out / 'AppIcon.png')
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        iconset = Path(tmp) / 'AppIcon.iconset'
        iconset.mkdir()
        for size in (16, 32, 128, 256, 512):
            for scale in (1, 2):
                name = f'icon_{size}x{size}{"@2x" if scale == 2 else ""}.png'
                icon.resize((size * scale, size * scale), Image.LANCZOS).save(iconset / name)
        subprocess.run(['iconutil', '-c', 'icns', str(iconset), '-o', str(out / 'AppIcon.icns')], check=True)
    print(out / 'AppIcon.icns')


if __name__ == '__main__':
    main()
