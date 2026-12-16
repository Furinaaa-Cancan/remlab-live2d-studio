// node --test 02_Source/tracking_tests/test_hand_input.cjs
const test=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),vm=require('node:vm');
const HandInput=require('../hand_input.js');
const face=[];
face[234]={x:.40,y:.40};face[454]={x:.60,y:.40};
function hand(extra={}){
  const raw=Array.from({length:21},(_,i)=>({x:.4,y:i===9?.36:.5}));
  return {trackId:1,side:'Left',points:raw,raw,held:false,armEvidence:0,palmPx:75,
    fingers:Array(5).fill({reliable:true}),handednessScore:.7,...extra};
}
function replay(){
  const verify=HandInput.verifier();
  return (hands,t,body)=>verify(hands,t,1000,500,face,body).length;
}
test('a tiny persistent detection cannot start a track, even at high label confidence',()=>{
  const run=replay();
  for(let t=0;t<450;t+=30)assert.equal(run([hand({palmPx:43,handednessScore:.99})],t),0);
});
test('a matched arm or same-side visible wrist is enough on the first frame',()=>{
  assert.equal(replay()([hand({armEvidence:-.8})],33),1);
  assert.equal(replay()([hand({armEvidence:.8})],33),0);
  const wrist={x:.41,y:.5,visibility:.85};
  assert.equal(replay()([hand()],33,{4:wrist}),1);
  assert.equal(replay()([hand()],33,{5:wrist}),0);
});
test('a second view of one palm is not a pair of hands near the face',()=>{
  const other=hand({side:'Right',trackId:2});
  assert.equal(replay()([hand(),other],33),0);
  other.points[0].x=.60;
  assert.equal(replay()([hand(),other],33),2);
});
test('only nearby fresh observations confirm a weak hit, held frames expire',()=>{
  const run=replay(),held=hand({held:true,age:30});
  assert.equal(run([hand()],10),0);
  assert.equal(run([held],40),0);
  assert.equal(run([hand()],70),1);
  assert.equal(run([held],100),1);
  assert.equal(run([held],170),0);
  assert.equal(run([hand()],240),0);
  assert.equal(run([hand()],5),0);
  const far=hand();far.points[0].x=.9;
  assert.equal(run([far],35),0);
});
// Feed already-associated observations to isolate the worker scheduler and
// frame pairing. The landmark solver has its own tests in test_hands.cjs.
function create(context={}){
  const HandTracking={create:()=>({update:hands=>({hands})})};
  const code=fs.readFileSync(require.resolve('../hand_input.js'),'utf8');
  return vm.runInNewContext(code+';HandInput.create()',{HandTracking,performance,...context});
}
test('an exact frame wins over a later pose, without replacing a dedicated pose',()=>{
  const input=create();
  const body=x=>Array.from({length:17},(_,i)=>({x,y:i*.03,visibility:.9}));
  input.observeBody(body(.3),20,null,1,2);
  input.observeBody(body(.8),50,null,2,2);
  const r={candidates:[]};
  input.update(r,19,1000,500,1);
  assert.equal(r.body[0].x,.3);
  assert.equal(r.wrists.right.x,.3);
  assert.equal(r.wrists.t,19);
  const own={ownPose:true,body:body(.5).slice(11),candidates:[]};
  input.update(own,50,1000,500,2);
  assert.equal(own.body[0].x,.5);
  input.reset();
  const fresh={candidates:[]};
  input.update(fresh,55,1000,500,2);
  assert.equal(fresh.wrists,null);
  assert.equal(fresh.body,undefined);
});
test('brief losses provide only a search region, never an extra hand',()=>{
  const input=create();
  const left=hand({armEvidence:-1}),right=hand({trackId:2,side:'Right',armEvidence:1});
  right.raw.forEach(p=>p.x=.7);
  const update=(candidates,t)=>input.update({candidates},t,1000,500,t);
  assert.equal(update([left,right],10).length,2);
  assert.equal(input.pair.palms.length,2);
  assert.equal(update([left],40).length,1);
  assert.equal(update([],145).length,0);
  assert.equal(input.pair,null);
  update([left,right],180);
  input.resetHands();assert.equal(input.pair,null);
});
test('camera backpressure, recalibration and stop cannot publish stale results',async()=>{
  const input=create(),pending=[],received=[],errors=[];
  let tick,stopped=false;
  const video={videoWidth:1000,videoHeight:500,readyState:3,currentTime:1,
    requestVideoFrameCallback(cb){tick=cb;return 7},
    cancelVideoFrameCallback(id){assert.equal(id,7);stopped=true}};
  const worker={detect:v=>new Promise(ok=>pending.push([v.currentTime,ok]))};
  const stop=input.run(video,worker,h=>received.push(h),e=>errors.push(e));
  const finish=async()=>{pending.shift()[1]({candidates:[]});await new Promise(setImmediate)};
  video.currentTime=2;tick();video.currentTime=3;tick();
  assert.deepEqual(pending.map(p=>p[0]),[1]);
  input.reset();await finish();
  assert.deepEqual(pending.map(p=>p[0]),[3]);
  assert.equal(received.length,0);
  await finish();assert.equal(received.length,1);
  video.currentTime=4;tick();stop();await finish();
  assert.ok(stopped);
  assert.equal(received.length,1);
  assert.deepEqual(errors,[]);
});
test('offscreen stages keep only a wake-up callback, including after a busy frame',async()=>{
  const LiveAssets={stageVisible:true},input=create({LiveAssets});
  let tick,finish;
  const calls=[],video={videoWidth:1000,videoHeight:500,readyState:3,currentTime:1,
    requestVideoFrameCallback(cb){tick=cb;return 9},
    cancelVideoFrameCallback(){tick=null}};
  const engine={detect:v=>new Promise(resolve=>{calls.push(v.currentTime);finish=resolve})};
  const stop=input.run(video,engine,()=>{},assert.fail);
  video.currentTime=2;tick();
  LiveAssets.stageVisible=false;
  finish({candidates:[]});await new Promise(setImmediate);
  for(let i=3;i<=1000;i++){video.currentTime=i;tick()}
  assert.deepEqual(calls,[1]);
  LiveAssets.stageVisible=true;video.currentTime=1001;tick();
  assert.deepEqual(calls,[1,1001]);
  stop();finish({candidates:[]});
  assert.equal(tick,null);
});
