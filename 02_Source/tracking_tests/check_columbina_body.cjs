// node 02_Source/tracking_tests/check_columbina_body.cjs /path/to/Pages/dist
// Exercise the shipped adapters without requesting video or using browser storage.
const assert=require('node:assert/strict'),test=require('node:test');
const fs=require('node:fs'),path=require('node:path');
const read=name=>fs.readFileSync(path.join(process.argv[2],name),'utf8');
const sandrone=read('index.html'),columbina=read('columbina/index.html');
function section(start,end){
  const i=columbina.indexOf(start),j=columbina.indexOf(end,i+1);
  assert.ok(i>=0&&j>i,start);
  return columbina.slice(i,j);
}
const shared=['Tracking','TorsoTracking','FaceCalibration','FaceProfile'].map(name=>{
  const src=section('const '+name+'=(()=>{','\n})();')+'\n})();';
  assert.ok(sandrone.includes(src),name);
  return src;
}).join('\n');
test('the two pages ship one copy of each shared camera module',()=>{
  for(const name of ['FaceEngine','HandEngine','HandTracking','HandMapping','HandInput']){
    const start='const '+name+'=(()=>{';
    const src=section(start,'\n})();')+'\n})();';
    for(const page of [sandrone,columbina]){
      assert.equal(page.split(start).length,2,name);
      assert.ok(page.includes(src),name);
    }
  }
});
const {Tracking,TorsoTracking}=new Function(shared+';return {Tracking,TorsoTracking}')();
test('retrying a failed face load retains the already running pose worker',async()=>{
  let faceLoads=0,bodyEngines=0,closed=0,hide;
  const FaceEngine={create:({pose})=>{
    if(pose)bodyEngines++;
    return {close(){closed++},async load(){if(!pose&&++faceLoads===1)throw Error('offline')}};
  }};
  const load=new Function('FaceEngine','window','let engines;function stop(){}'+
    section('function loadContinuous(){','function handsLoop(s,engine){')+
    section("window.addEventListener('pagehide',()=>{\n  stop();engines","document.addEventListener('visibilitychange'")+
    ';return loadContinuous')(FaceEngine,{addEventListener:(_,cb)=>{hide=cb}});
  await assert.rejects(load(),/offline/);
  const [a,b]=await Promise.all([load(),load()]);
  assert.ok(await a.bodyInit);
  assert.equal(a.face,b.face);
  assert.equal(a.body,b.body);
  assert.equal(bodyEngines,1);
  hide();assert.equal(closed,2);
  const restored=await load();
  assert.notEqual(restored.face,a.face);
  assert.notEqual(restored.body,a.body);
  assert.equal(bodyEngines,2);
});
const video={videoWidth:1280,videoHeight:720},aspect=16/9;
const pose=new Function('s','p','world','t','video',section('if(!p){s.shown=null;return}','\n    })'));
const face=new Function('s','result','t',section('s.face=result.faceLandmarks?.[0];','s.times.f='));

// Match the 60-frame shoulder pull in test_torso_occlusion.cjs. With both
// shoulders hidden, only the cheek landmarks carry a genuine sideways lean.
function replay({age=0,held=false,both=false,faceAge=0}={}){
  const s={bodyTrack:TorsoTracking.create()},x=.53,y=.4;
  let roll=0,turn=0,last;
  for(let i=-65;i<60;i++){
    const t=3000+40*i,p=[],world=[],f=[];
    s.hands=[];s.handAt=t-age;
    for(const side of [1,-1]){
      const id=side===1?11:12,px=x+side*.21/aspect;
      p[id]={x:px,y,visibility:1};world[id]={x:side*.2,z:0};
      if(i>=0&&(both||side===-1)){
        s.hands.push({held,points:Array(21).fill({x:px,y})});
        p[id].x-=side*.05*Math.sin(i*.7)/aspect;p[id].y-=side*(.06+.03*Math.cos(i*1.3));
        world[id].z=.08;
      }
      f[side===1?234:454]={x:x+(side*.07-(both&&i>=0 ? .04 : 0))/aspect,y:.15};
    }
    face(s,{faceLandmarks:[f]},t-faceAge);
    const raw=p[12].y;
    pose(s,p,world,t,video);
    assert.equal(p[12].y,raw);
    if(i>=0&&age<160&&!held)assert.ok(Math.abs(s.shown[12].y-y)<1e-6);
    last=s.bodyTrack.sample(t);
    roll=Math.max(roll,Math.abs(last.roll)*180/Math.PI);
    turn=Math.max(turn,Math.abs(last.turn)*180/Math.PI);
  }
  pose(s,null,null,5500,video);
  assert.equal(s.shown,null);
  return {roll,turn,x:last.x};
}
test('only fresh, visible hands suppress false tilt and turn',()=>{
  const clean=replay(),stale=replay({age:160}),held=replay({held:true});
  assert.ok(clean.roll<.01&&clean.turn<.01);
  assert.ok(stale.roll>7&&stale.turn>7);
  assert.deepEqual(stale,held);
});
test('both covered shoulders can follow a fresh face',()=>{
  assert.ok(replay({both:true}).x>25);
  assert.ok(Math.abs(replay({both:true,faceAge:160}).x)<.01);
});
test('clear shoulders use filtered anchors and still turn the body',()=>{
  const s={bodyTrack:TorsoTracking.create(),hands:[]},p=[],world=[];
  p[11]={x:.62,y:.4};p[12]={x:.38,y:.4};
  world[11]={x:.2,z:0};world[12]={x:-.2,z:0};
  s.feed={pts:[,,,p[11],{x:.38,y:.401}]};
  for(let t=0;t<=2400;t+=40){
    if(t===1200){p[12].y=.46;world[12].z=.08}
    pose(s,p,world,t,video);
    assert.equal(s.shown[12],s.feed.pts[4]);
  }
  const {roll,turn}=s.bodyTrack.sample(2400);
  assert.ok(roll>.09&&turn>.1);
});
test('a valid saved profile is optional per capture, malformed or unavailable storage is inert',()=>{
  const init=new Function('current','video','localStorage','document','$',shared+'\n'+
    section('function offerProfile(s){','function resetTrack(s){')+
    ';offerProfile(current);resetFace(current);return current');
  const profile={version:1,base:Object.fromEntries(Tracking.NAMES.map(k=>[k,0])),
    neutral:{yaw:0,pitch:0,roll:0,gazeX:0,gazeY:0,earL:.3,earR:.3,lip:.02,mw:.34},
    closed:{earL:.03,earR:.03,eyeBlinkLeft:.9,eyeBlinkRight:.9},
    open:{lip:.3,jawOpen:.6,mouthClose:0},gaze:[[0,0],[-28,0],[28,0],[0,26],[0,-26]]};
  const start=getItem=>init({running:true},video,{getItem},
    {createElement:()=>({setAttribute(k,v){this[k]=v}})},()=>({append(){}}));
  for(const read of [()=>'{',()=>null,()=>JSON.stringify({...profile,gaze:[]}),()=>{throw Error()}])
    assert.equal(start(read).profileButton,undefined);
  const key=sandrone.match(/const personalKey='([^']+)'/)[1];
  const saved=k=>k===key?JSON.stringify(profile):null,s=start(saved);
  assert.equal(s.profileButton['aria-pressed'],'false');
  assert.equal(s.faceTrack.calibrated,false);
  s.profileButton.onclick();
  assert.ok(s.faceTrack.calibrated&&s.faceTrack.calibrating);
  assert.equal(start(saved).faceTrack.calibrated,false);
  s.profileButton.onclick();
  assert.equal(s.faceTrack.calibrated,false);
});
