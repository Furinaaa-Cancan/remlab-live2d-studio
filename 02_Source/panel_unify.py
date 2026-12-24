"""Give both live players the same controls in the same places.

Sandrone's camera card, face positioning and hand bar come from her capture
templates. Columbina keeps her own trackers and rig: the build adds the same
card, panel and bar to her page, plus a few hooks so they can drive her
trackers. Controls that only one rig has stay in that character's section.
"""

import json
import math
from pathlib import Path
import re
from base64 import b64encode

SOURCE = Path(__file__).resolve().parent
TEMPLATES = SOURCE.parent / "01_Player/templates"


def _read(name):
    return (SOURCE / name).read_text(encoding="utf-8")


def _swap(text, old, new, what):
    if text.count(old) != 1:
        raise ValueError(f"Unexpected {what}: {old[:70]!r}")
    return text.replace(old, new)


def camera_card(page, privacy):
    """Replace the packed player's camera card with the shared one."""
    start, end = page.index('<div id="cam" role="group"'), page.index('<script id="mp-bundle"')
    old = page[start:end]
    # Its style travels with it, so it comes after the packed card's own rules.
    card = "<style>" + _read("camera_card.css") + "</style>\n" + _read("camera_card.html")
    # Every control the players look up must still be there.
    for name in re.findall(r'\bid="([\w-]+)"', old):
        if f'id="{name}"' not in card:
            raise ValueError(f"The camera card lost #{name}")
    still = b64encode((SOURCE.parent / "03_Assets/Face/head3d.webp").read_bytes()).decode()
    card = _swap(card, "__STILL__", "data:image/webp;base64," + still, "camera card")
    return page[:start] + _swap(card, "__PRIVACY__", privacy, "camera card") + page[end:]


def columbina_layer():
    """Style, markup and code for Columbina's camera card, face positioning and hand bar."""
    face = (TEMPLATES / "Facecap.part.html").read_text(encoding="utf-8")
    style = face.split("<style>", 1)[1].split("</style>", 1)[0]
    style = style.replace("__UI_STYLE__", _read("face_ui.css")).replace("__FIT_STYLE__", _read("face_fit.css"))
    body = face.split("</style>", 1)[1]
    body = camera_card(body, "视频只在本机处理，不会上传。")
    markup = body[body.index('<section id="fit-panel"'):body.index('<script id="mp-bundle"')]
    # Her trackers read #cap-video. The card only needs the preview canvas slot.
    markup, n = re.subn(r'<video id="cam-video"[^>]*></video>\n?', "", markup)
    markup, m = re.subn(r'<canvas id="cam-dots"[^>]*></canvas>', "", markup)
    if n != 1 or m != 1 or "__" in style + markup:
        raise ValueError("Unexpected Sandrone camera card")
    hand = (TEMPLATES / "Handcap.part.html").read_text(encoding="utf-8")
    style += hand.split("<style>", 1)[1].split("</style>", 1)[0]
    bar = hand[hand.index('<div id="hand-bar"'):hand.index("<script")]
    code = "\n".join(_read(f) for f in ("face_ui.js", "face_fit_ui.js", "panel_columbina.js"))
    if "</script" in code or "</style" in style:
        raise ValueError("Unexpected end tag in the Columbina camera layer")
    return style, markup + bar, code


