"""Exercise the packed Handcap renderer without requesting camera or microphone access."""

import argparse
import base64
from pathlib import Path

import cv2
import numpy as np
from playwright.sync_api import sync_playwright


PLAYER = Path(__file__).resolve().parents[2] / "01_Player" / "Handcap.html"

# Keep the normal framebuffer intact. Replay only the actual limb draw calls
# into a transparent atlas so the bodice cannot hide a hole between layers.
# Every mask pixel covers two units of the stage in both directions.
SETUP = r"""()=>{
  const s=Sand,c=document.querySelector('#stage canvas'),gl=c.getContext('webgl2');
  s.wind(0);s.pose(634);s.track({yaw:0,pitch:0,roll:0,gazeX:0,gazeY:0,face:{}});
  const rest=s.handRest(),dt=1000/30;
  let clock=performance.now();
  Object.defineProperty(performance,'now',{value:()=>clock});
  window.requestAnimationFrame=()=>0;
  const W=480,H=320,top=370;
  const output=document.createElement('canvas');output.width=W;output.height=3*H;
  const ctx=output.getContext('2d');
  const fb=gl.createFramebuffer(),buf=gl.createRenderbuffer();
  gl.bindFramebuffer(gl.FRAMEBUFFER,fb);gl.bindRenderbuffer(gl.RENDERBUFFER,buf);
  gl.renderbufferStorage(gl.RENDERBUFFER,gl.RGBA8,W*2,H*3);
  gl.framebufferRenderbuffer(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.RENDERBUFFER,buf);
  if(gl.checkFramebufferStatus(gl.FRAMEBUFFER)!==gl.FRAMEBUFFER_COMPLETE)throw Error('mask framebuffer');
  gl.bindFramebuffer(gl.FRAMEBUFFER,null);
  const pixels=new Uint8Array(W*H*24),masks=ctx.createImageData(W,H*2);
  const uniform=(program,key)=>{
    const loc=gl.getUniformLocation(program,key);
    return loc===null?null:gl.getUniform(program,loc);
  };
  const main=gl.getParameter(gl.CURRENT_PROGRAM);
  const crop=uniform(main,'crop'),root=uniform(main,'root');
  const screen=(x,y)=>[(root[0]*x+root[3]*y+root[6])/2,
                       (root[1]*x+root[4]*y+root[7]-top)/2];
  let recording=false,elbows,order,side;
  for(const name of ['drawArrays','drawElements']){
    const draw=gl[name].bind(gl);
    gl[name]=(...args)=>{
      draw(...args);
      if(!recording||gl.getParameter(gl.FRAMEBUFFER_BINDING))return;
      const program=gl.getParameter(gl.CURRENT_PROGRAM);
      const limb=uniform(program,'elbowInfo');
      let layer;
      if(limb?.[3]){
        side=limb[0]<481?1:0;
        layer=limb[3]>0?0:1;
        const m=uniform(program,'bone'),[x,y]=limb;
        elbows[side]=screen(m[0]*x+m[3]*y+m[6],m[1]*x+m[4]*y+m[7]);
      }else if(name==='drawArrays'&&uniform(program,'art')!==null){
        layer=2;order.push(side);
      }else return;
      const port=gl.getParameter(gl.VIEWPORT),scissor=gl.isEnabled(gl.SCISSOR_TEST);
      const box=gl.getParameter(gl.SCISSOR_BOX);
      gl.bindFramebuffer(gl.FRAMEBUFFER,fb);
      gl.enable(gl.SCISSOR_TEST);gl.scissor(side*W,layer*H,W,H);
      gl.viewport(side*W+Math.round(crop[0]/2),layer*H+H+Math.round((top-crop[1]-crop[3])/2),
                  Math.round(crop[2]/2),Math.round(crop[3]/2));
      draw(...args);
      gl.bindFramebuffer(gl.FRAMEBUFFER,null);gl.viewport(...port);gl.scissor(...box);
      if(!scissor)gl.disable(gl.SCISSOR_TEST);
    };
  }

  // Each keyframe stores elbow half-separation, elbow Y, wrist half-
  // separation, wrist Y, bend and roll. All arms use the same drawing units.
  const keys=[
    [0,175,810,217,650,0,0],[36,0,810,217,650,0,0],
    [48,0,810,217,650,0,0],[84,175,810,217,650,0,0],
    [114,210,830,221,763,0,0],[124,210,830,221,763,0,0],
    [161,210,798,258,505,0,0],[193,210,798,258,505,106,0],
    [239,210,798,258,505,106,180],[274,210,798,258,505,0,180]
  ];
  function goals(i){
    const k=Math.max(1,keys.findIndex(row=>row[0]>=i)),p=keys[k-1],q=keys[k];
    const t=(1-Math.cos(Math.PI*(i-p[0])/(q[0]-p[0])))/2;
    const [,gap,ey,spread,y,bend,roll]=p.map((x,j)=>x+t*(q[j]-x));
    return rest.map((hand,slot)=>{
      const sign=slot?-1:1,x=481.5+spread*sign,ex=481.5+gap*sign;
      const u=Math.hypot(ex-(slot?302:661),ey-679),f=Math.hypot(x-ex,y-ey);
      const angle=sign*bend*Math.PI/180,r=roll*Math.PI/180;
      const joints=hand.map(([a,b,z])=>{
        const h=a*Math.cos(r)-z*Math.sin(r);
        return [h*Math.cos(angle)-b*Math.sin(angle),h*Math.sin(angle)+b*Math.cos(angle),
                a*Math.sin(r)+z*Math.cos(r)];
      });
      const g={x,y,joints,projection:1,direction:angle-Math.PI/2,
        size:94+(i<=84?sign*(i%2?1:-1):-sign),trackId:slot+1,
        forearm:{dx:(ex-x)*340/346,dy:(ey-y)*340/346,weight:1,upper:u/288,
          lower:f/346,facing:Math.sqrt(1-(f/346)**2)}};
      if(i<=84)g.elbow={x:sign*gap/359,y:(ey-679)/359,blend:1};
      return g;
    });
  }
  function render(i){
    s.trackHands(goals(i));clock+=dt;s.close(false);
  }
  for(let i=0;i<34;i++)render(0);
  window.sample=i=>{
    gl.bindFramebuffer(gl.FRAMEBUFFER,fb);gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT);
    gl.bindFramebuffer(gl.FRAMEBUFFER,null);
    elbows=[];order=[];recording=true;render(i);recording=false;
    if(gl.isContextLost()||gl.getError()||elbows.length!==2||order.length!==2)
      throw Error('Unexpected WebGL output at '+i+' elbows='+elbows.length+' order='+order);
    ctx.clearRect(0,0,W,H);
    ctx.drawImage(c,-crop[0]*c.width/crop[2],(top-crop[1])*c.height/crop[3],
      2*W*c.width/crop[2],2*H*c.height/crop[3],0,0,W,H);
    gl.bindFramebuffer(gl.FRAMEBUFFER,fb);
    gl.readPixels(0,0,W*2,H*3,gl.RGBA,gl.UNSIGNED_BYTE,pixels);
    gl.bindFramebuffer(gl.FRAMEBUFFER,null);
    for(let s=0;s<2;s++)for(let y=0;y<H;y++)for(let x=0;x<W;x++){
      const j=4*(s*W*H+y*W+x),b=4*((H-1-y)*W*2+s*W+x)+3;
      masks.data[j]=pixels[b];masks.data[j+1]=pixels[b+W*H*8];
      masks.data[j+2]=pixels[b+W*H*16];masks.data[j+3]=255;
    }
    ctx.putImageData(masks,0,H);
    const wrists=s.wrists().map(([x,y])=>[(x*crop[2]+crop[0])/2,(y*crop[3]+crop[1]-top)/2]);
    return {elbows,wrists,order,image:output.toDataURL().split(',')[1]};
  };
  return keys.at(-1)[0]+1;
}"""


