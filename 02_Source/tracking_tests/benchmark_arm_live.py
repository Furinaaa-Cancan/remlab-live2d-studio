"""Compare offline Handcap pages with one 720p fake camera and no microphone.

Each JSON line describes one page. Pose Hz counts distinct successful body
observations delivered to hand mapping, including frames without detected hands.
Pose age is measured at delivery, so it includes processing time and cache reuse.
Torso Hz counts continuous posture samples separately from the arm detector.
"""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

import numpy as np
from playwright.sync_api import sync_playwright

from check_hands import REFERENCE, SHA
from face_browser import ready


# Collect short numeric rows in the page. No per-frame Playwright polling,
# saved landmarks, additional inference or synchronous GPU pixel readback.
PROBE = """()=>{
  const media=navigator.mediaDevices, get=media.getUserMedia.bind(media);
  const streams=[],video=document.querySelector('#cam-video');
  media.getUserMedia=async opts=>{
    if(opts.audio||!opts.video)throw Error('Benchmark accepts video only');
    const stream=await get(opts);streams.push(stream);return stream;
  };
  let sample=null;
  const gl=document.querySelector('#stage canvas').getContext('webgl2');
  const bind=gl.bindFramebuffer.bind(gl),clear=gl.clear.bind(gl);
  let fb=gl.getParameter(gl.DRAW_FRAMEBUFFER_BINDING);
  gl.bindFramebuffer=(target,next)=>{
    if(target!==gl.READ_FRAMEBUFFER)fb=next;
    return bind(target,next);
  };
  gl.clear=mask=>{
    if(sample&&!fb&&(mask&gl.COLOR_BUFFER_BIT))sample.draw.push(performance.now());
    return clear(mask);
  };
  const observe=Handcap.observe;
  Handcap.observe=(points,t)=>{
    if(sample)sample.face.push([performance.now(),!!points,!!Sand.bodyPose()]);
    return observe(points,t);
  };
  const create=HandMapping.create;
  HandMapping.create=(...args)=>{
    const map=create(...args),update=map.update;
    map.update=(...params)=>{
      const goals=update(...params);
      if(sample){
        const [hands,t,,,,pose]=params,now=performance.now();
        const stamp=pose?.body?.length===6&&Number.isFinite(pose.bodyAge)
            ? t-pose.bodyAge : null;
        sample.hand.push([now,now-t,pose?.ms,stamp,hands.filter(h=>!h.held).length,
          goals.some(g=>g?.forearm?.weight>0)]);
      }
      return goals;
    };
    return map;
  };
  window.measureLive=async duration=>{
    const width=video.videoWidth,height=video.videoHeight;
    const videoStart=video.getVideoPlaybackQuality().totalVideoFrames;
    const start=performance.now(),bodyStart=Facecap.bodyStats.frames;
    sample={draw:[],face:[],hand:[]};
    await new Promise(done=>setTimeout(done,duration));
    const elapsed=performance.now()-start,rows=sample;sample=null;
    return {...rows,width,height,elapsed,videoFrames:video.getVideoPlaybackQuality().totalVideoFrames-videoStart,
      torsoFrames:Facecap.bodyStats.frames-bodyStart,
      faceBackend:Facecap.stats.delegate,mode:Facecap.stats.mode,handBackend:Handcap.stats.backend,
      running:Facecap.running&&Handcap.ready&&!Facecap.mic.running,glError:gl.getError()};
  };
  window.stopLive=()=>{
    Facecap.stop();
    const tracks=streams.flatMap(s=>s.getTracks());
    const ended=tracks.length===1&&tracks.every(t=>t.kind==='video'&&t.readyState==='ended');
    for(const t of tracks)if(t.readyState!=='ended')t.stop();
    return ended&&!video.srcObject&&!Facecap.running&&!Handcap.ready&&!Sand.state().tracking;
  };
}"""


def summary(data):
    seconds = data["elapsed"] / 1000
    hands, faces, draws = data["hand"], data["face"], data["draw"]

    def rate(n):
        return round(n / seconds, 2)

    def percentiles(values):
        return (
            np.percentile(values, [50, 95]).round(2).tolist() if len(values) else None
        )

    pose = [(r[0], r[3]) for r in hands if r[3] is not None]
    # A body can occur in several hand results. Quantize only to eliminate
    # floating point cancellation when reconstructing the original stamp.
    unique = {}
    for now, stamp in pose:
        unique.setdefault(round(stamp, 2), now)
    return {
        "seconds": round(seconds, 3),
        "camera": f"{data['width']}x{data['height']}",
        "backend": [data["handBackend"], data["faceBackend"], data["mode"]],
        "hz": {
            "video": rate(data["videoFrames"]),
            "draw": rate(len(draws)),
            "hand": rate(len(hands)),
            "face": rate(len(faces)),
            "pose": rate(len(unique)),
            "torso": rate(data["torsoFrames"]),
        },
        "frames": {
            "hand": len(hands),
            "one_or_more": sum(r[4] > 0 for r in hands),
            "both": sum(r[4] == 2 for r in hands),
            "arm_output": sum(r[5] for r in hands),
            "face_present": sum(r[1] for r in faces),
            "torso_active": sum(r[2] for r in faces),
            "pose_available": len(pose),
            "pose_unique": len(unique),
        },
        "ms_p50_p95": {
            "draw_gap": percentiles(np.diff(draws)),
            "hand_gap": percentiles(np.diff([r[0] for r in hands])),
            "face_gap": percentiles(np.diff([r[0] for r in faces])),
            "hand_worker": percentiles([r[2] for r in hands if r[2] is not None]),
            "hand_delivery": percentiles([r[1] for r in hands]),
            "pose_gap": percentiles(np.diff(list(unique.values()))),
            "pose_age": percentiles([now - stamp for now, stamp in pose]),
        },
    }


