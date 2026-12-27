// Shared by both live players. Times below are image capture times in ms.
// Verify after handedness assignment, so a second view of a hand is never
// treated as independent evidence of a new track.
const HandInput=(()=>{
  'use strict';
  const dist=(a,b,w,h)=>a&&b?Math.hypot((a.x-b.x)*w,(a.y-b.y)*h):0;
  const visible=(p,min)=>p?.visibility>=min&&Number.isFinite(p.x+p.y);

  function verifier(){
    const tracks=new Map();
    let last=-Infinity;
    return (hands,t,w,h,face,body)=>{
      if(t<=last||t-last>250)tracks.clear();
      last=t;
      for(const [id,p] of tracks)if(t-p.t>150)tracks.delete(id);
      const fw=dist(face?.[234],face?.[454],w,h);
      const sw=visible(body?.[0],.46)&&visible(body?.[1],.46)?dist(body[0],body[1],w,h):0;
      // A hand close to the cheek can obscure its own Pose wrist. Two separate
      // palms of plausible size provide a second cue even on their first frame.
      const near=hands.filter(a=>!a.held&&fw>0&&a.palmPx>=.30*fw&&
        dist(a.points[0],face[234],w,h)+dist(a.points[0],face[454],w,h)<3.4*fw);
      const paired=near.length===2&&near[0].side!==near[1].side&&
        dist(near[0].points[0],near[1].points[0],w,h)>Math.max(near[0].palmPx,near[1].palmPx);
      return hands.filter(a=>{
        const prev=tracks.get(a.trackId);
        // Held samples can maintain a display, but never start or renew a track.
        if(a.held)return !!prev?.accepted&&a.age<95&&t-prev.t<95;
        const wrist=a.points[0],size=a.palmPx;
        if(!(size>0&&Number.isFinite(size)&&Number.isFinite(wrist.x+wrist.y)))return false;
        const right=a.side==='Right',joint=body?.[right?5:4];
        const arm=(right?1:-1)*a.armEvidence>=.4;
        const matched=visible(joint,.6)&&dist(joint,wrist,w,h)<1.2*size;
        const clear=!a.small&&a.handednessScore>.90&&a.fingers.filter(f=>f.reliable).length>=4&&
          fw>0&&sw>0&&size>=.35*fw&&size>=.18*sw;
        const strong=arm||matched||clear||(paired&&near.includes(a))||
          (!a.small&&((fw>0&&size>=.45*fw)||(sw>0&&size>=.25*sw)));
        const comparable=(fw>0&&size>=.35*fw)||(sw>0&&size>=.21*sw)||
          (!fw&&!sw&&size>=.095*w);
        const follows=prev&&prev.side===a.side&&dist(prev.point,wrist,w,h)<2.5*Math.max(prev.size,size);
        const continuing=follows&&prev.accepted&&
          ((fw>0&&size>=.25*fw)||(sw>0&&size>=.15*sw));
        // A wrist just outside the image can still be tracked on a wide sweep.
        // Only a previously accepted track can use the off-screen margin.
        const margin=continuing?size:0;
        if(wrist.x*w< -margin||wrist.x*w>w+margin||wrist.y*h< -margin||wrist.y*h>h+margin||
           !(strong||comparable||continuing)){
          tracks.delete(a.trackId);
          return false;
        }
        const accepted=!!(strong||continuing||(comparable&&follows));
        tracks.set(a.trackId,{t,side:a.side,point:wrist,size,accepted});
        return accepted;
      });
    };
  }

  function create(){
    let tracker,verify,face,feed,pair;
    const history=[];
    function resetHands(){
      tracker=HandTracking.create();
      verify=verifier();
      pair=null;
    }
    function reset(){
      resetHands();
      history.length=0;
      face=feed=null;
      filters.clear();
    }
    function observeFace(points,t){
      if(points)face={points,t};
    }
    // Reuse the same filtered shoulder coordinates for the overlay and arm.
    const filters=new Map();
    const alpha=(cutoff,dt)=>1/(1+1/(2*Math.PI*cutoff*dt));
    function steady(key,v,t){
      const s=filters.get(key);
      if(!s||t<=s.t||t-s.t>250){
        filters.set(key,{t,v:[...v],d:v.map(()=>0)});
        return v;
      }
      const dt=(t-s.t)/1000,a=alpha(1,dt);
      let speed=0;
      for(let i=0;i<v.length;i++){
        s.d[i]+=a*((v[i]-s.v[i])/dt-s.d[i]);speed+=s.d[i]*s.d[i];
      }
      const k=alpha(1+8*Math.sqrt(speed),dt);
      for(let i=0;i<v.length;i++)s.v[i]+=k*(v[i]-s.v[i]);
      s.t=t;
      return [...s.v];
    }
    function observeBody(points,t,world,frame,aspect){
      const at=i=>{
        const p={...points[i],world:world?.[i]};
        if(i!==11&&i!==12||!Number.isFinite(p.x+p.y))return p;
        const [x,y]=steady(i,[p.x*aspect,p.y],t);
        p.x=x/aspect;p.y=y;
        const v=p.world;
        if(v&&Number.isFinite(v.x+v.y+v.z)){
          const [x,y,z]=steady('w'+i,[v.x,v.y,v.z],t);
          p.world={...v,x,y,z};
        }
        return p;
      };
      feed={t,frame,pts:points?[0,7,8,11,12,13,14,15,16].map(at):null};
      history.push(feed);
      if(history.length>4)history.shift();
      return feed;
    }
    function update(r,t,w,h,frame){
      const sync=frame==null?null:history.findLast(f=>f.frame===frame);
      // Prefer a matched body frame, never a later frame that finished first.
      // Preserve the worker's own pose when it ran a dedicated near-head pass.
      if(sync?.pts&&!r.ownPose){
        const p=sync.pts;
        r.body=p.slice(3);r.bodyAge=0;
        r.head={nose:p[0],leftEar:p[1],rightEar:p[2]};
        for(const hand of r.candidates){hand.body=r.body;hand.bodyAge=0}
      }
      const source=sync||history.findLast(f=>f.t<=t);
      const p=source?.pts;
      r.wrists=p&&t-source.t<250?{left:p[7],right:p[8],leftElbow:p[5],rightElbow:p[6],t:sync?t:source.t}:null;
      const body=r.body&&(r.bodyAge??0)<160?r.body:null;
      const head=face&&Math.abs(face.t-t)<300?face.points:null;
      const hands=verify(tracker.update(r.candidates,t,w,h).hands,t,w,h,head,body);
      // These coordinates can guide a new fit, never drive fingers on their own.
      if(hands.length===2&&hands.every(a=>!a.held)){
        const palms=hands.map(({raw:p})=>{
          const {x,y}=p[0],dx=(p[9].x-x)*w,dy=(p[9].y-y)*h;
          return {x,y,size:Math.hypot(dx,dy),angle:Math.PI/2+Math.atan2(dy,dx)};
        });
        const separation=dist(palms[0],palms[1],w,h);
        pair=palms.every(p=>p.size>24&&separation>2*p.size)?{t,palms}:null;
      }else if(pair&&(t<=pair.t||t-pair.t>120))pair=null;
      return hands;
    }

    // One in-flight request and one pending frame, shared by both cameras.
    // Budget auxiliary passes from the camera interval, not the render rate.
    function run(video,engine,receive,fail){
      let live=true,busy=false,pending=false,last=-1,callback;
      let period=33.3,frameAt=0,presented=0,seen=-1;
      async function detect(){
        if(!live||video.readyState<2||video.currentTime===last)return;
        if(busy){pending=true;return}
        busy=true;
        const frame=last=video.currentTime,t=performance.now(),session=tracker;
        try{
          const P=Math.max(period,33.3),budget=frameAt?frameAt+1.45*P-t:undefined;
          const r=await engine.detect(video,t,{budget,period:P,body:feed,pair});
          if(!live||tracker!==session)return;
          globalThis.LiveAssets?.pacing?.observe(performance.now()-t,P,r.candidates.length>0);
          const w=video.videoWidth,h=video.videoHeight;
          if(w&&h)receive(update(r,t,w,h,frame),t,w/h,r);
        }catch(e){if(live){stop();fail(e)}}
        finally{
          busy=false;
          if(pending){pending=false;if(globalThis.LiveAssets?.stageVisible!==false)detect()}
        }
      }
      function tick(now,md){
        if(!live)return;
        callback=video.requestVideoFrameCallback?video.requestVideoFrameCallback(tick):requestAnimationFrame(tick);
        if(globalThis.LiveAssets?.stageVisible===false)return;
        if(video.currentTime!==seen){
          seen=video.currentTime;
          const at=performance.now(),n=md?.presentedFrames??presented+1;
          const ms=(at-frameAt)/Math.max(1,n-presented);
          if(frameAt&&ms>4&&ms<150)period+=.05*(ms-period);
          frameAt=at;presented=n;
        }
        detect();
      }
      function stop(){
        live=false;
        globalThis.LiveAssets?.pacing?.reset();
        if(video.cancelVideoFrameCallback)video.cancelVideoFrameCallback(callback);
        else cancelAnimationFrame(callback);
      }
      tick();
      return stop;
    }
    reset();
    return {reset,resetHands,observeBody,observeFace,update,run,get pair(){return pair},anchor:side=>tracker.anchor(side)};
  }
  return {create,verifier};
})();
if(typeof module!=='undefined')module.exports=HandInput;
