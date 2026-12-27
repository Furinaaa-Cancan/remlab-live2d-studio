// node --test 02_Source/tracking_tests/test_capture_lifecycle.cjs
// Synthetic cameras and model outputs. No device or network access.
const test=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),vm=require('node:vm');
const read=name=>fs.readFileSync(require.resolve('../'+name+'.js'),'utf8');
const flush=()=>new Promise(setImmediate);

test('camera pacing ignores warm-up spikes, backs off in stages and recovers',()=>{
  const boot=read('capture_boot');
  const source=boot.slice(boot.indexOf('function capturePacing()'),boot.indexOf('const pacing='));
  let now=0;
  const pace=vm.runInNewContext(source+';capturePacing()',{performance:{now:()=>now}});
  function report(n,cost,period=33.33){
    for(let i=0;i<n;i++){now+=period;pace.observe(cost,period,true)}
  }
  report(1,350);report(20,18);
  assert.ok(!pace.limitDraw);
  report(10,60);
  assert.ok(pace.limitDraw);
  assert.ok(!pace.skip(1,false)&&!pace.skip(1,true));
  report(25,60);
  const skipFace=pace.skip(2,false);
  assert.notEqual(pace.skip(2,true),skipFace);
  assert.equal(pace.skip(2,false),skipFace);
  assert.notEqual(pace.skip(3,false),skipFace);
  report(85,15);
  assert.ok(!pace.limitDraw);
  report(50,64);
  assert.ok(pace.limitDraw);
  now+=500;pace.observe(10,33,false);
  assert.ok(!pace.active&&!pace.limitDraw);
  report(50,52,66.67);
  assert.ok(!pace.limitDraw);
  pace.reset();assert.ok(!pace.active);
});

test('a delayed GPU snapshot cannot escape a stopped or hidden camera',async()=>{
  const timers=[],sent=[],released=[];
  let tick,now=500;
  const LiveAssets={stageVisible:true,pacing:{active:true,skip:()=>false}};
  const video={readyState:3,videoWidth:1280,videoHeight:720,currentTime:1,
    requestVideoFrameCallback(cb){tick=cb;return 1},cancelVideoFrameCallback(){}};
  class Worker{
    postMessage(data){
      if(data.type==='init')queueMicrotask(()=>this.onmessage({data:{type:'ready',delegate:'GPU'}}));
      else sent.push(data);
    }
    terminate(){}
  }
  const engine=vm.runInNewContext(read('face_engine')+';FaceEngine.create({bytes:async()=>new ArrayBuffer(1)})',{
    Worker,URL,Blob,AbortController,LiveAssets,performance:{now:()=>now},
    setTimeout:(cb,ms)=>{if(ms<=33)timers.push(cb)},clearTimeout(){},
    createImageBitmap:async v=>{const t=v.currentTime;return {close:()=>released.push(t)}}
  });
  await engine.load();
  engine.start(video,assert.fail);tick();await flush();
  engine.stop();engine.start(video,assert.fail);
  timers.shift()();await flush();
  now+=34;video.currentTime=2;tick();await flush();
  LiveAssets.stageVisible=false;timers.shift()();await flush();
  assert.deepEqual(released,[1,2]);assert.equal(sent.length,0);
  LiveAssets.stageVisible=true;now+=34;video.currentTime=3;tick();await flush();
  timers.shift()();await flush();
  assert.equal(sent.length,1);engine.close();
});

test('a callback dequeued before stop cannot duplicate the next camera loop',async()=>{
  let worker,n=0;
  const callbacks=new Map(),frames=[],seen=[],LiveAssets={stageVisible:true};
  const video={readyState:3,videoWidth:1280,videoHeight:720,currentTime:1,
    requestVideoFrameCallback(cb){callbacks.set(++n,cb);return n},
    cancelVideoFrameCallback(id){callbacks.delete(id)}};
  function tick(t){
    video.currentTime=t;
    const [id,cb]=callbacks.entries().next().value;
    callbacks.delete(id);cb();
  }
  class Worker{
    constructor(){worker=this}
    terminate(){}
    postMessage(data){
      if(data.type==='init')queueMicrotask(()=>this.onmessage({data:{type:'ready',delegate:'GPU'}}));
      else frames.push(data);
    }
  }
  const engine=vm.runInNewContext(read('face_engine')+';FaceEngine.create({bytes:async()=>new ArrayBuffer(1)})',{
    Worker,URL,Blob,performance,LiveAssets,AbortController,setTimeout,clearTimeout,createImageBitmap:async()=>({close(){}})
  });
  await engine.load();
  const start=()=>engine.start(video,(r,t,ms,frame)=>seen.push([frame,r.faceBlendshapes[0].categories[0].categoryName]));
  const reply=(id,names)=>worker.onmessage({data:{type:'result',id,face:true,pts:[],scores:[1],names,ms:5}});
  start();tick(1);await flush();
  const old=callbacks.get(n);
  engine.stop();start();old();
  assert.equal(callbacks.size,1);
  // The worker transmits its category names only on its first detection.
  reply(frames[0].id,['jawOpen']);
  assert.deepEqual(seen,[]);
  tick(2);await flush();
  for(let i=3;i<=1000;i++)tick(i);
  assert.equal(frames.length,2);
  reply(frames[1].id);await flush();
  assert.equal(frames.length,3);
  reply(frames[2].id);await flush();
  assert.deepEqual(seen,[[2,'jawOpen'],[1000,'jawOpen']]);
  tick(1001);await flush();tick(1002);
  LiveAssets.stageVisible=false;
  reply(frames[3].id);tick(1003);await flush();
  assert.equal(frames.length,4);
  LiveAssets.stageVisible=true;
  tick(1004);await flush();
  assert.equal(frames.length,5);
  for(let i=0;i<100;i++){
    const old=callbacks.get(n);
    engine.stop();start();old();
    assert.equal(callbacks.size,1);
  }
  engine.close();assert.equal(callbacks.size,0);
});