def measure(pw, player, clip, args):
    errors = []
    with pw.chromium.launch(
        args=[
            "--use-angle=metal",
            "--enable-gpu",
            "--use-fake-device-for-media-stream",
            "--use-fake-ui-for-media-stream",
            f"--use-file-for-fake-video-capture={clip}",
        ]
    ) as browser:
        page = browser.new_page(
            viewport={"width": 1440, "height": 920}, device_scale_factor=1
        )
        page.on("pageerror", lambda exc: errors.append(str(exc)[:180]))
        page.on(
            "console",
            lambda m: errors.append(m.text[:180])
            if m.type == "error"
            and "Created TensorFlow Lite XNNPACK" not in m.text
            # ONNX logs CPU shape-node placement warnings via stderr.
            and "[W:onnxruntime:, session_state.cc:" not in m.text
            else None,
        )
        page.goto(player.as_uri(), timeout=90000)
        ready(page, "Facecap")
        if args.guide:
            page.click("#fit-open")
            page.click("#fit-points")
            page.wait_for_function("!document.querySelector('#fit-dots').hidden")
        page.evaluate(PROBE)
        try:
            page.click("#cam-toggle")
            page.wait_for_function(
                "Handcap.ready && Handcap.last() && Facecap.stats.frames>3",
                timeout=30000,
            )
            page.wait_for_timeout(args.warmup * 1000)
            data = page.evaluate("ms=>measureLive(ms)", args.seconds * 1000)
        finally:
            released = page.evaluate("stopLive()")
    row = summary(data)
    row.update(
        player=str(player),
        released=released,
        errors=errors[:3],
        gl_error=data["glError"],
    )
    row["ok"] = (
        released
        and not errors
        and not data["glError"]
        and data["running"]
        and row["camera"] == "1280x720"
        and all(row["hz"][key] > 0 for key in ("hand", "face", "draw", "pose", "torso"))
        and row["frames"]["torso_active"] > 0
        and row["frames"]["arm_output"] > 0
        and row["frames"]["face_present"] > 0
    )
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("players", nargs="+", type=Path)
    parser.add_argument("--seconds", type=float, default=10.6)
    parser.add_argument(
        "--both-hands",
        action="store_true",
        help="Loop source frames 482–539 at the same 30 fps for sustained load",
    )
    parser.add_argument("--warmup", type=float, default=1.5)
    parser.add_argument("--guide", action="store_true", help="Open the face panel and render feature markers")
    args = parser.parse_args()
    if args.seconds <= 0 or args.warmup < 0:
        parser.error("use positive duration and nonnegative warmup")
    if hashlib.sha256(REFERENCE.read_bytes()).hexdigest() != SHA:
        raise ValueError("Reference clip hash does not match check_hands.py")
    success = True
    with tempfile.TemporaryDirectory() as temp, sync_playwright() as pw:
        clip = Path(temp) / "camera.mjpeg"
        # The file-backed camera loops automatically. Keep the moving
        # two-palm section separate from the full sequence with empty frames.
        trim = "trim=start_frame=482:end_frame=540," if args.both_hands else ""
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-i",
                str(REFERENCE),
                "-map",
                "0:v:0",
                "-vf",
                trim + r"select=not(mod(n\,2)),setpts=N/30/TB",
                "-r",
                "30",
                "-pix_fmt",
                "yuvj420p",
                "-c:v",
                "mjpeg",
                "-q:v",
                "3",
                "-an",
                "-f",
                "mjpeg",
                str(clip),
            ],
            check=True,
        )
        for player in args.players:
            try:
                row = measure(pw, player.resolve(strict=True), clip, args)
            except Exception as exc:
                row = {"player": str(player), "ok": False, "error": str(exc)[:340]}
            row["clip"] = "both-hands" if args.both_hands else "full"
            row["guide"] = args.guide
            print(json.dumps(row, ensure_ascii=False), flush=True)
            success &= row["ok"]
    return int(not success)


if __name__ == "__main__":
    raise SystemExit(main())
