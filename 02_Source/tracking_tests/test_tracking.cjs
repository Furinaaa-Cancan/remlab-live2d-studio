'use strict';
const fs=require('fs'),vm=require('vm');
const SRC=process.argv[2]||require('path').join(__dirname,'../tracking.js');
vm.runInThisContext(fs.readFileSync(SRC,'utf8')+';globalThis.Tracking=Tracking;');
const T=globalThis.Tracking;

// ---- synthetic results -------------------------------------------------
const r=d=>d*Math.PI/180;
const mul=(A,B)=>A.map((row,i)=>B[0].map((_,j)=>row.reduce((s,_,k)=>s+A[i][k]*B[k][j],0)));
const Ry=a=>[[Math.cos(a),0,Math.sin(a)],[0,1,0],[-Math.sin(a),0,Math.cos(a)]];
const Rx=a=>[[1,0,0],[0,Math.cos(a),-Math.sin(a)],[0,Math.sin(a),Math.cos(a)]];
const Rz=a=>[[Math.cos(a),-Math.sin(a),0],[Math.sin(a),Math.cos(a),0],[0,0,1]];
function colMajor(R,t=[0,0,-50]){const d=new Array(16).fill(0);
  for(let c=0;c<3;c++)for(let rr=0;rr<3;rr++)d[c*4+rr]=R[rr][c];
  d[12]=t[0];d[13]=t[1];d[14]=t[2];d[15]=1;return d;}
// Physical poses in the camera frame (+X raw-image right = subject's left, +Y up, +Z to camera):
// turnLeft = subject turns to their own left (nose to +X); up = nose to +Y; tiltRight = head top to -X.
function pose({turnLeft=0,up=0,tiltRight=0}={}){
  return mul(mul(Ry(r(turnLeft)),Rx(r(-up))),Rz(r(tiltRight)));}
const NEUTRAL={eyeBlinkLeft:.08,eyeBlinkRight:.1,jawOpen:.02,mouthClose:.01,mouthSmileLeft:.03,
  mouthSmileRight:.02,browInnerUp:.05,eyeLookDownLeft:.05,eyeLookDownRight:.05,eyeSquintLeft:.04,eyeSquintRight:.04};
const ALL=['_neutral','eyeBlinkLeft','eyeBlinkRight','eyeLookInLeft','eyeLookOutLeft','eyeLookUpLeft','eyeLookDownLeft',
 'eyeLookInRight','eyeLookOutRight','eyeLookUpRight','eyeLookDownRight','eyeSquintLeft','eyeSquintRight','eyeWideLeft',
 'eyeWideRight','jawForward','jawLeft','jawRight','jawOpen','mouthClose','mouthFunnel','mouthPucker','mouthLeft','mouthRight',
 'mouthSmileLeft','mouthSmileRight','mouthFrownLeft','mouthFrownRight','mouthDimpleLeft','mouthDimpleRight','mouthStretchLeft',
 'mouthStretchRight','mouthRollLower','mouthRollUpper','mouthShrugLower','mouthShrugUpper','mouthPressLeft','mouthPressRight',
 'mouthLowerDownLeft','mouthLowerDownRight','mouthUpperUpLeft','mouthUpperUpRight','browDownLeft','browDownRight','browInnerUp',
 'browOuterUpLeft','browOuterUpRight','cheekPuff','cheekSquintLeft','cheekSquintRight','noseSneerLeft','noseSneerRight'];
function shapes(d){const s={...NEUTRAL,...d};
  // shuffled order: the tracker must look up by name
  const cats=ALL.map((n,i)=>({index:i,categoryName:n,displayName:'',score:s[n]||0}));
  for(let i=cats.length-1;i>0;i--){const j=(i*7919)%(i+1);[cats[i],cats[j]]=[cats[j],cats[i]];}
  return cats;}
const LM=Array.from({length:478},()=>({x:.5,y:.5,z:0}));
function res(R,d,t){return {faceLandmarks:[LM],faceBlendshapes:[{categories:shapes(d)}],
  facialTransformationMatrixes:[{rows:4,columns:4,data:colMajor(R,t)}]};}
