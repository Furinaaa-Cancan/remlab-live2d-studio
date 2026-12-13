"""Record raw FaceLandmarker results from a y4m clip (Chrome fake capture
device, no real camera) for offline A/B of tracking.js versions.
usage: record_raw.py clip.y4m out.json seconds"""
import json, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
clip, out, secs = Path(sys.argv[1]).resolve(), Path(sys.argv[2]), float(sys.argv[3])
page = Path(__file__).resolve().parents[2] / "01_Player/Handcap.html"
with sync_playwright() as pw:
    b = pw.chromium.launch(args=["--use-angle=metal", "--enable-gpu",
        "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream",
        f"--use-file-for-fake-video-capture={clip}"])
    pg = b.new_page()
    pg.goto(page.as_uri()); pg.evaluate("Sand.ready")
    data = pg.evaluate("""async (secs)=>{
      const $=q=>document.querySelector(q);
      const bytes=id=>fetch('data:application/octet-stream;base64,'+$('#'+id).textContent.trim()).then(r=>r.arrayBuffer());
      const url=async(id,type)=>URL.createObjectURL(new Blob([await bytes(id)],{type}));
      const vision=await import(await url('mp-bundle','text/javascript'));
      const fs={wasmLoaderPath:await url('mp-loader','text/javascript'),wasmBinaryPath:await url('mp-wasm','application/wasm')};
      const lm=await vision.FaceLandmarker.createFromOptions(fs,{baseOptions:{modelAssetBuffer:new Uint8Array(await bytes('mp-face')),delegate:'GPU'},
        runningMode:'VIDEO',numFaces:1,outputFaceBlendshapes:true,outputFacialTransformationMatrixes:true});
      const v=document.createElement('video');v.muted=true;v.playsInline=true;
      v.srcObject=await navigator.mediaDevices.getUserMedia({video:{width:640,height:480}});await v.play();
      const frames=[];let last=-1;const t0=performance.now();
      await new Promise(done=>{
        const tick=()=>{
          const t=performance.now();
          if(t-t0>secs*1000){done();return}
          if(v.currentTime!==last){last=v.currentTime;
            const r=lm.detectForVideo(v,t);
            const L=r.faceLandmarks[0];
            frames.push({t:t-t0,
              lm:L?L.flatMap(p=>[+p.x.toFixed(5),+p.y.toFixed(5),+p.z.toFixed(5)]):null,
              bs:r.faceBlendshapes[0]?r.faceBlendshapes[0].categories.map(c=>[c.categoryName,+c.score.toFixed(4)]):null,
              m:r.facialTransformationMatrixes[0]?Array.from(r.facialTransformationMatrixes[0].data):null});
          }
          v.requestVideoFrameCallback(tick);
        };
        v.requestVideoFrameCallback(tick);
      });
      return {w:v.videoWidth,h:v.videoHeight,frames};
    }""", secs)
    json.dump(data, open(out, 'w'))
    print(out.name, 'frames', len(data['frames']), 'faces', sum(1 for f in data['frames'] if f['lm']), data['w'], data['h'])
    b.close()
