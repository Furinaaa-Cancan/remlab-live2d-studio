// node --test 02_Source/tracking_tests/test_elbow_direction.cjs
// Offline orthographic observations run through HandMapping and the live IK.
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const Mapping=require('../hand_capture.js');
const read=p=>fs.readFileSync(path.join(__dirname,p),'utf8');
const Drag=vm.runInNewContext(read('../hands_drag.js')+';HandDrag',{performance});
const model=JSON.parse(read('../../01_Player/Handcap.html')
  .split('<script id="model" type="application/json">')[1].split('</script>')[0]);
const bind=model.gloveRig.map(r=>r.joints),anchors=model.anchors.map(a=>a[0]);
const radians=Math.PI/180,n=634;
const diff=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);

function recording(s,{ratio=16/9,fps=60,gain=1,matched=false,faceOnly=false}={}){
  // faceOnly: scale by face width alone, without the shoulder-frame mapping,
  // to reach wrists the face mapping places far from the drawn shoulders.
  const map=faceOnly?Mapping.create(bind):Mapping.create(bind,anchors),rig=Drag.create({model,hit:()=>false});
  const [ax,ay]=anchors[s],sign=s?-1:1;
  const joint=(x,y,z=0)=>({x:.5+.68*x,y:.32+.68*y*ratio,z:.68*z,
    world:{x,y,z},visibility:.99});
  // Matched mode gives the camera and drawing a common scale of 1000 units/m.
  // Otherwise use human proportions independently of the drawing's face width.
  const face=[],width=matched ? .244:.145;
  face[234]=joint(-width/2,0);face[454]=joint(width/2,0);
  const world=bind[s].map(([x,y,z])=>({x:-x/1000,y:y/1000,z:z/1000}));
  const shoulder=j=>matched?joint((483-anchors[j][0])/1000,(anchors[j][1]-410)/1000):
    joint(j ? .19:-.19,.175);
  let t=0;
  const draw=()=>rig.frame(n,[0,0,1280,720],model.root[n],t)[s];
  draw();
  return (angle,{ticks=fps,heading=0,upper=.23,lower=.15}={})=>{
    const body=[shoulder(1),shoulder(0),joint(.3,.35),joint(-.3,.35),
      joint(.38,.5),joint(-.38,.5)];
    const a=body[1-s].world;
    const ux=upper*Math.sin(heading*radians),uy=upper*Math.cos(heading*radians);
    const e=body[3-s]=joint(a.x-sign*ux,a.y+uy,
      -Math.sqrt((matched ? .288:.30)**2-upper**2));
    const w=body[5-s]=joint(e.world.x+sign*lower*Math.sin(angle*radians),
      e.world.y-lower*Math.cos(angle*radians),
      e.world.z-Math.sqrt((matched ? .346:.25)**2-lower**2));
    const points=world.map(p=>joint(w.world.x+p.x,w.world.y+p.y,w.world.z+p.z));
    const hand={side:s?'Left':'Right',trackId:s+1,world,points,raw:points,
      palmPx:100,body,bodyAge:0,fingers:Array.from({length:5},()=>({reliable:true,curl:0}))};
    let goal,pose;
    for(let i=0;i<ticks;i++){
      map.observe(face,t,ratio);
      const goals=map.update([hand],t,ratio,gain);
      goal=goals[s];rig.track(goals,t);t+=1000/fps;pose=draw();
    }
    const [x,y,wx,wy]=pose;
    assert.ok(pose.every(Number.isFinite));
    const elbow=[x,y],wrist=[wx,wy],target=[goal.x,goal.y];
    const u=diff(elbow,anchors[s]),f=diff(elbow,wrist);
    assert.ok(u>=84.99&&u<=350.01&&f>=67.99&&f<=425.01,'sleeve length limits');
    return {elbow,wrist,target,desired:[ax+sign*ux*1000,ay+uy*1000],
      forearm:[e.world.x-w.world.x,w.world.y-e.world.y],
      tilt:Math.atan2(sign*(x-ax),y-ay)/radians};
  };
}

test('fixed upper arm remains vertical while the forearm rotates under face-based scaling',()=>{
  for(const s of [0,1]){
    const tick=recording(s,{faceOnly:true});
    for(let angle=-55;angle<=55;angle+=5){
      const r=tick(angle);
      // At the outer extreme the unmodified wrist is farther from the
      // vertical ray than the full forearm length. Keep the wrist first.
      if(s===0&&angle===-55)assert.ok(r.target[0]-anchors[s][0]>346);
      assert.ok(Math.abs(r.tilt)<1.5,`side ${s}, angle ${angle}, tilt ${r.tilt}`);
      assert.ok(diff(r.wrist,r.target)<.05);
    }
  }
});

test('compatible projected shoulder and wrist rays recover the joint on both sides and aspects',()=>{
  for(const s of [0,1])for(const ratio of [16/9,.8]){
    const tick=recording(s,{matched:true,ratio});
    for(const [heading,angle,upper,lower] of [[0,25,.2,.22],[36,48,.22,.15],
      [-32,-55,.23,.18],[22,-35,.14,.19]]){
      const row=tick(angle,{heading,upper,lower,ticks:100});
      assert.ok(diff(row.elbow,row.desired)<.2,'elbow missed its projected intersection');
      assert.ok(diff(row.wrist,row.target)<.05,'wrist moved to accommodate elbow');
    }
  }
});

test('the sleeve stays continuous through a moving wrist and a short projected forearm',()=>{
  for(const s of [0,1])for(const fps of [30,60,120]){
    const tick=recording(s,{fps});
    let prev=tick(-55,{ticks:2*fps});
    for(let i=1;i<=3*fps;i++){
      const row=tick(-55*Math.cos(2*Math.PI*i/(3*fps)),{ticks:1});
      assert.ok(Math.abs(row.tilt)<3,'wrist drove a fixed shoulder off axis');
      assert.ok(Math.abs(row.tilt-prev.tilt)<2,'upper-arm direction jumped');
      assert.ok(diff(row.elbow,prev.elbow)<500/fps,'elbow jumped');
      assert.ok(diff(row.wrist,row.target)<28,'excessive wrist lag');
      prev=row;
    }
  }
});

test('at an unreachable wrist the two segments extend up to the rig limit',()=>{
  for(const s of [0,1]){
    const tick=recording(s,{gain:1.35,faceOnly:true});
    const r=tick(-70,{heading:52,lower:.24,ticks:150});
    assert.ok(diff(r.target,anchors[s])>773);
    assert.ok(Math.abs(diff(r.wrist,anchors[s])-773)<.1);
    const returned=tick(12,{ticks:120});
    assert.ok(diff(returned.wrist,returned.target)<.05);
  }
});

test('the drawn forearm keeps the observed forearm direction when both segments are foreshortened',()=>{
  // Human proportions, not the drawing's: the elbow on the shoulder ray is
  // also placed where the observed forearm line through the wrist meets it.
  const angle=(a,b)=>Math.abs(Math.atan2(a[0]*b[1]-a[1]*b[0],a[0]*b[0]+a[1]*b[1]))/radians;
  for(const s of [0,1]){
    for(const [heading,bend,upper,lower] of [[0,40,.14,.12],[30,60,.15,.1],[-20,-50,.12,.12],[45,90,.16,.1]]){
      const row=recording(s)(bend,{heading,upper,lower,ticks:80});
      const drawn=[row.wrist[0]-row.elbow[0],row.wrist[1]-row.elbow[1]];
      assert.ok(angle(drawn,row.forearm)<3,`${s} ${heading} ${bend}: ${angle(drawn,row.forearm)}`);
    }
  }
});
