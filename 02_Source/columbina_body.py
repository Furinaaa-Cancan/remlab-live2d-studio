"""Connect the Pages player to the shared shoulder and performer calibration code."""

from pathlib import Path


def wire_body(runtime: str) -> str:
    """Keep the standalone rig and its expression/arm mappings intact."""

    def replace(old, new):
        nonlocal runtime
        if runtime.count(old) != 1:
            raise ValueError(f"Unexpected Columbina capture source: {old[:65]}")
        runtime = runtime.replace(old, new)

    start = runtime.index("// Unmirrored PoseLandmarker shoulders")
    end = runtime.index("\n})();", start) + len("\n})();")
    if (
        runtime.count("const TorsoTracking=") != 1
        or "const TorsoTracking=" not in runtime[start:end]
        or "const FaceCalibration=" in runtime
        or "const FaceProfile=" in runtime
    ):
        raise ValueError("Unexpected Columbina tracking modules")
    replace(
        runtime[start:end],
        "\n".join(
            Path(__file__).with_name(name).read_text(encoding="utf-8")
            for name in ("torso_tracking.js", "face_calibration.js", "face_profile.js")
        ),
    )

    # Compare detector timestamps, not the different workers' completion times.
    # As in Sandrone, a brief face dropout still allows two covered shoulders.
    replace(
        "s.face=result.faceLandmarks?.[0];",
        """s.face=result.faceLandmarks?.[0];
    if(s.face)s.lastFace={t,points:s.face};
    """,
    )
    replace(
        """if(!p)return;
     const at=i=>({...p[i],world:world?.[i]});
     s.bodyTrack.observe({body:[at(11),at(12)],hips:[at(23),at(24)]},t,video.videoWidth/video.videoHeight)""",
        """if(!p){s.shown=null;return}
     const at=i=>({...p[i],world:world?.[i]});
     const body=[at(11),at(12)],hips=[at(23),at(24)];
     const hands=Math.abs(s.handAt-t)<160?s.hands.filter(h=>!h.held).map(h=>h.points):null;
     const face=s.lastFace&&Math.abs(s.lastFace.t-t)<160?s.lastFace.points:null;
     const shown=s.bodyTrack.observe({body,hips,hands,face},t,video.videoWidth/video.videoHeight)||body;
     // Keep the raw landmarks for hand verification. Only change the shoulder
     // anchors used by the body controller and skeleton overlay.
     s.shown=p.slice();
     for(let i=0;i<2;i++){
      const pt=shown[i],steady=s.feed?.pts?.[3+i];
      s.shown[11+i]=steady&&pt.x===body[i].x&&pt.y===body[i].y?steady:pt;
     }""",
    )
    replace(
        "const body=now-s.times.p<420?s.body:null;",
        "const body=now-s.times.p<420?s.shown:null;",
    )

    # Offer an existing same-origin profile only after camera startup. Opt-in
    # lasts for this capture. Switching profiles must not reset arms or torso.
    replace(
        "current=null;latest=null;error=why;",
        "current=null;latest=null;error=why;s.profileButton?.remove();",
    )
    replace(
        "s.faceTrack=Tracking.create({aspect:video.videoWidth/video.videoHeight});",
        """if(!s.running)offerProfile(s);
  resetFace(s);s.lastFace=null;s.shown=null;""",
    )
    replace(
        "function resetTrack(s){",
        """function offerProfile(s){
  let saved;
  try{saved=FaceProfile.clean(JSON.parse(localStorage.getItem('live-face-calibration-v1')))}
  catch{return}
  if(!saved)return;
  const button=s.profileButton=document.createElement('button');
  button.id='cap-profile';button.type='button';button.textContent='个人档案';
  button.title='本次使用本机保存的面部校准档案，再次点击恢复快速校准';
  button.onclick=()=>{
   if(current!==s||!s.running)return;
   s.profile=s.profile?null:saved;
   resetFace(s)
  };
  $('cap-options').append(button)
 }
 function resetFace(s){
  s.result=null;
  const tracker=s.faceTrack=Tracking.create({aspect:video.videoWidth/video.videoHeight});
  if(s.profile&&tracker.setCalibration(s.profile)){
   tracker.setGazeMap(FaceProfile.gazeMap(s.profile.gaze));
   tracker.calibrate()
  }
  s.profileButton?.setAttribute('aria-pressed',String(!!s.profile))
 }
 function resetTrack(s){""",
    )
    return runtime
