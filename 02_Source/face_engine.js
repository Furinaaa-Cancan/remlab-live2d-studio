// Camera runner for face and continuous body tracking. Each task keeps
// its own video history. The intermittent hand solver uses a separate ROI.
// Loads tasks-vision from inlined bytes, prefers a background worker (classic,
// then module) and falls back to the main thread. Per video frame it hands a
// result with FaceLandmarker's own shape to onResult(result, timestampMs, ms).
const FaceEngine=(()=>{
  'use strict';
  const OPTIONS={runningMode:'VIDEO',numFaces:1,outputFaceBlendshapes:true,outputFacialTransformationMatrixes:true,
    minFaceDetectionConfidence:.5,minFacePresenceConfidence:.5,minTrackingConfidence:.5};
  const POSE_OPTIONS={runningMode:'VIDEO',numPoses:1,outputSegmentationMasks:false};

  // Worker body, stringified into a blob URL, so it must not touch anything outside
  // itself. It gets the raw bytes, makes its own blob URLs and import()s the ESM
  // bundle from them. Under file:// Chromium refuses module workers from blob URLs
  // but allows classic ones with dynamic import(), so a classic worker is tried
  // first and a module worker second.
  function workerMain(){
    let lm=null,sentNames=false,pose=false;
    const url=(buf,type)=>URL.createObjectURL(new Blob([buf],{type}));
    self.onmessage=async({data})=>{
      if(data.type==='init'){
        try{
          if(data.fail)throw new Error('worker disabled by ?facecap=failworker');
          const vision=await import(url(data.bundle,'text/javascript'));
          // The emscripten loader is a sloppy-mode classic script (it cannot run as a module).
          // Run it once in global scope, keep its factory and hand it over through
          // self.ModuleFactory before each create (MediaPipe clears it afterwards), with no
          // wasmLoaderPath so MediaPipe does not try to load it itself.
          // Module workers have importScripts but it throws; use an indirect (global) eval there.
          try{importScripts(url(data.loader,'text/javascript'))}
          catch(e){(0,eval)(new TextDecoder().decode(data.loader))}
          const factory=self.ModuleFactory;
          const fileset={wasmLoaderPath:'',wasmBinaryPath:url(data.wasm,'application/wasm')};
          const model=new Uint8Array(data.model);
          pose=data.pose;
          const Task=pose?vision.PoseLandmarker:vision.FaceLandmarker;
          const make=delegate=>{self.ModuleFactory=factory;
            return Task.createFromOptions(fileset,{...data.options,baseOptions:{modelAssetBuffer:model,delegate}})};
          let delegate='GPU';
          try{lm=await make('GPU')}catch(e){console.warn('GPU 识别不可用，改用 CPU',e);delegate='CPU';lm=await make('CPU')}
          self.postMessage({type:'ready',delegate});
        }catch(e){self.postMessage({type:'error',stage:'init',message:String(e&&e.message||e)})}
        return;
      }
      if(data.type==='frame'){
        const {bitmap,ts,id}=data;
        try{
          const t0=performance.now();
          const r=lm.detectForVideo(bitmap,ts);
          const ms=performance.now()-t0;
          if(pose){
            self.postMessage({type:'result',id,ms,landmarks:r.landmarks,worldLandmarks:r.worldLandmarks});
            return;
          }
          const L=r.faceLandmarks&&r.faceLandmarks[0];
          if(!L){self.postMessage({type:'result',id,ms,face:false});return}
          const pts=new Float32Array(L.length*3);
          for(let i=0;i<L.length;i++){const p=L[i];pts[i*3]=p.x;pts[i*3+1]=p.y;pts[i*3+2]=p.z}
          const cats=(r.faceBlendshapes&&r.faceBlendshapes[0]&&r.faceBlendshapes[0].categories)||[];
          const scores=new Float32Array(cats.length);cats.forEach((c,i)=>{scores[i]=c.score});
          const m=r.facialTransformationMatrixes&&r.facialTransformationMatrixes[0];
          const mat=m?Float32Array.from(m.data):null;
          const msg={type:'result',id,ms,face:true,pts,scores,mat};
          if(!sentNames&&cats.length){msg.names=cats.map(c=>c.categoryName);sentNames=true}
          self.postMessage(msg,[pts.buffer,scores.buffer,...(mat?[mat.buffer]:[])]);
        }catch(e){self.postMessage({type:'error',stage:'frame',id,message:String(e&&e.message||e)})}
        finally{bitmap.close()}
      }
    };
  }

  // bytes(id) → Promise<ArrayBuffer> for each inlined asset id.
  // force: '' | 'main' | 'module' | 'failworker' (test switches).
  function create({bytes,force='',onError=null,pose=false}){
    const modelId=pose?'mp-pose':'mp-face',config=pose?POSE_OPTIONS:OPTIONS;
    let landmarker=null,worker=null,video=null,onResult=null,running=false,lastStamp=-1;
    let session=0,inflight=null,busy=false,pending=false,lastTs=0,frameId=0,names=null,callback=null;
    // ms: inference time (worker side in worker mode); rtt: capture → result back here.
    const stats={frames:0,ms:0,rtt:0,fps:0,since:0,count:0,delegate:'',mode:''};
    const blobUrl=async(id,type)=>URL.createObjectURL(new Blob([await bytes(id)],{type}));

    async function loadMain(){
      const vision=await import(await blobUrl('mp-bundle','text/javascript'));
      const fileset={wasmLoaderPath:await blobUrl('mp-loader','text/javascript'),
                     wasmBinaryPath:await blobUrl('mp-wasm','application/wasm')};
      const model=new Uint8Array(await bytes(modelId));
      const Task=pose?vision.PoseLandmarker:vision.FaceLandmarker;
      const options=delegate=>({...config,baseOptions:{modelAssetBuffer:model,delegate}});
      try{landmarker=await Task.createFromOptions(fileset,options('GPU'));stats.delegate='GPU'}
      catch(e){console.warn('GPU 识别不可用，改用 CPU',e);
        landmarker=await Task.createFromOptions(fileset,options('CPU'));stats.delegate='CPU'}
      stats.mode='main';
    }
    function loadWorker(type){
      return new Promise(async(resolve,reject)=>{
        let w,timer;
        const fail=e=>{clearTimeout(timer);w?.terminate();reject(e instanceof Error?e:new Error(e?.message||String(e)))};
        try{
          const src=`(${workerMain.toString()})();`;
          w=new Worker(URL.createObjectURL(new Blob([src],{type:'text/javascript'})),{type});
          w.onerror=e=>{e.preventDefault?.();fail(new Error(e.message||'worker 载入失败'))};
          w.onmessage=({data})=>{
            if(data.type==='ready'){clearTimeout(timer);w.onerror=onWorkerError;w.onmessage=onWorkerMessage;
              worker=w;stats.delegate=data.delegate;stats.mode='worker';resolve()}
            else if(data.type==='error')fail(new Error(data.message));
          };
          const [bundle,loader,wasm,model]=await Promise.all(['mp-bundle','mp-loader','mp-wasm',modelId].map(bytes));
          // A slow transfer should not restart the detector or the download.
          timer=setTimeout(()=>fail(new Error('worker 初始化超时')),45000);
          w.postMessage({type:'init',bundle,loader,wasm,model,pose,options:config,fail:force==='failworker'},[bundle,loader,wasm,model]);
        }catch(e){fail(e)}
      });
    }
    async function load(){
      if(force!=='main'){
        for(const type of force==='module'?['module']:['classic','module']){
          try{await loadWorker(type);return}
          catch(e){console.warn(`后台线程（${type}）识别不可用`,e)}
        }
        console.warn('改在主线程识别');
      }
      await loadMain();
    }
    // A worker that breaks after starting: drop it and carry on in the main thread.
    async function demote(e){
      if(!worker)return;
      console.warn('后台线程识别出错，改在主线程识别',e);
      worker.terminate();worker=null;inflight=null;busy=false;pending=false;
      try{await loadMain()}catch(err){console.error(err);running=false;onError?.(err)}
    }
    function onWorkerError(e){e.preventDefault?.();demote(e.message||e)}

    // frame: the video's currentTime when the frame was captured. Other
    // trackers use it to pair their results from the same camera image.
    function consume(result,t,cost,frame){
      const now=performance.now();
      stats.frames++;stats.ms+=.1*(cost-stats.ms);stats.count++;
      if(now-stats.since>1000){stats.fps=Math.round(stats.count*1000/(now-stats.since));stats.since=now;stats.count=0}
      onResult?.(result,t,cost,frame);
    }
    // Strictly increasing timestamps, as detectForVideo requires (MediaPipe uses whole ms).
    const stamp=()=>{const t=Math.max(performance.now(),lastTs+1);lastTs=t;return t};

    function step(){
      if(!running)return;
      schedule();
      if(video.readyState<2||video.currentTime===lastStamp)return;
      if(pose&&performance.now()-lastTs<(!worker||stats.delegate==='CPU'?75:28))return;
      if(worker){
        // One frame in flight at most; remember that a newer one came and grab it when free.
        if(busy){pending=!pose;return}
        lastStamp=video.currentTime;send();return;
      }
      if(!landmarker)return;
      lastStamp=video.currentTime;
      const t0=stamp();
      const result=landmarker.detectForVideo(video,t0);
      const cost=performance.now()-t0;
      stats.rtt+=.1*(cost-stats.rtt);
      consume(result,t0,cost,lastStamp);
    }
    async function send(){
      busy=true;pending=false;
      const sid=session,w=worker,t=stamp(),frame=lastStamp;
      const vw=video.videoWidth,vh=video.videoHeight;
      let bitmap;
      try{
        bitmap=await createImageBitmap(video,vw>1280?{resizeWidth:1280,resizeHeight:Math.round(vh*1280/vw),resizeQuality:'medium'}:undefined);
      }catch(e){busy=false;return}
      if(sid!==session||w!==worker||!running){bitmap.close();busy=false;return}
      inflight={id:++frameId,t,sid};
      inflight.frame=frame;
      w.postMessage({type:'frame',bitmap,ts:t,id:frameId},[bitmap]);
    }
    function onWorkerMessage({data}){
      const f=inflight;
      if(!f||data.id!==f.id)return;
      inflight=null;busy=false;
      if(data.type==='error'){demote(data.message);return}
      if(f.sid!==session||!running)return;
      if(data.names)names=data.names;
      const rtt=performance.now()-f.t;
      stats.rtt+=.1*(rtt-stats.rtt);
      consume(pose?data:rebuild(data),f.t,data.ms,f.frame);
      // A newer frame arrived while busy: take the current one right away.
      if(pending&&running&&worker&&video.readyState>=2&&video.currentTime!==lastStamp){lastStamp=video.currentTime;send()}
      else pending=false;
    }
    // Same shape as FaceLandmarker's own result, which is what Tracking reads.
    function rebuild(d){
      if(!d.face)return{faceLandmarks:[],faceBlendshapes:[],facialTransformationMatrixes:[]};
      const p=d.pts,pts=new Array(p.length/3);
      for(let i=0;i<pts.length;i++)pts[i]={x:p[i*3],y:p[i*3+1],z:p[i*3+2]};
      const categories=Array.from(d.scores,(score,i)=>({index:i,score,categoryName:names?.[i]??'',displayName:''}));
      return{faceLandmarks:[pts],faceBlendshapes:categories.length?[{categories,headIndex:0,headName:''}]:[],
             facialTransformationMatrixes:d.mat?[{rows:4,columns:4,data:Array.from(d.mat)}]:[]};
    }
    function schedule(){
      callback=video.requestVideoFrameCallback?video.requestVideoFrameCallback(step):requestAnimationFrame(step);
    }
    function start(v,cb){
      if(running)stop();
      video=v;onResult=cb;lastStamp=-1;session++;pending=false;
      stats.since=performance.now();stats.count=0;running=true;schedule();
    }
    function stop(){
      running=false;session++;pending=false;
      // A pending video callback may survive a stopped stream until the next start.
      if(callback===null)return;
      if(video.requestVideoFrameCallback)video.cancelVideoFrameCallback(callback);
      else cancelAnimationFrame(callback);
      callback=null;
    }
    return {load,start,stop,stats,get running(){return running},get mode(){return stats.mode}};
  }

  // Requests the front camera at up to 1280×720 / 30 fps.
  function camera(){
    return navigator.mediaDevices.getUserMedia({video:{width:{ideal:1280},height:{ideal:720},frameRate:{ideal:30},facingMode:'user'},audio:false});
  }
  // Microphone loudness for lip-sync, as in nizima LIVE: input boost,
  // a threshold below which the mouth stays shut, and a release time
  // ("time until the mouth closes"). The audio never leaves the page.
  function microphone(settings={},onEnded){
    const S=Object.assign({threshold:-50,range:26,boost:0,attack:25,release:140},settings);
    let active=null,level=0,db=-120,t=-1;
    function start(){
      if(active)return active.ready;
      const request=active={};
      request.ready=open(request);
      return request.ready;
    }
    async function open(request){
      let timer;
      try{
        // Create/resume during the click, before waiting for device permission.
        const ctx=request.ctx=new (window.AudioContext||window.webkitAudioContext)();
        const audio=navigator.mediaDevices.getUserMedia({
          audio:{echoCancellation:true,noiseSuppression:true,autoGainControl:false}
        }).then(stream=>{
          // The browser prompt itself cannot be cancelled. Discard late grants.
          if(active!==request){stream.getTracks().forEach(track=>track.stop());return}
          request.stream=stream;
          stream.getAudioTracks()[0].onended=()=>{
            if(active===request){stop();onEnded?.()}
          };
        });
        const cancelled=new Promise((resolve,reject)=>{
          request.cancel=resolve;
          timer=setTimeout(()=>reject(new DOMException('Microphone start timed out','TimeoutError')),15000);
        });
        const resumed=ctx.state==='running'?null:ctx.resume();
        await Promise.race([cancelled,Promise.all([audio,resumed])]);
        if(active!==request)return false;
        const an=ctx.createAnalyser();an.fftSize=1024;
        ctx.createMediaStreamSource(request.stream).connect(an);
        request.buf=new Float32Array(an.fftSize);
        request.an=an;
        return true;
      }catch(error){
        if(active!==request)return false;
        stop();
        throw error;
      }finally{clearTimeout(timer);request.cancel=null}
    }
    function stop(){
      const request=active;
      if(!request)return;
      active=null;
      request.cancel?.();
      request.stream?.getTracks().forEach(track=>track.stop());
      request.ctx?.close().catch(()=>{});
      level=0;db=-120;t=-1;
    }
    // Call once per video frame; returns the smoothed mouth level 0..1.
    function read(now=performance.now()){
      if(!active?.an)return 0;
      const {an,buf}=active;
      an.getFloatTimeDomainData(buf);
      let e=0;for(let i=0;i<buf.length;i++)e+=buf[i]*buf[i];
      db=10*Math.log10(e/buf.length+1e-12)+S.boost;
      const x=Math.min(1,Math.max(0,(db-S.threshold)/S.range));
      const dt=t<0?0:Math.max(0,now-t);t=now;
      const k=1-Math.exp(-dt/(x>level?S.attack:S.release));
      level+=k*(x-level);
      return level;
    }
    return {start,stop,read,settings:S,get running(){return !!active?.an},get pending(){return !!active&&!active.an},
      get db(){return db},get level(){return level}};
  }
  // Pages serves immutable same-site files. The offline player embeds them.
  async function inlined(id){
    const node=document.getElementById(id);
    if(node.dataset.src)return window.LiveAssets.read(id);
    const response=await fetch('data:application/octet-stream;base64,'+node.textContent.trim());
    if(!response.ok)throw Error(id+' 加载失败 ('+response.status+')');
    return response.arrayBuffer();
  }
  return {create,camera,microphone,inlined,OPTIONS};
})();
