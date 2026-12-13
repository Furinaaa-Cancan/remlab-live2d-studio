"""Exercise the shipped IK solver, real pointer events, and inked glove masks."""

from base64 import b64decode
from math import dist
from pathlib import Path
from tempfile import TemporaryDirectory

import cv2
import numpy as np
from playwright.sync_api import sync_playwright


PLAYER = Path(__file__).resolve().parents[1] / "01_Player" / "index.html"


def instrument(target):
    # Inspect the actual texture after the sleeve clip and before WebGL scaling.
    # The public player needs no test hooks.
    text = PLAYER.read_text(encoding="utf-8")
    for marker, probe in [
        (
            "const started=init();",
            "window.rig={model,HandDrag,textures:[],get hands(){return hands},get drag(){return armDrag},get crop(){return crop}};",
        ),
        (
            "gl.texImage2D(target,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,canvas);",
            "window.rig.textures[side]=canvas;",
        ),
    ]:
        assert text.count(marker) == 1, marker
        text = text.replace(marker, probe + marker)
    target.write_text(text, encoding="utf-8")


def check_gaps(page):
    # Hand/frame pairs use the package order and zero-based frame numbers.
    for side, frame in [
        (0, 151),
        (0, 152),
        (0, 165),
        (0, 195),
        (0, 375),
        (1, 221),
        (1, 252),
        (1, 383),
        (1, 428),
        (1, 429),
        (1, 430),
        (0, 91),
    ]:
        scale, png = page.evaluate(
            """([side,n])=>{
          Sand.pose(n);
          return [2.6*rig.model.arms[n][side][4],rig.textures[side].toDataURL().split(',')[1]];
        }""",
            [side, frame],
        )
        pixels = cv2.imdecode(
            np.frombuffer(b64decode(png), np.uint8), cv2.IMREAD_UNCHANGED
        )
        body = (pixels[:, :, 3] >= 128).astype("uint8")
        cv2.floodFill(body, None, (0, 0), 2)
        area = np.count_nonzero(body == 0) / scale**2
        # Preserve projected contacts. The elbow turn opens R151's gap at R152.
        assert (area >= 50) == ((side, frame) in {(0, 91), (0, 151)}), (side, frame, area)
        print(f"{'RL'[side]}{frame} enclosed area {area:.2f}")


def check_direct_color(page):
    # Inspect the final clipped texture. Vector ink lacks the normal-based shadow.
    for side, n in [(0, 419), (1, 419), (1, 153)]:
        count = page.evaluate("""([side,n])=>{
            if(!rig.model.gloves[side].renders?.[n])return null;
            Sand.pose(n);
            const c=rig.textures[side];
            const rgba=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
            let count=0;
            for(let i=0;i<rgba.length;i+=4)
                if(rgba[i]===233&&rgba[i+1]===220&&rgba[i+2]===234&&rgba[i+3]===255)count++;
            return count;
        }""", [side, n])
        if count is not None:
            assert count > 50, (side, n, count)
            print(f"{'RL'[side]}{n} direct shadow: {count} pixels")


def check_pointer(page):
    # In this viewport the V-sign fingertip travels directly to its shoulder.
    page.evaluate("""() => {
      Sand.pose(132);Sand.pin(true);Sand.close(false);
      document.addEventListener('pointermove',e=>{if(e.buttons)window.moves++});
    }""")
    results = []
    for steps in (1, 103):
        page.evaluate("Sand.pose(132);window.moves=0")
        page.mouse.move(144.3885582146266, 396.2561703544391)
        page.mouse.down()
        assert page.evaluate("Sand.state().held && rig.drag.front===1")
        page.mouse.move(360.1892269599271, 535.4031520748467, steps=steps)
        page.mouse.up()
        assert page.evaluate("Sand.state().fixed && window.moves") == steps
        results.append(
            page.evaluate("rig.drag.frame(132,rig.crop,rig.model.root[132])[1]")
        )
    a, b = results
    elbow, wrist = dist(a[:2], b[:2]), dist(a[2:4], b[2:4])
    print(f"Fingertip drag, 1 vs 103 events: elbow {elbow:.5f}, wrist {wrist:.5f}")
    assert max(elbow, wrist) < 0.01, results


