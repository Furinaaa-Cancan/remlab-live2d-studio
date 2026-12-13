// node --test 02_Source/tracking_tests/test_face_calibration.cjs
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const source=name=>fs.readFileSync(path.join(__dirname,'..',name+'.js'),'utf8');
const {Tracking,FaceCalibration}=vm.runInNewContext(
  source('tracking')+'\n'+source('face_calibration')+'\n;({Tracking,FaceCalibration})');
const clip=require('./raw2.json');
function result(f){
  if(!f.lm)return {faceLandmarks:[]};
  const points=[];
  for(let i=0;i<f.lm.length;i+=3)points.push({x:f.lm[i],y:f.lm[i+1],z:f.lm[i+2]});
  return {faceLandmarks:[points],faceBlendshapes:[{categories:f.bs.map(([categoryName,score])=>({categoryName,score}))}],
    facialTransformationMatrixes:[{data:[...f.m]}]};
}
// Three measured poses of the same person. Hold each pose synthetically:
// neither recording was made with instructions to close the eyes for 650 ms.
const [neutral,closed,open]=[196,198,19].map(i=>result(clip.frames[i]));
const aspect=clip.w/clip.h;
function session(extended=false){
  let t=0;
  const c=FaceCalibration.create({aspect,extended});
  return {status:c.status,feed(frame,count=1,dt=33){
    for(let i=0;i<count;i++)c.update(frame,t+=dt);
    return c.status();
  }};
}
function profile(){
  const c=session();
  for(const frame of [neutral,closed,open])c.feed(frame,40);
  return c.status().profile;
}
const cats=r=>r.faceBlendshapes[0].categories;
const score=(r,k)=>cats(r).find(c=>c.categoryName===k);
const edit=(frame,fn)=>{const r=structuredClone(frame);fn(r,r.faceLandmarks[0]);return r;};
const shift=dx=>edit(neutral,(_,pts)=>pts.forEach(p=>p.x+=dx));
const resize=k=>edit(neutral,(_,pts)=>pts.forEach(p=>{
  p.x=.5+(p.x-.48)*k;p.y=.5+(p.y-.45)*k;
}));

test('three stable poses complete once, with robust medians and no image data',()=>{
  const c=session();
  assert.equal(c.status().stage,'neutral');
  const first=c.feed(neutral,14);
  assert.ok(first.progress>0&&first.progress<1&&first.box.w>.2&&first.box.h>.3);
  const outlier=edit(neutral,r=>score(r,'browInnerUp').score=.98);
  c.feed(outlier);
  assert.equal(c.feed(neutral,14).stage,'closed');
  assert.equal(c.feed(closed,21).stage,'open');
  assert.equal(c.status().profile,null);
  const done=c.feed(open,26),p=done.profile;
  assert.equal(done.stage,'done');
  assert.equal(done.progress,1);
  assert.equal(c.feed(null,90),done);
  assert.ok(FaceCalibration.validate(p));
  assert.equal(p.base.browInnerUp,score(neutral,'browInnerUp').score);
  assert.ok(p.neutral.earL>.33&&p.closed.earL<.07&&p.neutral.earR>.36&&p.closed.earR<.06);
  assert.ok(p.neutral.lip<.03&&p.open.lip>.25);
  assert.deepEqual(Object.keys(p).sort(),['base','closed','neutral','open','version']);
});

test('centering, scale, orientation and missing or corrupt measurements block progress',()=>{
  const c=session();
  for(const [frame,expected] of [
    [null,'noFace'],[{faceLandmarks:[[],[]]},'multiple'],[shift(.46),'edge'],
    [shift(.2),'center'],[resize(.7),'far'],[resize(2.35),'near'],
    [result(require('./raw1.json').frames[4]),'front'],[closed,'eyesOpen'],[open,'mouthClosed'],
    [edit(neutral,(_,pts)=>pts.pop()),'invalid'],[edit(neutral,(_,pts)=>pts[61].x=NaN),'invalid'],
    [edit(neutral,r=>r.facialTransformationMatrixes[0].data.fill(0)),'invalid'],
    [edit(neutral,r=>{const m=r.facialTransformationMatrixes[0].data;for(let i=0;i<3;i++)m[i]*=-1;}),'invalid'],
    [edit(neutral,r=>r.faceBlendshapes=[]),'invalid'],
    [edit(neutral,r=>cats(r).push(cats(r)[1])),'invalid'],
    [edit(neutral,r=>score(r,'jawOpen').score=Infinity),'invalid']
  ]){
    const s=c.feed(frame);
    assert.equal(s.reason,expected);
    assert.equal(s.progress,0);
    assert.equal(s.profile,null);
  }
});