def wire_columbina_panel(runtime):
    """Expose Columbina's capture session to the shared camera card and hand bar."""
    def swap(old, new):
        nonlocal runtime
        new = new.replace("CAM?.", "globalThis.ColumbinaCam?.").replace("CAM.", "globalThis.ColumbinaCam.")
        runtime = _swap(runtime, old, new, "Columbina capture")

    # One control object, created inside her capture closure.
    swap("\n function enable(){", """
 const shared=window.ColumbinaCam={video,gain:1,bodyOn:true,handsOn:true,
  get session(){return current},get stats(){return engines?.face.stats},
  startBody(s,callback){s.onBody=callback;s.bodyReady=true;if(shared.bodyOn)engines.body.start(video,callback)},
  body(on){
   shared.bodyOn=on;const s=current;
   if(!s?.running||!engines)return;
   engines.body.stop();s.body=null;s.shown=null;s.feed=null;s.bodyTrack=TorsoTracking.create();
   if(on&&s.onBody)engines.body.start(video,s.onBody)
  },
  hands(on){
   shared.handsOn=on;const s=current;
   if(!s?.running)return;
   s.stopHands?.();s.stopHands=null;s.hands=[];s.input?.resetHands();palms.resetTracking();
   if(on&&s.handReady)handsLoop(s,s.handEngine)
  },
  anchor(side){
   const s=current;
   if(!s?.input?.anchor(side))return false;
   palms.resetTracking();return true
  }
 };
 function enable(){""")
    # The hooks reach the control object as a global ("CAM" below): CI
    # checks compile parts of her capture code without this closure.
    swap("  current=null;latest=null;error=why;", "  current=null;latest=null;error=why;CAM?.onStop?.(why,s);")
    swap("  const tracker=s.faceTrack=Tracking.create({aspect:video.videoWidth/video.videoHeight});",
         "  const tracker=s.faceTrack=Tracking.create({aspect:video.videoWidth/video.videoHeight});CAM?.onTracker?.(tracker);")
    swap("    s.result=s.faceTrack.update(result,t)\n   });",
         "    s.result=s.faceTrack.update(result,t);CAM?.onFace?.(result,t,s.result)\n   });")
    swap("   palms.observe(hands,now,aspect,r)\n  },", "   palms.observe(hands,now,aspect,r);CAM?.onHands?.(hands,now)\n  },")
    swap("    if(ok){window.LiveAssets.ready('hand');handsLoop(s,engine)}",
         "    if(ok){window.LiveAssets.ready('hand');s.handReady=true;if(CAM?.handsOn!==false)handsLoop(s,engine)}")
    # Keep the body callback so the 身体开/关 button can restart it.
    swap("    tasks.body.start(video,(result,t,cost,frame)=>{", "    CAM.startBody(s,(result,t,cost,frame)=>{")
    # The 幅度 slider scales hand travel, as in Sandrone's hand bar.
    swap("mapping.update(hands,now,aspect,1,null,r)", "mapping.update(hands,now,aspect,CAM?.gain??1,null,r)")
    # The canvas fills the stage, as Sandrone's does, so a hand reaching past
    # the painted portrait is no longer cut off at an invisible edge. Each
    # framing keeps its height and centre and widens to the canvas's ratio,
    # so the portrait stays where the poster shows it. 双臂全景 is 1.3 times
    # wider, hem kept in place.
    swap("function crop(){return state.close?[174,79,612,807.32]:[10,-45,940,1240]}",
         "function crop(){\n"
         " const [l,t,w,h]=state.close?[174,79,612,807.32]:CAM?.wide?[-131,-417,1222,1612]:[10,-45,940,1240],"
         "a=canvas.width/canvas.height;\n"
         " return a>=w/h?[l+(w-h*a)/2,t,h*a,h]:[l,t,w,w/a]\n}")
    swap("""function sizeStage(){
 const step=Math.max(20,Math.min(40,Math.ceil(canvas.clientHeight*devicePixelRatio/62)));
 if(canvas.width!==47*step||canvas.height!==62*step){
  canvas.width=47*step;canvas.height=62*step
 }
}
sizeStage();
window.addEventListener('resize',sizeStage);""", """function sizeStage(){
 const step=Math.max(20,Math.min(40,Math.ceil(canvas.clientHeight*devicePixelRatio/62)));
 const H=62*step,W=Math.round(H*canvas.clientWidth/Math.max(1,canvas.clientHeight));
 if(W>0&&(canvas.width!==W||canvas.height!==H)){canvas.width=W;canvas.height=H}
}
sizeStage();
window.addEventListener('resize',sizeStage);
new ResizeObserver(sizeStage).observe(canvas);""")
    # Arms start and reset to 垂手, as on Sandrone's page.
    swap(" let mapping,drag,live,shot=496,mode='palm',showBones=false,playingFrame=496,recorded=true;",
         " let mapping,drag,live,shot=635,mode='down',showBones=false,playingFrame=635,recorded=true;")
    swap("  if(reset){for(const a of arms)a.flow=null;shot=496;drag?.reset();mode='palm'}",
         "  if(reset){for(const a of arms)a.flow=null;shot=635;drag?.reset();mode='down'}")
    # The head turns while the face is pressed and dragged, then springs
    # back, as on Sandrone's page. Hovering only moves the eyes.
    swap("let ptr=null, px=0,py=0, tx=0,ty=0, gazeX=0,gazeY=0,",
         "let ptr=null, px=0,py=0, tx=0,ty=0, lookX=0,lookY=0,lookUntil=-9, gazeX=0,gazeY=0,")
    swap(" tx=mix(tx,x,ease(10));ty=mix(ty,y,ease(10));gazeX=mix(gazeX,clamp(x+p.gazeX/100,-1,1),ease(19));gazeY=mix(gazeY,clamp(y+p.gazeY/100,-1,1),ease(19));",
         " const lw=ptr?0:smooth((lookUntil-t)/.35);"
         "tx=mix(tx,x,ease(10));ty=mix(ty,y,ease(10));gazeX=mix(gazeX,clamp(mix(x,lookX,lw)+p.gazeX/100,-1,1),ease(19));gazeY=mix(gazeY,clamp(mix(y,lookY,lw)+p.gazeY/100,-1,1),ease(19));")
    swap("\nfunction aim(e){", "\nfunction look(e){\n const [x,y]=point(e);\n lookX=clamp((x-480)/315,-1,1);lookY=clamp((405-y)/370,-1,1);\n lookUntil=t+1.25;lastControl=t\n}\nfunction aim(e){")
    swap("\n if(!manual)aim(e)\n});", "\n if(ptr&&!manual)aim(e);else if(!ptr)look(e)\n});")
    swap(" if(e.pointerType!=='mouse')px=py=0\n}", " px=py=0\n}")
    # Keep the error name for the shared status line, as Sandrone's shows it.
    swap("   if(current===s)stop(explain(e))", "   if(current===s){s.errorName=e?.name;stop(explain(e))}")
    # Head and face sliders stay free while the camera runs and add to the
    # tracked values, as Sandrone's do: angles and gaze add, 闭眼 closes the
    # remaining gap, 嘴巴开合 adds to the open mouth. Starting and stopping
    # the camera keeps them.
    swap("""   row.classList.toggle('live',active);
   row.querySelectorAll('input').forEach(el=>el.disabled=active)
""", "")
    swap("""   const p={...state.params};
   for(const key of ['wind','hair','bounce','ribbon','flap','charms','cloth'])s.wind[key]=p[key];
   for(const key of ['yaw','pitch','roll'])p[key]=Math.round(val[key]);
   p.gazeX=Math.round(val.gx*100);p.gazeY=Math.round(val.gy*100);
   p.brow=Math.round(50*(val.browL+val.browR));p.mouth=Math.round(val.mouth*100);p.blink=Math.round(50*(val.blinkL+val.blinkR));
   change({params:p})
""", """   for(const key of ['wind','hair','bounce','ribbon','flap','charms','cloth'])s.wind[key]=state.params[key];
""")
    swap("  home(true);change({params:{...defaults,...s.wind}});setUI(false)",
         "  {const keep={params:{...state.params},face:state.face};home(true);change(keep)}setUI(false)")
    swap("  home(true);change({params:{...defaults,...s.wind}});setUI(true);",
         "  {const keep={params:{...state.params},face:state.face};home(true);change(keep)}setUI(true);")
    swap(" if(camera.active&&c.group!=='风动与衣料')return;\n", "")
    swap("""  return {...c,open:c.mouth,L:c.blinkL,R:c.blinkR,wind:""",
         """  const shut=v=>v+p.blink/100*(1-v),eyes=v=>clamp(v+p.brow/100,-1,1);
  return {...c,yaw:p.yaw?clamp(c.yaw+p.yaw,-30,30):c.yaw,pitch:p.pitch?clamp(c.pitch+p.pitch,-30,30):c.pitch,roll:c.roll+p.roll,
   gx:clamp(c.gx+p.gazeX/100,-1,1),gy:clamp(c.gy+p.gazeY/100,-1,1),browL:eyes(c.browL),browR:eyes(c.browR),
   open:clamp(c.mouth+p.mouth/100),L:shut(c.blinkL),R:shut(c.blinkR),wind:""")
    return runtime


