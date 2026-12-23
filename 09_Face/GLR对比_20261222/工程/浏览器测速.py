"""不装新东西：借网页里已有的 MediaPipe 运行库（ImageEmbedder）在浏览器后台线程里跑 GLR-Small。核对数值，测每帧毫秒。"""
import sys;from pathlib import Path
H=Path(__file__).resolve().parent;sys.path.insert(0,str(H.parents[1]/'工程'))
import shared,sample,re,base64,json,numpy as np,cv2,time
import 跑GLR as G
S=''.join(re.findall(r'<script id="mp-(?:bundle|loader|wasm|face)"[^>]*>.*?</script>',sample.PLAYER.read_text(),re.S))
v=cv2.VideoCapture('_tmp/weak/p1.mp4');[v.read() for _ in range(300)];f=v.read()[1];g=G.GLR();z=np.load(H.parent/'数据/p1.npz')['pts'][299][:663];x,M=G.crop(cv2.cvtColor(f,cv2.COLOR_BGR2RGB),[*z.min(0),*z.max(0)]);o=g.run(image=x);ref=o['landmarks_pixel'][0];png=base64.b64encode(cv2.imencode('.png',x[0][...,::-1])[1]).decode()
W=r"""
self.onmessage=async({data:d})=>{try{
 if(d.t==='init'){const u=(b,t)=>URL.createObjectURL(new Blob([b],{type:t}));const vision=await import(u(d.bundle,'text/javascript'));try{importScripts(u(d.loader,'text/javascript'))}catch(e){(0,eval)(new TextDecoder().decode(d.loader))}
  const F=self.ModuleFactory,files={wasmLoaderPath:'',wasmBinaryPath:u(d.wasm,'application/wasm')};self.E={};for(const [k,m,cls] of [['glr',d.glr,'ImageEmbedder'],['face',d.face,'FaceLandmarker']])for(const del of d.only||['CPU','GPU']){try{self.ModuleFactory=F;const t=performance.now();self.E[k+del]=await vision[cls].createFromOptions(files,{baseOptions:{modelAssetBuffer:new Uint8Array(m),delegate:del},runningMode:'VIDEO',...(k==='face'?{numFaces:1,outputFaceBlendshapes:true,outputFacialTransformationMatrixes:true}:{})});self.postMessage({log:k+del+' 载入 '+Math.round(performance.now()-t)+' 毫秒'})}catch(e){self.postMessage({log:k+del+' 不行：'+String(e.message||e).slice(0,300)})}}
  self.postMessage({done:Object.keys(self.E)});return}
 if(d.t==='run'){const E=self.E[d.k];let T=[],r;for(let i=0;i<d.n;i++){const t=performance.now();r=d.k.startsWith('glr')?E.embedForVideo(d.img,++self.ts||(self.ts=1)):E.detectForVideo(d.img,++self.ts||(self.ts=1));T.push(performance.now()-t)}
  const q=T.slice(5).sort((a,b)=>a-b);self.postMessage({k:d.k,med:q[q.length>>1],p95:q[Math.floor(q.length*.95)],out:d.k.startsWith('glr')?r.embeddings.map(e=>[e.headName,(e.floatEmbedding||[]).length,(e.floatEmbedding||[]).slice(0,1458)]):null})}
}catch(e){self.postMessage({err:String(e.message||e)})}}"""
with sample.sync_playwright() as pw:
    b=pw.chromium.launch(args=['--use-angle=metal','--disable-gpu-shader-disk-cache']);p=b.new_page(offline=True);p.on('console',lambda m:print('  ',m.text[:200]) if 'glr' in m.text or 'rror' in m.text else None);p.set_content(S);p.evaluate("([m,w])=>{window.GLRB=m;window.WS=w}",[base64.b64encode((H.parent/'权重/model.tflite').read_bytes()).decode(),W])
    print(p.evaluate("""async()=>{const by=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0)).buffer,el=i=>by(document.getElementById(i).textContent.trim()),log=[];window.w=new Worker(URL.createObjectURL(new Blob([WS],{type:'text/javascript'})));
      return new Promise(ok=>{w.onmessage=({data:d})=>{if(d.log)log.push(d.log);if(d.err)ok([...log,'错 '+d.err]);if(d.done)ok([...log,d.done])};w.postMessage({t:'init',bundle:el('mp-bundle'),loader:el('mp-loader'),wasm:el('mp-wasm'),face:el('mp-face'),glr:by(GLRB)})})}"""))
    for k in('glrCPU','glrGPU','faceGPU','faceCPU'):
        r=p.evaluate("""async([k,s,n])=>{const img=await createImageBitmap(await(await fetch('data:image/png;base64,'+s)).blob());return new Promise(ok=>{w.onmessage=({data})=>ok(data);w.postMessage({t:'run',k,img,n})})}""",[k,png,60])
        if r.get('err'):print(k,'错',r['err'][:200]);continue
        s=f"{k} 中位 {r['med']:.1f} 毫秒  95% {r['p95']:.1f}"
        for h in r['out'] or []:
            if h[1]==1458:q=np.array(h[2]).reshape(-1,2);s+=f"  与本机结果差 平均 {np.linalg.norm(q-ref,axis=1).mean():.3f} 最大 {np.linalg.norm(q-ref,axis=1).max():.2f} 像素"
            else:s+=f'  另一头 {h[0]} {h[1]}'
        print(s)
    b.close()