test('motion, stale frames, short blinks, winks and long gaps cannot finish a capture',()=>{
  const c=session();
  c.feed(neutral,13);
  assert.equal(c.feed(shift(.035)).reason,'steady');
  assert.equal(c.feed(neutral,160,0).progress,0);
  assert.equal(c.feed(neutral,5,200).stage,'neutral');
  assert.equal(c.feed(neutral,1,500).progress,0);
  assert.equal(c.feed(neutral,28).stage,'closed');
  assert.equal(c.feed(closed,5).stage,'closed');
  assert.equal(c.feed(neutral).progress,0);
  const wink=edit(closed,r=>score(r,'eyeBlinkRight').score=.03);
  assert.equal(c.feed(wink,36).reason,'eyesClosed');
  assert.equal(c.feed(closed,21).stage,'open');
  assert.equal(c.feed(neutral,30).reason,'mouthOpen');
  assert.equal(c.feed(null,1,1100).stage,'neutral');
  assert.equal(c.feed(open,45).profile,null);
});

test('a new profile applies immediately and uses each eye and the lip range independently',()=>{
  const p=profile(),tr=Tracking.create({aspect});
  assert.ok(tr.setCalibration(p));
  assert.ok(tr.calibrated&&!tr.calibrating);
  const out=tr.update(neutral,0);
  for(const v of [out.yaw,out.pitch,out.roll,out.gazeX,out.gazeY,out.face.blink,out.face.mouth])assert.equal(v,0);
  const wink=edit(neutral,(r,pts)=>{
    for(const i of [362,385,387,263,373,380])pts[i]=closed.faceLandmarks[0][i];
    score(r,'eyeBlinkLeft').score=p.closed.eyeBlinkLeft;
  });
  tr.update(wink,33);
  const {blinkL,blinkR}=tr.debug().curveIn;
  assert.equal(blinkL,1);assert.equal(blinkR,0);
  tr.update(closed,66);
  assert.equal(tr.debug().target.blink,1);
  tr.update(open,99);
  assert.equal(tr.debug().curveIn.mouth,1);
  tr.tune({mouthSource:'mic'});tr.audio(.23,120);tr.update(open,132);
  assert.equal(tr.debug().target.mouth,.23);
  tr.tune({enhanced:false});tr.update(open,165);
  assert.equal(tr.debug().target.mouth,1);
});

test('JSON is sanitized and invalid replacements leave the active calibration intact',()=>{
  const p=profile(),tr=Tracking.create({aspect});
  const saved=JSON.parse(JSON.stringify(p));
  saved.image='extra';saved.base.landmarks=[1,2,3];
  assert.deepEqual(FaceCalibration.clean(saved),p);
  assert.ok(tr.setCalibration(saved));
  saved.neutral.earL=0;saved.open.lip=.9;
  const before=tr.debug();
  for(const corrupt of [undefined,false,{},saved,{...p,version:2},
    {...p,base:{...p.base,jawOpen:'0'}},{...p,closed:{...p.closed,earR:p.neutral.earR}},
    {...p,neutral:{...p.neutral,yaw:NaN}},{...p,open:{...p.open,lip:p.neutral.lip+.01}}]){
    assert.equal(FaceCalibration.clean(corrupt),null);
    assert.equal(tr.setCalibration(corrupt),false);
    assert.deepEqual(tr.debug(),before);
  }
  assert.equal(tr.update(open,33).face.mouth,1);
});