def check_paths(page):
    # Determine two visible grip points per glove. Run the path comparison
    # in drawing coordinates, independently of CSS scaling and the frame clock.
    count, elbow, wrist = page.evaluate("""() => {
      const {model,HandDrag,hands}=rig, unit=[1,0,0,0,1,0,0,0,1], box=[0,0,1600,1240];
      const canvas={getBoundingClientRect:()=>({left:0,top:0,width:1600,height:1240})};
      const event=(x,y)=>({clientX:x,clientY:y,button:0,pointerId:1});
      let count=0,elbow=0,wrist=0;
      for(const n of [61,90,132,153,239,317,419,495,598]){
        Sand.pose(n);
        const drag=HandDrag.create({canvas,model,hit:hands.hit});
        drag.frame(n,box,unit);
        for(const side of [0,1]){
          const [a,b]=model.anchors[side][0],[,,wx,wy,k]=model.arms[n][side];
          const angle=model.palmAngles[n][side],c=Math.cos(angle),s=Math.sin(angle);
          const points=[];
          for(let i=-90;i<=90;i+=3)for(let j=0;j<=250;j+=3){
            const u=c*j-s*i,v=s*j+c*i;
            if(hands.hit(side,n,u/k,v/k,0)&&drag.hover(event(wx+u,wy+v))===side)
              points.push({x:wx+u,y:wy+v,palm:Math.hypot(j-48,i),tip:Math.hypot(u,v)});
          }
          const palm=points.sort((p,q)=>p.palm-q.palm)[0],tip=points.sort((p,q)=>q.tip-p.tip)[0];
          for(const {x,y} of [palm,tip]){
            const targets=[[2*a-x,2*b-y],[a,b],[a-540,b],[a+540,b],[a,b-540],[a,b+540],
                           [a+740,b-70],[a-740,b+70]];
            for(const [tx,ty] of targets){
              function run(steps){
                drag.reset();drag.frame(n,box,unit);
                if(!drag.down(event(x,y))||drag.front!==side)throw Error('Missed glove '+n);
                for(let j=1;j<=steps;j++)drag.move(event(x+(tx-x)*(j/steps),y+(ty-y)*(j/steps)));
                const pose=drag.frame(n,box,unit)[side];
                drag.reset();
                return pose;
              }
              const ref=run(Math.ceil(Math.hypot(tx-x,ty-y)/3.7));
              for(const steps of [1,2,4,8]){
                const p=run(steps);
                elbow=Math.max(elbow,Math.hypot(p[0]-ref[0],p[1]-ref[1]));
                wrist=Math.max(wrist,Math.hypot(p[2]-ref[2],p[3]-ref[3]));
              }
              count++;
            }
          }
        }
      }
      return [count,elbow,wrist];
    }""")
    print(
        f"{count} straight drags, max differences: elbow {elbow:.6f}, wrist {wrist:.6f}"
    )
    assert count == 288 and max(elbow, wrist) < 0.01


if __name__ == "__main__":
    with (
        TemporaryDirectory() as tmp,
        sync_playwright() as pw,
        pw.chromium.launch(args=["--enable-unsafe-swiftshader"]) as browser,
    ):
        target = Path(tmp) / "hands.html"
        instrument(target)
        page = browser.new_page(
            viewport={"width": 1440, "height": 900}, reduced_motion="reduce"
        )
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(target.as_uri())
        page.evaluate("Sand.ready")
        page.evaluate("Sand.play(false);Sand.close(false)")
        # Exercise input routing without spending a render frame per move.
        page.evaluate("window.requestAnimationFrame=()=>0")
        check_gaps(page)
        check_direct_color(page)
        check_pointer(page)
        check_paths(page)
        assert not errors, errors