def capture(page, i):
    row = page.evaluate("i=>sample(i)", i)
    data = np.frombuffer(base64.b64decode(row.pop("image")), np.uint8)
    image, right, left = np.split(cv2.imdecode(data, cv2.IMREAD_UNCHANGED), 3)
    return image, [right[:, :, 2::-1], left[:, :, 2::-1]], row


def patch(array, center, radius):
    x, y = np.rint(center).astype(int)
    part = array[y - radius : y + radius, x - radius : x + radius]
    assert part.shape[:2] == (2 * radius, 2 * radius), "joint outside stage crop"
    return part


def largest(mask):
    stats = cv2.connectedComponentsWithStats(mask.astype(np.uint8))[2]
    return stats[1:, cv2.CC_STAT_AREA].max(initial=0)


def holes(mask):
    """Background touching the outside edge of a crop is part of its silhouette."""
    count, labels, stats, _ = cv2.connectedComponentsWithStats((~mask).astype(np.uint8))
    outside = np.r_[labels[:, 0], labels[:, -1], labels[0], labels[-1]]
    return max((stats[k, 4] for k in set(range(1, count)) - set(outside)), default=0)


def seam(upper, sleeve, glove, elbow, wrist):
    elbow_contact = largest(patch(upper & sleeve, elbow, 24))
    cuff_contact = largest(patch(sleeve & glove, wrist, 38))
    wrist_hole = holes(patch(sleeve | glove, wrist, 37))
    detached = glove.sum() - largest(glove)
    return elbow_contact, cuff_contact, wrist_hole, detached


