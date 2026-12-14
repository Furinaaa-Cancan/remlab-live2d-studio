// Unmirrored PoseLandmarker shoulders (11,12) and optional hips (23,24).
// Output matches dance.py: translation at the collar, clockwise roll,
// turn to screen right and an extra waist offset after the root rotation.
const TorsoTracking=(()=>{
  'use strict';
  const {abs,min,max,hypot,atan2,cos,sin,tanh,exp,sign}=Math;
  const clamp=(x,lo,hi)=>min(hi,max(lo,x));
  function dead(x,d){
    const a=max(0,abs(x)-d);
    return sign(x)*a*min(1,a/d);
  }
  const rest=()=>({x:0,y:0,roll:0,turn:0,scale:1,lean:0,confidence:0});
  const neutral=rest();
  const finite=Number.isFinite;
  function valid(p){
    return p&&finite(p.x)&&finite(p.y)&&finite(p.visibility??1)&&(p.visibility??1)>=.5&&
      p.x>-.12&&p.x<1.12&&p.y>-.05&&p.y<1.18;
  }
  function measure(pose,aspect){
    const l=pose?.body?.[0],r=pose?.body?.[1];
    if(!valid(l)||!valid(r)||!finite(aspect)||aspect<.25||aspect>4)return null;
    // Work in image-height units on both axes. Anatomical left appears on
    // the left of the mirrored preview, so screen right is decreasing x.
    const dx=(l.x-r.x)*aspect,dy=r.y-l.y,w=hypot(dx,dy);
    if(dx<.09||w>1.65||abs(dy)>.88*dx)return null;
    const x=(1-(l.x+r.x)/2)*aspect,y=(l.y+r.y)/2;
    const a=l.world,b=r.world;
    let turn=null;
    if(finite(a?.x)&&finite(b?.x)&&finite(a.z)&&finite(b.z)&&a.x-b.x>.05)
      turn=atan2(b.z-a.z,a.x-b.x);
    else if(finite(l.z)&&finite(r.z))turn=atan2((r.z-l.z)*aspect,dx);
    const hipL=pose.hips?.[0],hipR=pose.hips?.[1];
    let slope=null;
    if(valid(hipL)&&valid(hipR)){
      const h=(hipL.y+hipR.y)/2-y;
      if(h>.45*w&&h<2.8*w&&hipL.x>hipR.x)
        slope=((1-(hipL.x+hipR.x)/2)*aspect-x)/h;
    }
    return {x,y,w,roll:atan2(dy,dx),turn,slope,confidence:min(l.visibility??1,r.visibility??1,1)};
  }
  function median(rows,k,center){
    const v=rows.map(r=>r[k]).filter(finite);
    if(!v.length)return null;
    if(finite(center))for(let i=0;i<v.length;i++)v[i]=abs(v[i]-center);
    v.sort((a,b)=>a-b);
    return (v[(v.length-1)>>1]+v[v.length>>1])/2;
  }
  // Hand bones, for measuring how close a hand is to a shoulder.
  const BONES=[0,1,1,2,2,3,3,4,0,5,5,6,6,7,7,8,5,9,9,10,10,11,11,12,9,13,13,14,14,15,15,16,13,17,17,18,18,19,19,20,0,17];
  const smooth=(a,b,x)=>{const u=clamp((x-a)/(b-a),0,1);return u*u*(3-2*u)};
  // Distance from (px,py) to the nearest bone of any hand, in image-height
  // units on both axes, like the shoulders.
  function handDistance(px,py,hands,aspect){
    let best=Infinity;
    for(const h of hands){
      if(!Array.isArray(h)||h.length<21)continue;
      for(let i=0;i<BONES.length;i+=2){
        const a=h[BONES[i]],b=h[BONES[i+1]];
        if(!finite(a?.x)||!finite(b?.x))continue;
        const ax=a.x*aspect,ay=a.y,ux=b.x*aspect-ax,uy=b.y-ay,l=ux*ux+uy*uy;
        const k=l>0?clamp(((px-ax)*ux+(py-ay)*uy)/l,0,1):0;
        best=min(best,hypot(px-ax-k*ux,py-ay-k*uy));
      }
    }
    return best;
  }
  // Face frame from the two cheek landmarks, in image-height units.
  function faceFrame(face,aspect){
    const a=face?.[234],b=face?.[454];
    if(!finite(a?.x)||!finite(b?.x)||!finite(a.y)||!finite(b.y))return null;
    const w=hypot((a.x-b.x)*aspect,a.y-b.y);
    return w>.02?{x:(a.x+b.x)/2*aspect,y:(a.y+b.y)/2,w}:null;
  }
  // PoseLandmarker still reports a visibility near 1 for a shoulder that a
  // hand covers, and pulls it towards the hand. Judge cover from the hand
  // landmarks instead and replace a covered shoulder by the other shoulder
  // plus the last clear shoulder span, or by its learned place relative to
  // the face (in face widths) when both are covered. Learn only while both are clear.
  function occlusion(){
    let off=null,span=null,learned=-Infinity;
    const reset=()=>{off=null;span=null;learned=-Infinity};
    function correct(pose,t,aspect){
      const body=pose?.body,l=body?.[0],r=body?.[1];
      if(!valid(l)||!valid(r))return {pose,covered:0};
      const P=[[l.x*aspect,l.y],[r.x*aspect,r.y]];
      const face=faceFrame(pose.face,aspect),hands=pose.hands||[];
      const width=span?hypot(span[0],span[1]):hypot(P[0][0]-P[1][0],P[0][1]-P[1][1]);
      const c=P.map(([x,y])=>1-smooth(.3,.6,handDistance(x,y,hands,aspect)/width));
      if(c[0]<.02&&c[1]<.02){
        const k=learned<t?1-exp(-min(t-learned,250)/700):0,mix=(a,b)=>a===null?b:a+(b-a)*k;
        span=[0,1].map(i=>mix(span?.[i]??null,P[0][i]-P[1][i]));
        if(face)off=[0,1].map(s=>[0,1].map(i=>mix(off?.[s]?.[i]??null,(P[s][i]-(i?face.y:face.x))/face.w)));
        learned=t;
        return {pose,covered:0};
      }
      if(!span)return {pose,covered:max(c[0],c[1])};
      const sv=span;
      // Without a face, keep the measured midpoint and the clear span.
      const mid=[(P[0][0]+P[1][0])/2,(P[0][1]+P[1][1])/2];
      const fromFace=s=>face&&off?[face.x+face.w*off[s][0],face.y+face.w*off[s][1]]:
        [mid[0]+(s?-.5:.5)*sv[0],mid[1]+(s?-.5:.5)*sv[1]];
      const out=[0,1].map(s=>{
        const o=1-s,sign=s?-1:1,clear=1-c[o];
        const fromOther=[P[o][0]+sign*sv[0],P[o][1]+sign*sv[1]],f=fromFace(s);
        const pred=[0,1].map(i=>clear*fromOther[i]+(1-clear)*f[i]);
        return [0,1].map(i=>P[s][i]+c[s]*(pred[i]-P[s][i]));
      });
      const fixed=pose.body.slice();
      fixed[0]={...l,x:out[0][0]/aspect,y:out[0][1]};
      fixed[1]={...r,x:out[1][0]/aspect,y:out[1][1]};
      return {pose:{...pose,body:fixed},covered:max(c[0],c[1])};
    }
    return {correct,reset};
  }
  function create(){
    let origin,history,last,clock,target,value,turnHeld=null;
    const cover=occlusion();
    function reset(){
      origin=null;history=[];last=-Infinity;clock=-Infinity;
      value=rest();target=rest();cover.reset();turnHeld=null;
    }
    function observe(pose,nowMs,aspect=4/3){
      const age=pose?.bodyAge??0,t=nowMs-age;
      // Repeated hand callbacks can contain the exact same pose frame.
      if(!finite(nowMs)||!finite(age)||age<0||age>250||t<=last+1)return;
      const fixed=cover.correct(pose,t,aspect);
      const shown=fixed.pose?.body?.slice(0,2);
      const raw=measure(fixed.pose,aspect);
      if(!raw)return shown;
      // A covered shoulder's depth is the hand's: keep the last clear turn.
      if(fixed.covered>.5)raw.turn=turnHeld;
      else if(raw.turn!==null)turnHeld=raw.turn;
      sample(nowMs);
      if(t-last>300)history=[];
      last=t;
      history.push({...raw,t});
      if(!origin){
        if(history.length<5||t-history[0].t<600)return shown;
        origin={};
        for(const k of ['x','y','w','roll','turn','slope'])origin[k]=median(history,k);
        // PoseLandmarker can move the shoulder line even on a frozen image,
        // especially when cropped. Estimate the noise once, never chase a
        // slowly moving performer. Cap each threshold for moving starts.
        const mad=k=>median(history,k,origin[k])||0;
        const px=359/origin.w,crop=clamp((origin.y-.90)/.15,0,1);
        origin.noise={
          x:clamp(3*mad('x')*px,2.5,6)+2*crop,
          y:clamp(3*mad('y')*px,2.5,9)+5*crop,
          roll:clamp(2.1*mad('roll'),.012,.055),
          turn:clamp(2.2*mad('turn'),.055,.11)
        };
      }
      // A median rejects isolated jumps, particularly in shoulder depth.
      history=history.slice(-5);
      const recent=history.slice(-3),get=k=>median(recent,k);
      const d=origin.noise,a=get('roll')-origin.roll,roll=.18*tanh(dead(a,d.roll)/.18);
      const yaw=median(history,'turn'),slope=median(history,'slope');
      if(origin.turn===null)origin.turn=yaw;
      if(origin.slope===null)origin.slope=slope;
      const delta=yaw===null?0:yaw-origin.turn;
      const turn=.39*tanh(dead(delta,d.turn)/.39);
      // Correct for foreshortening before treating a larger shoulder span
      // as a move towards the camera. Depth is less reliable near profile.
      const correction=yaw===null?1:clamp(cos(origin.turn)/max(.5,cos(yaw)),.88,1.14);
      const scale=1+.05*tanh(dead(get('w')/origin.w*correction-1,.03)/.19);
      // arm_parts.ANCHORS: shoulder span 661-302, shoulders 38 px below
      // the collar (483,641). dance.py measures the belt 335 px below it.
      const px=359/origin.w;
      const x=135*tanh((dead((get('x')-origin.x)*px,d.x)+38*sin(roll))/135);
      const y=50*tanh((dead((get('y')-origin.y)*px,d.y)+38*(1-scale*cos(roll)))/50);
      const lean=slope===null?0:60*tanh(335*dead(slope-origin.slope+sin(roll),.025)/60);
      target={x,y,roll,turn,scale,lean,confidence:get('confidence')};
      return shown;
    }
    // Interpolate at render rate, independent of the detector cadence.
    // Hold a short dropout, then ease exactly to rest without losing the
    // performer's neutral reference. A fresh detection starts from there.
    function retention(age){
      const u=clamp((age-250)/850,0,1);
      return 1-u*u*(3-2*u);
    }
    function sample(nowMs){
      if(!finite(nowMs)||nowMs<=clock)return {...value};
      const age=nowMs-last,previous=clock-last;
      const dt=max(0,min(nowMs,last+250)-clock);
      clock=nowMs;
      if(!origin||age>=1100)value=rest();
      else{
        const weight=retention(age)/retention(previous);
        for(const k in value){
          const tau=k==='turn'||k==='scale'||k==='lean'?145:82;
          value[k]+=(target[k]-value[k])*(1-exp(-dt/tau));
          value[k]=neutral[k]+weight*(value[k]-neutral[k]);
        }
      }
      return {...value};
    }
    reset();
    return {observe,sample,reset,get calibrated(){return !!origin;}};
  }
  return {create};
})();
