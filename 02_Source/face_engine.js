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
    const urls=[];
    function url(buf,type){
      const src=URL.createObjectURL(new Blob([buf],{type}));
      urls.push(src);return src;
    }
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
        finally{for(const src of urls.splice(0))URL.revokeObjectURL(src)}
        return;
      }
      if(data.type==='frame'){
        const {bitmap,ts,id,keep}=data;
        let returned=false;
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
          // The page wants this very frame back for its probe.
          if(keep&&mat){msg.bitmap=bitmap;returned=true}
          self.postMessage(msg,[pts.buffer,scores.buffer,...(mat?[mat.buffer]:[]),...(returned?[bitmap]:[])]);
        }catch(e){self.postMessage({type:'error',stage:'frame',id,message:String(e&&e.message||e)})}
        finally{if(!returned)bitmap.close()}
      }
    };
  }
  // Runs one extra measurement per frame beside the model, never ahead of it.
  function probeMain(make){
    const measure=make();
    self.onmessage=({data})=>{
      const {bitmap,pts,mat}=data;
      let extra;
      try{extra=measure(bitmap,pts,mat)}catch(e){extra={error:String(e&&e.message||e)}}
      finally{bitmap.close()}
      self.postMessage(extra);
    };
  }

  // bytes(id) → Promise<ArrayBuffer> for each inlined asset id.
  // force: '' | 'main' | 'module' | 'failworker' (test switches).
  function create({bytes,force='',onError=null,pose=false}){
    const modelId=pose?'mp-pose':'mp-face',config=pose?POSE_OPTIONS:OPTIONS;
    let landmarker=null,worker=null,video=null,onResult=null,running=false,lastStamp=-1;
    let session=0,inflight=null,busy=false,pending=false,lastTs=0,frameId=0,names=null,callback=null;
    let loading=null,controller=null,prober=null;
    // ms: inference time (worker side in worker mode); rtt: capture → result back here.
    const emptyStats=()=>({frames:0,ms:0,rtt:0,fps:0,since:0,count:0,delegate:'',mode:''});
    const stats=emptyStats();
    const assets=()=>Promise.all(['mp-bundle','mp-loader','mp-wasm',modelId].map(bytes));

    async function loadMain(signal){
      const [bundle,loader,wasm,model]=await assets();
      signal.throwIfAborted();
      const urls=[];
      function url(buf,type){
        const src=URL.createObjectURL(new Blob([buf],{type}));
        urls.push(src);return src;
      }
      try{
        const vision=await import(url(bundle,'text/javascript'));
        signal.throwIfAborted();
        const fileset={wasmLoaderPath:url(loader,'text/javascript'),wasmBinaryPath:url(wasm,'application/wasm')};
        const Task=pose?vision.PoseLandmarker:vision.FaceLandmarker;
        const make=delegate=>Task.createFromOptions(fileset,{...config,baseOptions:{modelAssetBuffer:new Uint8Array(model),delegate}});
        let lm,delegate='GPU';
        try{lm=await make(delegate)}
        catch(e){
          signal.throwIfAborted();
          console.warn('GPU 识别不可用，改用 CPU',e);
          delegate='CPU';lm=await make(delegate);
        }
        // A main-thread createFromOptions cannot be interrupted mid-initialization.
        if(signal.aborted){lm.close();return}
        landmarker=lm;stats.delegate=delegate;stats.mode='main';
      }finally{for(const src of urls)URL.revokeObjectURL(src)}
    }
    function loadWorker(type,signal,[bundle,loader,wasm,model]){
      return new Promise((resolve,reject)=>{
        let w,timer;
        const abort=()=>fail(signal.reason);
        function done(){
          signal.removeEventListener('abort',abort);
          clearTimeout(timer);
        }
        function fail(e){
          done();
          if(w){w.onmessage=w.onerror=null;w.terminate()}
          reject(e);
        }
        const src=URL.createObjectURL(new Blob([`(${workerMain.toString()})();`],{type:'text/javascript'}));
        try{
          w=new Worker(src,{type});
          signal.addEventListener('abort',abort);
          w.onerror=e=>{e.preventDefault?.();fail(new Error(e.message||'worker 载入失败'))};
          w.onmessage=({data})=>{
            if(data.type==='ready'){done();w.onerror=onWorkerError;w.onmessage=onWorkerMessage;
              worker=w;stats.delegate=data.delegate;stats.mode='worker';resolve()}
            else if(data.type==='error')fail(new Error(data.message));
          };
          // A slow transfer should not restart the detector or the download.
          timer=setTimeout(()=>fail(new Error('worker 初始化超时')),45000);
          w.postMessage({type:'init',bundle,loader,wasm,model,pose,options:config,fail:force==='failworker'},[bundle,loader,wasm,model]);
        }catch(e){fail(e)}finally{URL.revokeObjectURL(src)}
      });
    }
    async function initialize(signal){
      if(force!=='main'){
        for(const type of force==='module'?['module']:['classic','module']){
          // A failed download cannot be fixed by creating a different kind of worker.
          const buffers=await assets();
          signal.throwIfAborted();
          try{await loadWorker(type,signal,buffers);return}
          catch(e){signal.throwIfAborted();console.warn(`后台线程（${type}）识别不可用`,e)}
        }
        console.warn('改在主线程识别');
      }
      await loadMain(signal);
    }
    function begin(init){
      controller=new AbortController();
      const {signal}=controller;
      // Downloads may be shared with another tracker. Cancel only this consumer.
      const aborted=new Promise((_,reject)=>signal.addEventListener('abort',()=>reject(signal.reason),{once:true}));
      return loading=Promise.race([aborted,init(signal)]).catch(e=>{
        if(!signal.aborted)loading=null;
        throw e;
      });
    }
    function load(){return loading||begin(initialize)}
    function releaseWorker(){
      if(worker){worker.onmessage=worker.onerror=null;worker.terminate();worker=null}
      if(inflight?.job)inflight.job.busy=false;
      inflight=null;busy=pending=false;
    }
    // A worker that breaks after starting: drop it and carry on in the main thread.
    function demote(e){
      if(!worker)return;
      console.warn('后台线程识别出错，改在主线程识别',e);
      releaseWorker();
      begin(loadMain).catch(err=>{
        if(err.name==='AbortError')return;
        console.error(err);stop();onError?.(err);
      });
    }
    function onWorkerError(e){e.preventDefault?.();demote(e.message||e)}

    // Optional extra measurements on frames the model saw. `source` is the text
    // of a function returning (bitmap, points, matrix) => data, run in a worker
    // of its own so it never delays tracking. It skips frames while busy; the
    // newest data comes with each result as result.extra. null stops it.
    function probe(source){
      prober?.worker.terminate();prober=null;
      if(!source)return;
      const src=URL.createObjectURL(new Blob([`(${probeMain})(${source});`],{type:'text/javascript'}));
      const job=prober={worker:new Worker(src),busy:false,extra:null,at:0};
      URL.revokeObjectURL(src);
      job.worker.onmessage=({data})=>{job.busy=false;job.extra=data;job.at=performance.now()};
      job.worker.onerror=e=>{e.preventDefault?.();job.extra={error:e.message||'probe'};job.at=Infinity};
    }
    function measure(bitmap,result){
      const L=result.faceLandmarks[0],pts=new Float32Array(L.length*3);
      L.forEach((p,i)=>pts.set([p.x,p.y,p.z],3*i));
      const mat=Float32Array.from(result.facialTransformationMatrixes[0].data);
      prober.busy=true;
      prober.worker.postMessage({bitmap,pts,mat},[bitmap,pts.buffer,mat.buffer]);
    }
    // No bitmap travels to a model on the main thread, so take one now.
    async function measureVideo(result){
      const job=prober;
      if(!job||job.busy||!result.faceLandmarks?.[0]||!result.facialTransformationMatrixes?.[0])return;
      job.busy=true;
      try{
        const bitmap=await createImageBitmap(video);
        if(job===prober)measure(bitmap,result);else bitmap.close();
      }catch(e){job.busy=false}
    }

    // frame: the video's currentTime when the frame was captured. Other
    // trackers use it to pair their results from the same camera image.
    function consume(result,t,cost,frame){
      const now=performance.now();
      if(prober)result.extra=now-prober.at<500||prober.extra?.error?prober.extra:null;
      stats.frames++;stats.ms+=.1*(cost-stats.ms);stats.count++;
      if(now-stats.since>1000){stats.fps=Math.round(stats.count*1000/(now-stats.since));stats.since=now;stats.count=0}
      onResult?.(result,t,cost,frame);
    }
    // Strictly increasing timestamps, as detectForVideo requires (MediaPipe uses whole ms).
    const stamp=()=>{const t=Math.max(performance.now(),lastTs+1);lastTs=t;return t};

    function step(){
      if(globalThis.LiveAssets?.stageVisible===false||video.readyState<2||video.currentTime===lastStamp)return;
      if(globalThis.LiveAssets?.pacing?.skip(video.currentTime,pose))return;
      if(pose&&performance.now()-lastTs<(!worker||stats.delegate==='CPU'?75:28))return;
      if(worker){
        // One frame in flight at most; remember that a newer one came and grab it when free.
        if(busy){pending=!pose||!!globalThis.LiveAssets?.pacing?.active;return}
        lastStamp=video.currentTime;send();return;
      }
      if(!landmarker)return;
      lastStamp=video.currentTime;
      const t0=stamp();
      const result=landmarker.detectForVideo(video,t0);
      const cost=performance.now()-t0;
      stats.rtt+=.1*(cost-stats.rtt);
      if(prober)measureVideo(result);
      consume(result,t0,cost,lastStamp);
    }
    async function send(){
      busy=true;pending=false;
      const sid=session,w=worker,t=stamp(),frame=lastStamp;
      const vw=video.videoWidth,vh=video.videoHeight;
      let bitmap;
      try{
        bitmap=await createImageBitmap(video,vw>1280?{resizeWidth:1280,resizeHeight:Math.round(vh*1280/vw),resizeQuality:'medium'}:undefined);
      }catch(e){if(w===worker)busy=false;return}
      // Snapshot the same frame as the hands, but give their detector the
      // first part of the 33 ms frame before queueing face and pose on the GPU.
      if(stats.delegate==='GPU'&&globalThis.LiveAssets?.pacing?.active){
        const delay=12-(performance.now()-t);
        if(delay>0)await new Promise(resolve=>setTimeout(resolve,delay));
      }
      if(sid!==session||w!==worker||!running||globalThis.LiveAssets?.stageVisible===false){
        bitmap.close();if(w===worker)busy=false;return;
      }
      inflight={id:++frameId,t,sid};
      inflight.frame=frame;
      const job=prober?.busy?null:prober;
      if(job){job.busy=true;inflight.job=job}
      try{w.postMessage({type:'frame',bitmap,ts:t,id:frameId,keep:!!job},[bitmap])}
      catch(e){bitmap.close();demote(e)}
    }
    function onWorkerMessage({data}){
      const f=inflight,{bitmap}=data;
      if(!f||data.id!==f.id){bitmap?.close();return}
      inflight=null;busy=false;
      if(f.job)f.job.busy=false;
      if(data.type==='error'){demote(data.message);return}
      // Names are sent once per worker, possibly with the last frame of a closed session.
      if(data.names)names=data.names;
      if(f.sid!==session||!running){bitmap?.close();return}
      const rtt=performance.now()-f.t,result=pose?data:rebuild(data);
      stats.rtt+=.1*(rtt-stats.rtt);
      if(bitmap&&f.job===prober)measure(bitmap,result);else bitmap?.close();
      consume(result,f.t,data.ms,f.frame);
      // A newer frame arrived while busy: take the current one right away.
      if(pending&&running&&worker){pending=false;step()}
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
    function start(v,cb){
      if(running)stop();
      video=v;onResult=cb;lastStamp=-1;pending=false;
      // A callback already queued for delivery can survive cancellation. It
      // must not schedule another loop after a stop/start or recalibration.
      const sid=++session;
      function schedule(){
        callback=video.requestVideoFrameCallback?video.requestVideoFrameCallback(tick):requestAnimationFrame(tick);
      }
      function tick(){
        if(!running||sid!==session)return;
        schedule();step();
      }
      stats.since=performance.now();stats.count=0;running=true;schedule();
    }
    function stop(){
      running=false;session++;pending=false;
      if(callback!==null){
        if(video.requestVideoFrameCallback)video.cancelVideoFrameCallback(callback);
        else cancelAnimationFrame(callback);
      }
      callback=onResult=video=null;
    }
    // stop() keeps the warm model for recalibration. Page suspension releases it.
    function close(){
      stop();probe(null);controller?.abort();controller=loading=null;
      releaseWorker();
      landmarker?.close();landmarker=null;names=null;lastTs=0;
      Object.assign(stats,emptyStats());
    }
    return {load,start,stop,close,probe,stats,get running(){return running},get mode(){return stats.mode}};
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
