"""逐帧解码一次，固定每帧时间。用原播放器的 FaceLandmarker 取面框和 A 路。"""
from render_face import environment, REPO, RUNTIME, PLAYER, external
environment()
import cv2, json, base64, re
from playwright.sync_api import sync_playwright

VIDEO = REPO / '02_Source/tracking_tests/video/face_test2.mp4'
FRAMES = 270   # 9 s, before the strong blur and the reversed half
TRACK = REPO / '02_Source/tracking.js'
def main():
    source = PLAYER.read_text()
    matches=re.findall(r'<script id="mp-(?:bundle|loader|wasm|face)"[^>]*>.*?</script>',source,re.S)
    assert len(matches)==4
    video=cv2.VideoCapture(str(VIDEO))
    assert video.get(cv2.CAP_PROP_FPS)==30 and video.get(cv2.CAP_PROP_FRAME_COUNT)>=FRAMES
    rows=[]
    with sync_playwright() as pw:
        br=pw.chromium.launch(args=['--disable-gpu','--disable-background-networking','--disable-gpu-shader-disk-cache',f'--disk-cache-dir={RUNTIME}/cache/sample'])
        p=br.new_page(offline=True)
        p.set_content(''.join(matches))
        p.add_script_tag(content=TRACK.read_text()+'\nwindow.tr=Tracking.create({aspect:4/3});')
        p.evaluate("""async ()=>{
          const bytes=async id=>Uint8Array.from(atob(document.getElementById('mp-'+id).textContent.trim()),x=>x.charCodeAt(0));
          const src=async (id,type)=>URL.createObjectURL(new Blob([await bytes(id)],{type}));
          const vision=await import(await src('bundle','text/javascript'));
          const fs={wasmLoaderPath:await src('loader','text/javascript'),wasmBinaryPath:await src('wasm','application/wasm')};
          const task=await vision.FaceLandmarker.createFromOptions(fs,{baseOptions:{modelAssetBuffer:await bytes('face'),delegate:'CPU'},runningMode:'VIDEO',numFaces:1,outputFaceBlendshapes:true,outputFacialTransformationMatrixes:true});
          window.capture=async ([i,src])=>{
            const img=new Image();img.src='data:image/png;base64,'+src;await img.decode();
            const t=i*1000/30,r=task.detectForVideo(img,t),pts=r.faceLandmarks[0],a=tr.update(r,t);
            let rect=null;
            if(pts){
              const x=pts.map(q=>q.x*img.width),y=pts.map(q=>q.y*img.height);
              rect=[Math.min(...x),Math.min(...y),Math.max(...x),Math.max(...y)];
            }
            return {i,rect,ready:tr.calibrated,face:a?.face||{},angle:[a?.yaw||0,a?.pitch||0,a?.roll||0]}
          };
        }""")
        for i in range(FRAMES):
            ok,frame=video.read()
            assert ok and frame.shape[:2]==(480,640)
            b64=base64.b64encode(cv2.imencode('.png',frame,[cv2.IMWRITE_PNG_COMPRESSION,1])[1]).decode()
            rows.append(p.evaluate("sample=>window.capture(sample)",[i,b64]))
        br.close()
    video.release()
    print('frames',len(rows),'detected',sum(r['rect']!=None for r in rows),'calibrated',sum(r['ready'] for r in rows))
    print('missing', [r['i'] for r in rows if not r['rect']])
    assert len(rows)==FRAMES and sum(r['rect']!=None for r in rows)>.75*len(rows)
    (RUNTIME/'mp.json').write_text(json.dumps(rows,allow_nan=False))

if __name__=='__main__':
    main()
