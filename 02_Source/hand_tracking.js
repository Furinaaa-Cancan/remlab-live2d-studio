// No screen direction tests: a finger can point down, towards the lens or sideways.
// Inputs are unmirrored MediaPipe image points + hand-local world points in metres.
const HandTracking=(()=>{
  'use strict';
  const clamp=x=>Math.max(0,Math.min(1,x));
  const ramp=(x,a,b)=>clamp((x-a)/(b-a));
  const sub=(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]];
  const norm=a=>Math.hypot(...a);
  const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2];
  const unit=a=>a.map(x=>x/Math.max(1e-8,norm(a)));
  const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
  const deg=180/Math.PI;
  const angle=(a,b)=>Math.atan2(norm(cross(a,b)),dot(a,b))*deg;
  const order=[1,5,9,13,17];
  const px=(a,b,w,h)=>Math.hypot((a.x-b.x)*w,(a.y-b.y)*h);
  const valid=p=>p?.length===21&&p.every(v=>v&&[v.x,v.y,v.z].every(Number.isFinite));
  const median=vs=>vs.slice().sort((a,b)=>a-b)[vs.length>>1];
  const roots=[0,5,9,13,17];

  // Pose landmarks 11..16 are left/right shoulders, elbows and wrists.
  // Match the physical wrist in the same coordinate space as HandLandmarker.
  // No image half, left-to-right ordering or screen centre enters this test.
  function armEvidence(d,w,h,size){
    const body=d.body,age=d.bodyAge??0;
    if(!body||body.length!==6||age>=95||
       body.some(p=>!p||![p.x,p.y,p.visibility].every(Number.isFinite)))return 0;
    const shoulders=px(body[0],body[1],w,h);
    const scale=Math.max(size,shoulders*.22,1);
    const dist=[4,5].map(i=>px(d.points[0],body[i],w,h)/scale);
    const which=dist[0]<dist[1]?0:1;
    const visibility=Math.min(...[0,2,4].map(i=>body[i+which].visibility??0));
    const separation=dist[1-which]-dist[which];
    if(!Number.isFinite(separation)||visibility<.56)return 0;
    // Pose can hallucinate a person on a close-up of one horizontal hand.
    // A nearby wrist alone is insufficient if the arm collapses or stretches.
    const upper=px(body[which],body[2+which],w,h);
    const lower=px(body[2+which],body[4+which],w,h);
    if(shoulders<size*.9||Math.min(upper,lower)<.09*shoulders||
       Math.max(upper,lower)>1.55*shoulders)return 0;
    const certainty=ramp(visibility,.56,.86)*ramp(dist[which],1.6,.65)
      *ramp(separation,.35,1.1)*ramp(age,95,45);
    return (which===0?-1:1)*certainty;
  }

  function measure(d,w,h){
    if(!valid(d.points)||!valid(d.world))return null;
    const p=d.points,q=d.world.map(v=>[v.x,v.y,v.z]);
    const distance=(i,j)=>norm(sub(q[i],q[j]));
    const pixels=(i,j)=>px(p[i],p[j],w,h);
    const forward=unit(sub(q[9],q[0]));
    const normal=unit(cross(forward,sub(q[5],q[17])));
    const radial=cross(normal,forward);
    const span=(distance(5,17)+distance(0,9))*.5;
    const size=Math.max(pixels(0,9),pixels(5,17));
    if(span<.005||norm(normal)<.99||size<12)return null;
    const center={x:0,y:0};
    for(const i of roots){center.x+=p[i].x/5;center.y+=p[i].y/5}
    const inside=v=>v.x>=0&&v.x<=1&&v.y>=0&&v.y<=1;
    if(!inside(center))return null;
    let flexion=0;
    const fingers=order.map((j,i)=>{
      const a=sub(q[j+1],q[j]),b=sub(q[j+2],q[j+1]),c=sub(q[j+3],q[j+2]);
      const near=angle(a,b),far=angle(b,c);
      // Out-of-plane elevation separates MCP flexion from lateral spread.
      // Thumb CMC is approximated by divergence from the wrist-to-CMC ray.
      const base=i?Math.abs(90-angle(a,normal)):angle(sub(q[1],q[0]),a);
      const spread=Math.atan2(dot(a,radial),dot(a,forward))*deg;
      const reach=distance(0,j+3)/Math.max(.001,distance(0,j));
      // Some open hands have appreciable DIP hyperextension. Use both joint
      // turns and path shortening so this alone doesn't close a finger.
      const bend=i?
        .23*ramp(base,18,76)+.39*ramp(near,18,91)+.13*ramp(far,28,78)+.25*ramp(reach,1.63,.91):
        .26*ramp(near,14,49)+.24*ramp(far,16,63)+.50*ramp(distance(4,17)/span,1.53,.72);
      const length=(norm(a)+norm(b)+norm(c))/span;
      const reliable=p.slice(j,j+4).every(inside)&&length>.32&&length<2.2&&
        Math.min(norm(a),norm(b),norm(c))>.032*span;
      // For a right hand, closing towards the palm bends away from this
      // normal and rotates about +radial. Both signs survive 3D rotations
      // (including palm/back) and reverse under reflection. Ignore straight
      // fingers, DIP hyperextension and an isolated noisy joint.
      if(i&&reliable&&near>28){
        const turn=dot(cross(unit(a),unit(b)),radial);
        const fold=-dot(unit(a),normal);
        if(turn*fold>=0)flexion+=turn*ramp(Math.abs(fold)+Math.abs(turn),.55,1.25);
      }
      return {base,near,far,spread,bend,reliable};
    });
    const gap=distance(4,8)/span;
    const projected=pixels(4,8)/size;
    const pinch=Math.max(gap,projected*.85);
    const small=size<42;
    const edge=!inside(p[0])||fingers.some(f=>!f.reliable);
    // Tasks Vision 0.10.35 reports Right on the unflipped right_hands.jpg
    // and Left on its reflection. The preview transform never enters here.
    const model=(d.label==='Right'?1:d.label==='Left'?-1:0)*
      (Number.isFinite(d.score)?clamp(2*d.score-1):0);
    let geometry=small?0:Math.sign(flexion)*ramp(Math.abs(flexion),1,2.2);
    if(!small&&!edge&&fingers.every(f=>f.bend<.3)){
      // With straight fingers use thumb opposition. Image Z is in units of
      // image width. A thumb extended towards the palm projects away from
      // the right-hand normal. A flat thumb gives no handedness information.
      const ray=j=>[p[j].x-p[0].x,(p[j].y-p[0].y)*h/w,p[j].z-p[0].z];
      const length=ray(9),width=sub(ray(5),ray(17));
      const plane=unit(cross(length,width));
      const scale=(norm(length)+norm(width))*.5;
      const tip=-dot(ray(4),plane)/scale,joint=-dot(ray(3),plane)/scale;
      if(tip*joint>0)geometry=Math.sign(tip)*ramp(Math.min(Math.abs(tip),1.5*Math.abs(joint)),.16,.35);
    }
    // When viewed edge-on the projected palm is almost a line. Small depth
    // errors can reverse its normal, even with a stationary, open hand.
    const area=Math.abs((p[9].x-p[0].x)*(p[5].y-p[17].y)-
      (p[9].y-p[0].y)*(p[5].x-p[17].x))*w*h/(size*size);
    if(fingers.every(f=>f.bend<.3))geometry*=ramp(area,.1,.35);
    const handVote=model*(1-Math.abs(geometry)*.8)+geometry*.8;
    const arm=armEvidence(d,w,h,size);
    const vote=handVote*(1-Math.abs(arm))+arm*1.3;
    return {...d,center,size,span,fingers,pinch,small,edge,vote,handVote,geometry,arm};
  }

  // Both a single detector and the exposure pass can return two skeletons
  // of the same hand, sometimes even with opposite labels. Compare the
  // measured geometry before assigning the two sides of a performer.
  function duplicate(a,b,w,h,paired,slotOf){
    if(a.arm*b.arm<-.25)return false;
    const scale=Math.max(a.size,b.size);
    const wrist=px(a.points[0],b.points[0],w,h)/scale;
    const center=px(a.center,b.center,w,h)/scale;
    if(center>.85||wrist>1.1)return false;
    const mean=ids=>ids.reduce((sum,j)=>sum+px(a.points[j],b.points[j],w,h),0)/(ids.length*scale);
    const palm=mean(roots),tips=mean([4,8,12,16,20]);
    // Palms pressed together look like one hand fitted twice: corresponding
    // joints are only a palm's thickness apart. Keep both when Pose puts
    // both wrists at the pair, or when the two fits continue the two
    // established tracks one to one. Not when both fits continue the same
    // track (a copy of one hand, the other hand missed), when a copy
    // coincides joint for joint, or for a fit from the second exposure
    // pass, which retries when a hand is missing.
    const p=slotOf?.get(a),q=slotOf?.get(b);
    const same=p&&q&&[0,1].some(k=>p[k]>p[1-k]+.2&&q[k]>q[1-k]+.2);
    if(!same&&!a.extra&&!b.extra&&!(palm<.12&&tips<.15&&a.handVote*b.handVote>=0)){
      if(bothWrists(a,b,w,h,scale))return false;
      // Each fit must also prefer its own track: a copy of one hand
      // prefers that hand's track.
      const one=(i,j)=>Math.min(p[i],q[j])>=.35&&p[i]>p[j]&&q[j]>q[i];
      if(p&&q&&(one(0,1)||one(1,0)))return false;
    }
    if(wrist<.4&&palm<.48&&tips<.65)return true;
    // During an actual crossing, Pose may report only one wrist. Keep two
    // established tracks when the observed fingers still distinguish them.
    if(paired&&a.handVote*b.handVote<-.25&&tips>.7)return false;
    if(a.arm*b.arm>.35&&wrist<.9)return true;
    if(a.vote*b.vote<-.25)return false;
    return (palm<.52&&tips<.7)||(tips<.42&&palm<.9);
  }

  function bothWrists(a,b,w,h,scale){
    const body=a.body??b.body,age=a.bodyAge??b.bodyAge??0;
    if(!body||body.length!==6||age>=95)return false;
    return [body[4],body[5]].every(p=>p&&Number.isFinite(p.x)&&Number.isFinite(p.y)&&
      (p.visibility??0)>=.5&&Math.min(px(p,a.points[0],w,h),px(p,b.points[0],w,h))<1.1*scale);
  }

  function unique(candidates,w,h,slots,t){
    const found=[];
    const paired=slots.every(a=>a&&t-a.t<=110);
    // How well each fit continues each of the two established tracks.
    const slotOf=new Map();
    // When two fits agree on the fingertips but one wrist has slid into
    // the palm, keep the one moving coherently with the rest of the hand.
    // Handedness confidence measures the label, not landmark accuracy.
    function coherence(d){
      let score=0;
      for(const a of slots){
        if(!a||t-a.t>120)continue;
        const wrist=d.points[0],last=a.out.raw;
        const x=wrist.x-last[0].x,y=wrist.y-last[0].y;
        const residual=median([4,8,12,16,20].map(i=>Math.hypot(
          (d.points[i].x-last[i].x-x)*w,(d.points[i].y-last[i].y-y)*h)));
        score=Math.max(score,affinity(d,a,t,w,h)-.7*residual/Math.max(a.size,d.size));
      }
      // Fits on just the distal half have consistent but steadily
      // shrinking bounds. Prefer a complete, in-frame hand in that case.
      const span=median([8,12,16,20].map(i=>px(d.points[0],d.points[i],w,h)));
      return .35*score+Math.log(Math.max(1,span))-(d.edge ? .12 : 0);
    }
    for(const raw of candidates){
      const d=measure(raw,w,h);
      if(!d)continue;
      if(paired)slotOf.set(d,slots.map(a=>affinity(d,a,t,w,h)));
      const i=found.findIndex(a=>duplicate(a,d,w,h,paired,slotOf));
      if(i>=0){
        const prev=found[i];
        if(px(prev.points[0],d.points[0],w,h)>.08*Math.max(prev.size,d.size)&&
           coherence(d)>coherence(prev)+.07){
          found[i]={...d,review:d.review??prev.review};
        }
        continue;
      }
      found.push(d);
      if(found.length===2)break;
    }
    return found;
  }

  // A One Euro filter bank per track. The speed term for image coordinates
  // is in palm widths/s; the same movement gets the same lag at any distance.
  function filter(bank,key,value,t,minCut,beta,scale=1){
    const f=bank[key];
    if(!f||t-f.t>150){bank[key]={x:value,t,dx:0,raw:value};return value}
    const dt=Math.max(.001,(t-f.t)/1000);
    const alpha=hz=>1-1/(1+2*Math.PI*hz*dt);
    f.dx+=alpha(3)*((value-f.raw)/dt-f.dx);
    f.x+=alpha(minCut+beta*Math.abs(f.dx)/scale)*(value-f.x);
    f.t=t;f.raw=value;
    return f.x;
  }
  // Use one cutoff for x and y to avoid bending a diagonal trajectory.
  // Stop averaging when the predicted lag itself exceeds 8% of a palm.
  function smoothPoint(bank,i,p,t,w,h,scale){
    const key='xy'+i,f=bank[key];
    if(!f||t-f.t>150){
      bank[key]={x:p.x,y:p.y,raw:p,vx:0,vy:0,t};
      return {x:p.x,y:p.y};
    }
    const dt=Math.max(.001,(t-f.t)/1000);
    const alpha=hz=>1-1/(1+2*Math.PI*hz*dt);
    // Smooth the signed velocity before taking its magnitude. Alternating
    // pixel noise would otherwise register as steady, high-speed motion.
    f.vx+=alpha(3)*((p.x-f.raw.x)*w/(dt*scale)-f.vx);
    f.vy+=alpha(3)*((p.y-f.raw.y)*h/(dt*scale)-f.vy);
    let k=alpha(2.4+6*Math.hypot(f.vx,f.vy));
    k+=(1-k)*ramp((1-k)*px(p,f,w,h)/scale,.02,.08);
    f.x+=k*(p.x-f.x);f.y+=k*(p.y-f.y);
    f.raw=p;f.t=t;
    return {x:f.x,y:f.y};
  }
  const labels=['Left','Right'];
  function affinity(d,last,t,w,h,meet=Infinity){
    if(!last)return 0;
    const dt=Math.min(80,t-last.t),ahead=Math.min(dt,meet);
    const guess={x:last.center.x+last.vx*ahead,y:last.center.y+last.vy*ahead};
    const scale=Math.max(d.size,last.size);
    const shift=px(guess,d.center,w,h)/scale;
    // Compare wrist and knuckle layout relative to each palm. Translation
    // and which half of the frame contains the hand contribute no side cue.
    let shape=0;
    for(const j of roots){
      const a=last.out.raw[j],b=d.points[j];
      shape+=Math.hypot((a.x-last.center.x-b.x+d.center.x)*w,
        (a.y-last.center.y-b.y+d.center.y)*h)/scale;
    }
    const error=shift+.28*shape+.45*Math.abs(Math.log(d.size/last.size));
    return clamp(1-error/(1.25+.009*dt)-.5*ramp(t-last.t,80,220));
  }

  // When two hands close on each other, the time from the last frame at
  // which they would meet, if they come within half a palm.
  function meeting(slots,t,w,h){
    const [a,b]=slots;
    if(!a||!b||a.t!==b.t||t-a.t>110)return Infinity;
    const rx=(b.center.x-a.center.x)*w,ry=(b.center.y-a.center.y)*h;
    const ux=(b.vx-a.vx)*w,uy=(b.vy-a.vy)*h,u2=ux*ux+uy*uy;
    const tau=u2>0?-(rx*ux+ry*uy)/u2:-1;
    if(!(tau>0&&tau<t-a.t))return Infinity;
    return Math.hypot(rx+ux*tau,ry+uy*tau)<.5*Math.max(a.size,b.size)?tau:Infinity;
  }

  // Pose ties a wrist to one arm of the performer. A detection on the arm
  // of a track seen in the last SAME.gap ms, near where that track was, is
  // the same hand: a fist turned knuckles-on that changes its label and
  // its index-to-pinky axis, a second partial fit, or a short dropout.
  // Another hand arriving at that spot comes on the other arm.
  const SAME={gap:500,arm:.5,near:1,size:2.5,fit:.5};
  function sameArm(d,a,t,w,h){
    const p=a.arm;
    if(!(t-a.t<=SAME.gap&&d.arm*p>0&&Math.min(Math.abs(d.arm),Math.abs(p))>=SAME.arm))return false;
    const scale=Math.max(d.size,a.size);
    return px(a.center,d.center,w,h)<SAME.near*scale&&scale<SAME.size*Math.min(d.size,a.size);
  }

  function associate(ds,slots,t,previous,w,h){
    if(!ds.length)return [];
    const solo=ds.length===1;
    if(solo){
      const d=ds[0];
      // The normalized crop is a separate image observation. Require a
      // confidence gain and preserve evidence from strongly flexed fingers.
      const check=d.review;
      if(check&&check.score>.85&&check.score>d.score+.02&&
         d.fingers.slice(1).every(f=>f.bend<.5)){
        d.handVote=(check.label==='Right'?1:-1)*(2*check.score-1);
        d.vote=d.handVote*(1-Math.abs(d.arm))+d.arm*1.3;
      }
      // A lone wrist may be assigned to the nearest arm by Pose. Do not
      // let that proximity overrule an independent, clear hand observation,
      // unless another tracked hand was just seen on the other Pose arm.
      const other=slots.some(a=>a&&t-a.t<=SAME.gap&&a.arm*d.arm<0&&Math.abs(a.arm)>=SAME.arm);
      if(!other&&d.arm*d.handVote<0&&Math.abs(d.handVote)>.55)d.vote=d.handVote;
    }
    // First associate physical tracks, allowing a new hand to arrive even
    // while the previous one is missing. A single detection gets one track.
    const fitsAt=meet=>ds.map(d=>slots.map((a,s)=>{
      if(!a)return 0;
      const same=sameArm(d,a,t,w,h)?SAME.fit:0;
      if(t-a.t>220)return same;
      if(!same&&solo&&a.t!==previous&&d.label!==a.out.handedness&&d.vote*(s?1:-1)<-.5){
        // A different hand can enter at the exact spot just vacated. Check
        // whether the index-to-pinky axis reversed during the gap.
        const axis=p=>[(p[5].x-p[17].x)*w,(p[5].y-p[17].y)*h,0];
        const reversed=dot(unit(axis(a.out.raw)),unit(axis(d.points)))<-.5;
        if(reversed||t-a.t>110)return 0;
      }
      const fit=Math.max(same,affinity(d,a,t,w,h,meet));
      if(!solo||a.t!==previous||t-a.t>110)return fit;
      // Turning a horizontal palm can move all knuckles while the wrist
      // stays put. Preserve this match through the unreliable interval.
      const wrist=px(a.out.raw[0],d.points[0],w,h)/Math.max(a.size,d.size);
      return Math.max(fit,.55*ramp(wrist,1.1,.2));
    }));
    let fits=fitsAt(Infinity);
    const cost=(i,s)=>fits[i][s]+.08*(s?1:-1)*ds[i].vote;
    const score=s=>cost(0,s)+(ds[1]?cost(1,1-s):0);
    // Two hands closing on each other either pass, one in front of the
    // other, or meet, as palms pressed together do. Extrapolated past the
    // meeting point, as across a dropped frame, they always pass, and a
    // pair that met looks swapped. Predict both only up to where they meet
    // as well, and keep whichever motion explains both hands better.
    const meet=ds.length===2?meeting(slots,t,w,h):Infinity;
    if(meet<Infinity){
      const pass=fits,best=Math.max(score(0),score(1));
      fits=fitsAt(meet);
      if(Math.max(score(0),score(1))<=best)fits=pass;
    }
    const first=score(1)>score(0)?1:0;
    // Two hands, each on its own Pose arm: Pose settles the sides, whatever
    // either track concluded while it was seen alone.
    const split=ds.length===2&&ds[0].arm*ds[1].arm<0&&Math.min(...ds.map(d=>Math.abs(d.arm)))>=SAME.arm;
    const rows=ds.map((d,i)=>{
      const s=first^i;
      const old=fits[i][s]>0?slots[s]:null;
      const sign=s?1:-1;
      // Keep identity on a continuous, confirmed single-hand trajectory.
      // Repeated arm guesses are correlated, not independent evidence to
      // switch sides every time the wrist crosses the other shoulder.
      const weak=old?.support&&sign*d.vote<0&&Math.abs(d.vote)<.55;
      const locked=solo&&Math.abs(old?.support)>=1.8;
      const challenge=solo&&old&&sign*d.vote<0;
      let vote=(weak?0:d.vote)+(split?0:old?.support||0);
      if(challenge&&!old.challenged&&sign*vote<0)vote=0;
      if(locked)vote=sign*2.8;
      if(old?.anchored)vote=sign*6;
      return {d,old,vote,locked,challenged:!!challenge};
    });
    // Single performer. If both hands were detected, use the stronger
    // evidence jointly. Identical labels on acquisition are always uncertain.
    const margin=rows[0].vote-(rows[1]?.vote||0);
    const rightFirst=margin>0||(margin===0&&first===1);
    const conflict=ds.length===2&&(ds[0].label===ds[1].label||Math.abs(margin)<.4);
    return rows.map(({d,old,vote,locked,challenged},i)=>{
      const side=Number(rightFirst)^i,sign=side?1:-1;
      const limit=solo&&!locked&&Math.abs(d.vote)<.55?1.25:2.8;
      const support=sign*Math.min(limit,Math.max(0,sign*vote));
      const uncertain=!old?.anchored&&sign*d.arm<.65&&(conflict||sign*d.arm<-.65||d.label!==labels[side]||
        !(d.score>=.7)||sign*d.geometry<-.25||sign*d.vote<.35);
      return {d,old,side,support,uncertain,challenged};
    });
  }

  function classify(fingers,pinch,d){
    if(d.small||fingers.some(f=>!f.reliable))return 'uncertain';
    const [a,b,c,e,f]=fingers.map(v=>v.state);
    if(pinch)return 'pinch';
    if([a,b,c,e,f].every(x=>x==='open'))return 'palm';
    if(e==='closed'&&f==='closed'){
      if(b==='open'&&c==='open'){
        const u=sub3(d.world[8],d.world[5]),v=sub3(d.world[12],d.world[9]);
        const separation=norm(sub3(d.world[8],d.world[12]))/d.span;
        return angle(u,v)>8&&separation>.42?'victory':'two';
      }
      if(b==='open'&&c==='closed')return 'point';
      if(b==='closed'&&c==='closed'){
        if(a==='open')return 'thumb';
        if(a==='closed')return 'fist';
      }
    }
    return 'free';
  }
  const sub3=(a,b)=>[a.x-b.x,a.y-b.y,a.z-b.z];

  function create(){
    const slots=[null,null],profiles=[{},{}];
    // IDs belong to physical trajectories, independent of side. A reset
    // drops tracks without reusing IDs for the lifetime of this tracker.
    let capture=null,prev=-Infinity,nextId=1;
    function reset(){slots.fill(null);capture=null;prev=-Infinity}
    function anchor(side){
      const s=labels.indexOf(side),live=slots.filter(a=>a&&a.t===prev);
      if(s<0||live.length!==1)return false;
      const a=live[0];
      slots.fill(null);
      slots[s]={...a,anchored:true,out:{...a.out,side,sideUncertain:false}};
      capture=null;
      return true;
    }
    function calibrate(pose,t){
      if(!['open','closed'].includes(pose))throw Error('校准姿势无效');
      capture={pose,start:t,rows:[[],[]]};
    }
    function calibration(t,observations){
      if(!capture)return null;
      const {pose,start,rows}=capture;
      for(const {side:s,d,uncertain} of observations){
        if(uncertain||d.small||d.edge||t-start<200)continue;
        if(d.fingers.slice(1).some(f=>pose==='open'?f.bend>.36:f.bend<.5))continue;
        rows[s].push(d.fingers.map(f=>f.bend));
      }
      if(t-start<1500)return {pose,remaining:1500-(t-start)};
      const saved=[];
      rows.forEach((data,s)=>{
        if(data.length<8)return;
        const values=order.map((_,i)=>median(data.map(row=>row[i])));
        if(pose==='open'?values[0]>.48:values[0]<.36)return;
        profiles[s][pose]=values;saved.push(labels[s]);
      });
      capture=null;
      return {pose,saved};
    }

    function update(raw,t,w,h){
      if(t<=prev)reset();
      const previous=prev;
      prev=t;
      const ds=unique(raw,w,h,slots,t);
      // A track on a Pose arm is kept longer, only to be found again.
      for(let i=0;i<2;i++){
        const a=slots[i];
        if(a&&t-a.t>(Math.abs(a.arm)>=SAME.arm?SAME.gap:220))slots[i]=null;
      }
      const obs=associate(ds,slots,t,previous,w,h);
      const cal=calibration(t,obs);
      // Don't emit a second, held hand when correcting a single track.
      if(obs.length===1&&(!obs[0].old||obs[0].old!==slots[obs[0].side]))slots.fill(null);
      for(const {side:s,d,old:track,support,uncertain,challenged} of obs){
        const old=track&&t-track.t<=150?track:null;
        const dt=old?t-old.t:1;
        const vel=k=>old ? .5*old['v'+k]+.5*(d.center[k]-old.center[k])/dt : 0;
        const bank=old?.bank||{};
        const sm=(key,x,cut,beta,scale)=>filter(bank,key,x,t,cut,beta,scale);
        const points=d.points.map((p,i)=>({
          ...smoothPoint(bank,i,p,t,w,h,d.size),
          z:sm('z'+i,p.z,2,4,d.size/w)
        }));
        const fingers=d.fingers.map((f,i)=>{
          const lo=profiles[s].open?.[i]??0,hi=profiles[s].closed?.[i]??1;
          const calibrated=hi-lo>.26?ramp(f.bend,lo,hi):f.bend;
          const curl=sm('c'+i,calibrated,2.4,3.2);
          const last=old?.out.fingers[i].state;
          const state=!f.reliable||d.small?'unknown':
            curl<(last==='open' ? .39 : .31)?'open':curl>(last==='closed' ? .49 : .59)?'closed':'partial';
          const r={curl,state,reliable:f.reliable&&!d.small};
          for(const k of ['base','near','far','spread'])r[k]=sm(k+i,f[k],2.5,.036);
          return r;
        });
        const gap=sm('pinch',d.pinch,3,3);
        const pinch=fingers[0].reliable&&fingers[1].reliable&&gap<(old?.out.pinch ? .34 : .23);
        const gesture=classify(fingers,pinch,d);
        const since=old?.candidate===gesture?old.since:t;
        const stable=gesture==='uncertain'||t-since>=65?gesture:(old?.out.gesture??'pending');
        const out={side:labels[s],trackId:track?.out.trackId??nextId++,
          points,raw:d.points,world:d.world,fingers,body:d.body,bodyAge:d.bodyAge,
          palmPx:d.size,small:d.small,edge:d.edge,extra:d.extra,
          sideUncertain:uncertain,armEvidence:d.arm,
          handedness:d.label,handednessScore:d.score,review:d.review,gesture:stable,instant:gesture,pinch,gap,
          held:false,age:0};
        // The arm Pose last placed this track on, until it says otherwise.
        const arm=Math.abs(d.arm)<SAME.arm&&d.arm*track?.arm>0?track.arm:d.arm;
        slots[s]={t,bank,out,center:d.center,size:d.size,vx:vel('x'),vy:vel('y'),candidate:gesture,since,arm,
          support,challenged,anchored:!!track?.anchored};
      }
      // Keep missing tracks available for matching without drawing a
      // second, stale skeleton next to the one currently visible.
      const latest=Math.max(...slots.map(a=>a?.t??-Infinity));
      const hands=slots.filter(a=>a&&a.t===latest&&t-a.t<=110)
        .map(a=>({...a.out,age:t-a.t,held:t>a.t}));
      return {t,hands,calibration:cal};
    }
    return {update,reset,anchor,calibrate,profiles};
  }
  return {create,measure};
})();
if(typeof module!=='undefined')module.exports=HandTracking;
