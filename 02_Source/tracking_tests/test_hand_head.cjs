// Projection evidence, visibility changes and occlusion history at the face.
const test=require('node:test'),assert=require('node:assert/strict');
const path=require('node:path'),fs=require('node:fs'),vm=require('node:vm');
const read=file=>fs.readFileSync(path.join(__dirname,file),'utf8');
const Mapping=require('../hand_capture.js');
const Face=vm.runInNewContext(read('../face_surface.js')+';FaceSurface',{atob});
const model=JSON.parse(read('../../01_Player/Handcap.html')
  .split('<script id="model" type="application/json">')[1].split('</script>')[0]);
const rest=model.gloveRig.map(r=>r.joints),aspect=16/9;
const surface=Face.create(model.layers);

test('touch starts at the rendered tip and follows the projected face, with no left/right swap',()=>{
  for(const [yaw,roll] of [[0,0],[24,-.22],[-21,.24]]){
    const points=surface.project(yaw,10,roll);
    for(const [key,id] of Object.entries({leftCheek:280,rightCheek:50,leftEye:473,
                                          rightEye:468,chin:152,nose:1,forehead:151})){
      const [x,y]=points[id],q=rest[0],tip=q[8];
      const arms=[[0,0,x-tip[0]+100,y-tip[1]]];
      const goal={joints:q,contact:{x,y,tip:8,weight:1}};
      const frame=t=>surface.touch.sample(points,arms,s=>s?null:goal,t);
      surface.touch.reset();
      for(let t=0;t<120;t+=16)assert.equal(frame(t),null);
      arms[0][2]-=100;
      let value;
      for(let t=128;t<=256;t+=16)value=frame(t);
      assert.ok(value?.[key]>.78,key+' missing');
      assert.equal(Object.values(value).filter(x=>x>0).length,1);
      for(let t=272;t<=576;t+=16)value=frame(t);
      if(key==='nose')assert.ok(!value||value.nose<.03,'held nose must not blink again');
      else assert.ok(value[key]>.99);
      goal.behindHead=true;
      for(let t=592;t<=1184;t+=16)value=frame(t);
      assert.equal(value,null,'release should restore captured face');
    }
  }
});

test('quick flyby, contact without reliable evidence and a hidden track do not trigger a reaction',()=>{
  const points=surface.project(0,0),[x,y]=points[50],q=rest[0],tip=q[8];
  const g={joints:q,contact:{tip:8,x,y,weight:1}};
  const frame=(t,goal)=>surface.touch.sample(points,[[0,0,x-tip[0],y-tip[1]]],s=>s?null:goal,t);
  surface.touch.reset();
  assert.equal(frame(0,g),null);
  assert.equal(frame(20,g),null);
  for(let t=40;t<280;t+=20)assert.equal(frame(t,null),null);
  for(let t=280;t<600;t+=20)assert.equal(frame(t,{...g,inferred:true}),null);
  g.contact.weight=.25;
  for(let t=600;t<940;t+=20)assert.equal(frame(t,g),null);
});

function recording(s){
  const map=Mapping.create(rest,model.anchors.map(a=>a[0]));
  const sign=s?1:-1;
  const mark=(x,y,z,visibility=.99)=>({x:.5+x*.14,y:.38+y*.14*aspect,z,world:{x:x*.14,y:y*.14,z},visibility});
  const face=[];face[234]=mark(-.5,0,0);face[454]=mark(.5,0,0);
  return (t,{present=true,x=.71,z=-.16,raised=true,visibility=.98,age=0,id=17,
             shoulder=1,other=false,pose=true}={})=>{
    const b=[mark(1.3,1.16,0),mark(-1.3,1.16,0),mark(1.9,.7,0),mark(-1.9,.7,0),
      mark(1.45,1.2,-.1),mark(-1.45,1.2,-.1)];
    b[1-s].visibility=shoulder;
    b[3-s]=mark(sign*1.85,raised ? .55 : 2.15,-.01);
    b[5-s]=mark(sign*x,-.06,z,visibility);
    const head={nose:mark(0,0,-.18),leftEar:mark(.5,0,-.08),rightEar:mark(-.5,0,-.08)};
    const world=rest[s].map(([u,v,z])=>({x:-u/1000,y:v/1000,z:z/1000}));
    const pts=world.map(p=>({x:b[5-s].x+p.x,y:b[5-s].y+p.y*aspect,z:p.z}));
    const hand={points:pts,raw:pts,world,trackId:id,side:s!==Number(other)?'Left':'Right',
      palmPx:96,fingers:Array.from({length:5},()=>({reliable:true,curl:0})),body:b,bodyAge:age};
    map.observe(face,t,aspect);
    return map.update(present?[hand]:[],t,aspect,1,null,pose?{body:b,head,bodyAge:age}:{});
  };
}

test('an observed raised hand goes behind the ear, follows measured wrists and reappears',()=>{
  for(const s of [0,1]){
    const r=recording(s);
    assert.ok(!r(0)[s].behindHead);
    const seen=r(60,{z:.02})[s];
    assert.ok(seen.behindHead&&!seen.inferred);
    const missing={present:false,z:.04,visibility:.5};
    const g=r(130,{...missing,x:.53});
    assert.ok(g[s].inferred&&g[s].behindHead&&!g[s].contact);
    assert.equal(g[1-s],null);assert.deepEqual(g[s].joints,seen.joints);
    const moved=r(230,{...missing,x:.39})[s];
    assert.ok(Math.abs(moved.x-g[s].x)>20);
    assert.equal(r(270,{...missing,x:.2,age:40})[s].x,moved.x);
    const visible=r(310,{z:-.20,id:45})[s];
    assert.ok(!visible.behindHead&&!visible.inferred);
    assert.equal(r(370,{present:false})[s],null);
  }
});

test('head proximity alone never creates a hand or resuscitates stale pose data',()=>{
  const hide={present:false,z:.02,visibility:.45};
  for(const s of [0,1]){
    const r=recording(s);
    assert.deepEqual(r(0,hide),[null,null]);
    r(60,{raised:false});
    assert.equal(r(135,hide)[s],null);
    r(200);
    assert.ok(r(280,hide)[s].behindHead);
    assert.equal(r(530,{...hide,pose:false})[s],null);
    const old=recording(s);
    old(0);
    for(let t=80;t<=4000;t+=80)assert.ok(old(t,hide)[s].inferred);
    assert.equal(old(4080,hide)[s],null);
    const fixed=recording(s);
    fixed(0);fixed(80,hide);
    const corrected=fixed(140,{other:true,z:-.2});
    assert.equal(corrected[s],null);assert.ok(corrected[1-s]);
  }
});
