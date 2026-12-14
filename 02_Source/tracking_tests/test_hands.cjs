// node --test 02_Source/tracking_tests/test_hands.cjs
const test=require('node:test');
const assert=require('node:assert/strict');
const HandTracking=require('../hand_tracking.js');
const W=1280,H=720;
const tick=(s,ds,t)=>s.update(ds,t,W,H);
function sample(label='Left',x=.68,folded=[]){
  // Coordinates in centimetres. A flexed finger turns away from the palm plane.
  const q=[[0,0,0],[-3,-2,0],[-5,-4,0],[-7,-5,0],[-9,-6,0]];
  if(folded.includes(0))q.splice(1,4,[-3,-2,0],[-4,-5,0],[-2,-6,2],[0,-6,2]);
  for(let i=1;i<=4;i++){
    const u=2.5*(i-2.5),v=-8+Math.abs(i-2.5);
    q.push([u,v,0]);
    if(folded.includes(i))q.push([u,v,3],[u,v+2,3],[u,v+2,1]);
    else q.push([u,v-3,0],[u,v-5,0],[u,v-7,0]);
  }
  // Fingers curling in +Z with the thumb at negative X describe a right
  // hand seen from the back. Reflect the skeleton to make the left fixture.
  const world=q.map(([x,y,z])=>({x:(label==='Left'?-x:x)/100,y:y/100,z:z/100}));
  const points=world.map(p=>({x:x+p.x,y:.64+p.y*W/H,z:p.z}));
  return {points,world,label,score:.98,extra:false};
}
test('individual joint chains, isolated flexion and scale/rotation invariance',()=>{
  for(let j=0;j<5;j++){
    const a=sample('Left',.6,[j]),b=structuredClone(a);
    for(const p of b.world)[p.x,p.y,p.z]=[-p.z*.76,p.x*.76,-p.y*.76];
    for(const p of b.points)[p.x,p.y]=[1-p.x,1-p.y];
    const raw=HandTracking.measure(a,W,H),rot=HandTracking.measure(b,W,H);
    raw.fingers.forEach((f,i)=>{
      assert.ok(i===j?f.bend>.55:f.bend<.15,[i,f.bend]);
      assert.ok(Math.abs(f.bend-rot.fingers[i].bend)<1e-8);
    });
  }
});
test('track identity under reordering, crossing and a transient label error',()=>{
  const s=HandTracking.create();
  for(let n=0;n<=10;n++){
    const l=sample('Left',.77-n*.053),r=sample('Right',.23+n*.053,[2]);
    for(const p of r.points)p.y-=.17;
    if(n===5)l.label='Right';
    const {hands}=tick(s,n%2?[r,l]:[l,r],100+n*33);
    assert.equal(hands.length,2);
    assert.equal(hands[0].side,'Left');
    assert.equal(hands[0].raw,l.points);
    assert.equal(hands[1].raw,r.points);
    if(n===5)assert.ok(hands.every(h=>h.sideUncertain));
  }
});
test('3D flexion establishes handedness regardless of rotation, image half and model inversion',()=>{
  for(const side of ['Left','Right'])for(const yaw of [0,Math.PI*.5,Math.PI])for(const x of [.18,.82]){
    const a=sample(side,x,[1,2,3,4]);
    const c=Math.cos(yaw),s=Math.sin(yaw);
    for(const p of a.world)[p.x,p.z]=[c*p.x+s*p.z,c*p.z-s*p.x];
    a.points=a.world.map(p=>({x:x+p.x,y:.64+p.y*W/H,z:p.z}));
    a.label=side==='Left'?'Right':'Left';
    const h=tick(HandTracking.create(),[a],0).hands[0];
    assert.equal(h.side,side);
    assert.equal(h.handedness,a.label);
    assert.equal(h.sideUncertain,true);
  }
});
test('two same-label detections use flexion and confidence, never the image half',()=>{
  for(const x of [.22,.78])for(const reverse of [true,false]){
    const a=sample('Left',x,[1,2,3,4]),b=sample('Right',1-x,[1,2,3,4]);
    a.label='Right';
    const pair=(a,b)=>tick(HandTracking.create(),reverse?[a,b]:[b,a],0).hands;
    const hs=pair(a,b);
    assert.deepEqual(hs.map(h=>h.side),['Left','Right']);
    assert.ok(hs.every(h=>h.sideUncertain));
    assert.equal(hs[0].raw,a.points);
    const weak={...sample('Right',x),score:.58},strong=sample('Right',1-x);
    assert.equal(pair(weak,strong)[1].raw,strong.points);
  }
});
test('an opposed thumb in 3D corrects persistent reversed labels on straight fingers',()=>{
  const tr=HandTracking.create();
  const a=sample('Left',.2),b=sample('Right',.8);
  a.label='Right';b.label='Left';
  for(let i=0;i<5;i++)tick(tr,[a,b],i*33);
  for(const hand of [a,b]){
    hand.points[3].z=.021;
    hand.points[4].z=.033;
  }
  for(let i=5;i<15;i++){
    const hs=tick(tr,i%2?[b,a]:[a,b],i*33).hands;
    if(i>=11){
      assert.equal(hs[0].raw,a.points);
      assert.equal(hs[1].raw,b.points);
      assert.ok(hs.every(h=>h.sideUncertain));
    }
  }
});
test('single hand crosses, briefly drops and returns without switching on an unreliable label',()=>{
  const tr=HandTracking.create();
  for(let i=0;i<14;i++){
    const a=sample('Left',.8-i*.05);
    if(i===4){tick(tr,[],i*33);continue}
    if(i===5||i>=8)a.label='Right';
    if(i>=8)a.score=.55;
    const hs=tick(tr,[a],i*33).hands;
    assert.equal(hs.length,1);
    assert.equal(hs[0].side,'Left');
    if(i===5||i>=8)assert.ok(hs[0].sideUncertain);
  }
});
test('separate sequential hands do not inherit stale identity or produce an extra held hand',()=>{
  const tr=HandTracking.create();
  for(let i=0;i<5;i++)tick(tr,[sample('Left',.19)],i*33);
  tick(tr,[],155);
  const hs=tick(tr,[sample('Right',.85)],190).hands;
  assert.deepEqual(hs.map(h=>h.side),['Right']);
  tick(tr,[],500);
  assert.equal(tick(tr,[sample('Left',.85)],530).hands[0].side,'Left');
});
test('manual correction applies to exactly one visible trajectory until loss or reset',()=>{
  const tr=HandTracking.create(),a=sample('Right',.78);
  assert.equal(tr.anchor('Left'),false);
  tick(tr,[a,sample('Left',.2)],0);
  assert.equal(tr.anchor('Left'),false);
  tick(tr,[a],30);
  assert.equal(tr.anchor('unknown'),false);
  assert.equal(tr.anchor('Left'),true);
  for(let i=2;i<8;i++){
    const hs=tick(tr,[a],i*30).hands;
    assert.equal(hs.length,1);
    assert.equal(hs[0].side,'Left');
    assert.equal(hs[0].sideUncertain,false);
    assert.equal(hs[0].handedness,'Right');
  }
  const pair=tick(tr,[sample('Right',.19),a],250).hands;
  assert.equal(pair[0].raw,a.points);
  assert.deepEqual(pair.map(h=>h.side),['Left','Right']);
  tick(tr,[],280);
  assert.equal(tr.anchor('Right'),false);
  assert.equal(tick(tr,[a],510).hands[0].side,'Right');
  assert.equal(tr.anchor('Left'),true);
  tr.reset();
  assert.equal(tick(tr,[a],540).hands[0].side,'Right');
});
test('merge duplicate exposure, preserve distinct hands and reject malformed geometry',()=>{
  const s=HandTracking.create(),a=sample(),b=sample('Right',.27);
  const bad=structuredClone(b);bad.world[7].z=NaN;
  assert.equal(tick(s,[bad],0).hands.length,0);
  assert.equal(tick(s,[a,{...a,extra:true},{...b,extra:true}],30).hands.length,2);
  const tiny=sample();
  for(const p of tiny.points){p.x=.5+p.x*.18;p.y=.5+p.y*.18}
  assert.ok(HandTracking.measure(tiny,W,H).small);
  const off=sample();off.points[8].y=-.01;
  assert.equal(HandTracking.measure(off,W,H).fingers[1].reliable,false);
});
test('no indefinite ghost hand, no filter carry-over after reacquisition',()=>{
  const s=HandTracking.create();
  tick(s,[sample()],0);
  assert.equal(tick(s,[],60).hands[0].held,true);
  assert.deepEqual(tick(s,[],111).hands,[]);
  const h=tick(s,[sample('Left',.7,[0,1,2,3,4])],250).hands[0];
  assert.equal(h.instant,'fist');
  assert.equal(h.held,false);
});
test('pinch uses depth, hysteresis and dwell, not just image overlap',()=>{
  const s=HandTracking.create();
  function check(d,t){
    const a=sample();
    a.points[4]={...a.points[8]};
    a.world[4]={...a.world[8],z:d};
    return tick(s,[a],t).hands[0];
  }
  assert.equal(check(.05,0).pinch,false);
  assert.equal(check(.01,35).pinch,true);
  assert.equal(check(.01,115).gesture,'pinch');
  assert.equal(check(.021,145).pinch,true);
  assert.equal(check(.05,180).pinch,false);
});
test('per-hand calibration rejects the wrong pose and accepts sustained samples',()=>{
  const s=HandTracking.create(),open=sample(),closed=sample('Left',.68,[0,1,2,3,4]);
  function record(k,d,t){
    s.calibrate(k,t);
    let r;
    for(let i=0;i<=30;i++)r=tick(s,[d],t+i*50);
    return r.calibration.saved;
  }
  assert.deepEqual(record('open',closed,0),[]);
  assert.deepEqual(record('open',open,2000),['Left']);
  assert.deepEqual(record('closed',closed,4000),['Left']);
  assert.equal(s.profiles[0].closed.length,5);
  assert.equal(s.profiles[1].closed,undefined);
});
test('stationary fingertip jitter is damped and a fast excursion follows promptly',()=>{
  const s=HandTracking.create(),xs=[];
  for(let i=0;i<40;i++){
    const a=sample();a.points[8].x+=(i%2?2:-2)/W;
    xs.push(tick(s,[a],i*33).hands[0].points[8].x);
  }
  const steady=xs.slice(10);
  assert.ok((Math.max(...steady)-Math.min(...steady))*W<2);
  const a=sample('Left',.78);
  assert.ok(Math.abs(tick(s,[a],1320).hands[0].points[8].x-a.points[8].x)*W<6);
});

