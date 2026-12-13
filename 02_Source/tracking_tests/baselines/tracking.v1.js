// Maps one MediaPipe FaceLandmarker result per video frame (tasks-vision
// 0.10.35: blendshapes and transformation matrix on, one face, VIDEO mode)
// to the live parameters of the character: head angles, gaze and the face
// keys that replace the recorded face-capture tracks of expressions.js.
//
// Axes. The facial transformation matrix carries the canonical face into a
// camera frame with +X towards the right of the raw (unmirrored) image, +Y
// up and +Z towards the viewer; a frontal face gives the identity rotation.
// We read it as R = Ry(a)·Rx(b)·Rz(c), stored column-major (m[col*4+row]):
//   a = atan2(m[8], m[10])          nose towards +X = the subject's own left
//   b = asin(-m[9] / |column 2|)    nose towards -Y = looking down
//   c = atan2(m[1], m[5])           head top towards -X = subject's own right
// The display is a mirror, so the subject's own left is screen-left:
//   yaw   = -a  positive = character looks towards screen-right
//   pitch = -b  positive = looks up
//   roll  = +c  positive = head top leans towards screen-right (clockwise on
//               a y-down canvas)
// Blendshape "Left" is the subject's own left too, so gaze is mirrored the
// same way. SIGN flips any channel in this one place.
const Tracking=(()=>{
  'use strict';
  const {atan2,asin,hypot,abs,min,max,PI}=Math;
  const SIGN={yaw:1,pitch:1,roll:1,gazeX:1,gazeY:1};

  // Ranges [lo,hi] map a baseline-relative blendshape score to 0..1.
  const DEFAULTS={
    calibrateMs:1500,          // present time averaged as the neutral face
    holdMs:500, fadeMs:1000,   // on loss: hold, then ease to neutral
    maxYaw:30, maxPitch:30, maxRoll:15,
    angleGain:{yaw:1,pitch:1,roll:1},
    gazeGain:{x:110,y:110},    // look scores rarely pass .65 at the extremes
    blinkRamp:[.35,.65],       // share of the calibrated open→closed range
    winkOn:.45, winkOff:.25,   // eye closure difference, with hysteresis
    mouthCloseK:.5, mouth:[.06,.5],
    // jawOpen stays near 0 for ordinary speech on many webcams. The inner lip
    // gap over the mouth width (landmarks 13/14 and 61/291) opens reliably.
    lipGap:[.05,.42], lipRest:.06, aspect:4/3,  // aspect: video width/height
    smile:[.04,.6], laughSquint:[.1,.5], laughGate:[.15,.45],
    cheek:[.08,.5], puff:[.15,.6], pout:[.15,.65], u:[.1,.5],
    browUp:[.06,.5], worry:[.06,.45], lidup:[.08,.45], wow:[.25,.7],
    // One Euro filters. Cutoffs in Hz; beta per unit of the channel
    // (degrees, gaze -100..100, keys 0..1). attack: rises pass unfiltered.
    filters:{
      head:{minCutoff:1,beta:.02,dCutoff:1},
      gaze:{minCutoff:.8,beta:.01,dCutoff:1},
      blink:{minCutoff:4,beta:3,dCutoff:2,attack:true},
      mouth:{minCutoff:4,beta:2,dCutoff:2},
      face:{minCutoff:2,beta:1,dCutoff:1}
    }
  };

  const NAMES=['eyeBlinkLeft','eyeBlinkRight','eyeLookInLeft','eyeLookOutLeft',
    'eyeLookUpLeft','eyeLookDownLeft','eyeLookInRight','eyeLookOutRight',
    'eyeLookUpRight','eyeLookDownRight','eyeSquintLeft','eyeSquintRight',
    'eyeWideLeft','eyeWideRight','jawOpen','mouthClose','mouthFunnel','mouthPucker',
    'mouthSmileLeft','mouthSmileRight','cheekSquintLeft','cheekSquintRight','cheekPuff',
    'browInnerUp','browOuterUpLeft','browOuterUpRight','browDownLeft','browDownRight'];
  const FACE=['smile','laugh','pout','wow','u','cheek','brow_up','brow_worry',
    'mouth','blink','lidup','wink'];
  const GROUP={yaw:'head',pitch:'head',roll:'head',gazeX:'gaze',gazeY:'gaze',
    blink:'blink',wink:'blink',mouth:'mouth',u:'mouth',pout:'mouth'};
  const CH=['yaw','pitch','roll','gazeX','gazeY',...FACE];

  const clamp=(v,a=0,b=1)=>v<a?a:v>b?b:v;
  const fin=(v,d=0)=>Number.isFinite(v)?v:d;
  const ramp=(v,r)=>clamp((v-r[0])/(r[1]-r[0]));
  const smooth=t=>t*t*(3-2*t);
  const deg=r=>r*180/PI;

  function merge(base,extra){
    const out={};
    for(const k in base)out[k]=base[k]&&typeof base[k]==='object'&&!Array.isArray(base[k])?
      merge(base[k],extra&&extra[k]):base[k];
    if(extra)for(const k in extra)
      if(!(k in base)||Array.isArray(extra[k])||typeof extra[k]!=='object')out[k]=extra[k];
    return out;
  }

  // One Euro filter (Casiez et al. 2012). Time based, so 15–70 ms jitter in
  // the frame interval changes the smoothing rate, not its time constant.
  const alpha=(cut,dt)=>{const r=2*PI*cut*dt;return r/(r+1);};
  function step(f,x,t){
    if(!f.has){f.x=x;f.dx=0;f.t=t;f.has=true;return x;}
    let dt=(t-f.t)/1000;
    if(!(dt>0)){if(dt<-.5)f.t=t;return f.x;}  // repeated stamp; resync a clock jump back
    dt=min(dt,.25);f.t=t;
    f.dx+=alpha(f.p.dCutoff,dt)*((x-f.x)/dt-f.dx);
    f.x+=alpha(f.p.minCutoff+f.p.beta*abs(f.dx),dt)*(x-f.x);
    // Blinks last ~100 ms: closing must not lag, opening may be smoothed.
    if(f.p.attack&&x>f.x)f.x=x;
    return f.x;
  }
  const set=(f,x,t)=>{f.x=x;f.dx=0;f.t=t;f.has=true;};

  function create(options){
    const o=merge(DEFAULTS,options);
    const sign=merge(SIGN,o.sign);
    const bs=Object.create(null), base=Object.create(null);
    const raw={yaw:0,pitch:0,roll:0,gazeX:0,gazeY:0,lip:0};
    const off={yaw:0,pitch:0,roll:0,gazeX:0,gazeY:0,lip:0};
    const target={}, last={}, held={}, filt={};
    let seen,lostAt,winkActive,lastNow,cal;

    const tracker={update,calibrate,reset,calibrating:false,calibrated:false,options:o};

    function reset(){
      for(const n of NAMES){bs[n]=0;base[n]=0;}
      for(const k in off){off[k]=0;raw[k]=0;}
      for(const k of CH){filt[k]={p:o.filters[GROUP[k]||'face'],x:0,dx:0,t:0,has:false};last[k]=0;}
      seen=false;lostAt=-1;winkActive=false;lastNow=0;
      tracker.calibrated=false;
      calibrate();
    }

    // Averages the next calibrateMs of present frames as the neutral face.
    // Old offsets stay in use until the new ones are complete.
    function calibrate(){
      cal={ms:0,n:0,prevT:-1,sum:Object.create(null)};
      tracker.calibrating=true;
    }
    function accumulate(now){
      const s=cal.sum;
      for(const k in raw)s[k]=(s[k]||0)+raw[k];
      for(const n of NAMES)s[n]=(s[n]||0)+bs[n];
      cal.n++;
      if(cal.prevT>=0)cal.ms+=clamp(now-cal.prevT,0,100);
      cal.prevT=now;
      if(cal.ms<o.calibrateMs||cal.n<5)return;
      for(const k in raw)off[k]=s[k]/cal.n;
      // An eye that looks closed while calibrating must not become "open".
      for(const n of NAMES)base[n]=min(s[n]/cal.n,.9);
      tracker.calibrating=false;tracker.calibrated=true;
    }

    // Score relative to the calibrated rest, rescaled to the remaining range.
    const rel=n=>clamp((bs[n]-base[n])/(1-base[n]));

    function readRaw(result){
      const fb=result.faceBlendshapes&&result.faceBlendshapes[0];
      const cats=fb&&fb.categories;
      if(cats&&cats.length){
        for(const n of NAMES)bs[n]=0;
        for(const c of cats)if(c&&c.categoryName in bs)bs[c.categoryName]=clamp(fin(c.score));
      }  // else keep the previous scores
      const mt=result.facialTransformationMatrixes&&result.facialTransformationMatrixes[0];
      const m=mt&&(mt.data||mt);
      if(m&&m.length>=16){
        const len=hypot(m[8],m[9],m[10]);
        const a=atan2(m[8],m[10]),b=asin(clamp(-m[9]/len,-1,1)),c=atan2(m[1],m[5]);
        if(Number.isFinite(a+b+c)&&len>1e-6){
          raw.yaw=sign.yaw*-deg(a);raw.pitch=sign.pitch*-deg(b);raw.roll=sign.roll*deg(c);
        }
      }
      const L=result.faceLandmarks&&result.faceLandmarks[0];
      if(L&&L.length>=292){
        const d=(i,j)=>hypot((L[i].x-L[j].x)*o.aspect,L[i].y-L[j].y);
        const w=d(61,291),g=d(13,14)/max(w,1e-6);
        if(Number.isFinite(g)&&w>1e-4)raw.lip=g;
      }
      // Gaze towards the subject's own left, then mirrored to screen-left.
      const left=(bs.eyeLookOutLeft-bs.eyeLookInLeft+bs.eyeLookInRight-bs.eyeLookOutRight)/2;
      const up=(bs.eyeLookUpLeft+bs.eyeLookUpRight-bs.eyeLookDownLeft-bs.eyeLookDownRight)/2;
      // A closing lid drags the look scores downwards; freeze gaze meanwhile.
      const shut=smooth(ramp((rel('eyeBlinkLeft')+rel('eyeBlinkRight'))/2,o.blinkRamp));
      const keep=1-shut;
      raw.gazeX+=keep*(sign.gazeX*-left*o.gazeGain.x-raw.gazeX);
      raw.gazeY+=keep*(sign.gazeY*up*o.gazeGain.y-raw.gazeY);
    }

    function features(){
      const T=target,g=o.angleGain;
      T.yaw=clamp((raw.yaw-off.yaw)*g.yaw,-o.maxYaw,o.maxYaw);
      T.pitch=clamp((raw.pitch-off.pitch)*g.pitch,-o.maxPitch,o.maxPitch);
      T.roll=clamp((raw.roll-off.roll)*g.roll,-o.maxRoll,o.maxRoll);
      T.gazeX=clamp(raw.gazeX-off.gazeX,-100,100);
      T.gazeY=clamp(raw.gazeY-off.gazeY,-100,100);

      const avg=(a,b)=>(rel(a)+rel(b))/2;
      // Calibrating while talking must not raise the closed-lip rest much.
      const lipBase=min(off.lip,o.lipRest);
      T.mouth=max(ramp(rel('jawOpen')-o.mouthCloseK*rel('mouthClose'),o.mouth),
                  ramp(raw.lip-lipBase,o.lipGap));
      const smileRaw=avg('mouthSmileLeft','mouthSmileRight');
      T.smile=ramp(smileRaw,o.smile);
      const cheekSq=avg('cheekSquintLeft','cheekSquintRight');
      // A laugh squints the eyes and lifts the cheeks; squinting alone is not.
      T.laugh=ramp((cheekSq+avg('eyeSquintLeft','eyeSquintRight'))/2,o.laughSquint)*
        smooth(ramp(smileRaw,o.laughGate));
      T.cheek=max(ramp(cheekSq,o.cheek),ramp(rel('cheekPuff'),o.puff));
      T.pout=ramp(rel('mouthPucker'),o.pout);
      T.u=ramp(rel('mouthFunnel'),o.u);
      T.brow_up=ramp(avg('browOuterUpLeft','browOuterUpRight'),o.browUp);
      T.brow_worry=ramp(rel('browInnerUp')-avg('browDownLeft','browDownRight'),o.worry);
      T.lidup=ramp(avg('eyeWideLeft','eyeWideRight'),o.lidup);
      T.wow=ramp(.4*T.lidup+.35*max(T.brow_up,ramp(rel('browInnerUp'),o.browUp))+.25*T.mouth,o.wow);

      const eL=smooth(ramp(rel('eyeBlinkLeft'),o.blinkRamp));
      const eR=smooth(ramp(rel('eyeBlinkRight'),o.blinkRamp));
      const diff=abs(eL-eR);
      if(winkActive?diff<o.winkOff:diff>o.winkOn)winkActive=!winkActive;
      // Continuous: reaches 0 exactly where the hysteresis switches off.
      T.wink=winkActive?ramp(diff,[o.winkOff,o.winkOn]):0;
      T.blink=(eL+eR)/2*(1-T.wink)+min(eL,eR)*T.wink;
    }

    function output(present){
      const f={};
      for(const k of FACE)f[k]=clamp(fin(last[k]));
      return {present,
        yaw:clamp(fin(last.yaw),-o.maxYaw,o.maxYaw),
        pitch:clamp(fin(last.pitch),-o.maxPitch,o.maxPitch),
        roll:clamp(fin(last.roll),-o.maxRoll,o.maxRoll),
        gazeX:clamp(fin(last.gazeX),-100,100),
        gazeY:clamp(fin(last.gazeY),-100,100),
        face:f};
    }

    function update(result,nowMs){
      const now=fin(nowMs,lastNow+33);lastNow=now;
      const lm=result&&result.faceLandmarks&&result.faceLandmarks[0];
      if(!(lm&&lm.length)){
        if(!seen)return null;
        // Hold, then ease towards neutral. Writing the eased value into the
        // filters makes a later re-acquire continue from it without a jump.
        if(lostAt<0){lostAt=now;for(const k of CH)held[k]=last[k];}
        const t=now-lostAt;
        const k=t<=o.holdMs?1:1-smooth(clamp((t-o.holdMs)/max(1,o.fadeMs)));
        for(const c of CH){last[c]=held[c]*k;set(filt[c],last[c],now);}
        winkActive=false;
        if(cal)cal.prevT=-1;  // the gap does not count as calibration time
        return output(false);
      }
      seen=true;lostAt=-1;
      readRaw(result);
      if(tracker.calibrating)accumulate(now);
      features();
      for(const c of CH)last[c]=fin(step(filt[c],fin(target[c]),now));
      return output(true);
    }

    reset();
    return tracker;
  }

  return {create,SIGN,DEFAULTS};
})();
