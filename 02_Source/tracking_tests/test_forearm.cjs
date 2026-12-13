// node --test 02_Source/tracking_tests/test_forearm.cjs
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const Mapping=require('../hand_capture.js');
const Drag=require('node:vm').runInNewContext(
  fs.readFileSync(path.join(__dirname,'../hands_drag.js'),'utf8')+';HandDrag',{performance});
const packed=fs.readFileSync(path.join(__dirname,'../../01_Player/Handcap.html'),'utf8');
const model=JSON.parse(packed.split('<script id="model" type="application/json">')[1].split('</script>')[0]);
const bind=model.gloveRig.map(r=>r.joints);
const close=(x,y)=>assert.ok(Math.abs(x-y)<1e-5,`${x} differs from ${y}`);

// Pose 11..16 alternate anatomical left/right. Keep the hand and wrist
// fixed and move the elbow alone, independently of the palm direction.
function scene(side='Right',aspect=16/9,faceWidth=.2,gain=1){
  const slot=side==='Right'?0:1,m=Mapping.create(bind);
  const face=[];
  face[234]={x:.5-faceWidth/2,y:.4,z:0};
  face[454]={x:.5+faceWidth/2,y:.4,z:0};
  const world=bind[slot].map(([x,y,z])=>({x:-y/1000,y:x/1000,z:z/1000}));
  const x=slot ? .70 : .30,y=.52;
  const points=world.map(p=>({x:x+p.x,y:y+p.y*aspect,z:p.z}));
  const joint=(x,y)=>({x,y,z:0,visibility:.99});
  return (t,{dx=.12,dy=.16,dz=.15,id=1,age=0,edit,missing=false,lift=0}={})=>{
    const body=[joint(.70,.44),joint(.30,.44),joint(.78,.72),joint(.22,.72),
      joint(.70,.52),joint(.30,.52)];
    const a=body[1-slot],e=body[3-slot],w=body[5-slot];
    w.y-=lift;
    Object.assign(e,{x:x-dx,y:w.y+dy*aspect,z:4*dz,world:{x:-dx,y:dy,z:dz}});
    w.world={x:0,y:0,z:0};
    edit?.({body,a,e,w,other:body[4+slot]});
    const shifted=points.map(p=>({...p,y:p.y-lift}));
    const hand={side,trackId:id,points:shifted,raw:shifted,world,palmPx:92,
      fingers:Array.from({length:5},()=>({reliable:true})),
      body:missing?undefined:body,bodyAge:age};
    m.observe(face,t,aspect);
    return m.update([hand],t,aspect,gain)[slot];
  };
}

// Rotate rigid 28 cm and 25 cm segments in depth. Their lengths in metres
// never change. At zero projection their image endpoints coincide.
function reach(upper,lower,overlap=false){
  return {dx:0,dy:.25*lower,dz:.25*Math.sqrt(1-lower**2),edit:({a,e,w,other})=>{
    const horizontal=(w.x>.5?1:-1)*.28*upper;
    a.x=e.x+horizontal;
    a.y=e.y;
    a.world={x:e.world.x+horizontal,y:e.world.y,z:e.world.z+.28*Math.sqrt(1-upper**2)};
    if(overlap){other.x=w.x;other.y=w.y}
  }};
}

test('both segments shorten independently during a reach towards the camera and extend on return',()=>{
  const sequence=[[1,1],[.8,1],[.8,.6],[.5,.4],[.25,.2],[0,0]];
  for(const side of ['Left','Right']){
    const frame=scene(side);
    for(const [i,[u,l]] of sequence.concat(sequence.slice().reverse()).entries()){
      const arm=frame(i*90,reach(u,l)).forearm;
      close(arm.upper,u);close(arm.lower,l);
      close(Math.hypot(arm.dx,arm.dy),340*l);
      close(arm.facing,Math.sqrt(1-l*l));close(arm.weight,1);
    }
  }
});

test('shoulder axis is independent of the wrist and requires a resolvable projection',()=>{
  for(const side of ['Right','Left']){
    const frame=scene(side);
    const a=frame(0,reach(.8,.8)).forearm.upperAxis;
    close(a.x,side==='Right'?-1:1);close(a.y,0);close(a.confidence,1);
    const b=frame(90,reach(.8,.55)).forearm.upperAxis;
    assert.deepEqual(b,a);
    assert.equal(scene(side)(0,reach(0,.8)).forearm.upperAxis,undefined);
    const pose=reach(.8,.8);
    const conflict=scene(side)(0,{...pose,edit:j=>{
      pose.edit(j);
      j.a.world.x=2*j.e.world.x-j.a.world.x;
    }}).forearm;
    assert.equal(conflict.upperAxis,undefined);
  }
});

