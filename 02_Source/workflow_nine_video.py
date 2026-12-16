"""Figure 15 as a looping video: the live player turning the head through the
nine sampled directions, with the current X / Y and a 3 x 3 pad.

The hands are the live player's gloves, the ones drawn during hand capture,
held in the performer's V sign from frame 132 and fed in the same goal format
as the camera pipeline. The packed dance cels are not used.

Local only (needs Playwright and ffmpeg); the poster build copies the result.
Builds 01_Player/Handcap.html with portal.py --hands when it is missing.

    python3 02_Source/workflow_nine_video.py [--frames DIR] [--stills-only]

Writes 03_Assets/Workflow/nine.mp4 (1600 x 900, 30 fps, H.264, no audio) and
the still renders of the nine samples: 03_Assets/Workflow/nine.jpg (English)
and 00_Start/Figures/Nine.jpg (Chinese), each 1920 x 1080.
"""

import argparse
import io
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "03_Assets" / "Workflow" / "nine.mp4"
STILLS = {"en": OUT.with_name("nine.jpg"), "zh": ROOT / "00_Start" / "Figures" / "Nine.jpg"}
PAGE = ROOT / "01_Player" / "Handcap.html"
POSE = 132  # the performer's V sign, both hands
FPS = 30
W, H = 1600, 900
BG = (233, 238, 242)
INK = (38, 47, 58)
MUTE = (120, 131, 143)
RED = (185, 51, 65)

# The tour: front, round the eight outer samples, back to front. Every move
# ends at rest on a sample, so the hair's follow-through is visible there.
NAMES = {
    (-30, 30): "Up-left", (0, 30): "Up", (30, 30): "Up-right",
    (-30, 0): "Left", (0, 0): "Front", (30, 0): "Right",
    (-30, -30): "Down-left", (0, -30): "Down", (30, -30): "Down-right",
}
NAMES_ZH = {
    (-30, 30): "左上", (0, 30): "上", (30, 30): "右上",
    (-30, 0): "左", (0, 0): "正面", (30, 0): "右",
    (-30, -30): "左下", (0, -30): "下", (30, -30): "右下",
}
TOUR = [(0, 0), (30, 0), (30, 30), (0, 30), (-30, 30), (-30, 0),
        (-30, -30), (0, -30), (30, -30), (30, 0), (0, 0)]
HOLD, MOVE = 0.5, 0.75
LOOP = (len(TOUR) - 1) * (HOLD + MOVE)


def smoother(u):
    return u * u * u * (u * (6 * u - 15) + 10)


def pose(t):
    """(X, Y) in degrees at time t within one loop."""
    t %= LOOP
    i, r = divmod(t, HOLD + MOVE)
    a, b = TOUR[int(i)], TOUR[int(i) + 1]
    u = smoother(max(0.0, (r - HOLD) / MOVE))
    return a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u


def fonts():
    bold = ImageFont.truetype("/System/Library/Fonts/HelveticaNeue.ttc", 44, index=1)
    mono = ImageFont.truetype("/System/Library/Fonts/Menlo.ttc", 28)
    small = ImageFont.truetype("/System/Library/Fonts/Menlo.ttc", 19)
    return bold, mono, small


