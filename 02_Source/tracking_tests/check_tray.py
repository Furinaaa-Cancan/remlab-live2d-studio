"""Pixel-to-arm stress test using a local MediaPipe right_hands.jpg.

The input is one cropped photograph and its reflection. Compressing its
projection tests ambiguity, not physical depth accuracy. No device or network.
"""

import argparse
import base64
import hashlib
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
SHA = "4b5134daa4cb60465535239535f9f74c2842aba3aa5fd30bf04ef5678f93d87f"

TEST = """
async source=>{
  await Sand.ready;
  const img=new Image();img.src=source;await img.decode();
  const c=document.createElement('canvas');c.width=1280;c.height=720;
  const ctx=c.getContext('2d'),results=[];
  for(const cold of [false,true])for(const thin of [.60,.55])
    for(const [mirror,start] of [[1,1],[-1,-1],[1,-1],[-1,1]]){
      const expected=mirror===1?'Right':'Left';
      const solve=HandMapping.skeleton(Sand.handRest()[mirror===1?0:1]);
      const angles=[];
      const tracker=HandTracking.create(),engine=HandEngine.create();
      await engine.load();
      let correct=0,miss=0,wrong=0,doubled=0,ghost=0;
      for(let i=0;i<50;i++){
        const x=640+start*354*Math.cos(i*Math.PI/20.5),t=33*i+1;
        const factor=cold?Math.min(1,thin+Math.max(0,i-19)/20):
          Math.max(thin,1-Math.max(0,i-4)/20);
        ctx.fillStyle='#999';ctx.fillRect(0,0,1280,720);
        if(i<42){
          ctx.save();ctx.translate(x,360);ctx.scale(mirror,factor);ctx.rotate(Math.PI/2);
          ctx.drawImage(img,0,0,360,382,-180,-191,360,382);ctx.restore();
        }
        const {candidates}=await engine.detect(c,t);
        const {hands}=tracker.update(candidates,t,1280,720);
        const real=hands.filter(h=>!h.held);
        if(i>=42){if(real.length||i===49&&hands.length)ghost++}
        else if(!real.length)miss++;
        else if(real.length>1)doubled++;
        else if(real[0].side!==expected)wrong++;
        else{
          correct++;
          const hand=real[0],p=hand.points,q=solve(hand,t,c.width/c.height).joints;
          for(const j of [4,8,12,16,20]){
            if(!hand.fingers[j/4-1].reliable)continue;
            const x=(p[0].x-p[j].x)*c.width,y=(p[j].y-p[0].y)*c.height;
            const [u,v]=q[j];
            angles.push(Math.abs(Math.atan2(x*v-y*u,x*u+y*v))*180/Math.PI);
          }
        }
      }
      engine.close();
      results.push({cold,thin,expected,start,correct,miss,wrong,doubled,ghost,angles});
    }
  return results;
}
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    args = parser.parse_args()
    data = args.image.read_bytes()
    if hashlib.sha256(data).hexdigest() != SHA:
        raise ValueError("Expected the unmodified 720 × 382 MediaPipe right_hands.jpg.")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--use-angle=metal", "--enable-gpu"])
        page = browser.new_page()
        page.goto((ROOT / "01_Player/Handcap.html").as_uri())
        rows = page.evaluate(
            TEST, "data:image/jpeg;base64," + base64.b64encode(data).decode()
        )
        browser.close()
    for cold in (False, True):
        group = [row for row in rows if row["cold"] == cold]
        counts = {
            key: sum(r[key] for r in group)
            for key in ("correct", "miss", "wrong", "doubled", "ghost")
        }
        print("Start flat" if cold else "Turn flat", counts)
        angles = sorted(a for row in group for a in row["angles"])
        p95 = angles[int((len(angles) - 1) * 0.95)]
        print(f"Preview to rig, {len(angles)} wrist-tip directions, p95 {p95:.2f}°")
        assert p95 < 2
        assert len(group) == 8 and all(r["correct"] > 0 for r in group)
        assert counts["wrong"] == counts["doubled"] == counts["ghost"] == 0


if __name__ == "__main__":
    main()
