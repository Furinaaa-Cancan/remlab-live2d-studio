"""Character avatars for the toolbar and the character chooser.

Square crops around each face from the player's preview images, kept
transparent outside her (the toolbar draws the round backdrop):

    python3 tools/make_avatars.py   ->  assets/avatar-<id>.png (256×256)
"""
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent.parent
PLAYER = HERE.parent / '01_Player'
# id: (preview image, face centre x, y, side) in the image's pixels.
CROPS = {
    'sandrone': ('Live.webp', 402, 400, 470),
    'columbina': ('Columbina.webp', 470, 410, 500),
}

for name, (file, cx, cy, side) in CROPS.items():
    image = Image.open(PLAYER / file).convert('RGBA')
    box = (cx - side // 2, cy - side // 2, cx + side // 2, cy + side // 2)
    out = Image.new('RGBA', (side, side), (0, 0, 0, 0))
    out.alpha_composite(image.crop(box))
    out = out.resize((256, 256), Image.LANCZOS)
    out.save(HERE / 'assets' / f'avatar-{name}.png', optimize=True)
    print(name, box)
