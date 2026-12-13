// node --test 02_Source/tracking_tests/test_elbow_pair.cjs
// Two tracked hands, one shared Pose sample, the packed drawing proportions.
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const read=p=>fs.readFileSync(path.join(__dirname,p),'utf8');
const Mapping=require('../hand_capture.js');
const Drag=vm.runInNewContext(read('../hands_drag.js')+';HandDrag',{performance});
const model=JSON.parse(read('../../01_Player/Handcap.html')
  .split('<script id="model" type="application/json">')[1].split('</script>')[0]);
const rest=model.gloveRig.map(r=>r.joints);
const distance=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
const n=634,view=[0,0,1280,720],dt=1000/60;

// Metres from the face centre, image X before mirroring. Orthographic
// projection keeps rigid upper arms (30 cm) and forearms (25 cm) measurable.
// Taking the same depth branch for both elbows makes gap=0 a 3D contact.
function performer({cx=.5,aspect=16/9,shoulders=.38,faceWidth=.145}={}){
  const map=Mapping.create(rest),drag=Drag.create({model,hit:()=>false});
  const point=(x,y,z=0)=>({x:cx+.82*x,y:.3+.82*y*aspect,z:.82*z,visibility:.99,world:{x,y,z}});
  const face=[];
  face[234]=point(-faceWidth/2,0);face[454]=point(faceWidth/2,0);
  let index=0,body;
  const draw=()=>drag.frame(n,view,model.root[n],index*dt);
  draw();
  return ({gap=0,wrist=.15,heights=[.145,.145],only,otherElbow,edit}={})=>{
    const hands=[],expected=[];
    // Pose runs at 12 Hz and hands at 60 Hz. Copies of a Pose sample retain
    // the observation timestamp, including while hands approach each other.
    const age=index%5;
    if(!age)body=[];
    for(let s=0;s<2;s++){
      const sign=s?1:-1;
      const ax=sign*shoulders/2,wx=sign*wrist;
      const ex=sign*(only!=null&&s!==only?otherElbow:gap/2);
      const ay=.175,ey=.265,wy=heights[s];
      if(!age){
        const ez=-Math.sqrt(.30**2-(ax-ex)**2-(ay-ey)**2);
        const wz=ez-Math.sqrt(.25**2-(ex-wx)**2-(ey-wy)**2);
        assert.ok(Number.isFinite(wz),'synthetic limb lengths must be attainable');
        body[1-s]=point(ax,ay);body[3-s]=point(ex,ey,ez);body[5-s]=point(wx,wy,wz);
      }
      if(only!=null&&only!==s)continue;
      const world=rest[s].map(([x,y,z])=>({x:-x/1000,y:y/1000,z:z/1000}));
      const raw=world.map(p=>({x:cx+.82*(wx+p.x),y:.3+.82*(wy+p.y)*aspect,z:.82*p.z}));
      hands.push({side:s?'Left':'Right',trackId:s+1,points:raw,raw,world,
        palmPx:94,fingers:Array.from({length:5},()=>({reliable:true})),body,bodyAge:age*dt});
      expected[s]=[483-wx*244/faceWidth,410+wy*244/faceWidth];
    }
    if(!age)edit?.(body);
    const t=index*dt;
    map.observe(face,t,aspect);
    const goals=map.update(index%2?hands.reverse():hands,t,aspect,1);
    drag.track(goals,t);index++;
    const arms=draw();
    return {goals,arms,expected,gap:distance(...arms)};
  };
}
function hold(tick,pose,count=80){
  let result;
  while(count--)result=tick(pose);
  return result;
}
function wrists({goals,expected,arms},confidence=.8){
  for(let s=0;s<2;s++)if(expected[s]){
    const goal=goals[s];
    assert.ok(goal?.forearm?.weight>confidence,'wrist association lost');
    assert.ok(distance([goal.x,goal.y],expected[s])<.1,'wrist goal drift');
    assert.ok(distance(arms[s].slice(2),expected[s])<1,'drawn wrist drift');
  }
}
function contact(row,label,confidence){
  wrists(row,confidence);
  // arm_parts.py draws 56-unit caps. Their inner edges should meet
  // without losing the silhouette of the second elbow to overlap.
  assert.ok(row.gap>98&&row.gap<=112,label+' elbow spacing '+row.gap.toFixed(1));
  assert.ok(Math.abs((row.arms[0][0]+row.arms[1][0])/2-483)<45,'contact left the chest');
}