const NOFACE={faceLandmarks:[],faceBlendshapes:[],facialTransformationMatrixes:[]};

// ---- harness ------------------------------------------------------------
let seed=12345;const rnd=()=>((seed=(seed*1103515245+12345)>>>0)/4294967296);
const rows=[];let nanSeen=0;
function check(name,ok,info=''){rows.push([ok?'PASS':'FAIL',name,info]);}
function finiteAll(o){if(!o)return true;const v=[o.yaw,o.pitch,o.roll,o.gazeX,o.gazeY,...Object.values(o.face)];
  const ok=v.every(Number.isFinite);if(!ok)nanSeen++;return ok;}
// Run frames from t0 to t1 at irregular 15–70 ms; returns {out,t}
function run(tr,mk,t0,ms,{irregular=true,dt=33}={}){let t=t0,out=null;
  while(t<t0+ms){t+=irregular?15+rnd()*55:dt;out=tr.update(mk(t),t);finiteAll(out);}return {out,t};}
const near=(a,b,e)=>Math.abs(a-b)<=e;
const f2=v=>(+v).toFixed(2);
const neutralPose=pose({up:-8,turnLeft:3,tiltRight:-2}); // camera below the eyes etc.
function calibrated(){const tr=T.create();let s=run(tr,()=>res(neutralPose,{}),0,1700);
  return {tr,t:s.t};}

// 1 null before any face
{const tr=T.create();check('null before any face',tr.update(NOFACE,0)===null&&tr.update(undefined,10)===null);}

// 2 neutral after calibration
{const tr=T.create();check('auto-calibrating at start',tr.calibrating&&!tr.calibrated);
 let s=run(tr,()=>res(neutralPose,{}),0,1700);
 check('calibrated after ~1.5 s',tr.calibrated&&!tr.calibrating);
 s=run(tr,()=>res(neutralPose,{}),s.t,1500);const o=s.out;
 const fmax=Math.max(...Object.values(o.face));
 check('neutral → ~0',o.present&&near(o.yaw,0,.3)&&near(o.pitch,0,.3)&&near(o.roll,0,.3)&&near(o.gazeX,0,1)&&near(o.gazeY,0,1)&&fmax<.02,
   `y${f2(o.yaw)} p${f2(o.pitch)} r${f2(o.roll)} gx${f2(o.gazeX)} faceMax${f2(fmax)}`);}

// 3 yaw sign (mirrored) and clamp
{let {tr,t}=calibrated();let s=run(tr,()=>res(mul(Ry(r(20)),neutralPose),{}),t,1500);
 check('user turns own-left 20° → yaw ≈ -20 (screen-left)',near(s.out.yaw,-20,1),f2(s.out.yaw));
 s=run(tr,()=>res(mul(Ry(r(-60)),neutralPose),{}),s.t,1500);
 check('user turns own-right 60° → yaw clamped +30',near(s.out.yaw,30,.05)&&s.out.yaw<=30,f2(s.out.yaw));}

// 4 pitch / roll signs
{let {tr,t}=calibrated();let s=run(tr,()=>res(pose({up:-8+15,turnLeft:3,tiltRight:-2}),{}),t,1500);
 check('look up 15° → pitch ≈ +15',near(s.out.pitch,15,1),f2(s.out.pitch));
 s=run(tr,()=>res(pose({up:-8,turnLeft:3,tiltRight:-2+10}),{}),s.t,1500);
 check('tilt to own right 10° → roll ≈ +10 (top to screen-right)',near(s.out.roll,10,1),f2(s.out.roll));
 s=run(tr,()=>res(pose({up:-8,turnLeft:3,tiltRight:-30}),{}),s.t,1500);
 check('roll clamped ±15',near(s.out.roll,-15,.05)&&s.out.roll>=-15,f2(s.out.roll));
 s=run(tr,()=>res(pose({up:-8-40,turnLeft:3,tiltRight:-2}),{}),s.t,1500);
 check('pitch clamped ±30',near(s.out.pitch,-30,.05)&&s.out.pitch>=-30,f2(s.out.pitch));
 // exact formula round trip on a combined pose without calibration offsets
 const t2=T.create({calibrateMs:1e9});let o;for(let k=0;k<200;k++)o=t2.update(res(pose({turnLeft:-12,up:7,tiltRight:5}),{}),k*33);
 check('combined pose decodes (yaw 12, pitch 7, roll 5)',near(o.yaw,12,.2)&&near(o.pitch,7,.2)&&near(o.roll,5,.2),`${f2(o.yaw)} ${f2(o.pitch)} ${f2(o.roll)}`);}

