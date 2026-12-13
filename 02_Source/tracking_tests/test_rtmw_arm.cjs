// Exercise the same snapshot, arm association and shutdown as the offline
// player. Replace model outputs only. Image replay lives in check_pose_cv.py.
const test=require('node:test');
const assert=require('node:assert/strict');
const vm=require('node:vm'),fs=require('node:fs'),path=require('node:path');
const source=fs.readFileSync(path.join(__dirname,'../rtmw_arm.js'),'utf8');

function fixture(){
  const body=[[.7,.3],[.3,.3],[.7,.65],[.3,.65],[.65,.45],[.35,.45]]
    .map(([x,y])=>({x,y,z:-.2,visibility:.91,world:{x,y,z:-.22}}));
  const pose=body.map(({x,y})=>({x:x+.02,y,score:2}));
  const candidates=body.slice(4).map(({x,y})=>({points:[{x,y}],body}));
  return {result:{body,bodyAge:0,candidates,ms:11},pose};
}

async function run({result,pose}){
  let stopped=false,released=false;
  class Worker {
    postMessage({files,frame}){
      if(frame)assert.equal(frame.id,71);
      queueMicrotask(()=>this.onmessage({data:files?{ready:true}:{points:pose,ms:29}}));
    }
    terminate(){stopped=true}
  }
  const base={
    load:async()=>({delegate:'GPU'}),
    detect:async snapshot=>{assert.equal(snapshot.id,71);return result},
    close:()=>{released=true}
  };
  const engine=vm.runInNewContext(source+';HandEngine.create()',{
    MediaPipeHandEngine:{create:()=>base},Worker,URL,Blob,atob,
    document:{getElementById:()=>({textContent:'AQ=='})},
    createImageBitmap:async frame=>({...frame,close(){}})
  });
  await engine.load();
  const output=await engine.detect({id:71,width:1280,height:720},100);
  engine.close();
  assert.ok(stopped&&released);
  assert.equal(output.ms,29);
  return output;
}

test('RTMW3D corrects only the measured side and preserves metric depth',async()=>{
  const data=fixture(),{result}=data,original=structuredClone(result.body);
  result.candidates.pop();
  const out=await run(data);
  assert.equal(out.fusedArms,1);
  assert.equal(out.candidates.length,1);
  assert.equal(out.body,out.candidates[0].body);
  for(const i of [0,2,4]){
    assert.ok(out.body[i].x>original[i].x&&out.body[i].x<data.pose[i].x);
    assert.deepEqual(out.body[i].world,original[i].world);
    assert.equal(out.body[i].visibility,original[i].visibility);
    assert.deepEqual(out.body[i+1],original[i+1]);
  }
});

test('stale, conflicting or missing evidence never adds observations',async()=>{
  for(const scenario of ['stale','crossed','empty','invalid','weak']){
    const data=fixture(),{result,pose}=data;
    if(scenario==='stale')result.bodyAge=17;
    if(scenario==='crossed')[pose[4],pose[5]]=[pose[5],pose[4]];
    if(scenario==='empty')result.candidates=[];
    if(scenario==='invalid')pose[2].x=pose[3].x=NaN;
    if(scenario==='weak')pose[2].score=pose[3].score=.1;
    const original=structuredClone(result.body),n=result.candidates.length;
    const out=await run(data);
    assert.equal(out.fusedArms||0,0,scenario);
    assert.equal(out.candidates.length,n);
    assert.deepEqual(out.body,original);
  }
});

test('both sides use the unmodified opposite wrist near a crossing',async()=>{
  const data=fixture(),{result,pose}=data;
  // The second hand is too close to both original wrists to assign safely.
  // Moving the first wrist outward must not make this ambiguity disappear.
  result.body[4].x=.54;result.body[5].x=.46;
  result.candidates[0].points[0].x=.58;
  result.candidates[1].points[0].x=.49;
  pose[4].x=.60;pose[5].x=.48;
  const out=await run(data);
  assert.equal(out.fusedArms,1);
  assert.ok(out.body[4].x>.54);
  assert.equal(out.body[5].x,.46);
});