test('coincident elbows with spread or close wrists and different shoulder widths',()=>{
  for(const shoulders of [.38,.31,.43])for(const wrist of [.15,.025,.09]){
    const row=hold(performer({shoulders}),{wrist});
    contact(row,'shoulders '+shoulders+', wrist separation '+2*wrist);
  }
});

test('asymmetric wrist heights, both image offsets and landscape or portrait framing',()=>{
  for(const cx of [.25,.75])for(const aspect of [16/9,4/3,.8]){
    for(const heights of [[.12,.175],[.175,.12]]){
      const row=hold(performer({cx,aspect}),{wrist:.12,heights});
      contact(row,'offset '+cx+', aspect '+aspect+', heights '+heights);
    }
  }
});

test('elbows close and reopen without jumps or pulling either stationary wrist',()=>{
  const tick=performer();
  let last=hold(tick,{gap:.24});
  const open=last;
  assert.ok(open.gap>180);
  for(const closing of [true,false]){
    for(let i=0;i<150;i++){
      const f=.5-.5*Math.cos(Math.PI*Math.min(1,i/90));
      const row=tick({gap:.24*(closing?1-f:f)});
      wrists(row);
      for(let s=0;s<2;s++)assert.ok(distance(last.arms[s],row.arms[s])<16,'abrupt elbow jump');
      last=row;
    }
    if(closing)contact(last,'after closing');
    else for(let s=0;s<2;s++)assert.ok(distance(last.arms[s],open.arms[s])<2,'failed to reopen');
  }
});

test('a single tracked hand cannot be pulled by the opposite elbow in the body sample',()=>{
  for(const only of [0,1]){
    const near=hold(performer(),{only,otherElbow:0});
    const far=hold(performer(),{only,otherElbow:.12});
    for(const row of [near,far]){
      wrists(row);
      assert.equal(row.goals[1-only],null);
      assert.equal(row.arms[1-only],model.arms[n][1-only]);
    }
    assert.ok(distance(near.arms[only],far.arms[only])<1);
  }
});

test('crossing or overlapping wrists do not imply elbow contact',()=>{
  for(const wrist of [-.06,0]){
    const row=hold(performer(),{gap:.20,wrist});
    wrists(row);
    assert.ok(row.gap>140,'separated elbows collapsed when wrists crossed');
    assert.ok(row.arms[0][0]>row.arms[1][0]);
  }
});

test('sleeve edges meet at a small physical elbow spacing with moderate visibility',()=>{
  const edit=b=>{b[2].visibility=b[3].visibility=.66};
  contact(hold(performer(),{gap:.08,edit}),'sleeves',.5);
});

test('elbows that overlap in the image but differ in depth do not trigger contact',()=>{
  const pose={edit:b=>{
    b[2].world.z*=-1;
    b[4].world.z*=-1;
  }};
  const row=hold(performer(),pose);
  wrists(row);
  assert.ok(row.goals.every(g=>!g.elbow));
});

test('missing elbow depth cannot initiate or indefinitely renew a projected contact',()=>{
  const pose={edit:b=>{delete b[3].world}};
  const tick=performer();
  assert.ok(hold(tick,pose).goals.every(g=>!g.elbow));
  contact(hold(tick,{}),'reliable depth');
  assert.ok(hold(tick,pose,5).goals.every(g=>g.elbow));
  assert.ok(hold(tick,pose,16).goals.every(g=>!g.elbow));
});

test('one rejected pose sample cannot separate the sleeves or retain a stale pair',()=>{
  const tick=performer();
  contact(hold(tick,{}),'settled');
  const hidden={edit:b=>{b[3].visibility=.1}};
  contact(hold(tick,hidden,5),'one noisy sample');
  const lost=hold(tick,hidden,15);
  assert.ok(lost.goals.every(g=>!g.elbow));
  assert.equal(lost.goals[0].forearm,null);
  contact(hold(tick,{}),'reacquired');
});
