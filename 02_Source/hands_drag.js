// All input, IK and cuff pivots use the drawing coordinates of dance.js.
const HandDrag=(()=>{
  const {atan2,cos,sin,hypot,PI}=Math;
  const clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
  const wrap=a=>atan2(sin(a),cos(a));

  function reachable(h,x,y){
    const dx=x-h.ax,dy=y-h.ay,k=Math.min(1,h.reach/Math.max(1,hypot(dx,dy)));
    return [h.ax+dx*k,h.ay+dy*k];
  }

  // In the projection the upper arm keeps its measured length. The forearm
  // can point towards the camera. Its two limiting lengths bound an arc
  // of possible elbows on the upper arm circle (the cosine rule).
  function solve(h,wx,wy){
    const {ax,ay,upper,short,long,initial,base,q}=h;
    [wx,wy]=reachable(h,wx,wy);
    const d=hypot(wx-ax,wy-ay),bearing=atan2(wy-ay,wx-ax);
    // Near a fully folded projection acos has an infinite derivative.
    // Ease into the angular limit before the hard length cap, fading this
    // margin in from zero to preserve the captured pose exactly.
    const margin=Math.min(1,hypot(wx-base[2],wy-base[3])/64)**2;
    const ease=(v,k)=>v>=k?v:v<=-k?0:(v+k)*(v+k)/(4*k);
    const bend=(q,z)=>Math.acos(clamp((upper*upper+z*z-q*q)/(2*upper*z),-1,1));
    const near=ease(short-Math.abs(d-upper),clamp(q-short,32*margin,32));
    const far=ease(d-(long-upper),clamp(long-q,40*margin,40));
    const lo=near>0?bend(short,upper+Math.sign(d-upper)*(short-near)):0;
    const hi=far>0?bend(long,long-upper+far):PI;

    // The pole follows a fraction of the wrist's tangential displacement.
    // Stay on the branch that contains the previous elbow. In particular a
    // pass through the shoulder must not flip the arm by half a turn.
    const tangent=cos(initial)*(wy-base[3])-sin(initial)*(wx-base[2]);
    const goal=initial+atan2(.45*tangent,upper);
    const step=hypot(wx-h.pose[2],wy-h.pose[3])/90;
    let a=wrap(h.angle-bearing),min=-hi,max=hi;
    if(lo>0 && hi===PI){
      if(a<0)a+=2*PI;
      min=lo;max=2*PI-lo;
    }else if(lo>0){
      if(a<0)max=-lo;
      else min=lo;
    }
    const angle=bearing+clamp(a+clamp(wrap(goal-h.angle),-step,step),min,max);
    return [angle,[ax+upper*cos(angle),ay+upper*sin(angle),wx,wy,base[4],base[5]]];
  }

  // Blend each bone in polar coordinates, never interpolating a wrist
  // straight through its elbow or an elbow through its shoulder.
  function restore(h,end,t){
    const k=t*t*(3-2*t);
    const a=h.angle+k*wrap(atan2(end[1]-h.ay,end[0]-h.ax)-h.angle);
    const upper=h.upper+(h.releaseUpper-h.upper)*(1-k);
    const ex=h.ax+upper*cos(a),ey=h.ay+upper*sin(a);
    const [x,y,u,v]=h.released;
    const start=atan2(v-y,u-x);
    const swing=wrap(atan2(end[3]-end[1],end[2]-end[0])-start);
    const b=start+k*swing;
    const q=(1-k)*hypot(v-y,u-x)+k*hypot(end[3]-end[1],end[2]-end[0]);
    h.pose=[ex,ey,...reachable(h,ex+q*cos(b),ey+q*sin(b)),h.released[4],end[5]];
    // Unwind the wrist relative to the returning forearm. Independent
    // shortest arcs can send palm and sleeve in opposite directions.
    h.turn=h.releaseTurn+k*(swing-wrap(h.releaseTurn+swing));
  }

  // Roll of the hand about the 3D forearm, from the knuckle line (index to
  // little finger). Wrist flexion leaves that line across the forearm, so it
  // is steadier than the palm normal. Zero roll shows the knuckles towards
  // the camera; a quarter turn lays them across the sleeve. Returns the roll
  // and a confidence: it fades when the knuckle line runs along the forearm
  // or the forearm points into the lens, where roll has no direction.
  function forearmRoll(q,fx,fy,facing){
    const w=[q[5][0]-q[17][0],q[5][1]-q[17][1],q[5][2]-q[17][2]];
    const span=Math.hypot(fx,fy),proj=Math.sqrt(Math.max(0,1-facing*facing));
    if(!(span>1e-6))return {angle:0,weight:0};
    const a=[fx/span*proj,fy/span*proj,-facing];
    const dot=(u,v)=>u[0]*v[0]+u[1]*v[1]+u[2]*v[2];
    const along=dot(w,a),perp=w.map((x,i)=>x-along*a[i]);
    // Towards the camera (-z), then a quarter turn about the forearm.
    const e1=[a[2]*a[0],a[2]*a[1],a[2]*a[2]-1],k=Math.hypot(...e1);
    if(!(k>1e-6))return {angle:0,weight:0};
    const u=e1.map(x=>x/k),v=[a[1]*u[2]-a[2]*u[1],a[2]*u[0]-a[0]*u[2],a[0]*u[1]-a[1]*u[0]];
    const size=Math.hypot(...w)||1,lens=clamp((k-.12)/.4,0,1);
    const weight=Math.min(1,Math.hypot(...perp)/size/.6)*lens*lens*(3-2*lens);
    return {angle:atan2(dot(perp,v),dot(perp,u)),weight};
  }

  // Hand detections reach the stage at the camera's pace at best (30 Hz,
  // with dropped frames and 20-55 ms of varying detection time), while the
  // stage draws at 60 Hz. Drawn as they arrive, the fingers move in steps.
  // Play the measured shapes back on the camera clock instead, a little
  // behind the newest one, interpolating between neighbouring samples.
  // Each sample is a palm orientation, each joint's rotation from its
  // parent bone, and the bone lengths: interpolation keeps bone lengths,
  // and a fast fist turns the knuckles the right way round. A held hand is
  // steadied (STEADY below); a moving one is shown almost as measured, so a
  // quick fist still closes completely.
  // delay: ms behind the newest sample's capture time plus its detection
  // time. Raising it trades latency for fewer stalls on dropped frames.
  const PLAY={delay:33,lag:.15,adjust:50,soft:8};
  const PARENT=[-1,0,1,2,3,0,5,6,7,0,9,10,11,0,13,14,15,0,17,18,19];
  const UP=[0,1,0];
  function qrot([x,y,z,w],v){
    const tx=2*(y*v[2]-z*v[1]),ty=2*(z*v[0]-x*v[2]),tz=2*(x*v[1]-y*v[0]);
    return [v[0]+w*tx+y*tz-z*ty,v[1]+w*ty+z*tx-x*tz,v[2]+w*tz+x*ty-y*tx];
  }
  const qdot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2]+a[3]*b[3];
  // Along the shorter arc.
  function slerp(a,b,u){
    let d=qdot(a,b),s=1;
    if(d<0){d=-d;s=-1}
    let p=1-u,r=u;
    if(d<.9999){
      const o=Math.acos(d),k=1/Math.sin(o);
      p=Math.sin(p*o)*k;r=Math.sin(r*o)*k;
    }
    const q=[p*a[0]+s*r*b[0],p*a[1]+s*r*b[1],p*a[2]+s*r*b[2],p*a[3]+s*r*b[3]];
    const k=1/Math.hypot(...q);
    return q.map(x=>x*k);
  }
  // Rotation matrix with columns x, y, z to a quaternion.
  function frameQuat(x,y,z){
    const t=x[0]+y[1]+z[2];
    let q;
    if(t>0){const k=.5/Math.sqrt(t+1);q=[(y[2]-z[1])*k,(z[0]-x[2])*k,(x[1]-y[0])*k,.25/k]}
    else if(x[0]>y[1]&&x[0]>z[2]){const k=2*Math.sqrt(1+x[0]-y[1]-z[2]);q=[.25*k,(y[0]+x[1])/k,(z[0]+x[2])/k,(y[2]-z[1])/k]}
    else if(y[1]>z[2]){const k=2*Math.sqrt(1+y[1]-x[0]-z[2]);q=[(y[0]+x[1])/k,.25*k,(z[1]+y[2])/k,(z[0]-x[2])/k]}
    else{const k=2*Math.sqrt(1+z[2]-x[0]-y[1]);q=[(z[0]+x[2])/k,(z[1]+y[2])/k,.25*k,(x[1]-y[0])/k]}
    const k=1/Math.hypot(...q);
    return q.map(v=>v*k);
  }
  function encode(q){
    const v=(i,j)=>[q[i][0]-q[j][0],q[i][1]-q[j][1],q[i][2]-q[j][2]];
    const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
    const unit=a=>{const m=Math.hypot(...a);return m>1e-9?a.map(x=>x/m):null};
    const y=unit(v(9,0)),z=y&&unit(cross(v(5,17),y));
    if(!z)return null;
    const x=cross(y,z),dirs=[UP],len=[0],rel=[[0,0,0,1]];
    for(let c=1;c<21;c++){
      const b=v(c,PARENT[c]),m=Math.hypot(...b);
      if(!(m>1e-9))return null;
      const d=[(x[0]*b[0]+x[1]*b[1]+x[2]*b[2])/m,(y[0]*b[0]+y[1]*b[1]+y[2]*b[2])/m,
               (z[0]*b[0]+z[1]*b[1]+z[2]*b[2])/m];
      const p=dirs[PARENT[c]],w=1+p[0]*d[0]+p[1]*d[1]+p[2]*d[2];
      if(w<1e-6)return null;
      const r=[p[1]*d[2]-p[2]*d[1],p[2]*d[0]-p[0]*d[2],p[0]*d[1]-p[1]*d[0],w];
      const k=1/Math.hypot(...r);
      dirs.push(d);len.push(m);rel.push(r.map(e=>e*k));
    }
    return {origin:q[0],palm:frameQuat(x,y,z),len,rel};
  }
  function decode({origin,palm,len,rel}){
    const out=[origin],dirs=[UP];
    for(let c=1;c<21;c++){
      const d=qrot(rel[c],dirs[PARENT[c]]),k=1/Math.hypot(...d);
      dirs.push([d[0]*k,d[1]*k,d[2]*k]);
      const w=qrot(palm,dirs[c]),p=out[PARENT[c]],m=len[c];
      out.push([p[0]+m*w[0],p[1]+m*w[1],p[2]+m*w[2]]);
    }
    return out;
  }
  function blend(a,b,u){
    return {origin:a.origin.map((x,i)=>x+u*(b.origin[i]-x)),palm:slerp(a.palm,b.palm,u),
            len:a.len.map((x,i)=>x+u*(b.len[i]-x)),rel:a.rel.map((q,i)=>slerp(q,b.rel[i],u))};
  }
  // Two successive measurements of one hand. A larger turn is a correction
  // (a reversed palm, another hand): show it at once, as measured.
  function close(a,b){
    if(qdot(a.palm,b.palm)**2<.41)return false; // 100 degrees
    for(let c=1;c<21;c++)if(qdot(a.rel[c],b.rel[c])**2<.25)return false; // 120
    return true;
  }
  // Rotation vector (axis times angle) from a to b, in a's frame.
  function spin(a,b){
    const x=a[3]*b[0]-a[0]*b[3]-a[1]*b[2]+a[2]*b[1],y=a[3]*b[1]+a[0]*b[2]-a[1]*b[3]-a[2]*b[0];
    const z=a[3]*b[2]-a[0]*b[1]+a[1]*b[0]-a[2]*b[3],w=qdot(a,b),m=Math.hypot(x,y,z);
    if(!(m>1e-12))return [0,0,0];
    const k=2*atan2(m,Math.abs(w))/m*(w<0?-1:1);
    return [x*k,y*k,z*k];
  }
  // A held hand's measured shapes differ by a few degrees of detection
  // noise (2-6 degrees per joint at 1-5 Hz), which the glove shows as a
  // shimmer of its palm and fingers. A One Euro filter on the camera clock
  // steadies the palm orientation and each joint rotation: it follows at min
  // Hz when still and opens by beta Hz per rad/s of angular speed above a
  // noise floor. Two speeds, from the signed angular velocity low-passed at
  // hz: the fast one sees the onset of a fist or a flick; the slow one
  // averages noise turning back and forth to zero but keeps a slow, steady
  // turn. Floors are [palm, joint] in rad/s.
  const STEADY={min:1,fast:{hz:5,beta:30,floor:[1,1.5]},slow:{hz:1,beta:20,floor:[.25,.4]}};
  const alpha=(hz,dt)=>1/(1+1/(2*PI*hz*dt));
  function steady(S,code,dt){
    const raw=[code.palm,...code.rel.slice(1)];
    if(!S.out){S.raw=raw;S.out=raw;S.fast=raw.map(()=>[0,0,0]);S.slow=raw.map(()=>[0,0,0]);return code}
    const out=raw.map((q,i)=>{
      const v=spin(S.raw[i],q);
      let hz=STEADY.min;
      for(const key of ['fast','slow']){
        const F=STEADY[key],w=S[key][i],k=alpha(F.hz,dt);
        for(let d=0;d<3;d++)w[d]+=k*(v[d]/dt-w[d]);
        hz+=F.beta*Math.max(0,hypot(...w)-F.floor[i?1:0]);
      }
      return slerp(S.out[i],q,alpha(hz,dt));
    });
    S.raw=raw;S.out=out;
    return {origin:code.origin,palm:out[0],len:code.len,rel:[code.rel[0],...out.slice(1)]};
  }
  function create({canvas,model,hit,liveHit}){
    // The painted cuff matches the glove's own rest roll on its rest forearm.
    const restRoll=(model.gloveRig||[]).map((rig,s)=>{
      const [,,E,,W]=model.anchors[s];
      return forearmRoll(rig.joints,W[0]-E[0],W[1]-E[1],0).angle;
    });
    const slots=[null,null];
    let n=-1,crop,root,latest=-1;
    const reset=()=>{slots.fill(null);latest=-1};
    const holding=h=>!!h&&!h.released&&!h.fixed&&!h.camera;
    // The measured 3D palm is authoritative in live mode. A user dragging
    // a captured hand and the fade back to rest can still rotate it.
    function joints(s){
      const h=slots[s];
      if(!h?.live)return null;
      if(h.camera&&!h.released)return h.play?.out??h.live.joints;
      const a=h.palm+h.turn-h.live.direction,c=cos(a),b=sin(a);
      return h.live.joints.map(([x,y,z])=>[c*x-b*y,b*x+c*y,z]);
    }
    // Keep the shapes of one camera hand, steadied. Start again from a
    // single shape (drawn as measured) on another track, a pressed pose,
    // a gap or a correction.
    function sample(h,goal,now){
      const t=Number.isFinite(goal.t)?goal.t:now,raw=encode(goal.joints);
      const next={t,code:raw,raw,joints:goal.joints,id:goal.trackId,pressed:!!goal.pressed};
      const P=h.play,last=P?.list.at(-1);
      if(!last?.code||!raw||last.id!==next.id||last.pressed!==next.pressed||
         !(t>last.t)||t-last.t>150||!close(last.raw,raw)){
        h.play={list:[next],v:t-PLAY.delay,lat:now-t,now,out:goal.joints,steady:{}};
        if(raw)steady(h.play.steady,raw);
        return;
      }
      // The detection time varies from frame to frame: follow its mean.
      P.lat+=PLAY.lag*(now-t-P.lat);
      next.code=steady(P.steady,raw,(t-last.t)/1000);
      next.joints=decode(next.code);
      P.list.push(next);
    }
    // Advance playback to render time now at the camera's pace, easing
    // towards a fixed delay behind capture. Never pass the newest sample:
    // wait there for the next one, slowing down as it gets close.
    function play(h,now){
      const P=h.play;
      if(!P)return;
      const list=P.list,last=list.at(-1),dt=Math.max(0,now-P.now);
      P.now=now;
      const target=now-P.lat-PLAY.delay,room=Math.max(0,last.t-P.v);
      const step=dt*clamp(1+(target-P.v)/PLAY.adjust,.5,2);
      P.v+=Math.min(step,room*(1-Math.exp(-dt/PLAY.soft)));
      if(last.t-P.v<.5)P.v=last.t;
      while(list.length>2&&list[1].t<=P.v)list.shift();
      // The shape at v, exactly as kept at a sample.
      let j=0;
      while(j<list.length&&list[j].t<P.v)j++;
      const a=list[Math.max(0,j-1)],b=list[Math.min(j,list.length-1)];
      P.out=a===b||b.t===P.v?b.joints:decode(blend(a.code,b.code,(P.v-a.t)/(b.t-a.t)));
    }
    // The same kind of filter steadies the wrist target of a held hand
    // (drawing units, per second): its measured position wanders by a few
    // units. Start again on another track, a touching, pressed or inferred
    // hand, or a gap.
    const WRIST={min:1,hz:5,beta:.1,floor:50};
    function aim(h,x,y,t,keep){
      const a=h.aim;
      if(!keep||!a||!(t>a.t)||t-a.t>150)return h.aim={x,y,t,rx:x,ry:y,u:0,v:0};
      const dt=(t-a.t)/1000,kd=alpha(WRIST.hz,dt);
      a.u+=kd*((x-a.rx)/dt-a.u);a.v+=kd*((y-a.ry)/dt-a.v);
      const k=alpha(WRIST.min+WRIST.beta*Math.max(0,hypot(a.u,a.v)-WRIST.floor),dt);
      a.x+=k*(x-a.x);a.y+=k*(y-a.y);a.rx=x;a.ry=y;a.t=t;
      return a;
    }
    function front(){
      if(latest<0)return -1;
      return holding(slots[latest])||!holding(slots[1-latest])?latest:1-latest;
    }
    function frame(index,view,matrix,now=performance.now()){
      if(index!==n)reset();
      n=index;crop=view;root=matrix;
      const arms=model.arms[n];
      if(latest<0)return arms;
      return arms.map((pose,s)=>{
        const h=slots[s];
        if(!h)return pose;
        if(h.camera&&!h.released){
          if(now-h.seen>holdFor(h,s))release(h,now);
          else{follow(h,s,now);play(h,now)}
        }
        if(h.released){
          const t=clamp((now-h.time)/300,0,1);
          if(t===1){
            slots[s]=null;
            latest=slots[1-s]?1-s:-1;
            return pose;
          }
          if(t>0)restore(h,pose,t);
        }
        return h.pose;
      });
    }
    // Pressed or clasped hands hide each other and the tracker often
    // drops one or both. A hand last seen in palm contact keeps its place
    // for a while unless the other, still visible hand moves away from it.
    function holdFor(h,s){
      if(!(h.live?.palmContact?.weight>.3))return 170;
      const o=slots[1-s];
      if(o?.camera&&!o.released&&o.seen>h.seen&&h.pairGap!=null&&
         hypot(o.pose[2]-h.pose[2],o.pose[3]-h.pose[3])>h.pairGap+80)return 170;
      return 1200;
    }
    function point(e){
      const r=canvas.getBoundingClientRect();
      const x=crop[0]+(e.clientX-r.left)*crop[2]/r.width-root[6];
      const y=crop[1]+(e.clientY-r.top)*crop[3]/r.height-root[7];
      const det=root[0]*root[4]-root[1]*root[3];
      const pad=(e.pointerType==='touch'?11:4)*crop[2]/(r.width*Math.sqrt(Math.abs(det)));
      return [(root[4]*x-root[3]*y)/det,(root[0]*y-root[1]*x)/det,Math.min(42,pad)];
    }
    function pick([x,y,pad]){
      const arms=model.arms[n];
      const top=latest<0?Number(arms[0][5]>=arms[1][5]):front();
      // Prefer visible ink over the other glove's enlarged touch target.
      for(const extra of [0,pad])for(const s of [top,1-top]){
        const h=slots[s];
        if(holding(h)||h?.camera&&h.live.behindHead)continue;
        const [,,wx,wy,k]=h?h.pose:arms[s];
        const dx=x-wx,dy=y-wy,a=h?h.turn:0,c=cos(a),b=sin(a);
        if(h?.live?liveHit(s,dx,dy,extra):hit(s,n,(c*dx+b*dy)/k,(c*dy-b*dx)/k,extra/k))return s;
        if(extra&&hypot(dx,dy)<20*k+extra)return s;
      }
      return -1;
    }
    function joint(s,base,turn){
      const [ax,ay]=model.anchors[s][0],[ex,ey,wx,wy]=base;
      const initial=atan2(ey-ay,ex-ax),upper=hypot(ex-ax,ey-ay),q=hypot(wx-ex,wy-ey);
      // Same working limits as the retargeted sleeves. Preserve the rare
      // source frame already outside a limit, including a mid-return grab.
      const short=Math.min(96,q),long=Math.max(365,q);
      const reach=Math.max(hypot(wx-ax,wy-ay),Math.min(593,upper+long-4));
      const forearm=atan2(wy-ey,wx-ex),palm=model.palmAngles?.[n][s]??forearm;
      const bend=wrap(palm+turn-forearm);
      return {ax,ay,initial,angle:initial,upper,short,long,q,reach,
        base,pose:base,turn,startTurn:turn,bend,palm};
    }
    // Pose elbows arrive every other camera frame. The fixed elbow spring
    // that hides those steps trails a moving arm by about 80 ms, more while
    // the speed limits bind. Estimate each target's velocity per sample.
    // While the elbow moves, use a faster spring and speed limits no lower
    // than the measured motion. Below the speed thresholds nothing changes:
    // a still arm keeps its old smoothing. The wrist keeps its spring:
    // a faster one, or extrapolating it, made a moving glove shake.
    const smooth=x=>{x=clamp(x,0,1);return x*x*(3-2*x)};
    function motion(h,key,x,y,t,keep,cutoff){
      const m=h[key];
      const rest={x,y,t,u:0,v:0,su:0,sv:0};
      if(!keep||!m||!(t>m.t)||t-m.t>150)return h[key]=rest;
      const dt=(t-m.t)/1000,vx=(x-m.x)/dt,vy=(y-m.y)/dt;
      // A remapped or corrected target jumps: not a velocity.
      if(hypot(vx,vy)>9000)return h[key]=rest;
      // Follow a slowing hand quickly, an accelerating one smoothly. The
      // slower estimate decides whether the hand moves at all: on recorded
      // clips a still hand passes 150 units/s in 20% of frames at 3 Hz, 2% at 1.5 Hz.
      const ease=(a,b,hz)=>{
        const k=1-Math.exp(-2*PI*(vx*vx+vy*vy<a*a+b*b?12:hz)*dt);
        return [a+k*(vx-a),b+k*(vy-b)];
      };
      const [u,v]=ease(m.u,m.v,cutoff),[su,sv]=ease(m.su,m.sv,1.5);
      return h[key]={x,y,t,u,v,su,sv};
    }
    const moving=(m,lo,range)=>m?smooth((hypot(m.su,m.sv)-lo)/range):0;
    // Contact, chest, pressed palms and inferred hands keep the old springs.
    const free=g=>!!g&&!g.inferred&&!g.pressed&&!g.behindHead&&!g.contact&&!g.chest&&!(g.palmContact?.weight>0);
    // A hand at the chest is steadied too; one touching keeps its target.
    const steadied=g=>!!g&&free({...g,chest:false});
    function down(e){
      if(n<0||e.button>0)return false;
      const p=point(e),s=pick(p);
      if(s<0)return false;
      const old=slots[s],base=old?old.pose:model.arms[n][s],turn=old?old.turn:0;
      latest=s;
      slots[s]={...joint(s,base,turn),live:old?.live,id:e.pointerId,
        px:p[0],py:p[1],gx:p[0]-base[2],gy:p[1]-base[3]};
      return true;
    }
    // Targets are in the same drawing coordinates as the pointer solver.
    // Do not take a hand from a mouse/touch drag, a pin, or its return.
    function track(goals,now=performance.now()){
      if(!goals){
        for(let s=0;s<2;s++)if(slots[s]?.camera)slots[s]=null;
        if(!slots[latest])latest=slots.findIndex(Boolean);
        return;
      }
      if(n<0)return;
      const frontBefore=latest;
      // On a corrected identity an old arm must not linger as a second
      // copy of the same hand through the normal 170 + 300 ms release.
      for(let s=0;s<2;s++){
        const other=slots[1-s];
        if(goals[s]?.trackId!=null&&other?.camera&&other.live.trackId===goals[s].trackId){
          slots[1-s]=null;latest=s;
        }
      }
      for(let s=0;s<2;s++){
        const goal=goals[s],old=slots[s];
        if(!goal||(old&&!old.camera))continue;
        if(!old||old.released){
          const base=model.arms[n][s];
          const h=joint(s,base,0);
          h.reach=cameraReach;
          h.camera=true;h.last=now;h.turn=wrap(goal.direction-h.palm);
          if(old){
            h.pose=old.pose;h.angle=atan2(h.pose[1]-h.ay,h.pose[0]-h.ax);
          }
          slots[s]=h;
        }
        const h=slots[s];
        h.pair=null;
        const keep=h.goal?.trackId===goal.trackId&&free(h.goal)&&free(goal);
        const same=h.goal?.trackId===goal.trackId&&steadied(h.goal)&&steadied(goal);
        h.goal=goal;h.live=goal;h.seen=now;
        sample(h,goal,now);
        aim(h,goal.x,goal.y,Number.isFinite(goal.t)?goal.t:now,same);
        h.keep=keep;
        motion(h,'wm',...reachable(h,goal.x,goal.y),Number.isFinite(goal.t)?goal.t:now,keep,3);
        if(!holding(slots[1-s])&&(!goals[1-s]||goal.size>=goals[1-s].size))latest=s;
      }
      if(goals[0]&&goals[1]&&slots.every(h=>h?.camera&&!h.released)){
        const gap=hypot(slots[0].pose[2]-slots[1].pose[2],slots[0].pose[3]-slots[1].pose[3]);
        slots[0].pairGap=slots[1].pairGap=gap;
      }
      if(goals[0]?.elbow&&goals[1]?.elbow&&slots.every(h=>h?.camera&&!h.released)){
        joinElbows();
        // Do not reverse the sleeve overlay on tiny palm-size fluctuations.
        if(frontBefore>=0&&goals[frontBefore].size*1.16>=goals[1-frontBefore].size)latest=frontBefore;
      }
      // The elbow target changes with each Pose sample: measure it then.
      for(let s=0;s<2;s++){
        const h=slots[s],g=goals[s],seen=g?.forearm?.observation?.t;
        if(!g||!h?.camera||h.released||h.goal!==g)continue;
        if(!Number.isFinite(seen)){h.pm=null;continue}
        if(h.keep&&h.pm?.seen===seen)continue;
        const [x,y]=elbowPole(h,s,...reachable(h,g.x,g.y),g.forearm,0);
        motion(h,'pm',x,y,seen,h.keep,2).seen=seen;
      }
    }
    // Nominal drawn lengths at full lateral extension. At the outer edge
    // of the stage allow limited extra reach, shared between both segments.
    const upperLength=288,lowerLength=346;
    const upperMin=85,upperMax=350,lowerMin=68,lowerMax=425;
    // Keep a small bend at maximum reach to avoid a straight-arm singularity.
    const normalReach=upperLength+lowerLength-2,cameraReach=upperMax+lowerMax-2;

    function limits(d){
      const extension=clamp((d-normalReach)/(cameraReach-normalReach),0,1);
      const hi=upperLength+extension*(upperMax-upperLength);
      const max=lowerLength+extension*(lowerMax-lowerLength);
      return [hi,max];
    }

    // arm_parts._elbow paints a round 56-unit cap on each sleeve. Let
    // their antialiased edges overlap slightly, not their entire centres.
    const elbowContact=2*(56-3);
    function joinElbows(){
      const [r,l]=slots,span=hypot(r.ax-l.ax,r.ay-l.ay);
      const cx=(r.ax+l.ax)/2,cy=(r.ay+l.ay)/2;
      const targets=slots.map(h=>{
        const {x,y,elbow}=h.goal,[wx,wy]=reachable(h,x,y);
        const [hi,max]=limits(hypot(wx-h.ax,wy-h.ay));
        return {h,wx,wy,hi,max,x:cx+span*elbow.x,y:cy+span*elbow.y};
      });
      const gapX=targets[0].x-targets[1].x,gapY=targets[0].y-targets[1].y;
      const chord=Math.sqrt(Math.max(0,elbowContact**2-gapY**2));
      if(Math.abs(gapX)<chord){
        // A clearly crossed pose can continue through contact. Fade the
        // separation smoothly when the elbow order reverses.
        const k=clamp(1+gapX/chord,0,1);
        const shift=(chord-gapX)*.5*k*k*(3-2*k);
        targets[0].x+=shift;targets[1].x-=shift;
      }
      // Translate the pair together to fit the two reachable regions.
      // Keep both wrist targets fixed. If the regions don't intersect,
      // leave each elbow at its own nearest physically permitted point.
      let dx=0,dy=0;
      for(let i=0;i<10;i++){
        let sx=0,sy=0;
        for(const {h,wx,wy,x,y,hi,max} of targets){
          const [u,v]=cameraArm(h,wx,wy,x+dx,y+dy,hi,max);
          h.pair={x:u,y:v,blend:h.goal.elbow.blend};
          sx+=u-x;sy+=v-y;
        }
        if(hypot(sx/2-dx,sy/2-dy)<.01)break;
        dx=sx/2;dy=sy/2;
      }
    }

    function elbowPole(h,s,x,y,arm,dt=0){
      const weight=arm?.weight||0;
      const dx=x-h.ax,dy=y-h.ay,drop=Math.max(0,dy);
      const [hi,max]=limits(hypot(dx,dy));
      // When pose evidence is absent, hang the elbow below the shoulder
      // with a slight outward bend. Palm roll never steers the sleeve.
      let tx=h.ax+dx*.46+(s?-1:1)*(upperLength*.38+drop*.22);
      let ty=h.ay+dy*.46+upperLength*.79-drop*.31;
      if(weight){
        let px=x+arm.dx,py=y+arm.dy;
        const fore=hypot(arm.dx,arm.dy);
        if(Number.isFinite(arm.lower)&&fore>.001){
          const scale=clamp(arm.lower*lowerLength,lowerMin,lowerLength)/fore;
          px=x+scale*arm.dx;py=y+scale*arm.dy;
        }
        const a=px-h.ax,b=py-h.ay,span=hypot(a,b);
        if(Number.isFinite(arm.upper)&&span>.001){
          const scale=clamp(arm.upper*upperLength,upperMin,upperLength)/span;
          const bias=Number.isFinite(arm.lower) ? .5 : 1;
          px+=bias*(scale-1)*a;
          py+=bias*(scale-1)*b;
        }
        if(arm.upperAxis){
          // Solve on the observed shoulder ray. Face gain and contact
          // corrections can move the wrist independently of the shoulder.
          // Combine both projected lengths along the ray, then intersect
          // it with the forearm's reachable annulus around the fixed wrist.
          const {x:u,y:v,confidence}=arm.upperAxis;
          const along=dx*u+dy*v,perp=dx*v-dy*u;
          const measured=Number.isFinite(arm.upper)?arm.upper*upperLength:span;
          const estimate=(2*measured+a*u+b*v)/3;
          // The elbow where the shoulder ray meets the observed forearm line
          // through the wrist keeps both directions. Move halfway towards it
          // where the two lines cross clearly at believable arm lengths.
          // The forearm direction is noisy frame to frame: smooth the shift.
          let shift=0;
          const fl=hypot(arm.dx,arm.dy);
          if(fl>.001){
            const fx=arm.dx/fl,fy=arm.dy/fl,det=fx*v-u*fy;
            const rt=(fx*dy-dx*fy)/det,tt=(u*dy-v*dx)/det;
            const fits=rt>upperMin&&rt<upperLength*1.15&&tt>lowerMin&&tt<lowerLength*1.15;
            if(fits)shift=.5*clamp((Math.abs(det)-.15)/.25,0,1)*(rt-estimate);
          }
          h.triangulated??=shift;
          h.triangulated+=(1-Math.exp(-dt/.4))*(shift-h.triangulated);
          const est=estimate+h.triangulated;
          const far=Math.sqrt(Math.max(0,max*max-perp*perp));
          let r=clamp(est,along-far,along+far);
          if(Math.abs(perp)<lowerMin){
            const near=Math.sqrt(lowerMin*lowerMin-perp*perp);
            if(Math.abs(r-along)<near)r=along+(r>=along?near:-near);
          }
          r=clamp(r,upperMin,hi);
          px+=confidence*(h.ax+u*r-px);
          py+=confidence*(h.ay+v*r-py);
        }
        tx+=weight*(px-tx);ty+=weight*(py-ty);
      }
      if(h.pair){
        tx+=h.pair.blend*(h.pair.x-tx);
        ty+=h.pair.blend*(h.pair.y-ty);
      }
      // Where the two arm segments cannot meet the target, two elbows on
      // either side of the shoulder-wrist line are about equally near.
      // Prefer the observed forearm's up/down sense, else the current side.
      let prefer=null;
      const fore=weight?hypot(arm.dx,arm.dy):0;
      if(fore>.001&&Math.abs(arm.dy)>.4*fore)prefer={dy:Math.sign(arm.dy)};
      const [px,py]=cameraArm(h,x,y,tx,ty,hi,max,prefer??{});
      return [px,py,hi,max];
    }

    // The projected segments can shorten independently. Find the nearest
    // feasible elbow to the small step from the current pose. A closest point
    // lies on one bounding circle or an intersection of two of them.
    function cameraArm(h,x,y,ex,ey,hi,max,prefer){
      const ax=h.ax,ay=h.ay,dx=x-ax,dy=y-ay,d=hypot(dx,dy);
      const lo=upperMin,min=lowerMin;
      const u=hypot(ex-ax,ey-ay),f=hypot(ex-x,ey-y);
      if(u>=lo&&u<=hi&&f>=min&&f<=max)return [ex,ey];
      if(u<lo||u>hi){
        const a=u>.001?atan2(ey-ay,ex-ax):h.angle,r=clamp(u,lo,hi);
        const p=ax+r*cos(a),q=ay+r*sin(a),len=hypot(p-x,q-y);
        if(len>=min&&len<=max)return [p,q];
      }
      if(f<min||f>max){
        const a=f>.001?atan2(ey-y,ex-x):atan2(h.pose[1]-h.pose[3],h.pose[0]-h.pose[2]);
        const r=clamp(f,min,max);
        const p=x+r*cos(a),q=y+r*sin(a),len=hypot(p-ax,q-ay);
        if(len>=lo&&len<=hi)return [p,q];
      }
      let best=Infinity,result;
      const found=[];
      for(const r of [lo,hi])for(const l of [min,max]){
        if(r+l<d||Math.abs(r-l)>d)continue;
        const along=(r*r+d*d-l*l)/(2*d);
        const height=Math.sqrt(Math.max(0,r*r-along*along));
        for(const side of [height,-height]){
          const p=ax+(along*dx-side*dy)/d,q=ay+(along*dy+side*dx)/d;
          const cost=(p-ex)**2+(q-ey)**2;
          found.push({p,q,cost,side:Math.sign(side)});
          if(cost<best){best=cost;result=[p,q]}
        }
      }
      if(prefer&&found.length>1&&d>.001){
        // Two elbows, one on either side of the shoulder-wrist line. When the
        // target asks for a forearm shorter than the cuff allows, or the two
        // are about equally near, keep the observed up/down sense of the
        // forearm, else the current side, so noise cannot flip the arm.
        const pick=k=>found.filter(c=>c.side===k).sort((a,b)=>a.cost-b.cost)[0];
        const a=pick(1),b=pick(-1);
        if(a&&b&&(f<min||Math.max(a.cost,b.cost)<2.5*Math.min(a.cost,b.cost)+400)){
          const current=Math.sign((h.pose[1]-ay)*dx-(h.pose[0]-ax)*dy);
          const score=c=>2*(prefer.dy?+(prefer.dy*(c.q-y)>0):0)+(c.side===current?1:0);
          const c=score(a)!==score(b)?(score(a)>score(b)?a:b):a.cost<=b.cost?a:b;
          result=[c.p,c.q];
        }
      }
      return result;
    }

    // In shoulder-to-wrist coordinates a change of elbow side crosses the
    // X axis. Find a crossing outside both joints with both sleeves in reach.
    // Three intervals are possible: behind the shoulder, between, or beyond.
    function crossing(h,x,y,ex,ey,tx,ty,hi,max){
      const ux=x-h.ax,uy=y-h.ay,d=hypot(ux,uy);
      if(d<.001)return [tx,ty];
      const a=ux/d,b=uy/d;
      const py=(ey-h.ay)*a-(ex-h.ax)*b,qy=(ty-h.ay)*a-(tx-h.ax)*b;
      if(py*qy>=0)return [tx,ty];
      const px=(ex-h.ax)*a+(ey-h.ay)*b,qx=(tx-h.ax)*a+(ty-h.ay)*b;
      const mid=px+(qx-px)*py/(py-qy);
      if(Math.abs(mid)>=upperMin&&Math.abs(mid-d)>=lowerMin)return [tx,ty];
      let waypoint,best=Infinity;
      for(const [lo,up] of [
        [Math.max(-hi,d-max),-upperMin],
        [Math.max(upperMin,d-max),Math.min(hi,d-lowerMin)],
        [d+lowerMin,Math.min(hi,d+max)]
      ]){
        if(lo>up)continue;
        const margin=Math.min(4,(up-lo)/2);
        const at=clamp(mid,lo+margin,up-margin);
        const cost=hypot(at-px,py)+hypot(at-qx,qy);
        if(cost<best){best=cost;waypoint=at}
      }
      // Aim just past the line so a damped approach actually changes sides.
      const over=4*Math.sign(qy);
      return [h.ax+a*waypoint-b*over,h.ay+b*waypoint+a*over];
    }

    // A straight spring aimed through a minimum-radius circle loses its
    // tangential component and can get stuck on the wrong side. Deflect
    // the step along the nearest tangent until the goal comes into view.
    function steer(h,s,x,y,ex,ey,tx,ty,hi,max,reach=61){
      [tx,ty]=crossing(h,x,y,ex,ey,tx,ty,hi,max);
      const dx=tx-ex,dy=ty-ey,d=hypot(dx,dy);
      if(d<.001)return [tx,ty];
      const heading=atan2(dy,dx);
      let left=0,right=0;
      for(const [cx,cy,r] of [[h.ax,h.ay,upperMin],[x,y,lowerMin]]){
        const a=cx-ex,b=cy-ey,q=hypot(a,b);
        if(q<.001||q*q-r*r>d*d)continue;
        const offset=wrap(atan2(b,a)-heading);
        const arc=Math.asin(Math.min(1,r/q));
        if(Math.abs(offset)>=arc)continue;
        left=Math.min(left,offset-arc);
        right=Math.max(right,offset+arc);
      }
      const turn=Math.abs(left+right)<.015?(s?left:right):left+right>0?left:right;
      const step=Math.min(d,reach);
      return [ex+step*cos(heading+turn),ey+step*sin(heading+turn)];
    }

    // Exact critically damped spring step for a fixed target over dt.
    function approach(p,v,target,rate,dt){
      const offset=p-target,delta=(v+rate*offset)*dt,k=Math.exp(-rate*dt);
      return [target+(offset+delta)*k,(v-rate*delta)*k];
    }

    function follow(h,s,now){
      const dt=clamp((now-h.last)/1000,0,.08);
      if(!dt)return;
      h.last=now;
      const g=h.goal,arm=g.forearm;
      const [wx,wy]=reachable(h,h.aim?.x??g.x,h.aim?.y??g.y);
      let [ex,ey]=h.pose;
      let [x,y]=h.wrist??h.pose.slice(2,4);
      // Camera wrists are independent end effectors. A tray palm can turn
      // over or point at the camera without pulling its sleeve sideways.
      const v=h.velocity??=[0,0,0,0];
      const steps=Math.ceil(dt*120),step=dt/steps;
      const wm=h.wm,pm=h.pm;
      // A wrist still catching up (acquisition, a corrected target) keeps
      // the old spring: only a hand it already follows moves faster.
      const near=smooth((200-hypot(wx-x,wy-y))/100);
      const fast=moving(wm,150,300)*near,elbowFast=moving(pm,500,500)*near;
      const elbowRate=22+38*elbowFast;
      // Speeds may be bounded, but never below the observed motion.
      const elbowSpeed=Math.max(1220,1.25*elbowFast*hypot(pm?.u??0,pm?.v??0));
      const swingSpeed=Math.max(2400,1.25*hypot(fast*(wm?.u??0)-elbowFast*(pm?.u??0),
                                                  fast*(wm?.v??0)-elbowFast*(pm?.v??0)));
      let maxForearm;
      for(let i=0;i<steps;i++){
        [x,v[2]]=approach(x,v[2],wx,38,step);
        [y,v[3]]=approach(y,v[3],wy,38,step);
        const [px,py,hi,max]=elbowPole(h,s,x,y,arm,step);
        maxForearm=max;
        const [tx,ty]=steer(h,s,x,y,ex,ey,px,py,hi,max,61*elbowRate/22);
        const [a,vx]=approach(ex,v[0],tx,elbowRate,step);
        const [b,vy]=approach(ey,v[1],ty,elbowRate,step);
        const [u,w]=cameraArm(h,x,y,a,b,hi,max);
        // A small radial change near tangent circles can move their
        // intersection by a large angle. Bound tangential and radial
        // speeds separately, preserving the upper-arm projection.
        const before=hypot(ex-h.ax,ey-h.ay),after=hypot(u-h.ax,w-h.ay);
        const delta=elbowSpeed*step;
        const r=clamp(after,before-delta,before+delta);
        const start=atan2(ey-h.ay,ex-h.ax);
        const angle=start+clamp(wrap(atan2(w-h.ay,u-h.ax)-start),-delta/r,delta/r);
        const elbowX=h.ax+cos(angle)*r,elbowY=h.ay+sin(angle)*r;
        v[0]=vx+(elbowX-a)/step;
        v[1]=vy+(elbowY-b)/step;
        ex=elbowX;ey=elbowY;
      }
      h.wrist=[x,y];
      h.angle=atan2(ey-h.ay,ex-h.ax);
      // During acquisition the target may move through the elbow. Respect
      // the cuff radius and move around the elbow instead of flipping.
      const [a,b,p,q]=h.pose;
      const previous=hypot(p-a,q-b),start=atan2(q-b,p-a);
      const span=hypot(x-ex,y-ey);
      const r=clamp(clamp(span,lowerMin,maxForearm),previous-2000*dt,previous+2000*dt);
      const swing=wrap(atan2(y-ey,x-ex)-start),angleLimit=dt*Math.min(18,swingSpeed/r);
      const fore=start+clamp(swing,-angleLimit,angleLimit);
      [x,y]=reachable(h,ex+r*cos(fore),ey+r*sin(fore));
      h.pose=[ex,ey,x,y,h.base[4],h.base[5]];
      h.turn=wrap(g.direction-h.palm);
      const projected=clamp(hypot(x-ex,y-ey)/lowerLength,0,1);
      const facing=Math.sqrt(1-projected*projected);
      const aim=Number.isFinite(arm?.facing)?facing+.55*arm.weight*(arm.facing-facing):facing;
      h.facing=aim+((h.facing??aim)-aim)*Math.exp(-dt/.052);
      // Filter the roll as a vector. A depth sign error near an edge-on palm
      // flips the knuckle line by half a turn; the vector then passes
      // through zero instead of snapping the sleeve from one side to the other.
      if(g.joints&&restRoll[s]!==undefined){
        const {angle,weight}=forearmRoll(g.joints,x-ex,y-ey,h.facing);
        const turn=angle-restRoll[s],c=Math.cos(turn),n=Math.sin(turn);
        const r=h.roll??=[0,0],size=Math.hypot(r[0],r[1]);
        // A real roll passes through the angles in between. Discount a
        // reading opposite an established estimate unless it persists.
        const agree=size>.3?(c*r[0]+n*r[1])/size:1;
        const trust=.2+.8*clamp((agree+.5)/.7,0,1);
        const k=(1-Math.exp(-dt/.11))*weight*trust;
        r[0]+=k*(c-r[0]);
        r[1]+=k*(n-r[1]);
      }
    }
    function owner(e){return slots.find(h=>holding(h)&&h.id===e.pointerId)}
    function move(e){
      const h=owner(e);
      if(!h)return false;
      const [x,y]=point(e);
      // Integrate on a one-unit grid along the drag, independent of event rate.
      // Draw the fractional tail immediately, then resume at the last full step.
      if(h.sample)Object.assign(h,h.sample);
      const {px,py}=h,d=hypot(x-px,y-py);
      const step=Math.max(1,d/1920); // Bound work for jumps far outside the canvas.
      const count=Math.floor(d/step);
      for(let i=1;i<=count;i++){
        const k=i*step/d;
        advance(h,px+(x-px)*k,py+(y-py)*k);
      }
      h.sample={px:h.px,py:h.py,pose:h.pose,turn:h.turn,angle:h.angle};
      if(d>count*step+1e-7)advance(h,x,y);
      return true;
    }
    function advance(h,x,y){
      const [,,wx,wy]=h.base;
      // Retain the exact caught pose, easing the original projected bend
      // into a small flexion as the hand is pulled away.
      const travel=hypot(x-wx-h.gx,y-wy-h.gy);
      const t=Math.min(1,travel/230),k=t*t*(3-2*t);
      const bend=h.bend*(1-k)+.22*sin(h.bend)*k;

      // Turning about a fingertip moves the wrist, which changes the IK
      // direction again. Iterate from the last accepted pose, never feeding
      // speculative elbows back into the branch selection.
      const distance=hypot(x-h.px,y-h.py);
      const grip=hypot(h.gx,h.gy),d=hypot(x-h.ax,y-h.ay);
      // Limit both per-step rotation and net rotation away from the caught
      // pose. Long fingertip grips amplify even a small wrist rotation.
      let limit=distance/Math.max(42,.38*grip);
      const maxTurn=travel/Math.max(64,.4*grip);
      const origin=wrap(h.startTurn-h.turn);
      // Intersect the circle about the caught point with the shoulder's
      // workspace. The valid rotations of the grip form a single arc.
      const center=wrap(atan2(y-h.ay,x-h.ax)-atan2(h.gy,h.gx)+origin);
      const width=grip<1e-6||d+grip<=h.reach ? PI :
        Math.acos(clamp((d*d+grip*grip-h.reach*h.reach)/(2*d*grip),-1,1));
      function bound(step){
        if(maxTurn<PI)step=clamp(step,origin-maxTurn,origin+maxTurn);
        if(width<PI)step=clamp(step,center-width,center+width);
        return clamp(step,-limit,limit);
      }
      let step=bound(0),chosen;
      for(let j=0;j<8;j++){
        const turn=h.turn+step;
        const c=cos(turn-h.startTurn),b=sin(turn-h.startTurn);
        const u=c*h.gx-b*h.gy,v=b*h.gx+c*h.gy;
        const [angle,pose]=solve(h,x-u,y-v);
        // A long grip can lever a folded elbow through a large arc.
        if(step&&j<7&&Math.abs(wrap(angle-h.angle))*h.upper>6*distance){
          step*=.5;limit=Math.abs(step);
          continue;
        }
        chosen={angle,pose,turn};
        const dx=pose[2]-pose[0],dy=pose[3]-pose[1],q2=dx*dx+dy*dy;
        const error=wrap(atan2(dy,dx)+bend-h.palm-turn);
        // Scale by the ratio of elbow→wrist to projected elbow→grip.
        const next=bound(step+error*q2/(q2+Math.max(0,dx*u+dy*v)));
        if(Math.abs(next-step)<1e-4)break;
        step=next;
      }
      Object.assign(h,chosen,{px:x,py:y});
    }
    function release(h,now=performance.now()){
      h.fixed=false;
      h.releaseUpper=hypot(h.pose[0]-h.ax,h.pose[1]-h.ay);
      h.released=h.pose;h.releaseTurn=h.turn;h.time=now;
    }
    function unpin(){
      for(const h of slots)if(h&&h.fixed)release(h);
    }
    function up(e,pin=false){
      const h=owner(e);
      if(!h)return false;
      if(pin)h.fixed=true;
      else release(h);
      return true;
    }
    function gloveRoot(s){
      const h=slots[s];
      if(!h||!h.turn)return root;
      const [,,x,y]=h.pose,c=cos(h.turn),b=sin(h.turn);
      const a=root[0]*c+root[3]*b,d=root[1]*c+root[4]*b;
      const u=root[3]*c-root[0]*b,v=root[4]*c-root[1]*b;
      return [a,d,0,u,v,0,root[6]+(root[0]-a)*x+(root[3]-u)*y,
                          root[7]+(root[1]-d)*x+(root[4]-v)*y,1];
    }
    // Sideways roll of the sleeve pattern, -1..1 (sine of the forearm roll),
    // fading with the arm's return to its painted pose.
    function twist(s,now=performance.now()){
      const h=slots[s];
      if(!h?.roll)return 0;
      const fade=h.released?1-clamp((now-h.time)/300,0,1):1;
      return fade*clamp(h.roll[1],-1,1);
    }
    return {frame,gloveRoot,down,move,up,reset,unpin,track,joints,twist,facing:s=>slots[s]?.facing,turn:s=>slots[s]?.turn??0,
            cameraGoal:s=>slots[s]?.camera&&!slots[s].released?slots[s].goal:null,
            behindHead:s=>!!(slots[s]?.camera&&slots[s].live?.behindHead),
            hover:e=>n<0?-1:pick(point(e)),
            get fixed(){return slots.some(h=>h?.fixed)},get held(){return slots.some(holding)},get active(){return latest>=0},get front(){return front()}};
  }
  return {create};
})();
