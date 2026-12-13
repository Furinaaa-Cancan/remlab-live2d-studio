// Offline experimental arm tracker. Both estimators receive the same frame.
// RTMW3D localizes upper-body joints. Keep GHUM metric depth since the
// pelvis needed to reference RTMW3D Z is frequently outside a webcam crop.
const HandEngine=(()=>{
  function armWorker(){
    let ort,session,ctx,input;
    const W=288,H=384,N=W*H;
    async function init(files){
      const adapter=await navigator.gpu?.requestAdapter();
      if(!adapter?.features.has('shader-f16'))throw Error('需要支持 FP16 的 WebGPU');
      const url=(bytes,type='text/javascript')=>URL.createObjectURL(new Blob([bytes],{type}));
      const lib=url(files.lib),mjs=url(files.glue),wasm=url(files.wasm,'application/wasm');
      try{
        ort=await import(lib);
        ort.env.logLevel='error';
        ort.env.wasm.numThreads=1;
        ort.env.wasm.wasmPaths={mjs,wasm};
        session=await ort.InferenceSession.create(new Uint8Array(files.model),
          {executionProviders:['webgpu'],graphOptimizationLevel:'all'});
      }finally{for(const link of [lib,mjs,wasm])URL.revokeObjectURL(link)}
      ctx=new OffscreenCanvas(W,H).getContext('2d',{willReadFrequently:true,alpha:false});
      ctx.imageSmoothingQuality='high';ctx.fillStyle='rgb(114,114,114)';
      input=new ort.Tensor('float32',new Float32Array(3*N),[1,3,H,W]);
      return {ready:true};
    }
    async function detect(frame){
      // Keep the entire image and leave room below the visible torso.
      const start=performance.now();
      const s=Math.min(W/frame.width,H/frame.height),w=s*frame.width,h=s*frame.height;
      const left=(W-w)*.5,top=(H-h)*.25;
      ctx.fillRect(0,0,W,H);ctx.drawImage(frame,left,top,w,h);
      const pixels=ctx.getImageData(0,0,W,H).data,buf=input.data;
      for(let i=0;i<N;i++){
        buf[i]=(pixels[4*i]-123.675)/58.395;
        buf[i+N]=(pixels[4*i+1]-116.28)/57.12;
        buf[i+N*2]=(pixels[4*i+2]-103.53)/57.375;
      }
      const {keypoints,scores}=await session.run({input});
      try{
        const p=keypoints.data,q=scores.data;
        const points=[5,6,7,8,9,10].map(i=>({x:(p[i*3]-left)/w,y:(p[i*3+1]-top)/h,score:q[i]}));
        return {points,ms:performance.now()-start};
      }finally{keypoints.dispose();scores.dispose()}
    }
    self.onmessage=async({data})=>{
      try{self.postMessage(data.files?await init(data.files):await detect(data.frame))}
      catch(e){self.postMessage({error:e.message||String(e)})}
      finally{data.frame?.close()}
    };
  }
  function fuse(result,pose,ratio){
    const b=result.body;
    if(result.bodyAge!==0||!b||!result.candidates.length)return;
    const dist=(p,q)=>Math.hypot(p.x-q.x,(p.y-q.y)/ratio);
    const width=dist(b[0],b[1]);
    if(!(width>.04))return;
    const ease=x=>Math.min(1,Math.max(0,x));
    const valid=q=>[q.x,q.y,q.score].every(Number.isFinite)&&q.score>0;
    // Compare both assignments against the original wrists. Correcting the
    // first wrist must not affect the evidence available to the other arm.
    const wrists=b.slice(4).map(({x,y})=>({x,y}));
    let fused=0;
    for(let s=0;s<2;s++){
      const a=pose[s],e=pose[2+s],w=pose[4+s];
      if(![a,e,w].every(valid)||!valid(pose[5-s]))continue;
      // Require a measured hand uniquely matching this side in both fits.
      // Avoid translating one elbow onto the far arm during a crossing.
      let error=Infinity;
      for(const d of result.candidates){
        const p=d.points[0],near=dist(p,w),base=dist(p,wrists[s]);
        if(near+.10*width>=dist(p,pose[5-s])||base+.10*width>=dist(p,wrists[1-s]))continue;
        if(base<.52*width)error=Math.min(error,near/width);
      }
      if(error>=.36||Math.min(dist(a,e),dist(e,w))<.08*width||
        Math.max(dist(a,e),dist(e,w))>1.6*width)continue;
      // RTMW scores are SimCC peak magnitudes, not visibility probabilities.
      // Blend only XY where wrist, shoulder and elbow geometry corroborate.
      const mix=.65*ease((.36-error)/.20)*ease((.34-dist(a,b[s])/width)/.19)
        *ease((.62-dist(e,b[2+s])/width)/.32)*ease((Math.min(a.score,e.score,w.score)-.8)/.8);
      if(!(mix>0))continue;
      for(const i of [s,s+2,s+4]){
        const q=b[i],r=pose[i];
        q.x+=mix*(r.x-q.x);q.y+=mix*(r.y-q.y);
      }
      fused++;
    }
    result.fusedArms=fused;
  }
  function bytes(id){
    const s=document.getElementById('rt-'+id).textContent.trim();
    if(Uint8Array.fromBase64)return Uint8Array.fromBase64(s).buffer;
    const out=new Uint8Array(s.length/4*3-(s.endsWith('==')?2:s.endsWith('=')?1:0));
    for(let i=0;i<s.length;i+=1048576){
      const block=atob(s.slice(i,i+1048576));
      for(let j=0;j<block.length;j++)out[i/4*3+j]=block.charCodeAt(j);
    }
    return out.buffer;
  }
  function create(mode='VIDEO'){
    const base=MediaPipeHandEngine.create(mode);
    let worker,pending,closed=false;
    function close(){
      closed=true;base.close();worker?.terminate();worker=null;
      pending?.reject(Error('已停止'));pending=null;
    }
    function request(message,transfer){
      if(closed||pending)throw Error('姿态线程未就绪');
      return new Promise((resolve,reject)=>{
        pending={resolve,reject};
        try{worker.postMessage(message,transfer)}catch(err){pending=null;reject(err)}
      });
    }
    async function load(delegate='GPU'){
      const u=URL.createObjectURL(new Blob(['('+armWorker.toString()+')()'],{type:'text/javascript'}));
      worker=new Worker(u);
      worker.onmessage=({data})=>{
        const cb=pending;pending=null;
        if(data.error)cb?.reject(Error(data.error));else cb?.resolve(data);
      };
      worker.onerror=e=>{pending?.reject(Error(e.message||'RTMW3D 初始化失败'));close()};
      const files=Object.fromEntries(['lib','glue','wasm','model'].map(key=>[key,bytes(key)]));
      const [info]=await Promise.all([base.load(delegate),request({files},Object.values(files))]).finally(()=>URL.revokeObjectURL(u));
      return {delegate:info.delegate+' + RTMW3D-L'};
    }
    async function detect(source,t,options){
      const snap=await createImageBitmap(source);
      try{
        const frame=await createImageBitmap(snap);
        if(closed){frame.close();throw Error('已停止')}
        const [result,pose]=await Promise.all([base.detect(snap,t,options),request({frame},[frame])]);
        fuse(result,pose.points,snap.width/snap.height);
        result.ms=Math.max(result.ms,pose.ms);
        return result;
      }finally{snap.close()}
    }
    return {load,detect,close};
  }
  return {create};
})();
