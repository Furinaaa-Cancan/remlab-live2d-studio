// Enhanced-mode checks on a real recorded frame with edited landmarks.
const fs=require('fs'),vm=require('vm');
const file=process.argv[2];
const c={Math,Number,Object,Array,JSON};vm.createContext(c);vm.runInContext(fs.readFileSync(file,'utf8')+';this.T=Tracking',c);
const raw=JSON.parse(fs.readFileSync(__dirname+'/raw1.json'));
const F=raw.frames.find((f,i)=>i>=170&&f.lm);  // an ordinary open-eyed frame
function res(edit){const L=[];for(let i=0;i<F.lm.length;i+=3)L.push({x:F.lm[i],y:F.lm[i+1],z:F.lm[i+2]});if(edit)edit(L);
  return {faceLandmarks:[L],faceBlendshapes:[{categories:F.bs.map(([n,s])=>({categoryName:n,score:s}))}],facialTransformationMatrixes:[{data:F.m}]}}
function run(edit,opts={}){const tr=c.T.create({aspect:4/3,...opts});let t=0,out;
  for(let i=0;i<70;i++)out=tr.update(res(),t+=33);      // calibrate on the plain frame
  for(let i=0;i<20;i++)out=tr.update(res(edit),t+=33);
  return out;}
let pass=0,fail=0;const ok=(name,cond,info)=>{console.log((cond?'PASS':'FAIL')+'  '+name.padEnd(58)+info);cond?pass++:fail++;};
const base=run(null);
ok('plain frame after calibration ~ neutral gaze',Math.abs(base.gazeX)<8&&Math.abs(base.gazeY)<8,`gx ${base.gazeX.toFixed(1)} gy ${base.gazeY.toFixed(1)}`);
const ew=Math.hypot(F.lm[3*133]-F.lm[3*33],F.lm[3*133+1]-F.lm[3*33+1]);
const shift=(dx,dy)=>L=>{for(let i=468;i<478;i++){L[i].x+=dx;L[i].y+=dy}};
const lookL=run(shift(.18*ew,0));    // iris towards raw image right = subject's own left
ok('iris to subject left → screen-left (gazeX<0)',lookL.gazeX<-20,`gx ${lookL.gazeX.toFixed(1)}`);
const lookR=run(shift(-.18*ew,0));
ok('iris to subject right → screen-right (gazeX>0)',lookR.gazeX>20,`gx ${lookR.gazeX.toFixed(1)}`);
const up=run(shift(0,-.12*ew));
ok('iris up → gazeY>0',up.gazeY>15,`gy ${up.gazeY.toFixed(1)}`);
const plainOff=run(shift(.18*ew,0),{enhanced:false});
ok('enhanced:false ignores the iris',Math.abs(plainOff.gazeX-base.gazeX)<3,`gx ${plainOff.gazeX.toFixed(1)}`);
// Close both eyes geometrically: upper-lid points onto the lower lid.
const shut=L=>{for(const [u,d] of [[159,145],[160,144],[158,153],[386,374],[385,380],[387,373]]){L[u].y=L[d].y-.0003}};
const closed=run(shut);
ok('lids together (blendshapes unchanged) → blink rises',closed.face.blink>.3,`blink ${closed.face.blink.toFixed(2)}`);
ok('...and it is not a wink',closed.face.wink<.1,`wink ${closed.face.wink.toFixed(2)}`);
const one=run(L=>{for(const [u,d] of [[386,374],[385,380],[387,373]])L[u].y=L[d].y-.0003});
ok('one eye closed geometrically → that eye only',one.face.blink<closed.face.blink,`blink ${one.face.blink.toFixed(2)} wink ${one.face.wink.toFixed(2)}`);
// Open and narrow the mouth: an "o".
const mw=Math.hypot(F.lm[3*291]-F.lm[3*61],F.lm[3*291+1]-F.lm[3*61+1]);
const oh=run(L=>{const cx=(L[61].x+L[291].x)/2;L[61].x=cx-(cx-L[61].x)*.75;L[291].x=cx+(L[291].x-cx)*.75;L[14].y=L[13].y+.35*mw});
ok('open + narrow mouth → round u',oh.face.u>.3&&oh.face.mouth>.3,`u ${oh.face.u.toFixed(2)} mouth ${oh.face.mouth.toFixed(2)}`);
const wide=run(L=>{L[14].y=L[13].y+.35*mw});
ok('open, normal width → not round',wide.face.u<.15,`u ${wide.face.u.toFixed(2)}`);