def overlay(frame, t, trail, bold, mono, small):
    x, y = pose(t)
    draw = ImageDraw.Draw(frame)
    # Label as on the still figure: the nearest sample's name, fading out
    # between samples, and the live parameter values.
    near = min(NAMES, key=lambda p: math.hypot(p[0] - x, p[1] - y))
    alpha = max(0.0, 1 - math.hypot(near[0] - x, near[1] - y) / 9)
    if alpha > 0:
        ink = tuple(round(BG[k] + (INK[k] - BG[k]) * alpha) for k in range(3))
        draw.text((56, 44), NAMES[near], font=bold, fill=ink)
    for row, (axis, v) in enumerate((("X", x), ("Y", y))):
        n = round(v)
        draw.text((58, 104 + 38 * row), f"{axis} {n:+d}°".replace("+0°", "0°").replace("-", "−"), font=mono, fill=INK)

    # The pad, drawn four times larger and reduced for smooth edges.
    S, size = 4, 300
    pad = Image.new("RGBA", (size * S, size * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(pad)
    c0, step = 60 * S, 90 * S
    at = lambda px, py: (c0 + (px + 30) / 30 * step, c0 + (30 - py) / 30 * step)
    d.rounded_rectangle((8 * S, 8 * S, (size - 8) * S, (size - 8) * S), 18 * S,
                        fill=(255, 255, 255, 150), outline=(23, 33, 43, 40), width=S)
    for k in (-30, 0, 30):
        d.line([at(-30, k), at(30, k)], fill=(23, 33, 43, 34), width=2 * S)
        d.line([at(k, -30), at(k, 30)], fill=(23, 33, 43, 34), width=2 * S)
    pts = [at(*p) for p in trail]
    for n in range(1, len(pts)):
        a = round(200 * n / len(pts))
        d.line([pts[n - 1], pts[n]], fill=RED + (a,), width=5 * S)
    for p in NAMES:
        cx, cy = at(*p)
        r = 9 * S
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(255, 255, 255, 255),
                  outline=INK + (150,), width=2 * S)
    cx, cy = at(x, y)
    r = 15 * S
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=RED + (255,), outline=(255, 255, 255, 255), width=3 * S)
    pad = pad.resize((size, size), Image.LANCZOS)
    left, top = W - size - 40, 40
    frame.paste(pad, (left, top), pad)
    draw.text((left + size // 2 - 6, top + size + 4), "X", font=small, fill=MUTE)
    draw.text((left - 22, top + size // 2 - 12), "Y", font=small, fill=MUTE)


def _unit(v):
    return v / np.linalg.norm(v)


def hand_goals(model):
    """Camera-style goals for both live gloves in the performer's pose POSE.

    As in hand_capture.js, the palm bases come from the glove rig turned into
    the observed palm frame, and each phalanx keeps the rig's length along the
    observed direction. Positions and elbows follow the dance pose.
    """
    with np.load(ROOT / "03_Assets" / "Motion" / "关节.npz") as data:
        hands = data["hand"][POSE].astype(float)
    # glove_rig._unproject: the performer's pinhole camera.
    hands[..., :2] = (hands[..., :2] - [640, 360]) * hands[..., 2:] / 817.7776
    goals = []
    for side, j in enumerate(hands):
        rest = np.array(model["gloveRig"][side]["joints"])
        y = _unit(j[0] - j[9])
        z = _unit(np.cross((1 - 2 * side) * (j[17] - j[5]), y))
        frame = np.stack([np.cross(y, z), y, z])
        q = np.zeros((21, 3))
        for root in (1, 5, 9, 13, 17):
            q[root] = rest[root] @ frame
            for i in range(root + 1, root + 4):
                q[i] = q[i - 1] + _unit(j[i] - j[i - 1]) * np.linalg.norm(rest[i] - rest[i - 1])
        ex, ey, wx, wy = model["arms"][POSE][side][:4]
        upper = math.hypot(ex - (302 if side else 661), ey - 679)
        lower = math.hypot(wx - ex, wy - ey)
        goals.append({
            "x": wx, "y": wy, "joints": q.round(4).tolist(), "size": 94, "trackId": side + 1,
            "direction": math.atan2(q[9, 1], q[9, 0]),
            "projection": math.hypot(q[9, 0], q[9, 1]) / np.linalg.norm(q[9]),
            "forearm": {"dx": (ex - wx) * 340 / 346, "dy": (ey - wy) * 340 / 346, "weight": 1,
                        "upper": upper / 288, "lower": lower / 346,
                        "facing": math.sqrt(max(0.0, 1 - (lower / 346) ** 2))},
        })
    return goals


def load_page():
    if not PAGE.exists():
        subprocess.run([sys.executable, str(ROOT / "02_Source" / "portal.py"), "--hands"], cwd=ROOT, check=True)
    text = PAGE.read_text(encoding="utf-8")
    head = '<script id="model" type="application/json">'
    start = text.index(head) + len(head)
    return json.loads(text[start : text.index("</script>", start)])


def render_stills(page, shoot, start):
    """Hold each sample for 1.5 s, then take the earlier figure's framing."""
    clock = [start]
    wide = {"x": 328, "y": 95, "width": 602, "height": 338}
    # Reduced motion stops only the idle gaze and blinks (dance.js idleLook),
    # so no sample is caught mid-blink.
    page.emulate_media(reduced_motion="reduce")

    def settle(x, y):
        for _ in range(45):
            clock[0] += 1 / FPS
            page.evaluate(f"()=>{{turn({x},{y});hands();advance({clock[0] * 1000})}}")

    stills(lambda: shoot(wide, (640, 360)), settle)


def stills(grab, settle):
    """The nine samples at rest, as the 3 x 3 grid of the earlier figure."""
    tiles = {}
    for (x, y) in NAMES:
        settle(x, y)
        tiles[x, y] = grab().resize((640, 360), Image.LANCZOS)
    title = {
        "en": ImageFont.truetype("/System/Library/Fonts/HelveticaNeue.ttc", 30, index=1),
        "zh": ImageFont.truetype("/System/Library/Fonts/Hiragino Sans GB.ttc", 29, index=2),
    }
    mono = ImageFont.truetype("/System/Library/Fonts/Menlo.ttc", 20)
    for lang, path in STILLS.items():
        sheet = Image.new("RGB", (1920, 1080), (255, 255, 255))
        for (x, y), tile in tiles.items():
            tile = tile.copy()
            draw = ImageDraw.Draw(tile)
            name = (NAMES_ZH if lang == "zh" else NAMES)[x, y]
            draw.text((21, 20), name, font=title[lang], fill=INK)
            for row, (axis, v) in enumerate((("X", x), ("Y", y))):
                draw.text((22, 62 + 28 * row), f"{axis} {v:+d}°".replace("+0", "0").replace("-", "−"),
                          font=mono, fill=MUTE)
            col, row = (x + 30) // 30, (30 - y) // 30
            # A two-pixel white rule between tiles, as before.
            sheet.paste(tile.crop((0, 0, 640 - (col < 2) * 1, 360 - (row < 2) * 1)),
                        (col * 640 + (col > 0) * 1, row * 360 + (row > 0) * 1))
        sheet.save(path, "JPEG", quality=90, optimize=True)
        print(path.relative_to(ROOT), path.stat().st_size, "bytes")


def main():
    options = argparse.ArgumentParser()
    options.add_argument("--frames", type=Path, help="also keep the frames as JPEG here")
    options.add_argument("--stills-only", action="store_true", help="only render the nine still samples")
    args = options.parse_args()
    bold, mono, small = fonts()
    total = round(LOOP * FPS)
    encoder = None if args.stills_only else subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS), "-i", "-",
         "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-pix_fmt", "yuv420p",
         "-movflags", "+faststart", "-an", str(OUT)],
        stdin=subprocess.PIPE,
    )
    if args.frames:
        args.frames.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--use-angle=metal", "--enable-gpu"])
        # In this window the stage spans the full width above the panel, and
        # the full view leaves room above the headdress at every pose.
        page = browser.new_page(viewport={"width": 1280, "height": 1200}, device_scale_factor=3)
        # A fixed clock, as in studio_movie.py.
        page.add_init_script("""(()=>{
          const raf=window.requestAnimationFrame.bind(window);
          let time=0,draw;
          performance.now=()=>time;
          window.requestAnimationFrame=f=>f.name==='tick'?(draw=f,1):raf(f);
          window.advance=t=>draw&&draw(time=t);
        })()""")
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        model = load_page()
        goals = hand_goals(model)
        page.goto(PAGE.as_uri())
        page.evaluate("Sand.ready")
        page.evaluate(f"()=>{{Sand.play(false);Sand.pose({POSE});Sand.face('neutral');Sand.close(false)}}")
        page.add_style_tag(content="*{visibility:hidden!important}canvas{visibility:visible!important}")
        # A fresh copy each frame, as the camera pipeline sends new goals.
        page.evaluate("g=>{window.hands=()=>Sand.trackHands(structuredClone(g))}", goals)
        # The sliders snap to whole degrees; pass fractions for a smooth turn.
        page.evaluate("""()=>{window.turn=(x,y)=>{const r=Math.round;Math.round=v=>v;
          try{Sand.set('yaw',x);Sand.set('pitch',y)}finally{Math.round=r}}}""")

        # Two seconds at rest and one full tour first, so the hair and the
        # ribbons are already moving the way they will at the loop point.
        lead = 2.0

        def step(t):
            x, y = pose(max(0.0, t - lead))
            page.evaluate(f"()=>{{turn({x},{y});hands();advance({t * 1000})}}")

        def shoot(clip, size):
            return Image.open(io.BytesIO(page.screenshot(clip=clip))).convert("RGB").resize(size, Image.LANCZOS)

        clip = {"x": 309, "y": 50, "width": 622, "height": 350}  # 16:9, head to chest
        grab = lambda: shoot(clip, (W, H))
        if args.stills_only:
            render_stills(page, shoot, lead)
            browser.close()
            if errors:
                raise SystemExit("page errors: " + "; ".join(errors[:3]))
            return
        # The idle sway is not periodic. The last half second fades into the
        # renders that lead into the first frame, at the same poses.
        fade = 15
        warm = round((lead + LOOP) * FPS)
        before = []
        for n in range(warm):
            step(n / FPS)
            if n >= warm - fade:
                before.append(grab())
        for n in range(total):
            tt = lead + LOOP + n / FPS
            step(tt)
            frame = grab()
            k = n - (total - fade)
            if k >= 0:
                frame = Image.blend(frame, before[k], (k + 1) / (fade + 1))
            tour = n / FPS
            trail = [pose(tour - k / FPS) for k in range(13, -1, -1)]  # wraps at the loop
            overlay(frame, tour, trail, bold, mono, small)
            buf = io.BytesIO()
            frame.save(buf, "PNG")
            encoder.stdin.write(buf.getvalue())
            if args.frames:
                frame.save(args.frames / f"{n:04d}.jpg", quality=88)
        render_stills(page, shoot, lead + 2 * LOOP)
        browser.close()
    encoder.stdin.close()
    if encoder.wait():
        raise SystemExit("ffmpeg failed")
    if errors:
        raise SystemExit("page errors: " + "; ".join(errors[:3]))
    print(OUT.name, OUT.stat().st_size, "bytes,", total, "frames")


if __name__ == "__main__":
    main()
