"""独立真值：在原片上重跑 MediaPipe 478 点，只存关键点与头部矩阵，不存像素。只用于核对。"""
import shared,sys,re,base64,json
from pathlib import Path
import numpy as np
import sample
from from_video import images
JS="""async()=>{
 const bytes=id=>Uint8Array.from(atob(document.getElementById('mp-'+id).textContent.trim()),c=>c.charCodeAt(0));
 const url=(id,type)=>URL.createObjectURL(new Blob([bytes(id)],{type}));
 const vision=await import(url('bundle','text/javascript'));
 const files={wasmLoaderPath:url('loader','text/javascript'),wasmBinaryPath:url('wasm','application/wasm')};
 const task=await vision.FaceLandmarker.createFromOptions(files,{baseOptions:{modelAssetBuffer:bytes('face'),delegate:'CPU'},runningMode:'VIDEO',numFaces:1,outputFaceBlendshapes:true,outputFacialTransformationMatrixes:true});
 window.cap=async([i,src])=>{const img=new Image();img.src='data:image/bmp;base64,'+src;await img.decode();
  const r=task.detectForVideo(img,i*1000/30);
  if(!r.faceLandmarks.length)return null;
  return {p:r.faceLandmarks[0].map(q=>[q.x*img.width,q.y*img.height,q.z*img.width]),m:[...r.facialTransformationMatrixes[0].data],
   b:r.faceBlendshapes[0].categories.map(c=>c.score),n:r.faceBlendshapes[0].categories.map(c=>c.categoryName)}};
}"""
def run(video,limit,out):
    html=sample.PLAYER.read_text()
    tags=re.findall(r'<script id="mp-(?:bundle|loader|wasm|face)"[^>]*>.*?</script>',html,re.S)
    P=[];M=[];B=[];names=None
    with sample.sync_playwright() as pw:
        br=pw.chromium.launch(args=['--disable-gpu','--disable-gpu-shader-disk-cache'])
        p=br.new_page(offline=True);p.set_content(''.join(tags));p.evaluate(JS)
        for i,b in enumerate(images(video,limit)):
            r=p.evaluate('cap',[i,base64.b64encode(b).decode()])
            if r is None:P.append(np.full((478,3),np.nan));M.append(np.full(16,np.nan));B.append(np.full(52,np.nan))
            else:P.append(r['p']);M.append(r['m']);B.append(r['b']);names=r['n']
        br.close()
    np.savez_compressed(out,pts=np.array(P,np.float32),mat=np.array(M,np.float32),bs=np.array(B,np.float32),names=np.array(names))
    print(out,len(P),'missing',int(np.isnan(np.array(P)[:,0,0]).sum()))
if __name__=='__main__':
    T=sample.REPO/'02_Source/tracking_tests/video'
    run(T/'face_test2.mp4',270,shared.RUN/'核对/landmarks_表情变化.npz')
    run(T/'face_test.mp4',450,shared.RUN/'核对/landmarks_连续说话.npz')