test('close aborts pending loads and releases a warm model before restoring the page',async()=>{
  let release,stopped=0,fail=false;
  const workers=[],pending=new Promise(resolve=>{release=resolve});
  const bytes=async()=>{await pending;if(fail)throw Error('offline');return new ArrayBuffer(1)};
  class Worker{
    constructor(){workers.push(this)}
    postMessage(){}
    terminate(){stopped++}
    ready(){this.onmessage({data:{type:'ready',delegate:'GPU'}})}
  }
  const engine=vm.runInNewContext(read('face_engine')+';FaceEngine.create({bytes})',{
    bytes,Worker,URL,Blob,AbortController,setTimeout,clearTimeout
  });
  const stats=engine.stats;
  const waiting=engine.load();
  assert.equal(engine.load(),waiting);
  engine.close();
  await assert.rejects(waiting,{name:'AbortError'});
  release();await flush();
  assert.equal(workers.length,0);
  fail=true;await assert.rejects(engine.load(),/offline/);fail=false;
  const init=engine.load();await flush();
  engine.close();await assert.rejects(init,{name:'AbortError'});
  assert.equal(stopped,1);
  for(let i=1;i<=3;i++){
    const ready=engine.load();await flush();
    workers[i].ready();await ready;await engine.load();
    assert.equal(workers.length,i+1);
    assert.equal(engine.stats.mode,'worker');
    engine.close();engine.close();
    assert.equal(stopped,i+1);
    assert.equal(engine.stats,stats);
    assert.equal(stats.mode,'');
  }
});

test('a slow main-thread fallback closes its old model even if the page has already resumed',async()=>{
  const bundle='data:text/javascript,'+encodeURIComponent(`
    export const pending=[];
    export let closed=0;
    export const FaceLandmarker={createFromOptions:()=>new Promise(resolve=>{
      pending.push(()=>resolve({close(){closed++}}));
    })};
  `);
  const model=await import(bundle);
  class Blob{constructor([src]){this.src=src}}
  const URL={createObjectURL:blob=>blob.src,revokeObjectURL(){}};
  const bytes=async id=>id==='mp-bundle'?bundle:new ArrayBuffer(1);
  const engine=new Function('URL','Blob','bytes',read('face_engine')+
    ';return FaceEngine.create({bytes,force:"main"})')(URL,Blob,bytes);
  const first=engine.load();await flush();
  engine.close();await assert.rejects(first,{name:'AbortError'});
  const second=engine.load();await flush();
  assert.equal(model.pending.length,2);
  model.pending[1]();await second;
  model.pending[0]();await flush();
  assert.equal(engine.mode,'main');assert.equal(model.closed,1);
  engine.close();assert.equal(model.closed,2);
});

// Exercise the actual worker on two monotonic clocks with synthetic models.
async function handWorker(models){
  const bundle='data:text/javascript,'+encodeURIComponent(models);
  let now=2000,capture=0,transfer=0,closed=0;
  const clock=timeOrigin=>({timeOrigin,now:()=>now-timeOrigin});
  class Blob{constructor([src]){this.src=src}}
  const URL={createObjectURL:blob=>blob.src,revokeObjectURL(){}};
  class OffscreenCanvas{getContext(){return {drawImage(){}}}}
  class Worker{
    constructor(src){
      const self=this.scope={postMessage:data=>queueMicrotask(()=>this.onmessage({data}))};
      new Function('self','URL','Blob','performance','OffscreenCanvas','importScripts',src)(
        self,URL,Blob,clock(1500),OffscreenCanvas,()=>{});
    }
    postMessage(data){
      if(data.bitmap)now+=transfer;
      this.scope.onmessage({data});
    }
    terminate(){}
  }
  const engine=vm.runInNewContext(read('hand_engine')+';HandEngine.create()',{
    Worker,URL,Blob,performance:clock(1000),
    document:{getElementById:()=>({dataset:{src:true}})},
    window:{LiveAssets:{read:id=>id==='mp-bundle'?bundle:new ArrayBuffer(1)}},
    createImageBitmap:async()=>{
      now+=capture;
      return {width:640,height:480,close(){closed++}};
    }
  });
  await engine.load();
  await flush();
  return {
    get closed(){return closed},
    close:engine.close,
    run(dt,options,snap=0,delivery=0){
      now+=dt;capture=snap;transfer=delivery;
      return engine.detect({},now-1000,options);
    }
  };
}