// Wink needs to persist; a one-frame mismatch (one eye opening first) is not a wink.
function seq(frames){const tr=c.T.create({aspect:4/3});let t=0,out,max=0;
  for(let i=0;i<70;i++)out=tr.update(res(),t+=33);
  for(const e of frames){out=tr.update(res(e),t+=33);max=Math.max(max,out.face.wink)}return {out,max};}
const bsEdit=(L)=>L; // landmarks unchanged
function withBs(edit){return {lm:F.lm,edit}}
const closeL=L=>{for(const [u,d] of [[386,374],[385,380],[387,373]])L[u].y=L[d].y-.0003};
// patch res() to also set blendshapes for the subject's left eye
const res0=res;
function resL(edit,score){const r=res0(edit);for(const c2 of r.faceBlendshapes[0].categories)if(c2.categoryName==='eyeBlinkLeft')c2.score=score;return r}
function seqL(n){const tr=c.T.create({aspect:4/3});let t=0,max=0,out;
  for(let i=0;i<70;i++)out=tr.update(res0(),t+=33);
  for(let i=0;i<n;i++){out=tr.update(resL(closeL,.95),t+=33);max=Math.max(max,out.face.wink)}
  for(let i=0;i<3;i++){out=tr.update(res0(),t+=33);max=Math.max(max,out.face.wink)}
  return max}
ok('one eye closed for 2 frames → no wink',seqL(2)<.05,`wink max ${seqL(2).toFixed(2)}`);
ok('one eye closed for 12 frames → wink',seqL(12)>.5,`wink max ${seqL(12).toFixed(2)}`);

// nizima-style sync: sync 1 never splits the eyes.
function seqTune(n,tune){const tr=c.T.create({aspect:4/3});tr.tune(tune);let t=0,max=0,out;
  for(let i=0;i<70;i++)out=tr.update(res0(),t+=33);
  for(let i=0;i<n;i++){out=tr.update(resL(closeL,.95),t+=33);max=Math.max(max,out.face.wink)}
  return {max,out}}
ok('sync 1 → one eye closed never winks',seqTune(12,{sync:1}).max<.01,`wink ${seqTune(12,{sync:1}).max.toFixed(2)}`);
ok('sync 0 → wink',seqTune(12,{sync:0}).max>.5,`wink ${seqTune(12,{sync:0}).max.toFixed(2)}`);
// Microphone: mic mode opens the mouth from audio; camera mode ignores it.
function micRun(src,level,stale=false){const tr=c.T.create({aspect:4/3});tr.tune({mouthSource:src});let t=0,out;
  for(let i=0;i<70;i++)out=tr.update(res0(),t+=33);
  for(let i=0;i<10;i++){t+=33;if(!stale)tr.audio(level,t);out=tr.update(res0(),t)}return out.face.mouth}
ok('mic mode: loud → mouth opens',micRun('mic',.8)>.6,`mouth ${micRun('mic',.8).toFixed(2)}`);
ok('mix mode: loud → mouth opens',micRun('mix',.8)>.6,`mouth ${micRun('mix',.8).toFixed(2)}`);
ok('camera mode ignores the mic',micRun('camera',.8)<.05,`mouth ${micRun('camera',.8).toFixed(2)}`);
ok('mic silent for long → falls back to camera',micRun('mic',.8,true)<.05,`mouth ${micRun('mic',.8,true).toFixed(2)}`);
// Curves are live: a steeper mouth curve opens more for the same input.
function mouthWith(curve){const tr=c.T.create({aspect:4/3});if(curve)tr.tune({curves:{mouth:curve}});let t=0,out;
  for(let i=0;i<70;i++)out=tr.update(res(),t+=33);
  for(let i=0;i<20;i++)out=tr.update(res(L=>{L[14].y=L[13].y+.18*mw}),t+=33);return out.face.mouth}
const m0=mouthWith(null),m1=mouthWith([[0,0],[.05,0],[.4,1],[1,1]]);
ok('steeper mouth curve → wider for same lips',m1>m0+.2,`${m0.toFixed(2)} → ${m1.toFixed(2)}`);
const g=c.T.create({aspect:4/3});
ok('curve() is monotone and bounded',[0,.1,.3,.5,.7,.9,1].map(x=>g.curve('blink',x)).every((y,i,a)=>y>=0&&y<=1&&(!i||y>=a[i-1]-1e-9)),'');
// tune(): gains and smoothing live.
const tr=c.T.create({aspect:4/3});tr.tune({head:2,mouth:.5,smooth:2,enhanced:false});
ok('tune() applies',tr.options.gain.head===2&&tr.options.gain.mouth===.5&&tr.options.enhanced===false&&Math.abs(tr.options.filters.head.minCutoff-.5)<1e-9,'');
console.log(`\n${pass}/${pass+fail} passed`);process.exit(fail?1:0);