# The arm presets on both pages, as frames of Sandrone's recorded dance.
# 垂手 (frame 635 on Columbina's page) is each character's own rest pose.
ARM_PRESETS = (496, 399, 0, 300, 421)


def sand_poses(columbina_html, live_model):
    """Arm poses, palm angles and glove joints of the presets, in Sandrone's rig.

    Columbina's page carries Sandrone's recording (arms, palm angles and the
    21 glove joints per hand). Apply the same hand-drop correction as her
    palms module, so both characters hold each preset the same way.
    """
    scripts = re.findall(r"<script>(.*?)</script>", columbina_html, re.S)
    marker = "(()=>{const model="
    sand = json.loads(scripts[1][len(marker):].split(";\n", 1)[0])["sand"]
    if sand["anchors"] != live_model["anchors"] or sand["arms"][634] != live_model["arms"][0]:
        raise ValueError("Columbina's copy of the recording no longer matches Sandrone's rig")
    smooth = lambda v, lo, hi: (lambda t: t * t * (3 - 2 * t))(min(1, max(0, (v - lo) / (hi - lo))))
    frames = {}
    for n in ARM_PRESETS:
        arms, palms, keys = [], [], []
        for s in (0, 1):
            ex, ey, wx, wy, scale = sand["arms"][n][s][:5]
            q = sand["handKeys"][n][s]
            x, y, z = q[9]
            length, axis = math.hypot(x, y, z), math.atan2(wy - ey, wx - ex)
            rest = math.hypot(*live_model["gloveRig"][s]["joints"][9])
            drop = smooth(wy, 1030, 1172) * smooth(math.sin(axis), .6, .95) * smooth(y / length, .17, .78)
            goal = axis + (1 if s else -1) * math.pi / 30
            angle = math.atan2(y, x)
            delta = drop * math.atan2(math.sin(goal - angle), math.cos(goal - angle))
            size = scale + (rest / length - scale) * drop
            c, b = math.cos(delta), math.sin(delta)
            arms.append(sand["arms"][n][s])
            palms.append(sand["palmAngles"][n][s] + delta)
            keys.append([[round((c * x - b * y) * size, 2), round((b * x + c * y) * size, 2), round(z * size, 2)]
                         for x, y, z in q])
        frames[n] = {"arms": arms, "palms": palms, "keys": keys}
    return frames


