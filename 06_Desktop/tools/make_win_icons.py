"""Windows icons, from the artwork the Mac app already uses.

    python3 tools/make_win_icons.py

    assets/AppIcon.ico     the app and its installer: AppIcon.png without the
                           empty margin that macOS icons keep around the square
    assets/tray-white.ico  the moon of the menu-bar icon, for a dark taskbar
    assets/tray-dark.ico   the same moon for a light taskbar

Needs Pillow.
"""
from pathlib import Path

from PIL import Image

from make_tray_icon import icon as moon

ASSETS = Path(__file__).resolve().parent.parent / 'assets'


def save(path, frames):
    frames = sorted(frames, key=lambda f: f.width, reverse=True)
    frames[0].save(path, format='ICO', sizes=[f.size for f in frames], append_images=frames[1:])
    print('wrote', path, [f.width for f in frames])


def tinted(size, colour):
    out = Image.new('RGBA', (size, size), colour + (0,))
    out.putalpha(moon(size).getchannel('A'))
    return out


if __name__ == '__main__':
    art = Image.open(ASSETS / 'AppIcon.png').convert('RGBA').crop((88, 88, 936, 936))
    save(ASSETS / 'AppIcon.ico', [art.resize((s, s), Image.LANCZOS) for s in (16, 20, 24, 32, 40, 48, 64, 128, 256)])
    for name, colour in (('tray-white', (255, 255, 255)), ('tray-dark', (32, 32, 36))):
        save(ASSETS / f'{name}.ico', [tinted(s, colour) for s in (16, 20, 24, 28, 32, 40, 48)])