test('an isolated reversed upper arm cannot move an otherwise stable elbow',()=>{
  const frame=scene(),pose=reach(.8,.8);
  const reverse={...pose,edit:j=>{
    pose.edit(j);
    j.a.x=2*j.e.x-j.a.x;
    j.a.world.x=2*j.e.world.x-j.a.world.x;
  }};
  const axis=(t,body)=>frame(t,body).forearm.upperAxis.x;
  close(axis(0,pose),-1);
  close(axis(85,reverse),-1);
  close(axis(170,pose),-1);
  close(axis(255,reverse),-1);
  close(axis(340,reverse),1);
});

test('lifting the wrist preserves independently observed projection and opposite depth signs',()=>{
  const frame=scene();
  const low=frame(0,reach(.8,.75));
  const high=frame(90,{...reach(.6,.5),lift:.23});
  assert.ok(high.y<low.y);
  close(high.forearm.upper,.6);close(high.forearm.lower,.5);
  const back=frame(180,{...reach(.6,.5),dz:-.25*Math.sqrt(.75),lift:.23});
  close(back.forearm.lower,.5);close(back.forearm.facing,0);
});

test('a crossed-arm depth outlier needs a second independent pose before shortening the upper sleeve',()=>{
  const frame=scene();
  close(frame(0,reach(.95,.65)).forearm.upper,.95);
  close(frame(90,reach(.45,.65,true)).forearm.upper,.95);
  close(frame(125,{...reach(.45,.65,true),age:35}).forearm.upper,.95);
  close(frame(180,reach(.95,.65)).forearm.upper,.95);
  close(frame(270,reach(.45,.65,true)).forearm.upper,.95);
  close(frame(360,reach(.45,.65,true)).forearm.upper,.45);
});

test('a missing world point leaves only its affected ratios unknown, never zero',()=>{
  for(const [joint,upper,lower] of [['a',undefined,.8],['e',undefined,undefined],['w',.6,undefined]]){
    const sample=reach(.6,.8);
    const arm=scene()(0,{...sample,edit:j=>{sample.edit(j);delete j[joint].world}}).forearm;
    if(upper==null)assert.equal(arm.upper,undefined);
    else close(arm.upper,upper);
    if(lower==null)assert.equal(arm.lower,undefined);
    else close(arm.lower,lower);
  }
});

test('mirror only the horizontal component and use metric depth, independent of camera aspect and gain',()=>{
  for(const [aspect,width,gain] of [[16/9,.2,1],[4/3,.14,1.4],[.75,.3,.7]]){
    for(const side of ['Left','Right']){
      const sign=side==='Left'?-1:1;
      const f=scene(side,aspect,width,gain)(0,{dx:.12*sign}).forearm;
      close(f.dx,sign*163.2);close(f.dy,217.6);
      close(f.facing,.6);close(f.weight,1);
    }
  }
  const away=scene()(0,{dz:-.15}).forearm;
  close(away.facing,0);
  close(Math.hypot(away.dx,away.dy),272);
});

test('stationary horizontal palm and wrist do not pin the elbow',()=>{
  const frame=scene();
  const a=frame(0,{dx:.06}),b=frame(95,{dx:-.06});
  close(a.x,b.x);close(a.y,b.y);close(a.direction,b.direction);
  assert.ok(a.forearm.dx>80&&b.forearm.dx< -80);
  close(a.forearm.dy,b.forearm.dy);
});

test('a precise hand wrist corrects a coarse Pose wrist without changing the measured bone length',()=>{
  for(const sign of [-1,1]){
    const frame=scene();
    const arm=frame(0,{edit:({w})=>w.x+=sign*.06}).forearm;
    // The actual wrist→elbow ray is [.12,.16], despite a wrist detection
    // displaced by 15% of shoulder span. Keep the metric projection.
    close(arm.dx/arm.dy,.12/.16);
    close(Math.hypot(arm.dx,arm.dy),340*.8);
    const partial=frame(40,{age:40,lift:.04}).forearm;
    close(partial.dx/partial.dy,.12/(.16+.04*9/16));
    close(partial.lower,arm.lower);
    assert.equal(frame(251,{missing:true}).forearm,null);
  }
});

test('only an unambiguous hand corroborates a partly hidden Pose wrist',()=>{
  const hidden=({w})=>w.visibility=.38;
  assert.ok(scene()(0,{edit:hidden}).forearm.weight>.5);
  for(const edit of [
    j=>{hidden(j);j.w.x+=.13},
    j=>{hidden(j);j.e.visibility=.31},
    j=>{hidden(j);Object.assign(j.other,j.w)}
  ])assert.equal(scene()(0,{edit}).forearm,null);
});

