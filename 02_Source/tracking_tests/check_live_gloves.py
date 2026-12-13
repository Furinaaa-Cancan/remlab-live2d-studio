"""Exercise sideways palms, sleeve occlusion and hit testing without media devices."""

from pathlib import Path
import sys

from playwright.sync_api import sync_playwright

SOURCE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SOURCE))

from arm_parts import ANCHORS  # noqa: E402
import glove_rig  # noqa: E402

CHECK = """
([rigs,anchors])=>{
  const canvas=document.createElement('canvas');
  canvas.width=420;canvas.height=320;
  const gl=canvas.getContext('webgl2',{depth:false,premultipliedAlpha:true});
  gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE_MINUS_SRC_ALPHA);
  const renderer=LiveGloves.create(gl,rigs,anchors);
  const pixels=new Uint8Array(canvas.width*canvas.height*4);
  const view=[0,0,canvas.width,canvas.height],root=[1,0,0,0,1,0,0,0,1];
  const x=180,y=160;
  function check(value,message){
    if(!value)throw Error(message);
  }
  let cases=0;
  for(const s of [0,1]){
    const skin=GloveSkin.create(rigs[s]),[,,e,gold,w]=anchors[s];
    const theta=Math.atan2(w[1]-e[1],w[0]-e[0]),a=Math.cos(theta),b=Math.sin(theta);
    for(const roll of [-1,1]){
      // Fingers point horizontally. Rotate the normal through 90 degrees
      // so the palm faces up/down, as if the actor were carrying a tray.
      const pose=rigs[s].joints.map(([u,v,z])=>[-v,-z*roll,u*roll]);
      const vertices=skin.deform(pose);
      for(const tilt of [0,.62,1.55,-1.55,Math.PI]){
        const c=Math.cos(tilt),d=Math.sin(tilt);
        const rest=Math.hypot(w[0]-e[0],w[1]-e[1]);
        for(const [span,facing] of [[68,1],[96,1],[160,.89],[245,.7],[346,0],[425,0]]){
          const label=JSON.stringify({s,roll,tilt,facing,span});
          const {tip:length,breadth:width}=Elbow.profile(rest,span,facing);
          const m=[length*a*c+width*b*d,length*a*d-width*b*c,0,
                   length*b*c-width*a*d,length*b*d+width*a*c,0,0,0,1];
          gl.clear(gl.COLOR_BUFFER_BIT);
          renderer.draw(s,vertices,x,y,view,root,m);
          gl.readPixels(0,0,canvas.width,canvas.height,gl.RGBA,gl.UNSIGNED_BYTE,pixels);
          check(!gl.getError()&&gl.isEnabled(gl.BLEND)&&!gl.isEnabled(gl.DEPTH_TEST),label);
          check(renderer.hit(s,pose[9][0],pose[9][1],2),'missing palm '+label);
          check(!renderer.hit(s,-125,100),'empty point picked '+label);
          for(let i=0;i<pixels.length;i+=4){
            check(Math.max(pixels[i],pixels[i+1],pixels[i+2])<=pixels[i+3]+1,
                  'non-premultiplied edge '+label);
          }
          // Independently project the painted edge from Gloves.frontLip.
          // Offset in screen pixels so short and long sleeves test the same
          // narrow strip immediately on either side of the original ink.
          function lip(offset,depth){
            const t=13+offset,r=99.65-11*Math.sqrt(1-(offset/84)**2)+depth/length;
            const u=gold[0]-w[0]+(s?1:-1)*(.82*t-.572*r);
            const v=gold[1]-w[1]+.572*t+.82*r;
            return [m[0]*u+m[3]*v,m[1]*u+m[4]*v];
          }
          function pixel([u,v]){
            return 4*((canvas.height-1-y-Math.round(v))*canvas.width+x+Math.round(u));
          }
          const end=[-71*length*c,-71*length*d];
          if(tilt===Math.PI){
            // Fold the arm back so a distal palm covers the cut end.
            // The silk must not punch through the visible hand.
            check(renderer.hit(s,...end)&&pixels[pixel(end)+3]>230,
                  'visible palm clipped by sleeve '+label);
            cases++;
            continue;
          }
          check(!renderer.hit(s,...end),'exposed cut ring '+label);
          let widthAtLip=0,matched=0;
          for(let t=-75;t<=75;t++){
            const pt=lip(t,4),i=pixel(pt);
            if(pixels[i]>218&&pixels[i+1]>206&&pixels[i+2]>216){
              widthAtLip++;
              if(renderer.hit(s,...pt))matched++;
            }
            if(tilt===0)check(pixels[pixel(lip(t,-2))+3]<20,'wrist over front rim '+label);
          }
          check(widthAtLip>=20&&matched>=widthAtLip-2,'wrist pinched or clipped '+label);
          // The glove pass must leave the sleeve artist's lining untouched.
          // At least one side is uncovered even when the palm is sideways.
          let transparent=0;
          for(const t of [-44,44])for(let depth=1;depth<=10;depth++){
            if(pixels[pixel(lip(t,depth))+3]<20)transparent++;
          }
          check(transparent>=9,'glove overpainted sleeve lining '+label);
          cases++;
        }
      }
    }
  }
  return cases;
}
"""


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--enable-unsafe-swiftshader"])
        page = browser.new_page()
        for source in ["elbow.js", "glove_skin.js", "live_gloves.js"]:
            page.add_script_tag(content=(SOURCE / source).read_text(encoding="utf-8"))
        count = page.evaluate(CHECK, [glove_rig.build(), [ANCHORS["R"], ANCHORS["L"]]])
        browser.close()
    print(f"Checked {count} tray poses, cuff visibility, premultiplication and picking.")


if __name__ == "__main__":
    main()