// 5 gaze mirrored
{let {tr,t}=calibrated();let s=run(tr,()=>res(neutralPose,{eyeLookOutLeft:.5,eyeLookInRight:.5}),t,1000);
 check('eyes to own left → gazeX < -50',s.out.gazeX<-50,f2(s.out.gazeX));
 s=run(tr,()=>res(neutralPose,{eyeLookUpLeft:.4,eyeLookUpRight:.4,eyeLookDownLeft:0,eyeLookDownRight:0}),s.t,1000);
 check('eyes up → gazeY > 40',s.out.gazeY>40,f2(s.out.gazeY));}

// 6 blink / wink
{let {tr,t}=calibrated();
 let o=tr.update(res(neutralPose,{eyeBlinkLeft:.85,eyeBlinkRight:.85,eyeLookDownLeft:.5,eyeLookDownRight:.5}),t+=33);
 check('blink closes within 1 frame',o.face.blink>.95,f2(o.face.blink));
 let s=run(tr,()=>res(neutralPose,{eyeBlinkLeft:.85,eyeBlinkRight:.85,eyeLookDownLeft:.5,eyeLookDownRight:.5}),t,300);
 check('both eyes → blink≈1, wink≈0',s.out.face.blink>.95&&s.out.face.wink<.05,`b${f2(s.out.face.blink)} w${f2(s.out.face.wink)}`);
 check('gaze frozen during blink',Math.abs(s.out.gazeY)<15,f2(s.out.gazeY));
 s=run(tr,()=>res(neutralPose,{}),s.t,600);
 check('reopens',s.out.face.blink<.05,f2(s.out.face.blink));
 s=run(tr,()=>res(neutralPose,{eyeBlinkLeft:.85}),s.t,500);
 check('one eye → wink≈1, blink≈0',s.out.face.wink>.95&&s.out.face.blink<.05,`w${f2(s.out.face.wink)} b${f2(s.out.face.blink)}`);
 // hysteresis: closure difference ~0.35 keeps an active wink, does not start one
 // Closure of one eye at a raw score, measured with the tracker itself (both eyes equal → blink = closure).
 const closure=raw=>{const c=calibrated();return run(c.tr,()=>res(neutralPose,{eyeBlinkLeft:raw,eyeBlinkRight:raw}),c.t,300).out.face.blink;};
 let lo=.08,hi=.9;for(let i=0;i<30;i++){const m=(lo+hi)/2;closure(m)<.65?lo=m:hi=m;} // right eye closure .65
 s=run(tr,()=>res(neutralPose,{eyeBlinkLeft:.85,eyeBlinkRight:lo}),s.t,400);
 check('wink holds at diff .35 (hysteresis)',s.out.face.wink>.3,f2(s.out.face.wink));
 s=run(tr,()=>res(neutralPose,{}),s.t,600);
 s=run(tr,()=>res(neutralPose,{eyeBlinkLeft:.85,eyeBlinkRight:lo}),s.t,400);
 check('wink not started at diff .35',s.out.face.wink<.05,f2(s.out.face.wink));}

