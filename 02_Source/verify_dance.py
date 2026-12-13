"""Render each arm alone on a keyed background and test connectivity."""

from playwright.sync_api import sync_playwright
from dance import DATA, TARGET, retarget, torso_motion
import glove_turn
import numpy as np

TEST = """
async (palms) => {
  live=false; setPlaying(false);
  // Include off-camera wrist positions during the final downward release.
  canvas.width=800; canvas.height=800;
  // Use the final scene, hiding everything except one shoulder, sleeve and hand.
  const isolated=eval('('+render.toString()
      .replace('gl.clearColor(r/255,g/255,b/255,1)','gl.clearColor(0,1,0,1)')
      .replace('face.update(n,expr,x,y);','')
      .replace('const h=near?697:1240;', 'const h=1800;')
      .replace('const layer=byName.get(name);',
          "if(name!=='肩部'&&!/^(上臂|宽袖|袖口)/.test(name))return;const layer=byName.get(name);")
      .replace('function limb(s,upper){','function limb(s,upper){if(s!==side)return;')+')');
  const w=canvas.width,h=canvas.height,count=w*h;
  const data=new Uint8Array(4*count), queue=new Int32Array(count), seen=new Int32Array(count);
  const failures=[], extents=[10,10,10,10,10]; let iteration=0;
  let side=0;
  function offset(x,y){return Math.floor((x-crop[0])*w/crop[2])+w*(h-1-Math.floor((y-crop[1])*h/crop[3]))}
  for(side=0;side<2;side++){
    const [sx,sy]=model.anchors[side][0];
    for(let n=0;n<frames;n++){
      iteration++;
      isolated(n,'auto',false);
      gl.readPixels(0,0,w,h,gl.RGBA,gl.UNSIGNED_BYTE,data);
      if(gl.getError()!==0)throw Error('webgl '+n);
      const [ex,ey,wx,wy]=model.arms[n][side];
      const m=model.root[n];
      const project=(x,y)=>offset(m[0]*x+m[3]*y+m[6],m[1]*x+m[4]*y+m[7]);
      const at=project(sx,sy);
      let head=0, tail=1;
      queue[0]=at;seen[at]=iteration;
      while(head<tail){
        const a=queue[head++];
        for(let i=0;i<4;i++){
          const k=a+(i<2?(i===0?1:-1):(i===2?w:-w));
          if(k<0||k>=count||seen[k]===iteration||data[k*4]<12&&data[k*4+1]>235)continue;
          queue[tail++]=k;seen[k]=iteration;
        }
      }
      const targets=[[sx,sy],[ex,ey],[(ex+wx)*.5,(ey+wy)*.5],[wx,wy],palms[n][side]];
      for(let j=0;j<targets.length;j++){
        const p=project(...targets[j]);
        let hit=0;
        for(let dy=-1;dy<=1;dy++)for(let dx=-1;dx<=1;dx++)if(seen[p+dx+dy*w]===iteration)hit++;
        extents[j]=Math.min(extents[j],hit);
        if(!hit)failures.push([side,n,j]);
      }
    }
  }
  return {iteration,extents,misses:failures.length,failed:failures.slice(0,10)}
}
"""

if __name__ == "__main__":
    with sync_playwright() as pw:
        with pw.chromium.launch(args=["--enable-unsafe-swiftshader"]) as b:
            page = b.new_page()
            page.goto(TARGET.as_uri())
            page.wait_for_function("ready===true")
            ref = np.load(DATA / "关节.npz")
            _, arms = retarget(ref, torso_motion(ref)[0])
            # Sample the same 65% wrist-to-knuckle point after wrist rotation.
            hands = ref["hand"]
            offsets = glove_turn.palm_offsets(hands, glove_turn.correction(hands))
            np.testing.assert_allclose(
                page.evaluate("model.palmAngles"),
                np.arctan2(offsets[..., 1], offsets[..., 0]),
                atol=6e-6,
            )
            palms = arms[:, :, 2:4] + offsets * arms[:, :, 4:5] * 0.65
            result = page.evaluate(TEST, palms.tolist())
            print(result)
            assert result["iteration"] == 1270 and result["misses"] == 0
