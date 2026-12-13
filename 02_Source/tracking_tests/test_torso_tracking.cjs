// node --test 02_Source/tracking_tests/test_torso_tracking.cjs
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const TorsoTracking=vm.runInNewContext(fs.readFileSync(path.join(__dirname,'../torso_tracking.js'),'utf8')+';TorsoTracking');
const aspect=16/9;
// Camera coordinates before display mirroring. Positive x moves left in
// the source; positive turn brings the person's own left shoulder closer.
function frame({x=0,y=0,turn=0,roll=0,size=1,hips=false,bend=0,visibility=1,bodyAge=0}={}){
  const span=.42*size*Math.cos(turn),cx=.53-x/aspect,cy=.4+y;
  const shoulder=s=>({
    x:cx+s*span*Math.cos(roll)/(2*aspect),y:cy-s*span*Math.sin(roll)/2,
    z:-s*.21*Math.sin(turn)/aspect,visibility,
    world:{x:s*.2*Math.cos(turn),y:0,z:-s*.2*Math.sin(turn)}
  });
  const hip=s=>({x:cx+(.48*(Math.sin(roll)-bend)+s*.12)/aspect,y:cy+.48,visibility:1});
  return {body:[shoulder(1),shoulder(-1)],hips:hips?[hip(1),hip(-1)]:null,bodyAge};
}
function sequence(start={}){
  const t=TorsoTracking.create();
  let now=-40;
  function feed(pose,n=1,dt=40){
    for(let i=0;i<n;i++)t.observe(pose,now+=dt,aspect);
    return t.sample(now);
  }
  const sample=ms=>t.sample(now+ms);
  feed(frame(start),25);
  return {feed,sample,t};
}
function still(p){
  for(const k of ['x','y','turn','roll','lean'])assert.ok(Math.abs(p[k])<1e-6,k+' drifted');
  assert.ok(Math.abs(p.scale-1)<1e-6);
}

test('automatic neutral is relative to the seated pose and cannot drift from hand or head motion',()=>{
  const initial={x:.12,y:.09,roll:.13,turn:.2,hips:true},s=sequence(initial);
  assert.ok(s.t.calibrated);
  for(let i=0;i<150;i++){
    const p=frame(initial);
    p.body.push(...Array.from({length:4},()=>({x:Math.sin(i),y:Math.cos(i)})));
    p.head={nose:{x:Math.cos(i),y:Math.sin(i)}};
    still(s.feed(p));
  }
  s.t.reset();
  assert.equal(s.t.calibrated,false);
  assert.equal(s.sample(40).confidence,0);
});

test('shoulder-only tracking follows mirrored translation, roll, turn and distance within rig limits',()=>{
  const s=sequence();
  const p=s.feed(frame({x:.16,y:.11,roll:.19,turn:.39,size:1.35}),32);
  assert.ok(p.x>90&&p.x<=135&&p.y>35&&p.y<=50);
  assert.ok(p.roll>.10&&p.roll<=.18&&p.turn>.2&&p.turn<=.39);
  assert.ok(p.scale>1.04&&p.scale<=1.05);
  assert.equal(p.lean,0);
  const q=s.feed(frame({x:-.16,y:-.1,roll:-.2,turn:-.4,size:.75}),32);
  assert.ok(q.x<-90&&q.x>=-135&&q.y<-35&&q.y>=-50);
  assert.ok(q.roll<-.1&&q.turn<-.2&&q.scale<.96&&q.scale>=.95);
});

test('hips add only the waist displacement left over after rotating the collar',()=>{
  const s=sequence({hips:true});
  const rigid=s.feed(frame({roll:.06,hips:true}),40);
  assert.ok(Math.abs(rigid.lean)<.1);
  const bent=s.feed(frame({hips:true,bend:.13}),40);
  assert.ok(bent.lean>25&&bent.lean<60);
  const cropped=frame({hips:true,bend:-.2});
  cropped.hips[0].visibility=.05;
  const lost=s.feed(cropped,40);
  assert.ok(Math.abs(lost.lean)<.1&&lost.confidence>.9);
});

test('static jitter and one bad depth frame do not cause travel or turning',()=>{
  const s=sequence();
  for(let i=0;i<160;i++){
    const noise=Math.sin(i*1.6);
    const p=frame({x:noise*.002,y:-noise*.002,roll:noise*.01,turn:noise*.045,size:1+noise*.01});
    if(i===45)p.body[0].world.z=-2;
    still(s.feed(p));
  }
  // Rotating in place narrows the projected span; that alone is not a retreat.
  const yaw=s.feed(frame({turn:.37}),40);
  assert.ok(yaw.turn>.22&&Math.abs(yaw.scale-1)<.0001);
});

test('stale or missing shoulders hold briefly, ease to neutral, and reacquire smoothly',()=>{
  const s=sequence(),moved=frame({x:.13,y:.06,roll:.12,turn:.3});
  const p=s.feed(moved,50);
  assert.ok(p.x>80);
  s.feed(frame({x:-.2,visibility:.1}));
  s.feed(null);s.feed(frame({x:-.15,bodyAge:330}));
  const short=s.sample(60),middle=s.sample(560),gone=s.sample(1000);
  assert.ok(Math.abs(short.x-p.x)<.1);
  assert.ok(middle.x>0&&middle.x<short.x*.65);
  still(gone);assert.equal(gone.confidence,0);
  const first=s.feed(moved,1,1050);
  assert.ok(first.x<1);
  const recovering=s.sample(30);
  assert.ok(recovering.x>0&&recovering.x<p.x*.45);
  assert.ok(s.feed(moved,30).x>80);
});

test('noisy initial measurements establish a bounded dead zone, not a drifting baseline',()=>{
  const t=TorsoTracking.create();
  for(let i=0;i<90;i++){
    const d=i%2?1:-1;
    t.observe(frame({x:d*.006,y:d*.009,roll:d*.018,turn:d*.062}),i*40,aspect);
    if(i>20)still(t.sample(i*40));
  }
  for(let i=90;i<180;i++)t.observe(frame({x:.08,roll:.11}),i*40,aspect);
  const p=t.sample(7200);
  assert.ok(p.x>50&&p.roll>.06);
});

test('bad landmarks and duplicate cached frames cannot establish a neutral pose',()=>{
  const t=TorsoTracking.create(),invalid=frame();invalid.body[1].x=NaN;
  for(let i=0;i<20;i++){
    t.observe(invalid,i*40,aspect);
    t.observe(frame({bodyAge:i*40}),i*40,aspect);
  }
  assert.equal(t.calibrated,false);
  still(t.sample(800));
  for(let i=0;i<=15;i++)t.observe(frame(),900+40*i,aspect);
  assert.ok(t.calibrated);
});
