// node --test 02_Source/tracking_tests/test_face_channels.cjs
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const Tracking=vm.runInNewContext(fs.readFileSync(path.join(__dirname,'../tracking.js'),'utf8')+';Tracking');
const sides=['blinkLeft','blinkRight','browLeft','browRight','smileLeft','smileRight'];

// Isolate the score path. Tests with real geometry are in test_face_calibration.
function rig(options={},rest={},restYaw=0){
  const tr=Tracking.create({calibrateMs:0,...options});
  let t=0;
  function feed(scores,n=1,yaw=0){
    const a=-yaw*Math.PI/180,c=Math.cos(a),s=Math.sin(a);
    const categories=Object.entries(scores||{}).map(([categoryName,score])=>({categoryName,score}));
    const result=scores?{faceLandmarks:[[{}]],faceBlendshapes:[{categories:[{categoryName:'_neutral',score:0},...categories]}],
      facialTransformationMatrixes:[{data:[c,0,-s,0,0,1,0,0,s,0,c,0,0,0,-35,1]}]}:null;
    let out;
    for(let i=0;i<n;i++)out=tr.update(result,t+=33);
    return out;
  }
  feed(rest,8,restYaw);
  return {tr,feed};
}

test('a short lead stays synchronized, a sustained wink preserves the person’s left or right',()=>{
  for(const side of ['Left','Right']){
    const other=side==='Left'?'Right':'Left',r=rig(),scores={['eyeBlink'+side]:.9};
    const brief=r.feed(scores,3).face;
    assert.equal(brief.blinkLeft,brief.blinkRight);
    assert.equal(brief.wink,0);
    const held=r.feed(scores,16).face;
    assert.ok(held['blink'+side]>.98&&held['blink'+other]<.02);
    assert.ok(held.wink>.98&&held.blink<.02);
    const shut=r.feed({eyeBlinkLeft:.9,eyeBlinkRight:.9}).face;
    assert.ok(shut.blinkRight>.98&&shut.blinkLeft>.98);
  }
});

test('full synchronization and side-view assistance still override the far lid',()=>{
  const forced=rig({sync:1}).feed({eyeBlinkLeft:.95},20).face;
  assert.equal(forced.blinkLeft,forced.blinkRight);
  assert.equal(forced.wink,0);
  const turned=rig().feed({eyeBlinkLeft:.95},20,-29).face;
  assert.equal(turned.blinkLeft,0);
  assert.equal(turned.blinkRight,0);
});

test('brows and smile corners retain their own magnitudes and share face gain',()=>{
  const r=rig(),d={browOuterUpLeft:.38,mouthSmileRight:.52};
  const f=r.feed(d,60).face;
  assert.ok(f.browLeft>.85&&f.smileRight>.85);
  assert.equal(f.browRight,0);assert.equal(f.smileLeft,0);
  assert.ok(f.smile>0&&f.brow_up>0);
  r.tr.tune({face:0});
  const reset=r.feed(d,60).face;
  assert.ok(reset.smileRight<.01&&reset.browLeft<.01);
});

test('side-view assist also protects brows and lips when quick calibration began turned',()=>{
  const r=rig({}, {},-30),scores={browOuterUpLeft:.6,mouthSmileRight:.7};
  const out=r.feed(scores,40,-30);
  assert.ok(Math.abs(out.yaw)<1e-6);
  assert.equal(out.face.browLeft,out.face.browRight);
  assert.equal(out.face.smileLeft,out.face.smileRight);
  r.tr.tune({assist:false});
  const free=r.feed(scores,40,-30).face;
  assert.ok(free.browLeft-free.browRight>.9&&free.smileRight-free.smileLeft>.9);
});

test('all six side channels hold then fade on loss and recover without stale values',()=>{
  const r=rig();
  const values=r.feed({eyeBlinkLeft:.9,browOuterUpRight:.7,mouthSmileLeft:.85},40).face;
  const held=r.feed(null,12).face,fade=r.feed(null,22).face,lost=r.feed(null,22).face;
  for(const key of sides){
    assert.equal(held[key],values[key]);
    if(values[key]>0)assert.ok(fade[key]<values[key]&&fade[key]>0);
    assert.equal(lost[key],0);
  }
  const reacquired=r.feed({},2).face;
  for(const key of sides)assert.equal(reacquired[key],0);
});

test('gaze correction receives centered offsets before the enhanced dead zone and curve',()=>{
  const {tr,feed}=rig({},{eyeLookOutLeft:.2,eyeLookDownRight:.2});
  const scores={eyeLookOutLeft:.6,eyeLookDownRight:.4};
  let count=0;
  assert.ok(tr.setGazeMap((x,y)=>{
    assert.ok(Math.abs(x+22)<1e-6&&Math.abs(y+11)<1e-6);
    count++;return [3,-70];
  }));
  feed(scores);
  const {curveIn,target}=tr.debug();
  assert.equal(curveIn.gazeX,.03);assert.equal(curveIn.gazeY,.7);
  assert.equal(target.gazeX,0);
  assert.equal(target.gazeY,-100*tr.curve('gaze',.7));
  tr.tune({enhanced:false});feed(scores);assert.equal(count,1);
  tr.tune({enhanced:true});tr.setGazeMap(()=>[Infinity,NaN]);feed(scores);
  assert.ok(Math.abs(tr.debug().curveIn.gazeX-.22)<1e-6);
  assert.equal(tr.setGazeMap('bad'),false);
  assert.ok(tr.setGazeMap(null));feed(scores);
  assert.ok(Math.abs(tr.debug().curveIn.gazeY-.11)<1e-6);
});
