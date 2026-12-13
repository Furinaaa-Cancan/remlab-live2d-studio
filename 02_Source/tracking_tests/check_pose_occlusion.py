"""Offline worker contract and local video replay. No media-device access.

Run from the repository root with python3 02_Source/tracking_tests/check_pose_occlusion.py.
The timed dropout fixture controls only detector outputs. The optional real
replay uses the existing HandTest assets and current source code, without
presuming that any particular unseen hand actually went behind the head.
"""

import argparse
import base64
from pathlib import Path

import cv2
from playwright.sync_api import sync_playwright

from check_hands import REFERENCE

SOURCE = Path(__file__).resolve().parents[1]

# Image width encodes the input case so a real Worker, ImageBitmap transfer,
# OffscreenCanvas and the production sampling clock can run without a camera.
FIXTURE = """
let calls=0;
function task(detect){return {detect,detectForVideo:detect,close(){}}}
export const HandLandmarker={createFromOptions:async()=>task(({width})=>{
  if(![321,326,327].includes(width))return {landmarks:[]};
  const x=width===326 ? .20 : width===327 ? .38 : .62;
  const y=width===326 ? .83 : .25;
  const points=[{x,y,z:0}];
  for(let j=0;j<5;j++)for(let k=0;k<4;k++)
    points.push({x:x+.045*(j-2),y:y+(y>.5?-1:1)*(.12+.04*k),z:.018*j});
  return {landmarks:[points],worldLandmarks:[points],handedness:[[{categoryName:'Left',score:.95}]]};
})};
export const PoseLandmarker={createFromOptions:async()=>task(({width})=>{
  calls++;
  if(width===325)return {landmarks:[],worldLandmarks:[]};
  const pts=Array.from({length:33},(_,i)=>({x:.5,y:.24,z:0,visibility:.99,index:i,calls}));
  pts[7].x=.60;pts[8].x=.40;
  for(let j=0;j<2;j++){
    pts[11+j].x=j?.30:.70;pts[11+j].y=.6;
    pts[13+j].x=j?.25:.75;pts[13+j].y=.58;
    pts[15+j].x=j?.2:.8;pts[15+j].y=.83;
  }
  if([321,322,324,327].includes(width)){
    pts[15].x=.62;pts[15].y=.25;
    if(width===324)pts[15].visibility=.1;
  }
  return {landmarks:[pts],worldLandmarks:[pts.map((p,i)=>({...p,z:i/100}))]};
})};
"""

TEST = """
async backend=>{
  const check=(condition,label)=>{if(!condition)throw Error(backend+' '+label)};
  const engine=ProbeEngine.create(),tracker=ProbeTracking.create();
  await engine.load(backend);
  const c=document.createElement('canvas');c.height=240;
  let calls=0;
  async function frame(width,t,expected,age){
    c.width=width;
    const r=await engine.detect(c,t,{assist:false});
    const real=tracker.update(r.candidates,t,width,240).hands.filter(h=>!h.held);
    check(r.candidates.length===([321,326,327].includes(width)?1:0),'fabricated detection at '+t);
    check(real.length===r.candidates.length,'fabricated tracking sample at '+t);
    check(Boolean(r.body)===expected,'unexpected body at '+t);
    if(!expected){
      check(r.head===undefined&&r.bodyAge===undefined,'stale head at '+t);
      return;
    }
    check(r.body.length===6&&r.body.every((p,i)=>p.index===11+i&&p.world.z===(11+i)/100),
      'arm index or depth changed');
    check(r.head.nose.index===0&&r.head.leftEar.index===7&&r.head.rightEar.index===8,
      'head side changed');
    check(r.bodyAge===age,'incorrect observation age at '+t);
    if(width===321)check(r.candidates[0].body===r.body&&real[0].bodyAge===age,
      'candidate and shared observation differ');
    calls=r.head.nose.calls;
  }
  await frame(322,1,false); // A head alone must not start tracking.
  await frame(321,100,true,0);
  check(calls===1,'cold start ran pose');
  await frame(322,120,true,20);
  for(let i=1;i<=40;i++)await frame(322,100+i*100,true,0);
  check(calls===41,'near-head evidence was not refreshed');
  for(let i=1;i<=20;i++)await frame(322,4100+i*100,false);
  await frame(321,6200,true,0);
  check(calls===42,'pose kept running past hard timeout');
  for(let i=1;i<=12;i++)await frame(324,6200+i*100,true,0);
  await frame(324,7500,false); // A low-visibility wrist must not renew the lease.
  await frame(321,7600,true,0);
  for(let i=1;i<=12;i++)await frame(323,7600+i*100,true,0);
  await frame(323,8900,false); // Visible but far from the head.
  await frame(321,9000,true,0);
  await frame(325,9100,false); // Pose itself failed: no stale landmarks.
  await frame(321,9120,true,0); // Reacquire immediately, even after a short gap.
  // Ordinary dropout must not contribute extra frames to the stateful
  // Pose VIDEO graph. A different wrist near the other ear cannot arm it.
  await frame(326,14000,true,0);
  const baseline=calls;
  await frame(323,14100,false);
  await frame(322,14200,false);
  await frame(327,14300,true,0);
  await frame(322,14400,false);
  await frame(321,14500,true,0);
  check(calls===baseline+2,'unrelated dropouts altered pose inference history');
  await frame(322,14600,true,0);
  // A stationary wrist does not imply a stationary shoulder or elbow.
  // Reacquire at once, suppress duplicate frames and track a 30 Hz camera.
  await frame(321,14610,true,0);
  await frame(321,14630,true,20);
  await frame(321,14643,true,backend==='GPU'?0:33);
  await frame(321,14676,true,backend==='GPU'?0:66);
  await frame(321,14696,true,backend==='GPU'?20:0);
  await frame(326,14745,true,0); // Moving wrist also advances CPU after 48 ms.
  engine.close();
  return calls;
}
"""

