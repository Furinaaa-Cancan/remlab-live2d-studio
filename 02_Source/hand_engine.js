// The worker owns the video trackers and independent palm and arm checks.
// Only one frame can be outstanding. No camera permission is requested here.
const HandEngine=(()=>{
  'use strict';
  function workerMain(){
    let live,boosted,canvas,ctx,lastRetry=-Infinity;
    let pose,receivePose,small,body,head,lastBody=-Infinity,hadHand=false,wrists=[],cpu,novelAt=-Infinity;
    let lastApproach=-Infinity,lastNearHead=-Infinity,ownPose=false;
    let verifier,patch,previousPalm,checkedAt=-Infinity;
    // Extra passes run only in the time left before the next camera frame,
    // judged from running averages of their cost. Live always runs. A slow
    // first call (shader setup) counts at most double, and an estimate
    // that keeps a due pass waiting decays until the pass is tried again.
    let end=Infinity,period=33.3;
    const cost={boost:16,verify:10,pose:8};
    const fits=(k,slack=0)=>{
      if(performance.now()+cost[k]<=end+slack*period)return true;
      cost[k]=Math.max(4,.97*cost[k]);return false;
    };
    const timed=(k,f)=>{
      const a=performance.now();
      try{return f()}finally{cost[k]+=.25*(Math.min(performance.now()-a,2*cost[k])-cost[k])}
    };
    const urls=[];
    function url(buf,type){
      const src=URL.createObjectURL(new Blob([buf],{type}));
      urls.push(src);return src;
    }
    async function init(data){
      const vision=await import(url(data.bundle,'text/javascript'));
      importScripts(url(data.loader,'text/javascript'));
      const factory=self.ModuleFactory;
      const files={wasmLoaderPath:'',wasmBinaryPath:url(data.wasm,'application/wasm')};
      const modelAssetBuffer=new Uint8Array(data.model);
      const make=(delegate,runningMode=data.mode,numHands=2)=>{
        self.ModuleFactory=factory;
        return vision.HandLandmarker.createFromOptions(files,{
          baseOptions:{modelAssetBuffer,delegate},runningMode,numHands,
          minHandDetectionConfidence:.30,minHandPresenceConfidence:.36,minTrackingConfidence:.50
        });
      };
      const makePose=delegate=>{
        self.ModuleFactory=factory;
        return vision.PoseLandmarker.createFromOptions(files,{
          runningMode:data.mode,numPoses:1,outputSegmentationMasks:false,
          baseOptions:{modelAssetBuffer:new Uint8Array(data.pose),delegate}
        });
      };
      let delegate=data.delegate;
      try{
        live=await make(delegate);
        boosted=await make(delegate);
        if(data.pose)pose=await makePose(delegate);
        verifier=await make(delegate,'IMAGE',1);
      }catch(err){
        if(delegate!=='GPU')throw err;
        pose?.close();boosted?.close();live?.close();
        delegate='CPU';
        live=await make(delegate);
        boosted=await make(delegate);
        if(data.pose)pose=await makePose(delegate);
        verifier=await make(delegate,'IMAGE',1);
      }
      cpu=delegate==='CPU';
      self.postMessage({ready:true,delegate});
      // The web player can track fingers while the larger body model loads.
      // Keep the WASM URL alive for the independent arm check. A late failure
      // must never be delivered as the response to a hand frame.
      if(!data.pose){
        data.pose=await new Promise(resolve=>{receivePose=resolve});
        receivePose=null;
        if(data.pose){
          try{pose=await makePose(delegate)}
          catch(e){console.warn('手部独立姿态复核不可用',e)}
        }
      }
    }
    const hands=(r,extra=false)=>r.landmarks.map((points,i)=>({
      points,world:r.worldLandmarks[i],label:r.handedness[i][0].categoryName,
      score:r.handedness[i][0].score,extra
    }));
    function inspect(bitmap,{x,y,angle,k},stretch=1){
      patch??=new OffscreenCanvas(384,384);
      const g=patch.getContext('2d',{alpha:false});
      g.save();g.fillStyle='#999';g.fillRect(0,0,384,384);
      g.translate(192,280);g.scale(k*stretch,k);g.rotate(-angle);
      g.drawImage(bitmap,-x,-y);g.restore();
      return hands(timed('verify',()=>verifier.detect(patch)),true)[0];
    }
    // The thumb can disappear behind the index finger on a narrow palm.
    // Recheck handedness on a wrist-centred crop with its long axis upright.
    // Keep all 21 points and depths from the original, undistorted video.
    function checkPalm(bitmap,d,t,image){
      const p=d.points,w=bitmap.width,h=bitmap.height;
      const x=p[0].x*w,y=p[0].y*h,u=p[9].x*w-x,v=p[9].y*h-y;
      const length=Math.hypot(u,v);
      const width=Math.abs(u*(p[5].y-p[17].y)*h-v*(p[5].x-p[17].x)*w)/length;
      if(!(length>=42&&width<.72*length)){
        previousPalm=null;
        return;
      }
      const old=previousPalm;
      const dt=old?t-old.t:Infinity;
      const match=!image&&dt>0&&dt<120&&Math.hypot(x-old.x,y-old.y)<length;
      const frames=match?old.frames+1:1;
      const vx=match ? .5*(old.vx+(x-old.x)/dt) : 0;
      const vy=match ? .5*(old.vy+(y-old.y)/dt) : 0;
      previousPalm={x,y,t,vx,vy,frames,angle:Math.PI/2+Math.atan2(v,u),k:384/(3.85*length)};
      if(frames>4&&t-checkedAt<150||!fits('verify'))return;
      checkedAt=t;
      const stretch=Math.min(1.7,.83*length/Math.max(width,1));
      const check=inspect(bitmap,previousPalm,stretch),q=check?.points;
      // A neighbouring hand in the crop is not a second vote for this wrist.
      if(!q||Math.hypot(q[0].x-.5,q[0].y-280/384)>.13||
         Math.hypot(q[9].x-.5,q[9].y-(280/384-1/3.85))>.13)return;
      d.review={label:check.label,score:check.score};
    }
    // On dropout, velocity guides the search window only. Require a fresh
    // landmark fit, with isotropic scale, on the current camera pixels.
    function recover(bitmap,t){
      const a=previousPalm,dt=t-a.t;
      if(dt<=0||dt>150)return;
      // Leave room for acceleration. Tight crops repeatedly cut off the
      // fingertips and each retry would shrink the next search window.
      const k=a.k*.76,angle=a.angle,x=a.x+a.vx*dt,y=a.y+a.vy*dt;
      return fitWrist(bitmap,x,y,k,angle);
    }
    function fitWrist(bitmap,x,y,k,angle){
      const d=inspect(bitmap,{x,y,k,angle});
      if(!d||Math.hypot(d.points[0].x-.5,d.points[0].y-280/384)>.22)return;
      const c=Math.cos(angle),s=Math.sin(angle);
      for(const p of d.points){
        const u=(384*p.x-192)/k,v=(384*p.y-280)/k;
        p.x=(x+c*u-s*v)/bitmap.width;p.y=(y+s*u+c*v)/bitmap.height;
        p.z*=384/(k*bitmap.width);
      }
      for(const p of d.world)[p.x,p.y]=[c*p.x-s*p.y,s*p.x+c*p.y];
      return d;
    }
    // A short loss of just one hand has a better search region than the
    // whole frame. Only use a previously verified, well-separated pair.
    function recoverOther(bitmap,t,pair,first){
      if(!pair||t-pair.t>120||t<=pair.t)return;
      const {width:w,height:h}=bitmap;
      const distance=(a,b)=>Math.hypot((a.x-b.x)*w,(a.y-b.y)*h);
      const missing=pair.palms.filter(p=>first.every(d=>distance(p,d.points[0])>1.55*p.size));
      if(missing.length!==1||!fits('verify'))return;
      const p=missing[0];
      // Five palm lengths leave space for a spread hand and inter-frame motion.
      const found=fitWrist(bitmap,p.x*w,p.y*h,384/(5*p.size),p.angle);
      if(found&&distance(p,found.points[0])<p.size&&
         first.every(d=>distance(d.points[0],found.points[0])>p.size))first.push(found);
    }
    // This only extends sampling. A pose wrist near the head is neither
    // a detected hand nor proof that the wrist is behind the head.
    function nearHead(width,height,first){
      if(!body||!head)return false;
      const dist=(a,b)=>Math.hypot((a.x-b.x)*width,(a.y-b.y)*height);
      const span=dist(body[0],body[1]);
      if(!(span>.1*Math.min(width,height)))return false;
      const close=p=>[head.nose,head.leftEar,head.rightEar].some(q=>
        q?.visibility>.5&&dist(p,q)<.55*span);
      for(let i=0;i<2;i++){
        const shoulder=body[i],elbow=body[i+2],wrist=body[i+4];
        if(!(shoulder.visibility>.5&&elbow.visibility>.45&&wrist.visibility>.3))continue;
        if((wrist.y-shoulder.y)*height>.15*span||
           (elbow.y-shoulder.y)*height>.55*span||
           dist(elbow,shoulder)>1.6*span||dist(elbow,wrist)>1.6*span)continue;
        // A Pose-only estimate can sustain a previous approach. It cannot
        // initiate one unless a detected hand agrees with this very wrist.
        if(close(wrist)&&(!first.length||first.some(d=>
          close(d.points[0])&&dist(d.points[0],wrist)<.36*span)))return true;
      }
      return false;
    }
    // The body worker's pose, sent with the frame. Same model and input.
    function adopt(ext,t){
      const pts=ext.pts,point=i=>pts[i];
      body=pts&&pts.slice(3,9);
      head=pts&&{nose:point(0),leftEar:point(1),rightEar:point(2)};
      lastBody=ext.t;
    }
    function detect(bitmap,t,image,assist,ext,pair){
      const run=(task,input)=>image?task.detect(input):task.detectForVideo(input,t);
      const first=hands(run(live,bitmap));
      const base=first.length;
      // Keep an independent temporal state for exposure-corrected frames.
      // Rate limit empty scenes. Track a second hand it found at up to 35 Hz,
      // otherwise look for one at about 17 Hz.
      const hot=t-novelAt<250;
      const retry=assist&&base<2&&(image||t-lastRetry>=(base?hot?28:58:115))&&fits('boost',hot?.3:0);
      if(retry){
        if(!image)lastRetry=t;
        // 640 px is enough for the detector, which works at 192 px.
        const bw=Math.min(bitmap.width,640),bh=Math.round(bitmap.height*bw/bitmap.width);
        if(!canvas||canvas.width!==bw||canvas.height!==bh){
          canvas=new OffscreenCanvas(bw,bh);
          ctx=canvas.getContext('2d',{alpha:false});
          ctx.filter='brightness(120%)';
        }
        ctx.drawImage(bitmap,0,0,bw,bh);
        const more=hands(timed('boost',()=>run(boosted,canvas)),true);
        if(more.some(e=>first.every(d=>Math.hypot(d.points[0].x-e.points[0].x,d.points[0].y-e.points[0].y)>.06)))novelAt=t;
        first.push(...more);
      }
      if(assist&&!image&&first.length&&base<2)recoverOther(bitmap,t,pair,first);
      if(assist&&!image&&!first.length&&previousPalm&&fits('verify')){
        const found=recover(bitmap,t);
        if(found)first.push(found);
      }
      if(assist&&first.length&&base<2)checkPalm(bitmap,first[0],t,image);
      else if(!assist||image||base===2||(previousPalm&&t-previousPalm.t>150))previousPalm=null;
      // Only CPU needs to budget pose updates according to wrist motion.
      // A second exposure of the same palm must not trigger an early update.
      const wristsNow=cpu&&first.map(({points:p})=>{
        const dist=(a,b)=>Math.hypot((a.x-b.x)*bitmap.width,(a.y-b.y)*bitmap.height);
        return {x:p[0].x*bitmap.width,y:p[0].y*bitmap.height,
          size:Math.max(dist(p[0],p[9]),dist(p[5],p[17]),bitmap.width*.06)};
      });
      const moving=cpu&&wristsNow.some(p=>wrists.every(q=>
        Math.hypot(p.x-q.x,p.y-q.y)>.48*Math.max(p.size,q.size)));
      const dt=t-lastBody;
      // Pose VIDEO retains its tracking region. Extra frames on unrelated
      // hand dropouts can change the next arm assignment. Only a measured
      // approach starts a grace period; pose-only updates never reset it.
      const gap=t-lastApproach;
      const follow=!image&&!first.length&&gap>=0&&
        (gap<=1200||(gap<=4000&&t-lastNearHead<=350));
      // Elbows can move with stationary wrists. On GPU, pose on every
      // other 30 Hz camera frame: hand plus pose on one frame takes 27-33 ms
      // and dropped a third of the hand frames. Elbow data is smoothed and
      // accepted up to 95 ms old. Reacquire immediately.
      const interval=cpu?(moving?48:85):60;
      const due=first.length&&(!hadHand||dt>=interval);
      hadHand=first.length>0;
      // Give a delayed worker one extra interval from the last accepted
      // sample. A stream of stale replies must not keep renewing that grace.
      // Once independent checks start, keep their cadence until recovery.
      const fresh=!image&&ext&&t-ext.t<95;
      const needPose=image||!ext||(!fresh&&(ownPose||dt>=190));
      if(fresh&&ext.t>lastBody&&(first.length||follow)){
        adopt(ext,t);ownPose=false;
        if(nearHead(bitmap.width,bitmap.height,first)){
          lastNearHead=t;
          if(first.length)lastApproach=t;
        }
      }else if(pose&&needPose&&(image||due||(follow&&dt>=(body?85:180)))&&(image||dt>=85||fits('pose'))){
        if(cpu)wrists=wristsNow;
        const w=Math.min(bitmap.width,cpu?640:1280),h=Math.round(w*bitmap.height/bitmap.width);
        let input=bitmap;
        if(w<bitmap.width){
          if(!small||small.width!==w||small.height!==h)small=new OffscreenCanvas(w,h);
          small.getContext('2d',{alpha:false}).drawImage(bitmap,0,0,w,h);
          input=small;
        }
        const r=timed('pose',()=>run(pose,input));
        const pts=r.landmarks[0],world=r.worldLandmarks?.[0];
        const point=i=>({...pts[i],world:world?.[i]});
        body=pts&&[11,12,13,14,15,16].map(point);
        head=pts&&{nose:point(0),leftEar:point(7),rightEar:point(8)};
        lastBody=t;ownPose=true;
        if(!image&&nearHead(w,h,first)){
          lastNearHead=t;
          if(first.length)lastApproach=t;
        }
      }
      const result={candidates:first,base,retry};
      if((image||first.length||follow)&&body&&t-lastBody<95){
        result.body=body;result.bodyAge=t-lastBody;result.head=head;result.ownPose=ownPose;
        for(const d of first){d.body=body;d.bodyAge=result.bodyAge}
      }
      return result;
    }
    self.onmessage=async({data})=>{
      try{
        if(data.type==='init'){
          try{await init(data)}
          finally{for(const src of urls.splice(0))URL.revokeObjectURL(src)}
          return;
        }
        if(data.type==='pose'){receivePose?.(data.pose);return}
        const t0=performance.now();
        end=data.deadline-performance.timeOrigin;period=data.period||period;
        const result=detect(data.bitmap,data.t,data.image,data.assist,data.body,data.pair);
        self.postMessage({...result,ms:performance.now()-t0});
      }catch(err){self.postMessage({error:String(err.message||err)})}
      finally{data.bitmap?.close()}
    };
  }

  function create(mode='VIDEO'){
    let worker,waiting,closed=false;
    function request(data,transfer){
      if(waiting)throw Error('上一帧尚未返回');
      return new Promise((resolve,reject)=>{
        waiting={resolve,reject};
        try{worker.postMessage(data,transfer)}catch(e){data.bitmap?.close();waiting=null;reject(e)}
      });
    }
    function close(){
      closed=true;worker?.terminate();worker=null;
      waiting?.reject(Error('已停止'));waiting=null;
    }
    async function load(delegate='GPU'){
      const deferred=mode==='VIDEO'&&document.getElementById('mp-pose').dataset.src;
      const ids=['bundle','loader','wasm','hand'];
      if(!deferred)ids.push('pose');
      const bytes=await Promise.all(ids.map(async id=>{
        const node=document.getElementById('mp-'+id);
        if(node.dataset.src)return window.LiveAssets.read('mp-'+id);
        const response=await fetch('data:application/octet-stream;base64,'+node.textContent.trim());
        if(!response.ok)throw Error(id+' 加载失败 ('+response.status+')');
        return response.arrayBuffer();
      }));
      if(closed)throw Error('已停止');
      const src=URL.createObjectURL(new Blob(['('+workerMain.toString()+')()'],{type:'text/javascript'}));
      try{worker=new Worker(src)}finally{URL.revokeObjectURL(src)}
      worker.onmessage=({data})=>{
        const cb=waiting;waiting=null;
        if(!cb)return;
        if(data.error)cb.reject(Error(data.error));else cb.resolve(data);
      };
      worker.onerror=e=>{waiting?.reject(Error(e.message||'无法启动识别线程'));close()};
      const [bundle,loader,wasm,model,pose]=bytes;
      try{
        const ready=await request({type:'init',mode,delegate,bundle,loader,wasm,model,pose},bytes);
        if(deferred){
          const receiver=worker;
          Promise.resolve(window.LiveAssets.read('mp-pose')).then(
            pose=>{if(worker===receiver)receiver.postMessage({type:'pose',pose},[pose])},
            ()=>{if(worker===receiver)receiver.postMessage({type:'pose',pose:null})}
          );
        }
        return ready;
      }
      catch(e){close();throw e}
    }
    // budget: ms from now until the frame should be done; period: the camera
    // frame interval, at least 1/30 s. body: the latest
    // body-worker pose {t,pts} with landmarks 0,7,8,11-16, or pts null.
    // pair: last verified two-hand search regions, never synthetic landmarks.
    async function detect(source,t,{assist=true,budget,period,body,pair}={}){
      // Capture and delivery spend the same frame budget as inference. The
      // window and its worker have different performance.now() origins.
      const deadline=budget==null?Infinity:performance.timeOrigin+performance.now()+budget;
      const bitmap=await createImageBitmap(source);
      if(!worker||waiting){bitmap.close();throw Error('识别线程未就绪')}
      return request({bitmap,t,image:mode==='IMAGE',assist,deadline,period,body,pair},[bitmap]);
    }
    return {load,detect,close};
  }
  return {create};
})();
