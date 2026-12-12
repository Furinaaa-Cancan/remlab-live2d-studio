"""Drive the real Studio UI on a fixed clock."""

from pathlib import Path
from playwright.sync_api import sync_playwright
import subprocess

FPS = 24
ROOT = Path(__file__).resolve().parent.parent
dest = ROOT / "04_Media" / "Studio.mp4"
dest.parent.mkdir(exist_ok=True)
url = (ROOT / "01_Player" / "index.html").as_uri()
if __name__ == "__main__":
    with (
        sync_playwright() as pw,
        pw.chromium.launch(args=["--enable-unsafe-swiftshader"]) as browser,
    ):
        p = browser.new_page(viewport={"width": 1366, "height": 768})
        p.add_init_script("""(()=>{
          const raf=window.requestAnimationFrame.bind(window);
          let time=0,draw;
          performance.now=()=>time;
          window.requestAnimationFrame=f=>f.name==='tick'?(draw=f,1):raf(f);
          window.advance=(t)=>draw(time=t);
        })()""")
        errors = []
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.goto(url)
        p.evaluate("Sand.ready")
        p.evaluate("""()=>{
          const hint=document.createElement('div');document.body.append(hint);
          hint.style.cssText='position:fixed;left:0;top:0;z-index:100;pointer-events:none;width:12px;height:12px;border:2px solid white;background:#b0394c;border-radius:100%;box-shadow:0 1px 4px #482b3166;transform:translate(-50%,-50%)';
          addEventListener('pointermove',e=>{hint.style.left=e.clientX+'px';hint.style.top=e.clientY+'px'});
          addEventListener('pointerdown',()=>hint.style.boxShadow='0 0 0 11px #b0394c33');
          addEventListener('pointerup',()=>hint.style.boxShadow='0 1px 4px #482b3166');
        }""")

        def at(selector, factor=0.5):
            box = p.locator(selector).bounding_box()
            return box["x"] + 7 + (box["width"] - 14) * factor, box["y"] + box[
                "height"
            ] / 2

        play = at("#b-play")
        wind = at("#b-wind", 2 / 3)
        hair = at("#b-hair", 5 / 7)
        calm = at("#b-calm", 0.14)
        pose = at("#b-poses button:nth-child(6)")
        face = at("#b-faces button:nth-child(8)")
        yaw = at("#b-yaw")
        reset = at("#b-defaults")
        cues = [
            (0, play),
            (10, play, "down"),
            (14, play, "up"),
            (39, wind, "down"),
            (61, at("#b-wind", 1), "up"),
            (70, hair, "down"),
            (84, at("#b-hair", 1), "up"),
            (103, calm, "down"),
            (136, calm, "up"),
            (157, calm),
            (179, pose, "down"),
            (182, pose, "up"),
            (195, face, "down"),
            (198, face, "up"),
            (215, yaw, "down"),
            (231, at("#b-yaw", 0.88)),
            (255, at("#b-yaw", 0.12), "up"),
            (278, reset, "down"),
            (281, reset, "up"),
            (294, reset),
        ]
        args = [
            "ffmpeg",
            "-y",
            "-nostdin",
            "-v",
            "error",
            "-f",
            "image2pipe",
            "-framerate",
            str(FPS),
            "-vcodec",
            "mjpeg",
            "-i",
            "pipe:0",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-preset",
            "veryfast",
            "-crf",
            "15",
            "-movflags",
            "+faststart",
            str(dest),
        ]
        with subprocess.Popen(args, stdin=subprocess.PIPE) as ff:
            for start, end in zip(cues, cues[1:]):
                for n in range(start[0], end[0]):
                    f = (n - start[0]) / (end[0] - start[0])
                    f = f * f * (3 - 2 * f)
                    p.mouse.move(*(a + (b - a) * f for a, b in zip(start[1], end[1])))
                    if n == start[0] and len(start) == 3:
                        getattr(p.mouse, start[2])()
                    p.evaluate("t=>advance(t)", (n + 1) * 1000 / FPS)
                    if n in (20, 90, 115, 142, 201, 257, 290):
                        state = p.evaluate("Sand.state()")
                        print(
                            n,
                            state["frame"],
                            state["playing"],
                            state["calm"],
                            state["face"],
                            [state["params"][k] for k in ("wind", "hair", "yaw")],
                            flush=True,
                        )
                        assert state["calm"] == (n == 115)
                        if n in (90, 115, 142):
                            assert (
                                state["playing"]
                                and state["wind"] >= 149
                                and state["params"]["hair"] >= 139
                            )
                        if n == 201:
                            assert state["frame"] == 317 and state["face"] == "jelly"
                    ff.stdin.write(p.screenshot(type="jpeg", quality=94))
            ff.stdin.close()
            assert ff.wait() == 0 and not errors, errors