def pulse(earlier, prior, current):
    # Register on the displayed joints before comparing three successive
    # frames. Only score a change which disappears again one frame later.
    if earlier is None:
        return 0
    return max(
        largest(
            (cv2.absdiff(a, c) < 14)
            & (cv2.absdiff(a, b) > 52)
            & (cv2.absdiff(c, b) > 52)
        )
        for a, b, c in zip(earlier, prior, current)
    )


def analyze(page, n, sheet):
    report = []
    images = []
    earlier = prior = order = None
    for i in range(n):
        raw, masks, row = capture(page, i)
        alpha = raw[:, :, 3:].astype(np.float32) / 255
        image = (raw[:, :, :3] * alpha + 240 * (1 - alpha)).astype(np.uint8)
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        upper, sleeve, glove = np.stack(masks).transpose(3, 0, 1, 2) > 115
        elbows, wrists = row["elbows"], row["wrists"]
        if order is None:
            order = row["order"]
            assert sorted(order) == [0, 1]
        assert row["order"] == order, f"glove stacking reversed at frame {i}"
        layers = [
            seam(upper[s], sleeve[s], glove[s], elbows[s], wrists[s]) for s in (0, 1)
        ]
        elbow, cuff, hole, island = zip(*layers)

        # Signed inner-edge separation across the two painted elbows. The
        # centre lines may remain far apart even when the cloth touches.
        center = np.mean(elbows, axis=0)
        y = round(center[1])
        gaps = []
        for r in range(y - 7, y + 8):
            right, left = (np.flatnonzero(a[r]) for a in sleeve)
            if right.size and left.size:
                gaps.append(right.min() - left.max() - 1)
        assert gaps, f"missing sleeve outline at frame {i}"
        area = (sleeve[0] & sleeve[1]).sum() / min(sleeve.sum(axis=(1, 2)))
        current = [cv2.getRectSubPix(gray, (80, 80), tuple(p)) for p in elbows + wrists]
        flash = pulse(earlier, prior, current)
        earlier, prior = prior, current
        report.append(
            (
                min(elbow),
                min(cuff),
                max(hole),
                max(island),
                np.median(gaps) * 2,
                area,
                flash,
            )
        )

        if sheet and i in (0, 30, 47, 84, 112, 123, 143, 161, 193, 216, 239, 274):
            target = center if i <= 84 else wrists[0]
            box = patch(image, np.clip(target, [110, 110], [370, 210]), 110).copy()
            cv2.putText(
                box, str(i), (5, 17), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255)
            )
            images.append(box)
    if sheet:
        panel = np.vstack(
            [np.hstack(images[i : i + 4]) for i in range(0, len(images), 4)]
        )
        assert cv2.imwrite(str(sheet), panel)
    elbow, cuff, hole, island, gap, overlap, flash = np.asarray(report).T
    touch = slice(42, 49)
    print(
        f"{n} WebGL frames at 30 fps, glove stacking {order}, minimum connected overlap "
        f"{elbow.min():.0f} elbow pixels and {cuff.min():.0f} wrist pixels"
    )
    print(
        f"Contact edge gap {np.median(gap[touch]):.1f} stage units, maximum sleeve overlap "
        f"{overlap.max():.2%}, largest wrist hole {hole.max():.0f} px, detached glove area {island.max():.0f} px"
    )
    print(
        f"Largest one-frame luminance pulse {flash.max():.0f}/6400 px at frame {flash.argmax() - 1}"
    )
    assert elbow.min() > 0, f"disconnected upper arm at frame {elbow.argmin()}"
    assert cuff.min() > 0, f"disconnected glove at frame {cuff.argmin()}"
    assert hole.max() <= 4, f"wrist aperture at frame {hole.argmax()}"
    assert island.max() <= 4, f"detached glove fragment at frame {island.argmax()}"
    assert np.max(np.abs(gap[touch])) <= 12, "sleeve edges have a gap or merged"
    assert overlap.max() < 0.06, f"merged sleeves at frame {overlap.argmax()}"
    assert min(gap[0], gap[84]) > 120, "elbows did not reopen"
    assert flash.max() < 128, (
        f"single-frame pulse near a joint at frame {flash.argmax() - 1}"
    )


def run(player, sheet):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--use-angle=metal", "--enable-gpu"])
        page = browser.new_page(
            viewport={"width": 1280, "height": 935}, device_scale_factor=1
        )
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)[:180]))
        page.on(
            "request",
            lambda r: errors.append(r.url[:80]) if r.url.startswith("http") else None,
        )
        page.goto(player.resolve().as_uri())
        page.evaluate("Sand.ready")
        n = page.evaluate(SETUP)
        analyze(page, n, sheet)
        browser.close()
        assert not errors, errors


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--player", type=Path, default=PLAYER)
    parser.add_argument(
        "--sheet", type=Path, help="optional contact sheet of representative crops"
    )
    args = parser.parse_args()
    run(args.player, args.sheet)