// 7 smile / mouth ranges
{let {tr,t}=calibrated();let s=run(tr,()=>res(neutralPose,{mouthSmileLeft:.7,mouthSmileRight:.7}),t,800);
 check('smile .7 → smile≈1, laugh≈0',s.out.face.smile>.95&&s.out.face.laugh<.05,`s${f2(s.out.face.smile)} l${f2(s.out.face.laugh)}`);
 s=run(tr,()=>res(neutralPose,{mouthSmileLeft:.7,mouthSmileRight:.7,cheekSquintLeft:.6,cheekSquintRight:.6,eyeSquintLeft:.6,eyeSquintRight:.6}),s.t,800);
 check('smile + squint → laugh high',s.out.face.laugh>.8,f2(s.out.face.laugh));
 s=run(tr,()=>res(neutralPose,{cheekSquintLeft:.6,cheekSquintRight:.6,eyeSquintLeft:.6,eyeSquintRight:.6}),s.t,800);
 check('squint without smile → laugh≈0',s.out.face.laugh<.05,f2(s.out.face.laugh));
 s=run(tr,()=>res(neutralPose,{jawOpen:.6}),s.t,600);
 check('jawOpen .6 → mouth≈1',s.out.face.mouth>.95,f2(s.out.face.mouth));
 s=run(tr,()=>res(neutralPose,{jawOpen:.07}),s.t,600);
 check('jawOpen .07 → mouth 0 (dead zone)',s.out.face.mouth<.01,f2(s.out.face.mouth));
 s=run(tr,()=>res(neutralPose,{jawOpen:.3}),s.t,600);
 check('jawOpen .3 → mouth mid',s.out.face.mouth>.3&&s.out.face.mouth<.8,f2(s.out.face.mouth));
 s=run(tr,()=>res(neutralPose,{eyeWideLeft:.5,eyeWideRight:.5,browInnerUp:.7,browOuterUpLeft:.6,browOuterUpRight:.6,jawOpen:.4}),s.t,600);
 const f=s.out.face;
 check('surprise → wow, lidup, brow_up high',f.wow>.8&&f.lidup>.8&&f.brow_up>.8,`wow${f2(f.wow)} lid${f2(f.lidup)} brow${f2(f.brow_up)}`);
 s=run(tr,()=>res(neutralPose,{mouthPucker:.7,mouthFunnel:.5,browInnerUp:.5,cheekPuff:.6}),s.t,600);
 check('pout/u/worry/cheek respond',s.out.face.pout>.9&&s.out.face.u>.9&&s.out.face.brow_worry>.8&&s.out.face.cheek>.9,
   ['pout','u','brow_worry','cheek'].map(k=>k+f2(s.out.face[k])).join(' '));
 const extreme=Object.fromEntries(ALL.map(n=>[n,1]));
 s=run(tr,()=>res(neutralPose,extreme),s.t,400);
 check('all keys within 0..1 at extremes',Object.values(s.out.face).every(v=>v>=0&&v<=1));}

// 8 jitter
{let {tr,t}=calibrated();let s=run(tr,()=>res(mul(Ry(r(-10)),neutralPose),{}),t,1500);
 const ins=[],outs=[];t=s.t;
 for(let k=0;k<600;k++){t+=15+rnd()*55;const n=rnd()*2-1;ins.push(n);
   const o=tr.update(res(mul(Ry(r(-10+n)),neutralPose),{}),t);finiteAll(o);outs.push(o.yaw);}
 const sd=a=>{const m=a.reduce((x,y)=>x+y)/a.length;return Math.sqrt(a.reduce((x,y)=>x+(y-m)**2,0)/a.length);};
 check('±1° jitter: out sd < in sd / 2',sd(outs)<sd(ins)/2,`in ${f2(sd(ins))} out ${f2(sd(outs))}`);
 // responsiveness: an 18° step settles within 0.4 s
 s=run(tr,()=>res(mul(Ry(r(-28)),neutralPose),{}),t,400,{irregular:false,dt:33});
 check('18° step settles within 0.4 s',near(s.out.yaw,28,1),f2(s.out.yaw));}

// 9 loss: hold then ease
{let {tr,t}=calibrated();let s=run(tr,()=>res(mul(Ry(r(-20)),neutralPose),{mouthSmileLeft:.7,mouthSmileRight:.7}),t,1500);
 const y0=s.out.yaw,s0=s.out.face.smile;let t0=s.t;
 let o=tr.update(NOFACE,t0+33);check('loss → present:false',o&&o.present===false);
 o=tr.update(NOFACE,t0+400);check('holds for 0.5 s',near(o.yaw,y0,.01)&&near(o.face.smile,s0,.01),f2(o.yaw));
 o=tr.update(NOFACE,t0+1000);check('easing mid-way',o.yaw>1&&o.yaw<y0-1,f2(o.yaw));
 o=tr.update(NOFACE,t0+1560);check('neutral by 1.6 s',o.yaw===0&&o.face.smile===0&&o.present===false,f2(o.yaw));
 o=tr.update(res(mul(Ry(r(-20)),neutralPose),{}),t0+1600);
 check('re-acquire does not jump',o.present&&o.yaw<10,f2(o.yaw));
 s=run(tr,()=>res(mul(Ry(r(-20)),neutralPose),{}),t0+1600,1000);
 check('then follows again',near(s.out.yaw,20,1),f2(s.out.yaw));}