test('crossed shoulder-elbow-wrist chains overrule confidently reversed palm labels',()=>{
  const l=sample('Left',.27),r=sample('Right',.73);
  l.label='Right';r.label='Left';
  const joint=(x,y)=>({x,y,visibility:.98});
  const body=[joint(.70,.72),joint(.30,.72),joint(.58,.86),joint(.42,.86),
    joint(.27,.64),joint(.73,.64)];
  const observe=(pose,age=0)=>tick(HandTracking.create(),
    [r,l].map(d=>({...d,body:pose,bodyAge:age})),1).hands;
  const [left,right]=observe(body);
  assert.equal(left.raw,l.points);assert.equal(right.raw,r.points);
  assert.ok(left.armEvidence<-.9 && right.armEvidence>.9);
  const overlapping=body.slice(0,4).concat([joint(.48,.64),joint(.48,.64)]);
  for(const pair of [observe(body,160),observe(overlapping),observe(body.map(p=>({...p,visibility:.1})))])
    assert.ok(pair.every(h=>!h.armEvidence));
});
test('a single palm stays on its trajectory despite a sustained label and apparent arm reversal',()=>{
  const tr=HandTracking.create(),joint=(x,y)=>({x,y,visibility:.99});
  const ids=new Set();
  for(let i=0;i<64;i++){
    const x=.18+.02*Math.min(i,63-i),a=sample('Left',x);
    // Simulate Pose mistaking whichever wrist is nearest for the moving
    // hand, with a spurious palm classification after it turns edge on.
    a.body=[joint(.70,.38),joint(.30,.38),joint(.76,.57),joint(.24,.57),
      joint(.72,.64),joint(.28,.64)];
    a.bodyAge=12;
    if(i>=6){
      a.label='Right';
      for(const p of a.points)p.x=x+(p.x-x)*.18;
    }
    const {hands}=tick(tr,[a],i*33);
    assert.equal(hands.length,1);
    const h=hands[0];
    assert.equal(h.side,'Left');
    assert.equal(h.body,a.body);
    assert.equal(h.bodyAge,12);
    if(i===6)assert.ok(h.armEvidence>.8);
    ids.add(h.trackId);
  }
  assert.equal(ids.size,1);
});
test('same wrist detected with opposite labels in one pass or across exposures is a single hand',()=>{
  for(const extra of [true,false]){
    const tr=HandTracking.create(),a=sample('Left',.35),b=structuredClone(a);
    b.extra=extra;b.label='Right';
    // Single-hand stress capture: wrist within .24 palm widths, second
    // skeleton shorter, opposite labels, fingertips about .5 widths apart.
    for(const p of b.points){p.x+=.006;p.y=.64+(p.y-.64)*.72}
    const h=tick(tr,[a,b],0).hands;
    assert.deepEqual(h.map(h=>h.side),['Left']);
    const other=sample('Right',.75);other.extra=true;
    const pair=tick(tr,[a,b,other],33).hands;
    assert.equal(pair.length,2);
    assert.equal(pair[0].raw,a.points);
    assert.equal(pair[1].raw,other.points);
    assert.notEqual(pair[0].trackId,pair[1].trackId);
    const solo=tick(tr,[a],66).hands;
    assert.deepEqual(solo.map(h=>h.trackId),[pair[0].trackId]);
    assert.deepEqual(tick(tr,[],99).hands.map(h=>h.trackId),[pair[0].trackId]);
  }
});
test('a second fit on the same arm cannot become the opposite hand',()=>{
  const joint=(x,y)=>({x,y,visibility:.99});
  const body=[joint(.7,.36),joint(.3,.36),joint(.72,.5),joint(.28,.5),
    joint(.72,.64),joint(.28,.64)];
  const a=sample('Right',.28),b=sample('Left',.31);
  a.body=b.body=body;
  const hs=tick(HandTracking.create(),[a,b],0).hands;
  assert.equal(hs.length,1);
  assert.equal(hs[0].side,'Right');
  const collapsed=body.slice();
  collapsed[3]=collapsed[5];
  assert.equal(HandTracking.measure({...a,body:collapsed},W,H).arm,0);
});
test('track IDs survive anchor and hold, reset and a new hand at the same place get new IDs',()=>{
  const tr=HandTracking.create(),a=sample('Right',.45);
  const first=tick(tr,[a],0).hands[0];
  assert.ok(Number.isInteger(first.trackId));
  assert.ok(tr.anchor('Left'));
  const corrected=tick(tr,[a],33).hands[0];
  assert.equal(corrected.side,'Left');
  assert.equal(corrected.trackId,first.trackId);
  assert.equal(tick(tr,[],66).hands[0].trackId,first.trackId);
  tr.reset();
  const next=tick(tr,[a],0).hands[0];
  assert.ok(next.trackId>first.trackId);
  tick(tr,[a],33);tick(tr,[a],66);tick(tr,[],99);
  const replacement=tick(tr,[sample('Left',.45)],132).hands;
  assert.equal(replacement.length,1);
  assert.equal(replacement[0].side,'Left');
  assert.ok(replacement[0].trackId>next.trackId);
});
test('a fist on its Pose arm keeps its ID and side through misread labels and short dropouts',()=>{
  // Two fists seen knuckles-on, as when holding something at the chest.
  // Pose puts the right wrist on the image left and the left one opposite.
  const joint=(x,y)=>({x,y,visibility:.99});
  const body=[joint(.7,.36),joint(.3,.36),joint(.72,.5),joint(.28,.5),joint(.72,.64),joint(.28,.64)];
  const fist=[0,1,2,3,4],on=d=>({...d,body,bodyAge:0});
  const right=on(sample('Right',.28,fist)),left=on(sample('Left',.72,fist));
  // The right fist read as a left hand: label and depth both mirrored.
  const misread=on(sample('Left',.28,fist));
  const tr=HandTracking.create(),side=(hs,s)=>hs.find(h=>h.side===s&&!h.held);
  let hs=tick(tr,[right,left],0).hands;
  const a=side(hs,'Right').trackId,b=side(hs,'Left').trackId;
  for(let i=1;i<6;i++)tick(tr,[right],i*33);
  tick(tr,[],198);
  // Re-detected after a dropped frame with the other label: still the right fist.
  hs=tick(tr,[misread],231).hands;
  assert.equal(hs.length,1);
  assert.equal(hs[0].side,'Right');
  assert.equal(hs[0].trackId,a);
  for(let i=8;i<12;i++)assert.equal(side(tick(tr,[i%2?misread:right],i*33).hands,'Right').trackId,a);
  // The left fist, seen again 396 ms later on the same arm, is the same hand.
  hs=tick(tr,[right,left],396).hands;
  assert.equal(side(hs,'Left').trackId,b);
  assert.equal(side(hs,'Right').trackId,a);
  // A track is not kept indefinitely.
  for(let i=13;i<30;i++)tick(tr,[right],i*33);
  assert.notEqual(side(tick(tr,[right,left],990).hands,'Left').trackId,b);
});

