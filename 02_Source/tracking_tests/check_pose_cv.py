"""Replay the project reference through the packed hand, pose and sleeve pipeline.

Run from the repository root. The camera is never opened. Pose/Hand wrist
agreement measures consistency on the same frames, not human-labelled accuracy.
"""

import argparse
import base64
from pathlib import Path

import cv2
import numpy as np
from playwright.sync_api import sync_playwright

from check_hands import REFERENCE

SOURCE = Path(__file__).resolve().parents[1]
INIT = """
async delegate=>{
  const engine=HandEngine.create(),tracker=HandTracking.create();
  const map=HandMapping.create(Sand.handRest(),Sand.shoulders(),Sand.pairPalms());
  // Keep the face anchor fixed to isolate arm motion. Step the player by
  // video time so inference speed cannot change the IK integration.
  Sand.wind(0);Sand.pose(634);Sand.track({yaw:0,pitch:0,roll:0,gazeX:0,gazeY:0,face:{}});
  let clock=performance.now();
  Object.defineProperty(performance,'now',{value:()=>clock});
  window.requestAnimationFrame=()=>0;
  const gl=document.querySelector('#stage canvas').getContext('webgl2');
  const program=gl.getParameter(gl.CURRENT_PROGRAM);
  const info=gl.getUniformLocation(program,'elbowInfo'),bone=gl.getUniformLocation(program,'bone');
  const draw=gl.drawElements.bind(gl);
  let elbows;
  gl.drawElements=(...args)=>{
    draw(...args);
    if(!elbows||elbows[0]&&elbows[1]||gl.getParameter(gl.CURRENT_PROGRAM)!==program)return;
    const [x,y,,axis]=gl.getUniform(program,info);
    if(!axis)return;
    const m=gl.getUniform(program,bone);
    elbows[x<481?1:0]=[m[0]*x+m[3]*y+m[6],m[1]*x+m[4]*y+m[7]];
  };
  const start=clock;
  const face=[];
  face[234]={x:.4,y:.4,z:0};face[454]={x:.6,y:.4,z:0};
  window.measureFrame=async ([jpeg,i])=>{
    const img=new Image();img.src='data:image/jpeg;base64,'+jpeg;
    await img.decode();
    const t=1+i*1000/60,aspect=img.width/img.height;
    const result=await engine.detect(img,t),{candidates,ms}=result;
    const hands=tracker.update(candidates,t,img.width,img.height).hands.filter(h=>!h.held);
    map.observe(face,t,aspect);
    const goals=map.update(hands,t,aspect,1,undefined,result);
    elbows=[];
    clock=start+t;
    Sand.trackHands(goals);
    Sand.close(false);
    if(!elbows[0]||!elbows[1]||gl.getError())throw Error('Elbow render failed on frame '+i);
    const rows=hands.map(h=>{
      const s=h.side==='Right'?0:1, b=h.body, fore=goals[s]?.forearm;
      const p=h.raw[0],err=q=>Math.hypot((q.x-p.x)*img.width,(q.y-p.y)*img.height);
      const arm=fore?[fore.dx,fore.dy,fore.weight]:null;
      return {id:h.trackId,age:h.bodyAge,err:b&&err(b[5-s]),near:b&&Math.min(err(b[4]),err(b[5])),
        side:h.side,x:p.x,arm,elbow:elbows[s]};
    });
    return {ms,raw:candidates.length,fresh:candidates.some(d=>d.bodyAge===0),
      fused:result.fusedArms||0,rows};
  };
  return (await engine.load(delegate)).delegate;
}
"""


def collect(browser, delegate, step, player):
    page = browser.new_page()
    page.goto(player.resolve(strict=True).as_uri(), timeout=90000)
    page.wait_for_function(
        "window.Sand && !document.getElementById('cam-toggle').disabled"
    )
    page.evaluate("Sand.ready")
    backend = page.evaluate(INIT, delegate)
    cap = cv2.VideoCapture(str(REFERENCE))
    assert cap.isOpened() and abs(cap.get(cv2.CAP_PROP_FPS) - 60) < 0.01
    results = {}
    for i in range(635):
        ok, frame = cap.read()
        assert ok and frame.shape == (720, 1280, 3)
        if i % step:
            continue
        ok, image = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 95])
        assert ok
        results[i] = page.evaluate(
            "args=>measureFrame(args)", [base64.b64encode(image).decode(), i]
        )
    cap.release()
    page.close()
    return backend, results


def summary(backend, results):
    def percentiles(values):
        assert np.isfinite(values).all() and len(values)
        return np.round(np.percentile(values, [50, 95]), 1).tolist()

    rows = [row for r in results.values() for row in r["rows"]]
    eligible = [row for row in rows if "age" in row]
    matched = [row for row in eligible if row["arm"]]
    if "RTMW3D" in backend:
        fused = [r["fused"] for r in results.values() if r["fused"]]
        assert fused, "RTMW3D did not contribute to any arms in the reference"
        print("RTMW3D fused frames", len(fused), "arm observations", sum(fused))
    jumps = []
    previous = {}
    for i, frame in results.items():
        current = {(r["id"], r["side"]): r for r in frame["rows"] if r["arm"]}
        for key in current.keys() & previous.keys():
            prev, now = previous[key], current[key]
            a, b = prev["arm"], now["arm"]
            change = np.hypot(a[0] - b[0], a[1] - b[1])
            step = np.linalg.norm(np.subtract(prev["elbow"], now["elbow"]))
            assert np.isfinite(step)
            if change > 180:
                jumps.append(
                    (i, now["side"], round(float(change), 1), round(float(step), 1))
                )
        previous = current
    print(
        backend,
        "frames",
        len(results),
        "live hand observations",
        len(rows),
        "with pose",
        len(eligible),
        "with forearm",
        sum(bool(r["arm"]) for r in rows),
        "reliable weight >=.5",
        sum((r["arm"] or [0, 0, 0])[2] >= 0.5 for r in rows),
    )
    print(
        "Fresh Pose frames",
        sum(r["fresh"] for r in results.values()),
        "inference ms p50/p95",
        percentiles([r["ms"] for r in list(results.values())[5:]]),
        "pose age ms",
        percentiles([r["age"] for r in eligible]),
    )
    print(
        "Pose vs hand wrist px p50/p95, nearest",
        percentiles([r["near"] for r in eligible]),
        "assigned",
        percentiles([r["err"] for r in eligible]),
        "assigned with forearm",
        percentiles([r["err"] for r in matched]),
        "changes >180 units (frame, side, forearm vector delta, rendered elbow step)",
        jumps,
    )
    for label, subset in [
        ("fresh", [r for r in eligible if r["age"] == 0]),
        ("reused", [r for r in eligible if r["age"] > 0]),
    ]:
        print(
            label,
            len(subset),
            "nearest wrist px",
            # A 30 Hz source can get a fresh GPU pose on every hand frame.
            percentiles([r["near"] for r in subset]) if subset else "n/a",
        )
    # Only these annotated, uncrossed frames use horizontal order for scoring.
    for i in (132, 142, 360, 495, 514):
        if i in results:
            print(
                i,
                [
                    (h["side"], round(h["x"], 2), bool(h["arm"]))
                    for h in results[i]["rows"]
                ],
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--player", type=Path, default=SOURCE.parent / "01_Player/Handcap.html")
    parser.add_argument("--delegate", choices=["GPU", "CPU"], default="GPU")
    parser.add_argument("--step", type=int, choices=[1, 2], default=1)
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            headless=True, args=["--use-angle=metal", "--enable-gpu"]
        )
        summary(*collect(browser, args.delegate, args.step, args.player))
        browser.close()