// 10 recalibrate + reset
{let {tr,t}=calibrated();tr.calibrate();check('calibrate() starts',tr.calibrating&&tr.calibrated);
 let s=run(tr,()=>res(mul(Ry(r(-15)),neutralPose),{}),t,1700);
 s=run(tr,()=>res(mul(Ry(r(-15)),neutralPose),{}),s.t,1000);
 check('recalibrated to new neutral',!tr.calibrating&&near(s.out.yaw,0,.5),f2(s.out.yaw));
 tr.reset();check('reset()',!tr.calibrated&&tr.calibrating&&tr.update(NOFACE,s.t+33)===null);}

// 11 robustness: irregular/duplicate/backwards stamps, NaN, missing parts
{const tr=T.create();let t=0,ok=true;
 for(let k=0;k<2000;k++){
   const pick=rnd();t+=pick<.05?0:pick<.07?-20:15+rnd()*55;
   let x;
   if(pick<.1)x=NOFACE;
   else if(pick<.13)x={faceLandmarks:[LM]};                        // no blendshapes / matrix
   else if(pick<.16)x=res(neutralPose,{jawOpen:NaN,eyeBlinkLeft:undefined});
   else if(pick<.18){x=res(neutralPose,{});x.facialTransformationMatrixes[0].data.fill(NaN);}
   else if(pick<.19){x=res(neutralPose,{});x.facialTransformationMatrixes[0].data.fill(0);}
   else x=res(pose({turnLeft:rnd()*80-40,up:rnd()*60-30,tiltRight:rnd()*40-20}),{jawOpen:rnd(),eyeBlinkLeft:rnd(),mouthSmileRight:rnd()});
   const o=tr.update(x,pick<.005?NaN:t);if(!finiteAll(o))ok=false;}
 check('irregular/duplicate/backwards timestamps + bad input',ok);}
check('no NaN in any output',nanSeen===0,`${nanSeen} bad`);

// Each head curve works on angle magnitude, independently of blink detection.
for(const [key,limit] of [['yaw',30],['pitch',30],['roll',15]]){
 const tr=T.create();let t=0;
 const sample=v=>{tr.update(res(pose({turnLeft:key==='yaw'?-v:0,
   up:key==='pitch'?v:0,tiltRight:key==='roll'?v:0})),t+=33);return tr.debug().target[key]};
 for(let i=0;i<50;i++)sample(0);
 check(key+' steady near zero',sample(.5)===0&&sample(-.5)===0);
 check(key+' symmetric at half and full range',near(sample(limit/2),limit/2,.01)&&
   near(sample(-limit/2),-limit/2,.01)&&near(sample(limit),limit,.01));
 tr.tune({curves:{[key]:[[0,.7],[.5,.25],[1,1]]},chSmooth:{[key]:2}});
 check(key+' live curve and locked centre',sample(0)===0&&near(sample(-limit/2),-limit/4,.01));
 check(key+' separate smoothing',tr.options.filters[key].minCutoff===.5&&
   T.HEAD.every(k=>k===key||tr.options.filters[k].minCutoff===1));
 tr.tune({enhanced:false});
 check(key+' basic mode ignores curve',near(sample(limit/2),limit/2,.01));
}

// ---- report --------------------------------------------------------------
const w=Math.max(...rows.map(x=>x[1].length));
for(const [s,n,i] of rows)console.log(`${s}  ${n.padEnd(w)}  ${i}`);
const fail=rows.filter(x=>x[0]==='FAIL').length;
console.log(`\n${rows.length-fail}/${rows.length} passed`);process.exit(fail?1:0);