test('two hands on opposite Pose arms correct the side a lone, misread hand took',()=>{
  const joint=(x,y)=>({x,y,visibility:.99});
  const body=[joint(.7,.36),joint(.3,.36),joint(.72,.5),joint(.28,.5),joint(.72,.64),joint(.28,.64)];
  const fist=[0,1,2,3,4],on=d=>({...d,body,bodyAge:0});
  const misread=on(sample('Left',.28,fist)),left=on(sample('Left',.72,fist));
  const tr=HandTracking.create();
  // Alone, a clear left-hand reading overrules the nearest Pose wrist.
  for(let i=0;i<8;i++)assert.equal(tick(tr,[misread],i*33).hands[0].side,'Left');
  const pair=tick(tr,[misread,left],264).hands;
  assert.equal(pair.find(h=>h.raw===misread.points).side,'Right');
  assert.equal(pair.find(h=>h.raw===left.points).side,'Left');
  // With the left hand just seen on the left arm, the misread one stays right.
  for(let i=9;i<20;i++){
    const hs=tick(tr,[misread],i*33).hands;
    assert.equal(hs.length,1);
    assert.equal(hs[0].side,'Right');
  }
});

test('a strong one-frame contradiction cannot flip a provisional low-confidence track',()=>{
  const tr=HandTracking.create(),a=sample('Left',.64);
  const id=tick(tr,[{...a,score:.62}],0).hands[0].trackId;
  const h=tick(tr,[{...a,label:'Right',score:.999}],33).hands[0];
  assert.equal(h.side,'Left');
  assert.equal(h.trackId,id);
  assert.ok(h.sideUncertain);
  assert.equal(tick(tr,[a],66).hands[0].side,'Left');
});
test('weak votes alone cannot lock a wrong side permanently',()=>{
  const tr=HandTracking.create(),a=sample('Left',.42);
  for(let i=0;i<30;i++)tick(tr,[{...a,label:'Right',score:.61}],i*33);
  let h;
  for(let i=30;i<36;i++)h=tick(tr,[a],i*33).hands[0];
  assert.equal(h.side,'Left');
});
test('a clearer palm crop settles a narrow single-hand start without replacing joint coordinates',()=>{
  for(const side of ['Right','Left']){
    const tr=HandTracking.create();
    for(let i=0;i<30;i++){
      const a=sample(side,.20+i*.02);
      a.label=side==='Left'?'Right':'Left';
      a.score=.79;
      if(i<4)a.review={label:side,score:.95};
      const hs=tick(tr,[a],33*i).hands;
      assert.equal(hs.length,1);
      assert.equal(hs[0].side,side);
      assert.equal(hs[0].raw,a.points);
      assert.equal(hs[0].world,a.world);
    }
  }
  const h=sample('Right');
  for(const score of [.54,.84,.99]){
    const a={...h,review:{label:'Left',score}};
    assert.equal(tick(HandTracking.create(),[a],0).hands[0].side,'Right');
  }
});
test('both IDs cross an overlapping wrist even when Pose only resolves one arm',()=>{
  const tr=HandTracking.create(),joint=(x,y)=>({x,y,visibility:.99});
  let ids;
  for(let i=0;i<=12;i++){
    const a=sample('Left',.2+i*.05),b=sample('Right',.8-i*.05);
    if(i===6){
      a.body=b.body=[joint(.72,.38),joint(.32,.38),joint(.66,.55),joint(.25,.59),
        joint(.5,.64),joint(.16,.72)];
    }
    const hs=tick(tr,i%2?[b,a]:[a,b],i*33).hands;
    assert.equal(hs.length,2);
    if(!ids)ids=hs.map(h=>h.trackId);
    assert.deepEqual(hs.map(h=>h.trackId),ids);
    assert.equal(hs[0].raw,a.points);
    assert.equal(hs[1].raw,b.points);
  }
});
test('severe flat-hand foreshortening does not replace the true wrist by a half-hand fit',()=>{
  for(const reverse of [false,true]){
    const tr=HandTracking.create(),a=sample('Left',.36);
    for(let i=0;i<=10;i++){
      const whole=structuredClone(a);
      for(const p of whole.points){
        const x=p.x-.36;p.x=.20+i*.045+(p.y-.64)*H/W;p.y=.58-x*.38*W/H;
      }
      const partial=structuredClone(whole);
      partial.points[0].x-=.043;
      for(const j of [5,9,13,17])partial.points[j].x-=.02;
      const input=reverse?[whole,partial]:[partial,whole];
      const {hands}=tick(tr,i?input:[whole],i*33);
      assert.equal(hands.length,1);
      assert.equal(hands[0].raw,whole.points);
    }
  }
});
test('palms pressed together stay two hands; one hand fitted twice stays one',()=>{
  // Prayer seen from the front: each hand turned 75 degrees towards the
  // other, corresponding joints a palm's thickness (2 cm) apart.
  function pressed(gap){
    const a=75*Math.PI/180;
    return ['Right','Left'].map((label,i)=>{
      const d=sample(label,.5),s=i?-1:1;
      for(const p of d.world)[p.x,p.z]=[Math.cos(a)*p.x+s*Math.sin(a)*p.z,-s*Math.sin(a)*p.x+Math.cos(a)*p.z];
      d.points=d.world.map(p=>({x:.5+p.x-s*gap/2,y:.64+p.y*W/H,z:p.z}));
      return d;
    });
  }
  const joint=(x,y)=>({x,y,visibility:.99});
  const together=[joint(.62,.3),joint(.38,.3),joint(.6,.55),joint(.4,.55),joint(.505,.66),joint(.495,.66)];
  const apart=[joint(.62,.3),joint(.38,.3),joint(.66,.55),joint(.34,.55),joint(.7,.75),joint(.49,.66)];
  const [r,l]=pressed(.02);
  assert.ok(HandTracking.measure(r,W,H).size>0);
  const both=tick(HandTracking.create(),[{...r,body:together},{...l,body:together}],0).hands;
  assert.deepEqual(both.map(h=>h.side).sort(),['Left','Right']);
  // Pose shows the other arm hanging away: a mirrored second fit of one hand.
  assert.equal(tick(HandTracking.create(),[{...r,body:apart},{...l,body:apart}],0).hands.length,1);
  // Without Pose, two tracks that came together stay separate.
  const tr=HandTracking.create();
  for(let n=0;n<=12;n++){
    const g=.02+Math.max(0,.2-n*.025),[a,b]=pressed(g);
    assert.equal(tick(tr,[a,b],n*33).hands.length,2,`frame ${n}`);
  }
  // A copy that coincides joint for joint is still one hand.
  const copy=structuredClone(r);for(const p of copy.points)p.x+=.002;
  assert.equal(tick(HandTracking.create(),[{...r,body:together},{...copy,extra:true,body:together}],0).hands.length,1);
  // The detector misses one pressed hand and fits the other twice, the
  // copy shifted, its wrist slid into the palm and labelled as the missed
  // hand. Both wrists are at the pair, but both fits continue the left
  // track: the right track must not jump onto the left hand.
  const pair=HandTracking.create(),body=[...together.slice(0,4),joint(.53,.66),joint(.47,.66)];
  let t=0;
  for(let n=0;n<20;n++,t+=33){const [a,b]=pressed(.06);tick(pair,[{...a,body},{...b,body}],t)}
  const [,left]=pressed(.06),size=HandTracking.measure(left,W,H).size,twice=structuredClone(left),q=twice.points;
  const cx=(q[5].x+q[9].x+q[13].x+q[17].x)/4,cy=(q[5].y+q[9].y+q[13].y+q[17].y)/4;
  for(const p of q){p.x+=.1*size/W;p.y+=.05*size/H}
  q[0]={...q[0],x:q[0].x+.3*(cx-q[0].x),y:q[0].y+.3*(cy-q[0].y)};
  twice.label='Right';
  const seen=tick(pair,[{...left,body},{...twice,body}],t).hands;
  assert.deepEqual(seen.map(h=>h.side),['Left']);
});

test('palms closing fast across a dropped frame meet instead of passing each other',()=>{
  // Extrapolated past the point where they meet, two closing hands always
  // look as if they had passed; pressed together, that swaps their tracks.
  const {W:w,H:h,frames}=require('./meet_palms.json');
  const P=a=>a.map(([x,y,z])=>({x,y,z}));
  const tr=HandTracking.create();
  let onFirst=null;
  for(const f of frames){
    const hands=tr.update(f.candidates.map(c=>({...c,points:P(c.points),world:P(c.world)})),f.t,w,h).hands.filter(x=>!x.held);
    if(hands.length!==2)continue;
    const d=(x,k)=>Math.hypot(x.raw[0].x-f.wrists[k][0],x.raw[0].y-f.wrists[k][1]);
    const id=d(hands[0],0)+d(hands[1],1)<d(hands[0],1)+d(hands[1],0)?hands[0].trackId:hands[1].trackId;
    onFirst??=id;
    assert.equal(id,onFirst,`tracks swapped at ${f.t} ms`);
  }
  assert.ok(onFirst!=null);
});
