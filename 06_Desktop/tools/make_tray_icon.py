"""Draw the menu-bar icon: a crescent moon and a star, black on transparent.

macOS treats *Template.png as a template image and recolours it for light and
dark menu bars. Run from anywhere: python3 tools/make_tray_icon.py
tools/make_win_icons.py draws the same moon for the Windows taskbar.
"""
from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent.parent / "assets"


def icon(size: int) -> Image.Image:
    k = 8  # supersample, then downscale for clean edges
    s = size * k
    moon = Image.new("L", (s, s), 0)
    d = ImageDraw.Draw(moon)
    d.ellipse((0.08 * s, 0.12 * s, 0.84 * s, 0.88 * s), fill=255)
    d.ellipse((0.30 * s, 0.02 * s, 1.02 * s, 0.74 * s), fill=0)
    # Four-pointed star in the cut-out.
    cx, cy, r, w = 0.72 * s, 0.60 * s, 0.19 * s, 0.055 * s
    d.polygon([(cx, cy - r), (cx + w, cy - w), (cx + r, cy), (cx + w, cy + w),
               (cx, cy + r), (cx - w, cy + w), (cx - r, cy), (cx - w, cy - w)], fill=255)
    alpha = moon.resize((size, size), Image.LANCZOS)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.putalpha(alpha)
    return out


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    icon(18).save(OUT / "trayTemplate.png")
    icon(36).save(OUT / "trayTemplate@2x.png")
    print("wrote", OUT / "trayTemplate.png", OUT / "trayTemplate@2x.png")