test('later hand movement cannot make the same rejected Pose sample valid',()=>{
  const frame=scene();
  const old=frame(0,{dx:.06}).forearm;
  const delayed={dx:-.06,edit:({e,w})=>{w.y=.10;e.y=w.y+.16*16/9}};
  close(frame(80,delayed).forearm.dx,old.dx);
  const held=frame(112,{...delayed,lift:.42,age:32}).forearm;
  close(held.dx,old.dx);
  assert.equal(held.observation,old.observation);
  const fresh=frame(150,{...delayed,lift:.42}).forearm;
  close(fresh.dx,-old.dx);
  assert.equal(fresh.observation.t,150);
  close(fresh.observation.x,.36);
});

test('a rejected first elbow cannot be acquired from a reused pose or a different track',()=>{
  const frame=scene();
  const delayed={edit:({e,w})=>{w.y=.10;e.y=w.y+.16*16/9}};
  assert.equal(frame(0,delayed).forearm,null);
  assert.equal(frame(32,{...delayed,lift:.42,age:32}).forearm,null);
  assert.ok(frame(64,{...delayed,lift:.42}).forearm);
  assert.equal(frame(80,{...delayed,lift:.42,age:16,id:2}).forearm,null);
});

test('both actual sleeves swing and return with the same captured wrist target',()=>{
  for(const [slot,side] of ['Right','Left'].entries()){
    const rig=Drag.create({model,hit:()=>false,liveHit:()=>false,canvas:{}});
    const sample=scene(side);
    let t=0;
    const draw=()=>rig.frame(634,[0,0,1280,720],model.root[634],t);
    draw();
    function settle(dx){
      for(let i=0;i<45;i++){
        const goals=[null,null];
        goals[slot]=sample(t,{dx});
        rig.track(goals,t);
        t+=16;draw();
      }
      return [...draw()[slot]];
    }
    const a=settle(.06),b=settle(-.06),c=settle(.06);
    assert.ok(Math.hypot(a[0]-b[0],a[1]-b[1])>20);
    assert.ok(Math.hypot(a[2]-b[2],a[3]-b[3])<1);
    assert.ok(Math.hypot(a[0]-c[0],a[1]-c[1])<2);
  }
});

test('isolated elbow swap is ignored, a persistent large swing needs two distinct pose timestamps',()=>{
  const frame=scene();
  const out=frame(0).forearm;
  const overlap=({other,w})=>Object.assign(other,{x:w.x,y:w.y});
  const flipped={dx:-.12,edit:overlap};
  close(frame(90,flipped).forearm.dx,out.dx);
  close(frame(130,{...flipped,age:40}).forearm.dx,out.dx);
  close(frame(180).forearm.dx,out.dx);
  close(frame(270,flipped).forearm.dx,out.dx);
  close(frame(360,flipped).forearm.dx,-out.dx);
});

test('a nearly end-on sleeve cannot flip on one reversed short projection',()=>{
  const frame=scene();
  const current=frame(0,{dx:.04,dy:0,dz:.25}).forearm;
  assert.ok(current.facing>.95&&current.dx>0&&current.dx<96);
  const next=frame(85,{dx:-.04,dy:0,dz:.25}).forearm;
  close(next.dx,current.dx);
});

test('missing or intermittently occluded pose fades by source time and cannot leak across track IDs',()=>{
  const frame=scene(),out=frame(0).forearm;
  const hidden={edit:({e})=>e.visibility=.2};
  assert.deepEqual(frame(90,hidden).forearm,out);
  assert.deepEqual(frame(120,{age:30,...hidden}).forearm,out);
  const fade=frame(190,{missing:true}).forearm;
  close(fade.weight,.5);close(fade.dx,out.dx);
  assert.equal(frame(251,{missing:true}).forearm,null);
  assert.ok(frame(320).forearm);
  assert.equal(frame(350,{missing:true,id:2}).forearm,null);
  close(frame(370,{dx:-.12,id:2}).forearm.dx,-out.dx);
});

test('reject wrong, stale or invalid arm observations, including a closer opposite wrist',()=>{
  for(const edit of [
    ({a})=>a.visibility=.3,({w})=>w.visibility=undefined,({e})=>e.y=NaN,
    ({w})=>w.x+=.3,({e,w})=>Object.assign(e,w),
    ({other,w})=>{other.x=w.x;w.x+=.09},
    ({e})=>e.world.z=2
  ])assert.equal(scene()(0,{edit}).forearm,null);
  for(const age of [95,-1,Infinity,NaN])assert.equal(scene()(0,{age}).forearm,null);
});

test('missing world data retains a bounded lower-confidence direction without treating normalized Z as metres',()=>{
  for(const edit of [({e})=>delete e.world,({w})=>w.world.z=NaN]){
    const f=scene()(0,{edit}).forearm;
    assert.ok(f.weight>0&&f.weight<1);
    close(f.dx/f.dy,.75);
    close(Math.hypot(f.dx,f.dy),340*.2/.28);
    assert.ok(f.facing>0&&f.facing<1);
  }
});
