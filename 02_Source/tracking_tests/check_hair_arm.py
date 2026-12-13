"""Measure strand visibility in the packed Handcap renderer with synthetic hand poses."""

import argparse
from pathlib import Path

from playwright.sync_api import sync_playwright


PLAYER = Path(__file__).resolve().parents[2] / "01_Player" / "Handcap.html"

PROBE = r"""()=>{
  const s=Sand,gl=document.querySelector('#stage canvas').getContext('webgl2');
  s.wind(0);s.pose(634);s.track({yaw:0,pitch:0,roll:0,gazeX:0,gazeY:0,face:{}});
  const hands=s.handRest(),shoulders=s.shoulders();
  let clock=performance.now();
  Object.defineProperty(performance,'now',{value:()=>clock});
  window.requestAnimationFrame=()=>0;

  // Replay the actual deformed meshes at two drawing units per pixel. White
  // attenuated by (1-source alpha) stores transmittance independently in
  // R (both strands), G (upper arm), B (sleeve and cuff), A (glove).
  const W=480,H=185,top=640;
  const fb=gl.createFramebuffer(),buf=gl.createRenderbuffer(),mask=new Uint8Array(W*H*4);
  gl.bindFramebuffer(gl.FRAMEBUFFER,fb);gl.bindRenderbuffer(gl.RENDERBUFFER,buf);
  gl.renderbufferStorage(gl.RENDERBUFFER,gl.RGBA8,W,H);
  gl.framebufferRenderbuffer(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.RENDERBUFFER,buf);
  if(gl.checkFramebufferStatus(gl.FRAMEBUFFER)!==gl.FRAMEBUFFER_COMPLETE)throw Error('mask framebuffer');
  gl.bindFramebuffer(gl.FRAMEBUFFER,null);
  const main=gl.getParameter(gl.CURRENT_PROGRAM);
  const get=key=>gl.getUniform(main,gl.getUniformLocation(main,key));
  const crop=get('crop'),port=gl.getParameter(gl.VIEWPORT);
  let recording=false,hanging,elbows,stack;
  for(const name of ['drawArrays','drawElements']){
    const draw=gl[name].bind(gl);
    gl[name]=(...args)=>{
      draw(...args);
      if(!recording||gl.getParameter(gl.FRAMEBUFFER_BINDING))return;
      const p=gl.getParameter(gl.CURRENT_PROGRAM);
      // The two hanging layers are the rear ribbon, then the long hair.
      const hair=p===main&&get('part')===2&&++hanging===2;
      const limb=p===main?get('elbowInfo'):null,segment=limb?.[3]??0;
      const glove=name==='drawArrays'&&gl.getUniformLocation(p,'art')!==null;
      // Above the ear, the lining, upper sleeve, forearm and cuff must
      // remain on the same side of the headpiece, including a raised arm
      // whose elbow is just OUTSIDE the shoulder.
      if(p===main&&get('part')===1)stack.head=++stack.seq;
      if(hair)stack.hair=++stack.seq;
      if(segment)stack.limbs[limb[0]<481?0:1].push([++stack.seq,Math.sign(segment)]);
      if(segment>0){
        const m=get('bone'),[x,y]=limb;
        elbows[x<481?0:1]=Math.abs(m[0]*x+m[3]*y+m[6]-481.5);
      }
      // Earlier arms cannot hide a strand, including behind-head poses.
      if(!hair&&(hanging<2||(!segment&&!glove)))return;
      gl.bindFramebuffer(gl.FRAMEBUFFER,fb);
      gl.viewport(Math.round(crop[0]/2),H+Math.round((top-crop[1]-crop[3])/2),
                  Math.round(crop[2]/2),Math.round(crop[3]/2));
      gl.colorMask(hair,segment>0,segment<0,glove);
      gl.blendFunc(gl.ZERO,gl.ONE_MINUS_SRC_ALPHA);
      draw(...args);
      gl.blendFunc(gl.ONE,gl.ONE_MINUS_SRC_ALPHA);
      gl.colorMask(true,true,true,true);
      gl.bindFramebuffer(gl.FRAMEBUFFER,null);gl.viewport(...port);
    };
  }

  function metrics(side){
    let area=0,upper=0,front=0,gap=0,missing=0;
    // Each strand stays in its own half of this chest crop. Count rows
    // containing less than a pixel of visible hair as a break.
    for(let y=0;y<H;y++){
      let row=0;
      for(let x=side*W/2;x<(1+side)*W/2;x++){
        const j=4*(y*W+x);
        const hair=1-mask[j]/255,near=(mask[j+2]/255)*(mask[j+3]/255);
        area+=hair;
        front+=hair*(1-near);
        upper+=hair*near*(1-mask[j+1]/255);
        row+=hair*near*mask[j+1]/255;
      }
      missing=row<1?missing+1:0;
      gap=Math.max(gap,missing);
    }
    return {area,upper,front,gap,visible:area-front-upper,elbow:elbows[side]};
  }

  function pose(gap,ey,spread,y,count=30,behindHead=false){
    const goals=hands.map((joints,slot)=>{
      const sign=slot?-1:1,x=481.5+sign*spread,ex=481.5+sign*gap;
      const u=Math.hypot(ex-shoulders[slot][0],ey-shoulders[slot][1]),f=Math.hypot(x-ex,y-ey);
      return {x,y,joints,projection:1,direction:-Math.PI/2,size:95-slot,trackId:slot+1,behindHead,
        elbow:{x:sign*gap/359,y:(ey-679)/359,blend:1},
        forearm:{dx:(ex-x)*340/346,dy:(ey-y)*340/346,weight:1,upper:u/288,
          lower:f/346,facing:Math.sqrt(Math.max(0,1-(f/346)**2))}};
    });
    hanging=0;elbows=[];stack={seq:0,limbs:[[],[]]};
    gl.bindFramebuffer(gl.FRAMEBUFFER,fb);gl.clearColor(1,1,1,1);gl.clear(gl.COLOR_BUFFER_BIT);
    gl.bindFramebuffer(gl.FRAMEBUFFER,null);
    for(let i=1;i<=count;i++){
      recording=i===count;s.trackHands(goals);clock+=1000/30;s.close(false);
    }
    recording=false;
    gl.bindFramebuffer(gl.FRAMEBUFFER,fb);gl.readPixels(0,0,W,H,gl.RGBA,gl.UNSIGNED_BYTE,mask);
    gl.bindFramebuffer(gl.FRAMEBUFFER,null);
    if(gl.isContextLost()||gl.getError()||hanging!==2||!elbows[0]||!elbows[1])
      throw Error('unexpected Handcap layers or WebGL error');
    return [metrics(0),metrics(1)];
  }

  const open=pose(435,715,675,640),still=pose(385,738,640,730);
  // Cross the 179.5-unit shoulder threshold slowly, keeping wrists out.
  const sweep=[pose(190,830,366,680)];
  for(let i=188;i>=170;i-=2)sweep.push(pose(i,830,366,680,3));
  const down=pose(224,936,224,1190);
  const front=pose(200,765,100,480),back=pose(200,765,100,480,8,true);
  const raised=pose(210,417,232,104),over=stack;
  pose(210,417,232,104,8,true);
  return {open,still,sweep,down,front,back,raised,over,rear:stack};
}"""


