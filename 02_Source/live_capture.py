"""Assemble one hand pipeline for the two live players."""

from pathlib import Path

SOURCE = Path(__file__).resolve().parent
TEMPLATE = SOURCE.parent / "01_Player/templates/Handcap.part.html"


def hand_modules():
    files = ("hand_engine.js", "hand_tracking.js", "hand_capture.js", "hand_input.js")
    code = "\n".join((SOURCE / file).read_text(encoding="utf-8") for file in files)
    if "</script" in code:
        raise ValueError("Unexpected script end in hand capture")
    return code


def hand_layer():
    part = TEMPLATE.read_text(encoding="utf-8")
    if part.count("__HAND_MODULES__") != 1:
        raise ValueError("Missing hand controller entry")
    return part.replace("__HAND_MODULES__", hand_modules())


def wire_columbina(runtime):
    """Replace the standalone camera loop, retaining the character's rig bindings."""
    def replace(old, new):
        nonlocal runtime
        if runtime.count(old) != 1:
            raise ValueError(f"Unexpected Columbina camera source: {old[:65]}")
        runtime = runtime.replace(old, new)

    def block(start, end, new):
        i = runtime.index(start)
        replace(runtime[i:runtime.index(end, i)], new)

    # The two workers must report the same video frame identity for pairing.
    start = runtime.index("// Camera runner for face and continuous body tracking.")
    stop = runtime.index("\n})();", start) + len("\n})();")
    replace(runtime[start:stop], (SOURCE / "face_engine.js").read_text(encoding="utf-8"))
    end = "if(typeof module!=='undefined')module.exports=HandMapping;"
    start = runtime.index("// The worker owns the video trackers")
    replace(runtime[start:runtime.index(end, start) + len(end)], hand_modules())

    # `now` is when hand detection started. The arm lets go 170 ms after the
    # last goal, so stamp goals on arrival, as Sandrone's page does; with the
    # start time a 70-130 ms detection used up most of that hold.
    block(" function observe(hands,now,aspect,body,stamp,r){", " // 手动试姿势",
          """ function observe(hands,now,aspect,r){
  drag.track(mapping.update(hands,now,aspect,1,null,r))
 }
""")
    block("  if(s.frame!=null){", "  engines?.face.stop();", "  s.stopHands?.();\n")
    replace("s.handsTrack=HandTracking.create();", "if(s.input)s.input.reset();else s.input=HandInput.create();")
    replace("s.valid=new Set();", "s.feed=null;s.handAt=-Infinity;")
    # Keep successful and in-flight loads independent. Retrying a failed
    # face download must not strand a loaded body worker (or vice versa).
    replace("engines,loading,latest=null", "engines,latest=null")
    block(" function loadContinuous(){", " // 近景中麦克风", """ function loadContinuous(){
  if(!engines){
   const face=FaceEngine.create({bytes:FaceEngine.inlined,onError:()=>stop('面部识别中断，请重新开启摄像头。')});
   const body=FaceEngine.create({bytes:FaceEngine.inlined,pose:true,onError:()=>{if(current)current.bodyError=true}});
   engines={face,body};
  }
  const {face,body}=engines;
  const bodyInit=body.load().then(()=>true,()=>false);
  return face.load().then(()=>({face,body,bodyInit}))
 }
""")
    replace("window.addEventListener('pagehide',()=>stop());", """window.addEventListener('pagehide',()=>{
  stop();engines?.face.close();engines?.body.close();engines=null;
 });""")
    block(" // 近景中麦克风", " async function startCamera()", """ function handsLoop(s,engine){
  s.stopHands=s.input.run(video,engine,(hands,now,aspect,r)=>{
   if(current!==s||now<s.began)return;
   s.hands=hands;s.handAt=now;s.times.h=performance.now();
   palms.observe(hands,now,aspect,r)
  },()=>{if(current===s){s.handError=true;engine.close()}})
 }
""")
    replace("s.times.f=performance.now();", "s.times.f=performance.now();s.input.observeFace(s.face,t);")
    replace("tasks.body.start(video,(result,t)=>{", "tasks.body.start(video,(result,t,cost,frame)=>{")
    replace("s.body=p;s.times.p=performance.now();",
            """s.body=p;s.times.p=performance.now();
     s.feed=s.input.observeBody(p,t,world,frame,video.videoWidth/video.videoHeight);""")
    # Show each stage only for an active camera session. A late result
    # from a closed tab or stopped session must not restart the indicator.
    replace("s.stopHands?.();", "s.stopHands?.();window.LiveAssets.endCapture();")
    replace("video.srcObject=stream;await video.play();",
            "window.LiveAssets.beginCapture();video.srcObject=stream;await video.play();")
    replace("resetTrack(s);s.running=true;", "window.LiveAssets.ready('face');resetTrack(s);s.running=true;")
    replace("if(!ok){s.bodyError=true;return}", """if(!ok){s.bodyError=true;window.LiveAssets.failed('body');return}
    window.LiveAssets.ready('body');""")
    replace("if(ok)handsLoop(s,engine);else s.handError=true",
            """if(ok){window.LiveAssets.ready('hand');handsLoop(s,engine)}
    else{s.handError=true;window.LiveAssets.failed('hand')}""")
    return runtime