test('the saved gaze center works in both modes, including live switches',()=>{
  const p=profile();
  for(const enhanced of [false,true]){
    const tr=Tracking.create({aspect,enhanced});
    tr.setCalibration(p);
    for(let i=0;i<4;i++){
      const out=tr.update(neutral,i*33);
      assert.ok(Math.hypot(out.gazeX,out.gazeY)<1e-9);
      tr.tune({enhanced:!tr.options.enhanced});
    }
  }
});

test('extended poses require both sides and preserve individual brow and smile ranges',()=>{
  const c=session(true),brow=result(clip.frames[402]),smile=result(clip.frames[299]);
  for(const f of [neutral,closed,open])c.feed(f,40);
  assert.equal(c.status().stage,'brow');
  const oneBrow=edit(brow,r=>score(r,'browOuterUpLeft').score=.13);
  assert.equal(c.feed(oneBrow,32).reason,'browUp');
  assert.equal(c.feed(brow,32).stage,'smile');
  const oneSmile=edit(smile,r=>score(r,'mouthSmileRight').score=.01);
  assert.equal(c.feed(oneSmile,32).reason,'smile');
  const p=c.feed(smile,32).profile;
  assert.ok(FaceCalibration.validate(p));
  assert.equal(FaceCalibration.clean({...p,smile:undefined}),null);
  assert.equal(FaceCalibration.clean({...p,brow:{...p.brow,browOuterUpRight:.05}}),null);
  const tr=Tracking.create({aspect});tr.setCalibration(JSON.parse(JSON.stringify(p)));
  tr.update(oneBrow,33);
  assert.equal(tr.debug().target.browLeft,0);
  assert.equal(tr.debug().target.browRight,1);
  tr.update(oneSmile,66);
  assert.equal(tr.debug().target.smileLeft,1);
  assert.equal(tr.debug().target.smileRight,0);
});

test('opting out after the first three poses returns just the basic profile',()=>{
  const c=FaceCalibration.create({aspect,extended:true});
  let t=0;
  assert.equal(c.finishBasic().profile,null);
  for(const f of [neutral,closed,open,result(clip.frames[402])]){
    for(let i=0;i<35;i++)c.update(f,t+=33);
  }
  assert.equal(c.status().stage,'smile');
  const done=c.finishBasic();
  assert.equal(done.stage,'done');
  assert.deepEqual(done.profile,profile());
  assert.equal(c.finishBasic(),done);
});

test('quick calibration recenters a saved profile, clearing it restores the original path',()=>{
  const p=profile(),tr=Tracking.create({aspect});
  tr.setCalibration(p);tr.calibrate();
  const repositioned=edit(neutral,r=>r.facialTransformationMatrixes=open.facialTransformationMatrixes);
  for(let i=0;i<50;i++)tr.update(repositioned,i*33);
  assert.ok(!tr.calibrating&&tr.calibrated);
  const {off}=tr.debug();
  assert.ok(Math.abs(off.yaw-p.neutral.yaw)>2);
  assert.equal(off.earL,p.neutral.earL);
  tr.update(open,1700);
  assert.equal(tr.debug().curveIn.mouth,1);
  assert.ok(tr.setCalibration(null)&&tr.calibrating&&!tr.calibrated);
  const plain=Tracking.create({aspect});
  for(let i=0;i<60;i++){
    const r=i<50?neutral:open;
    assert.deepEqual(tr.update(r,2000+i*33),plain.update(r,2000+i*33));
  }
  assert.ok(tr.debug().curveIn.mouth<.6);
});

test('unprompted clips do not create profiles and all mapped outputs stay finite',()=>{
  const tr=Tracking.create({aspect});
  tr.setCalibration(profile());
  for(const data of [require('./raw1.json'),clip]){
    const c=FaceCalibration.create({aspect:data.w/data.h});
    for(const f of data.frames){
      const r=result(f);
      assert.equal(c.update(r,f.t).profile,null);
      const out=tr.update(r,f.t);
      if(out)assert.ok([out.yaw,out.pitch,out.roll,out.gazeX,out.gazeY,...Object.values(out.face)].every(Number.isFinite));
    }
  }
});