test('snapshot and transport latency spend the hand budget before optional inferences',async()=>{
  const engine=await handWorker(`
    export const HandLandmarker={createFromOptions:async()=>({detectForVideo:()=>({landmarks:[]})})};
    export const PoseLandmarker={createFromOptions:async()=>({})};
  `);
  async function run(snap,delivery,budget){
    const result=await engine.run(150,{budget},snap,delivery);
    assert.equal(result.base,0);
    return result.retry;
  }
  assert.equal(await run(2,2,40),true);
  assert.equal(await run(45,1,40),false);
  assert.equal(await run(1,45,40),false);
  assert.equal(await run(2,2,40),true);
  assert.equal(await run(45,45,undefined),true);
  assert.equal(engine.closed,5);
  engine.close();
});

test('a stream of late poses cannot suppress independent arm checks indefinitely',async()=>{
  const engine=await handWorker(`
    const pts=Array(33).fill({x:.5,y:.4});
    export const HandLandmarker={createFromOptions:async()=>({detectForVideo:()=>({
      landmarks:[pts,pts],worldLandmarks:[pts,pts],
      handedness:['Left','Right'].map(categoryName=>[{categoryName,score:.9}])
    })})};
    export const PoseLandmarker={createFromOptions:async()=>({detectForVideo:()=>({landmarks:[pts]})})};
  `);
  let t=1000;
  const frame=age=>{
    t+=33;
    return engine.run(33,{assist:false,body:{t:t-age,pts:Array(9).fill({x:.2,y:.3})}});
  };
  const good=await frame(33);
  assert.equal(good.body[0].x,.2);
  assert.equal(good.ownPose,false);
  await frame(66);
  assert.equal((await frame(99)).body,undefined); // Allow a single late frame.
  for(let i=0;i<90;i++){
    const r=await frame(100+33*(i%3));
    if(i<3)continue; // Allow time for the previous good sample to expire.
    assert.ok(r.ownPose && r.bodyAge<95);
    assert.equal(r.body[0].x,.5);
  }
  const recovered=await frame(12);
  assert.equal(recovered.ownPose,false);
  assert.equal(recovered.body[0].x,.2);
  engine.close();
});

test('an extra probe gets the frame the model saw, never queues and never outlives its switch',async()=>{
  let n=0;
  const workers=[],callbacks=new Map(),seen=[],closed=[],LiveAssets={stageVisible:true};
  const video={readyState:3,videoWidth:640,videoHeight:480,currentTime:1,
    requestVideoFrameCallback(cb){callbacks.set(++n,cb);return n},
    cancelVideoFrameCallback(id){callbacks.delete(id)}};
  const tick=async t=>{
    video.currentTime=t;
    const [id,cb]=callbacks.entries().next().value;
    callbacks.delete(id);cb();await flush();
  };
  class Worker{
    constructor(){this.sent=[];workers.push(this)}
    terminate(){this.dead=true}
    postMessage(data){
      if(data.type==='init')queueMicrotask(()=>this.onmessage({data:{type:'ready',delegate:'GPU'}}));
      else this.sent.push(data);
    }
  }
  let images=0;
  const engine=vm.runInNewContext(read('face_engine')+';FaceEngine.create({bytes:async()=>new ArrayBuffer(1)})',{
    Worker,URL,Blob,performance,LiveAssets,AbortController,setTimeout,clearTimeout,
    createImageBitmap:async()=>{const id=++images;return {id,close(){closed.push(id)}}}
  });
  await engine.load();
  const [face]=workers;
  // The worker returns the bitmap only when the page asked to keep it.
  const reply=()=>{
    const {id,keep,bitmap}=face.sent.at(-1),names=face.sent.length===1?['jawOpen']:undefined;
    if(!keep)bitmap.close();
    face.onmessage({data:{type:'result',id,face:true,pts:new Float32Array(9),scores:[1],names,ms:5,
      mat:new Float32Array(16),bitmap:keep?bitmap:undefined}});
  };
  engine.start(video,r=>seen.push(r.extra));
  await tick(1);reply();
  assert.deepEqual(seen,[undefined]);
  assert.equal(workers.length,1);
  engine.probe('()=>()=>1');
  const probe=workers[1];
  await tick(2);reply();
  assert.equal(probe.sent.length,1);
  assert.equal(probe.sent[0].bitmap.id,2);
  // Busy: the next frame goes to the model alone and its image is released.
  await tick(3);reply();
  assert.equal(probe.sent.length,1);
  assert.deepEqual(closed,[1,3]);
  probe.onmessage({data:{px:[1]}});
  await tick(4);reply();
  assert.deepEqual(seen.at(-1),{px:[1]});
  assert.equal(probe.sent.length,2);
  // Switched off with a frame in flight: the image is released, not leaked.
  probe.onmessage({data:{px:[2]}});
  await tick(5);engine.probe(null);reply();
  assert.ok(probe.dead);
  assert.equal(seen.at(-1),undefined);
  assert.deepEqual(closed,[1,3,5]);
  engine.close();
});
