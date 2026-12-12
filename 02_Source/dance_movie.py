"""Capture the exact interactive WebGL scene at the reference's 60 Hz."""

import base64
import subprocess
import sys
from playwright.sync_api import sync_playwright
from dance import SOUND, TARGET, MEDIA

EXPRESSIONS = [
    ("neutral", 14),
    ("smile", 26),
    ("laugh", 108),
    ("wink", 98),
    ("pout", 255),
    ("wow", 481),
    ("jelly", 461),
]


def movie(page, faces):
    if faces:
        frames = [(first + i, mode) for mode, first in EXPRESSIONS for i in range(72)]
        dest = MEDIA / "Expressions.mp4"
        size = [1200, 1080]
    else:
        frames = [(n, "auto") for n in range(635)]
        dest = MEDIA / "Sandrone.mp4"
        size = [1800, 1440]
    page.evaluate("([w,h])=>{canvas.width=w;canvas.height=h}", size)
    command = [
        "ffmpeg",
        "-loglevel",
        "error",
        "-nostdin",
        "-y",
        "-f",
        "image2pipe",
        "-framerate",
        "60",
        "-vcodec",
        "mjpeg",
        "-i",
        "pipe:0",
    ]
    if not faces:
        command.extend(
            ["-i", str(SOUND), "-map", "0:v", "-map", "1:a:0", "-c:a", "copy"]
        )
    command.extend(
        [
            "-vf",
            "scale=in_range=pc:out_range=tv:in_color_matrix=bt601:out_color_matrix=bt709,format=yuv420p",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "15",
            "-threads",
            "5",
            "-profile:v",
            "high",
            "-colorspace",
            "bt709",
            "-color_primaries",
            "bt709",
            "-color_trc",
            "bt709",
            "-movflags",
            "+faststart",
            str(dest),
        ]
    )
    with subprocess.Popen(command, stdin=subprocess.PIPE) as ff:
        for i, (n, expr) in enumerate(frames):
            data = page.evaluate(
                """([n,mode,zoom])=>{
              render(n,mode,zoom);
              const err=gl.getError();
              if(err)throw Error('frame '+n+' GL '+err);
              return canvas.toDataURL('image/jpeg',.98).split(',')[1]
            }""",
                [n, expr, faces],
            )
            ff.stdin.write(base64.b64decode(data))
            if i % 120 == 0:
                print(dest.name, i, flush=True)
        ff.stdin.close()
        if ff.wait():
            raise RuntimeError(dest)
    print(dest.name, dest.stat().st_size, flush=True)


if __name__ == "__main__":
    MEDIA.mkdir(exist_ok=True)
    with sync_playwright() as pw:
        with pw.chromium.launch(args=["--enable-unsafe-swiftshader"]) as b:
            page = b.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(TARGET.as_uri())
            page.wait_for_function("ready===true")
            page.evaluate("live=false;setPlaying(false)")
            movie(page, "--face" in sys.argv)
            assert not errors, errors