REPLAY = """
async backend=>{
  const engine=ProbeEngine.create(),tr=ProbeTracking.create();
  window.step=async ([i,jpeg])=>{
    const im=new Image();im.src='data:image/jpeg;base64,'+jpeg;await im.decode();
    const t=i*1000/60+1,r=await engine.detect(im,t);
    const active=tr.update(r.candidates,t,1280,720).hands.filter(h=>!h.held);
    if(!r.candidates.length&&active.length)throw Error('pose produced a phantom hand');
    if(r.body){
      const joints=[...r.body,r.head.nose,r.head.leftEar,r.head.rightEar];
      if(!(r.bodyAge>=0&&r.bodyAge<95&&joints.length===9&&
          joints.every(p=>[p.x,p.y,p.z,p.visibility,p.world.z].every(Number.isFinite))))
        throw Error('malformed pose on frame '+i);
    }
    return {hands:active.length,raw:r.candidates.length,pose:!!r.body,fresh:r.bodyAge===0};
  };
  return (await engine.load(backend)).delegate;
}
"""


def install(page):
    for file, export, symbol in [
        ("hand_engine", "ProbeEngine", "HandEngine"),
        ("hand_tracking", "ProbeTracking", "HandTracking"),
    ]:
        source = (SOURCE / f"{file}.js").read_text(encoding="utf-8")
        page.add_script_tag(content=f"window.{export}=(()=>{{{source}\nreturn {symbol}}})()")


def check_worker(browser):
    page = browser.new_page()
    install(page)
    page.evaluate("""bundle=>{
      for(const [id,code] of Object.entries({
        bundle,loader:'self.ModuleFactory=()=>{}',hand:'0',pose:'0',wasm:'0'
      })){
        const script=document.createElement('script');
        script.id='mp-'+id;script.type='application/octet-stream';script.textContent=btoa(code);
        document.body.append(script);
      }
    }""", FIXTURE)
    for delegate in ["GPU", "CPU"]:
        calls = page.evaluate(TEST, delegate)
        print(f"{delegate} schedule fixture passed, {calls} pose calls")
    page.close()


def replay(browser, delegate):
    page = browser.new_page()
    page.goto((SOURCE.parent / "01_Player/HandTest.html").as_uri())
    install(page)
    backend = page.evaluate(REPLAY, delegate)
    cap = cv2.VideoCapture(str(REFERENCE))
    assert cap.isOpened() and abs(cap.get(cv2.CAP_PROP_FPS) - 60) < .01
    results = []
    for i in range(445):
        ok, frame = cap.read()
        assert ok
        if i < 340:
            continue
        ok, jpeg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 95])
        assert ok
        results.append(page.evaluate("a=>step(a)", [i, base64.b64encode(jpeg).decode()]))
    cap.release()
    page.close()
    hidden = [r for r in results if r["raw"] == 0 and r["pose"]]
    fresh = sum(r["fresh"] for r in hidden)
    assert any(r["hands"] for r in results[:30])
    assert any(r["hands"] for r in results[-24:])
    # Ordinary motion in this clip includes several hand dropouts. It is
    # not an annotated example of holding a hand behind the head.
    assert any(r["raw"] and r["pose"] for r in results)
    assert any(not r["raw"] and not r["pose"] for r in results)
    print(f"{backend}, {len(results)} frames, {len(hidden)} pose-only, {fresh} fresh pose-only")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--delegate", choices=["GPU", "CPU", "both"], default="both")
    parser.add_argument("--fixture-only", action="store_true")
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--use-angle=metal", "--enable-gpu"])
        check_worker(browser)
        if not args.fixture_only:
            for device in (["GPU", "CPU"] if args.delegate == "both" else [args.delegate]):
                replay(browser, device)
        browser.close()
