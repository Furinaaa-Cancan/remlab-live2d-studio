// From image coordinates through the packed skeleton and real wrist IK.
const test=require('node:test'),assert=require('node:assert/strict');
const path=require('node:path'),fs=require('node:fs'),vm=require('node:vm');
const read=p=>fs.readFileSync(path.join(__dirname,p),'utf8');
const Mapping=require('../hand_capture.js');
const Drag=vm.runInNewContext(read('../hands_drag.js')+';HandDrag',{performance});
const Surface=vm.runInNewContext(read('../face_surface.js')+';FaceSurface',{atob});
const model=JSON.parse(read('../../01_Player/Handcap.html')
  .split('<script id="model" type="application/json">')[1].split('</script>')[0]);
const rest=model.gloveRig.map(r=>r.joints),surface=Surface.create(model.layers);
const n=634,aspect=16/9;
const face=[];
// Synthetic camera proportions. They deliberately differ from the drawing.
for(const [id,x,y] of [[234,-.5,0],[454,.5,0],[10,0,-.60],[1,0,.13],[152,0,.67],
  [33,-.32,-.12],[263,.32,-.12],[50,-.24,.18],[280,.24,.18],
  [61,-.16,.31],[291,.16,.31],[13,0,.32],[14,0,.34]]){
  face[id]={x:.5+x*.18,y:.37+y*.18*aspect,z:0};
}
function finger(s,tip,target){
  const a=s?.64:-.64,c=Math.cos(a),b=Math.sin(a);
  const world=rest[s].map(([x,y,z])=>({x:-(c*x-b*y)/1000,y:(b*x+c*y)/1000,z:z/1000}));
  const points=world.map(p=>({x:target.x+(p.x-world[tip].x)*.75,
    y:target.y+(p.y-world[tip].y)*aspect*.75,z:p.z*.75}));
  return {side:s?'Left':'Right',trackId:7,raw:points,points,world,palmPx:90,
    fingers:[4,8,12,16,20].map(i=>({reliable:true,curl:i===tip?0:1}))};
}

test('single extended finger reaches the turning face independent of wrist gain and side',()=>{
  for(const s of [0,1]){
    const m=Mapping.create(rest),rig=Drag.create({model,canvas:{}});
    let t=0;
    const draw=()=>rig.frame(n,[0,0,1280,720],model.root[n],t);
    draw();
    for(const [yaw,pitch,roll,gain] of [[0,0,0,1],[-23,8,.2,.6],[22,-13,-.21,1.3]]){
      const surfaceNow=surface.project(yaw,pitch,roll);
      for(const [tip,id] of [[8,1],[8,50],[8,280],[8,152],[12,61],[16,291],[20,33],[4,13]]){
        const input=finger(s,tip,face[id]);
        for(let j=0;j<50;j++){
          m.observe(face,t,aspect);
          const goals=m.update([input],t,aspect,gain,surfaceNow);
          assert.equal(goals[1-s],null);
          assert.equal(goals[s].contact?.tip,tip);
          rig.track(goals,t);t+=20;draw();
        }
        const [,,wx,wy]=draw()[s],[x,y]=rig.joints(s)[tip],[u,v]=surfaceNow[id];
        const err=Math.hypot(wx+x-u,wy+y-v);
        assert.ok(err<1,'contact '+[s,tip,id,err]);
      }
    }
  }
});

test('a deeper temple behind an eye does not steal the tip, stale faces release the correction',()=>{
  const source=face.slice(),m=Mapping.create(rest),surfaceNow=surface.project(-20,10,.1);
  source[356]={...source[263],z:.09};
  const h=finger(0,8,source[263]);
  m.observe(source,0,aspect);
  const g=m.update([h],0,aspect,1,surfaceNow)[0];
  assert.ok(Math.hypot(g.contact.x-surfaceNow[263][0],g.contact.y-surfaceNow[263][1])<.1);
  assert.equal(m.update([h],240,aspect,1,surfaceNow)[0].contact,null);
  assert.equal(m.update([h],3010,aspect,1,surfaceNow)[0],null);
});

test('an extended hand far from the face keeps the free wrist target and all joints',()=>{
  const m=Mapping.create(rest),other=Mapping.create(rest),h=finger(1,8,{x:.85,y:.39});
  m.observe(face,1,aspect);other.observe(face,1,aspect);
  const a=m.update([h],1,aspect,1,surface.project(20,0))[1];
  const b=other.update([h],1,aspect,1)[1];
  assert.equal(a.contact,null);
  assert.deepEqual(a,b);
});

test('upright open fingers in front of the face do not steal palm contact or trigger a poke',()=>{
  const m=Mapping.create(rest),h=finger(0,8,face[1]);
  for(const finger of h.fingers)finger.curl=.08;
  m.observe(face,0,aspect);
  const g=m.update([h],0,aspect,1,surface.project(0,0))[0];
  assert.equal(g.contact,null);
});

test('sliding a finger between landmarks is continuous and the anchor releases off the face',()=>{
  const map=Mapping.create(rest),target=surface.project(0,0);
  let last;
  for(let i=0;i<150;i++){
    const t=i*33,x=.44+i*.002;
    const h=finger(1,8,{x,y:face[1].y});
    map.observe(face,t,aspect);
    const g=map.update([h],t,aspect,1,target)[1];
    const tip=[g.x+g.joints[8][0],g.y+g.joints[8][1]];
    if(last)assert.ok(Math.hypot(tip[0]-last[0],tip[1]-last[1])<10);
    if(i===30)assert.ok(Math.hypot(tip[0]-target[1][0],tip[1]-target[1][1])<4);
    if(i===149)assert.equal(g.contact,null);
    last=tip;
  }
});

test('overlapping a cheek with the wrist well in front of the nose is not a poke',()=>{
  const h=finger(0,8,face[50]),m=Mapping.create(rest);
  const pose={body:[],head:{nose:{visibility:.96,world:{z:-.12}}}};
  pose.body[5]={...h.points[0],visibility:.94,world:{z:-.63}};
  m.observe(face,0,aspect);
  assert.equal(m.update([h],0,aspect,1,surface.project(0,0),pose)[0].contact,null);
  pose.body[5].world.z=-.17;
  assert.equal(m.update([h],30,aspect,1,surface.project(0,0),pose)[0].contact.tip,8);
});

test('a hand covering the face keeps its fingertip on the cheek while the shoulders are seen',()=>{
  const shoulders=model.anchors.map(a=>a[0]),surfaceNow=surface.project(0,0,0);
  const v=p=>({...p,visibility:.99,z:0,world:{z:0}});
  const body=[v({x:.75,y:.73}),v({x:.25,y:.73}),v({x:.8,y:1}),v({x:.2,y:1}),v({x:.7,y:.9}),v({x:.3,y:.9})];
  for(const s of [0,1]){
    const m=Mapping.create(rest,shoulders),h={...finger(s,8,face[50]),body,bodyAge:0};
    let g;
    for(let t=0;t<=900;t+=20){
      // The face mesh is lost after 0.3 s: the hand covers it.
      if(t<=300)m.observe(face,t,aspect);
      g=m.update([h],t,aspect,1,surfaceNow)[s];
    }
    assert.ok(g.contact,`${s} contact`);
    assert.ok(Math.hypot(g.contact.x-surfaceNow[50][0],g.contact.y-surfaceNow[50][1])<1,`${s} on the cheek`);
  }
});