def verify(data):
    failures = []
    for side, label in enumerate(("left", "right")):
        sweep = [frame[side] for frame in data["sweep"]]
        start, end, down, front, back = (
            data[key][side] for key in ("open", "still", "down", "front", "back")
        )
        # Compare alpha areas after compositing, independently of strand motion.
        jump = max(abs(b["visible"] - a["visible"]) for a, b in zip(sweep, sweep[1:]))
        print(
            f"{label}  shoulder jump {jump:.1f} px  hanging gap {down['gap']} rows"
            f"  front / behind occlusion {front['front']:.1f} / {back['front']:.1f} px"
        )
        area = start["area"]
        assert area > 2000, f"{label} strand missing from test crop"
        assert sweep[0]["elbow"] > 184 and sweep[-1]["elbow"] < 175, (
            f"{label} elbow did not cross the shoulder"
        )
        if (
            min(start["visible"], end["visible"]) < 0.99 * area
            or abs(end["area"] - area) > 0.01 * area
        ):
            failures.append(f"{label} strand changed with arms clear")
        if jump > 0.04 * area:
            failures.append(f"{label} strand popped at the shoulder")
        if down["gap"] > 2:
            failures.append(f"{label} strand disappeared at the hanging sleeve")
        if front["front"] < 0.15 * area:
            failures.append(f"{label} raised forearm no longer covers hair")
        if back["upper"] + back["front"] > 0.01 * area:
            failures.append(f"{label} behind-head arm covered hair")
        assert data["raised"][side]["elbow"] > 184, "raised elbow fell inside shoulder"
        for case in ("over", "rear"):
            stack = data[case]
            order = stack["limbs"][side]
            assert stack["head"] > stack["hair"]
            if [segment for _, segment in order] != [1, 1, -1, -1]:
                failures.append(f"{label} {case} sleeve parts out of order {order}")
            elif case == "over" and order[0][0] < stack["head"]:
                failures.append(f"{label} raised sleeve behind temple/hair ornament")
            elif case == "rear" and order[-1][0] > stack["hair"]:
                failures.append(f"{label} rear sleeve in front of long hair")
        print(
            f"{label} raised / rear sleeve sequence {data['over']['limbs'][side]} / {data['rear']['limbs'][side]}"
        )
    assert not failures, ", ".join(failures)


def run(player):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            args=[
                "--use-angle=metal",
                "--enable-gpu",
                "--use-fake-device-for-media-stream",
                "--use-fake-ui-for-media-stream",
            ]
        )
        page = browser.new_page(viewport={"width": 1280, "height": 935}, offline=True)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)[:180]))
        page.on(
            "request",
            lambda r: errors.append(r.url[:80]) if r.url.startswith("http") else None,
        )
        page.goto(player.resolve().as_uri())
        page.evaluate("Sand.ready")
        data = page.evaluate(PROBE)
        browser.close()
        assert not errors, errors
        verify(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--player", type=Path, default=PLAYER)
    run(parser.parse_args().player)
