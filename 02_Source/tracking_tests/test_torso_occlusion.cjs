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

// A hand resting on a shoulder: 21 points spread over a palm-sized patch.
function hand(x,y,size=.06){
  return Array.from({length:21},(_,i)=>({x:x+size*((i%5)/4-.5)/aspect,y:y+size*(Math.floor(i/5)/4-.5)}));
}
// Two cheek landmarks, 0.25 image heights above the shoulder centre.
function face(dx=0,dy=0){
  const f=[];
  f[234]={x:.53-.07/aspect+dx/aspect,y:.15+dy};f[454]={x:.53+.07/aspect+dx/aspect,y:.15+dy};
  return f;
}
// PoseLandmarker pulls a covered shoulder towards the hand. Model that.
function pulled(pose,s,dx,dy){
  const p=pose.body[s];
  pose.body[s]={...p,x:p.x+dx/aspect,y:p.y+dy,world:{...p.world,z:p.world.z+.08}};
  return pose;
}

test('a hand covering one shoulder does not move, tilt or turn the body',()=>{
  const s=sequence();
  for(let i=0;i<40;i++)s.feed({...frame(),face:face(),hands:[]});
  let worst={x:0,y:0,roll:0,turn:0};
  for(let i=0;i<60;i++){
    const base=frame(),r=base.body[1];
    const pose=pulled(base,1,.05*Math.sin(i*.7),.06+.03*Math.cos(i*1.3));
    pose.face=face();pose.hands=[hand(r.x,r.y)];
    const p=s.feed(pose);
    for(const k in worst)worst[k]=Math.max(worst[k],Math.abs(p[k]));
  }
  assert.ok(worst.roll<.005&&worst.turn<.005&&worst.x<1&&worst.y<1,JSON.stringify(worst));
});

test('without the correction the same frames do tilt the body',()=>{
  // Same drift, hands not passed: guards the test above against passing trivially.
  const s=sequence();
  for(let i=0;i<40;i++)s.feed(frame());
  let roll=0;
  for(let i=0;i<60;i++){
    const pose=pulled(frame(),1,.05*Math.sin(i*.7),.06+.03*Math.cos(i*1.3));
    roll=Math.max(roll,Math.abs(s.feed(pose).roll));
  }
  assert.ok(roll>.02,String(roll));
});

test('with both shoulders covered the body follows the face, not the hands',()=>{
  const s=sequence();
  for(let i=0;i<40;i++)s.feed({...frame(),face:face(),hands:[]});
  let p;
  for(let i=0;i<60;i++){
    const shift=.04*Math.min(1,i/20);
    const base=frame({x:shift}),[l,r]=base.body;
    const pose=pulled(pulled(base,0,-.04,.07),1,.05,.05);
    pose.face=face(-shift);pose.hands=[hand(l.x,l.y),hand(r.x,r.y)];
    p=s.feed(pose);
  }
  const clear=sequence();
  for(let i=0;i<40;i++)clear.feed(frame());
  const q=clear.feed(frame({x:.04}),60);
  assert.ok(Math.abs(p.x-q.x)<2&&Math.abs(p.roll)<.005,JSON.stringify([p,q]));
});

test('hands away from the shoulders leave the tracking unchanged',()=>{
  const a=sequence(),b=sequence();
  for(let i=0;i<80;i++){
    const o={x:.03*Math.sin(i*.2),roll:.08*Math.sin(i*.13)};
    const pose=frame(o),r=pose.body[1];
    const pa=a.feed({...pose,face:face(),hands:[hand(r.x-.3/aspect,r.y+.3)]}),pb=b.feed(frame(o));
    for(const k of ['x','y','roll','turn','scale'])assert.ok(Math.abs(pa[k]-pb[k])<1e-9,k);
  }
});