def wire_sandrone_panel(runtime, poses):
    """Expressions as on Columbina's page, plus arm presets and hand shapes."""
    def swap(old, new):
        nonlocal runtime
        runtime = _swap(runtime, old, new, "Sandrone panel")

    # The live page has no dance, so 自动 shows the natural face with the
    # idle blinks. 自然 drops the blinks. The opening frame is unchanged.
    swap("mode=model.gloveRig?'neutral':'auto',", "mode='auto',")
    swap("const attention={x:0,y:0,gx:0,gy:0,expires:0,at:-1,sample:null,time:0};",
         "const attention={x:0,y:0,gx:0,gy:0,expires:0,at:-1,sample:null,time:0};\n"
         "let quietFrom=null,quietSample=null;\n"
         "function still(a){if(a&&a!==quietFrom){quietFrom=a;quietSample={...a,blink:0}}return a&&quietSample}")
    swap("face.update(n,talking&&expr==='auto'?'neutral':expr,x,y,attention.sample,current,talking);",
         "face.update(n,expr==='auto'?'neutral':expr,x,y,expr==='neutral'?still(attention.sample):attention.sample,current,talking);")
    swap("['smile','甜笑'],['laugh','眯眼笑']", "['smile','微笑'],['laugh','眯眼笑']")

    # A preset is a fixed hand with a recorded pose and glove shape. A drag
    # started from it returns there when let go, as on Columbina's page.
    swap("""          if(t===1){
            slots[s]=null;
            latest=slots[1-s]?1-s:-1;
            return pose;
          }
          if(t>0)restore(h,pose,t);""", """          if(t===1){
            if(h.home){slots[s]=settle(s,h.home);return slots[s].pose}
            slots[s]=null;
            latest=slots[1-s]?1-s:-1;
            return pose;
          }
          if(t>0)restore(h,h.home?.pose??pose,t);""")
    swap("        px:p[0],py:p[1],gx:p[0]-base[2],gy:p[1]-base[3]};",
         "        px:p[0],py:p[1],gx:p[0]-base[2],gy:p[1]-base[3],home:old?.home};\n"
         "      if(old?.home&&!old.released){slots[s].palm=old.palm;slots[s].bend=old.bend}")
    swap("    return {space:(s,pose)=>spatial(", """    function settle(s,home){
      const lengths=boneLengths(...model.anchors[s][0],home.pose);
      const h={...joint(s,home.pose,0),lengths,live:home.live,fixed:true,home};
      const [ex,ey,wx,wy]=home.pose;
      h.palm=home.palm;h.bend=wrap(home.palm-atan2(wy-ey,wx-ex));
      h.reach=Math.min(h.reach,lengths[0]+.98*lengths[1]);
      return h;
    }
    // Set a preset, or with none let the hand go back to the rest frame.
    function preset(s,home){
      const old=slots[s];
      if(holding(old)||old?.camera&&!old.released)return false;
      if(!home){if(old&&!old.released){old.home=null;release(old)}return true}
      slots[s]=settle(s,home);latest=s;return true;
    }
    // Change only the glove shape of a hand that is not tracked.
    function shape(s,live){
      const h=slots[s];
      if(!h||h.camera&&!h.released)return false;
      h.live=live;if(h.home)h.home={...h.home,live};return true;
    }
    function clear(){
      for(const h of slots)if(h&&!holding(h)&&!(h.camera&&!h.released)){h.home=null;if(!h.released)release(h)}
    }
    return {preset,shape,clear,space:(s,pose)=>spatial(""")
    swap("   reset(){armDrag.unpin()},", "   reset(){armDrag.clear()},")
    swap("   handJoints:s=>armDrag.joints(s),", """   handJoints:s=>armDrag.joints(s),
   armPreset(side,home){const ok=armDrag.preset(side,home);show(index);return ok},
   armShape(side,live){return armDrag.shape(side,live)},
   armRest:()=>({arms:model.arms[0],palms:model.palmAngles?.[0]??[0,0]}),
   armPresets:""" + json.dumps(poses, separators=(",", ":")) + ",")
    return runtime


def panel_script():
    code = _read("panel_unify.js")
    if "</script" in code:
        raise ValueError("Unexpected end tag in the shared panel")
    return code


def panel_style():
    return _read("panel_unify.css")
