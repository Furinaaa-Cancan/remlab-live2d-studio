// Whole chain from two shoulder landmarks and hand landmarks to rendered joints.
const test=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const read=file=>fs.readFileSync(path.join(__dirname,file),'utf8');
const mapModule=require('../hand_capture.js');
const Drag=vm.runInNewContext(read('../hands_drag.js')+';HandDrag',{performance});
const model=JSON.parse(read('../../01_Player/Handcap.html')
  .split('<script id="model" type="application/json">')[1].split('</script>')[0]);
const rest=model.gloveRig.map(r=>r.joints),shoulders=model.anchors.map(a=>a[0]);
const centre=(points,k)=>points[0][k]/2+[5,9,13,17].reduce((sum,i)=>sum+points[i][k]/8,0);
const mapping=()=>mapModule.create(rest,shoulders);

function scene(s,{aspect=16/9,u=0,v=.35,tilt=0,head=.08,span=.36,age=0,
                  flip=false,depth=.1,curl=0,confidence=.99,angle=.2}={}){
  const c=Math.cos(tilt),a=Math.sin(tilt),sign=s?-1:1;
  // Input u is positive to the viewer's right in the mirrored preview.
  const point=(u,v)=>({x:.47+span*(-u*c-v*a),y:.46+span*aspect*(v*c-u*a),
                       visibility:confidence,z:0,world:{z:0}});
  const face=[];
  face[234]={x:.47+head-.065,y:.20,z:0};face[454]={x:.47+head+.065,y:.20,z:0};
  const world=rest[s].map(([x,y,z])=>{
    const w=flip?-x:x;
    return {x:(Math.sin(angle)*w-sign*Math.cos(angle)*y)/1000,
            y:(sign*Math.cos(angle)*w+Math.sin(angle)*y)/1000,z:-z/1000};
  });
  const mid=point(u,v);
  const points=world.map(q=>({x:mid.x+(q.x-centre(world,'x'))*span/.38,
    y:mid.y+(q.y-centre(world,'y'))*span*aspect/.38,z:q.z}));
  const body=[point(-.5,0),point(.5,0),point(-.6,.68),point(.6,.68),point(-.55,.42),point(.55,.42)];
  body[5-s]={...points[0],world:{z:-depth},visibility:.98};
  const h={side:s?'Left':'Right',trackId:s+1,points,raw:points,world,palmPx:91,
    fingers:Array.from({length:5},()=>({reliable:true,curl})),body,bodyAge:age};
  return {face,h,aspect};
}

test('palm reaches the sternum and crosses to the opposite side with either hand',()=>{
  for(const s of [0,1])for(const aspect of [.85,4/3,16/9])for(const tilt of [-.22,.18]){
    const m=mapping(),rig=Drag.create({model,canvas:{}});
    let t=0;
    const draw=()=>rig.frame(634,[0,0,1280,720],model.root[634],t);
    draw();
    for(const [u,gain,head] of [[0,.55,.06],[-.29,1.35,-.07],[.29,1,.08],[0,1.2,-.09]]){
      for(let i=0;i<55;i++){
        const {face,h}=scene(s,{u,head,aspect,tilt,age:(i%4)*16});
        m.observe(face,t,aspect);
        const goals=m.update([h],t,aspect,gain);
        assert.equal(goals[1-s],null);
        assert.ok(goals[s].chest?.weight>.99);
        rig.track(goals,t);t+=16;draw();
      }
      const [,,x,y]=draw()[s],q=rig.joints(s);
      const err=Math.hypot(x+centre(q,0)-(481.5+359*u),y+centre(q,1)-(679+359*.35));
      assert.ok(err<1,'palm error '+[s,u,tilt,err]);
    }
  }
});

test('flat palm moves continuously through centre without clamping or changing fingers',()=>{
  const m=mapping(),free=mapModule.create(rest);
  let prior;
  for(let i=0;i<=120;i++){
    const t=i*20,u=.38-.76*i/120,{face,h,aspect}=scene(0,{u,span:.29,head:-.08});
    m.observe(face,t,aspect);free.observe(face,t,aspect);
    const goal=m.update([h],t,aspect,1)[0];
    assert.deepEqual(goal.joints,free.update([h],t,aspect,1)[0].joints);
    const x=goal.x+centre(goal.joints,0);
    assert.ok(Math.abs(x-481.5-359*u)<4);
    if(i)assert.ok(x<prior&&prior-x<5);
    prior=x;
  }
});

test('raised hands, distant palms, clenched fingers and unreliable shoulders stay free',()=>{
  for(const opts of [{flip:true},{u:.7},{v:-.2},{v:.88},{depth:.5},{confidence:.2},{curl:.8},{age:130}]){
    const {h,face,aspect}=scene(0,{aspect:4/3,...opts}),m=mapping();
    m.observe(face,0,aspect);
    const g=m.update([h],0,aspect,1)[0];
    assert.equal(g.chest,undefined,JSON.stringify(opts));
    assert.ok(Math.abs(g.x-(483+244*(.55-h.points[0].x)/.13))<1e-6);
  }
});

test('bad shoulder frames cannot reset the age, both palms share one chest frame',()=>{
  const m=mapping();
  const {face,h,aspect}=scene(0,{u:-.2});
  const other=scene(1,{u:.2}).h;
  for(let t=0;t<=600;t+=20){
    m.observe(face,t,aspect);
    const pair=[h,other].map(p=>({...p,bodyAge:t}));
    const goals=m.update(t%40?pair.reverse():pair,t,aspect,1);
    if(t<100)for(const [s,g] of goals.entries())
      assert.ok(Math.abs(g.chest.x-481.5-(s?1:-1)*359*.2)<1e-6);
    if(t>=260)assert.ok(goals.every(g=>!g.chest));
  }
});
