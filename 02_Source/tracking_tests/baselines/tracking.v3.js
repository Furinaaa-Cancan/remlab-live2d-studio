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
//
// Enhanced mode (default) adds cheap landmark geometry on top of the
// blendshapes, all from the same 478 points, no extra model:
//  - gaze from the iris centre (468/473) inside each eye's corner frame;
//  - blink fused with the eye aspect ratio (EAR) of six lid points;
//  - mouth opening from the inner-lip gap, round/wide from mouth width;
//  - per-user range adaptation (a weak smile still reaches full scale);
//  - a short look-ahead on head angles to hide detection latency.
// tune({...}) changes sensitivity and smoothing while running.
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
    winkHoldMs:150,            // a difference must last this long to be a wink
    winkMaxYaw:25,             // beyond this the far eye is too foreshortened
    winkMaxDown:12,            // looking further down, the lids differ by themselves
    // Looking down lowers the lids, a laugh squints them: neither is a blink.
    // The closure below `shift` is dropped and the rest rescaled, so a real
    // blink still reaches 1.
    eyeComp:{pitch:[-6,-25], pitchShift:.5, laughShift:.35, smileGate:[.5,1]},
    gazeDead:4,                // ± dead zone around the calibrated centre
    irisWeightY:.5,            // lids cover the iris top and bottom: trust it less
    mouthCloseK:.5, mouth:[.08,.55],
    // jawOpen stays near 0 for ordinary speech on many webcams. The inner lip
    // gap over the mouth width (landmarks 13/14 and 61/291) opens reliably.
    // Ordinary speech should move the mouth a little, wide vowels fully.
    lipGap:[.055,.45], lipRest:.06, aspect:4/3,  // aspect: video width/height
    smile:[.04,.6], laughSquint:[.1,.5], laughGate:[.15,.45],
    cheek:[.08,.5], puff:[.15,.6], pout:[.15,.65], u:[.1,.5],
    browUp:[.06,.5], worry:[.06,.45], lidup:[.08,.45], wow:[.25,.7],
    enhanced:true,
    irisGain:{x:330,y:330},    // iris offset in half eye-widths → -100..100
    irisWeight:.75,            // share of the iris in the fused gaze
    earRamp:[.35,.8],          // EAR drop relative to the calibrated open eye (a blink drops ~85%)
    earWeight:.45,             // share of EAR in the fused eye closure
    roundRamp:[.04,.18],       // mouth narrower than rest (share) → round
    // The mouth is measured absolutely (lip gap), so it is not stretched.
    adapt:{keys:['smile','brow_up','brow_worry','cheek','wow','pout'],
           floor:.55, decay:.02},   // peak decays 0.02/s towards the floor
    // Head look-ahead. Off by default: at 30 Hz detection the measured lag is
    // one frame, and extrapolation raised jitter ~50% on real footage.
    lead:{ms:0,max:4,dead:10,settle:300},
    // Live sensitivity: head, face and mouth gains; smooth>1 is steadier.
    gain:{head:1,face:1,mouth:1}, smooth:1,
    // One Euro filters. Cutoffs in Hz; beta per unit of the channel
    // (degrees, gaze -100..100, keys 0..1). attack: rises pass unfiltered.
    filters:{
      head:{minCutoff:1,beta:.02,dCutoff:1},
      gaze:{minCutoff:.55,beta:.01,dCutoff:1},
      blink:{minCutoff:4,beta:3,dCutoff:2,attack:true},
      mouth:{minCutoff:3,beta:1.5,dCutoff:2},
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
  const MEDIAN=['lip','earL','earR','mw'];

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
    const raw={yaw:0,pitch:0,roll:0,gazeX:0,gazeY:0,lip:0,earL:0,earR:0,mw:0};
    const off={yaw:0,pitch:0,roll:0,gazeX:0,gazeY:0,lip:0,earL:0,earR:0,mw:0};
    const geo={iris:false,ear:false,mw:false}, peak=Object.create(null);
    const target={}, last={}, held={}, filt={};
    let seen,lostAt,winkActive,winkSince=-1,lastNow,cal,acquiredAt=-1;
    const vel={yaw:{v:0,x:0,t:-1},pitch:{v:0,x:0,t:-1},roll:{v:0,x:0,t:-1}};

    // debug(): the intermediate measures, for the FaceTest page.
    const debug=()=>({raw:{...raw},off:{...off},geo:{...geo},peak:{...peak},target:{...target},
      base:{...base},bs:{...bs}});
    const tracker={update,calibrate,reset,tune,debug,calibrating:false,calibrated:false,options:o};
    const baseFilters=JSON.parse(JSON.stringify(o.filters));
    // Gains and smoothing can change mid-stream; filters keep their state.
    function tune(t){
      if(!t)return;
      for(const k of ['head','face','mouth'])if(Number.isFinite(t[k]))o.gain[k]=clamp(t[k],0,3);
      if(typeof t.enhanced==='boolean')o.enhanced=t.enhanced;
      if(Number.isFinite(t.smooth)){
        o.smooth=clamp(t.smooth,.25,4);
        for(const g in o.filters){
          o.filters[g].minCutoff=baseFilters[g].minCutoff/o.smooth;
          o.filters[g].beta=baseFilters[g].beta/Math.sqrt(o.smooth);
        }
      }
    }
    tune({smooth:o.smooth});

    function reset(){
      for(const n of NAMES){bs[n]=0;base[n]=0;}
      for(const k in off){off[k]=0;raw[k]=0;}
      for(const k of CH){filt[k]={p:o.filters[GROUP[k]||'face'],x:0,dx:0,t:0,has:false};last[k]=0;}
      seen=false;lostAt=-1;winkActive=false;winkSince=-1;lastNow=0;
      for(const k of o.adapt.keys)peak[k]=o.adapt.floor;
      tracker.calibrated=false;
      calibrate();
    }

    // Averages the next calibrateMs of present frames as the neutral face.
    // Old offsets stay in use until the new ones are complete.
    function calibrate(){
      cal={ms:0,n:0,prevT:-1,sum:Object.create(null),hist:Object.create(null)};
      tracker.calibrating=true;
    }
    function accumulate(now){
      const s=cal.sum,h=cal.hist;
      for(const k in raw)s[k]=(s[k]||0)+raw[k];
      for(const n of NAMES)s[n]=(s[n]||0)+bs[n];
      // Medians for the face shape: one blink or a word spoken during
      // calibration must not shift the open-eye or closed-mouth rest.
      if(o.enhanced)for(const k of [...MEDIAN,...NAMES]){const v=k in raw?raw[k]:bs[k];(h[k]||(h[k]=[])).push(v);}
      cal.n++;
      if(cal.prevT>=0)cal.ms+=clamp(now-cal.prevT,0,100);
      cal.prevT=now;
      if(cal.ms<o.calibrateMs||cal.n<5)return;
      const med=k=>{const a=h[k].slice().sort((x,y)=>x-y);return a[a.length>>1];};
      for(const k in raw)off[k]=o.enhanced&&h[k]?med(k):s[k]/cal.n;
      // An eye that looks closed while calibrating must not become "open".
      for(const n of NAMES)base[n]=min(o.enhanced&&h[n]?med(n):s[n]/cal.n,.9);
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
      geo.iris=geo.ear=geo.mw=false;
      if(L&&L.length>=292){
        const X=i=>L[i].x*o.aspect,Y=i=>L[i].y;
        const d=(i,j)=>hypot(X(i)-X(j),Y(i)-Y(j));
        const w=d(61,291),g=d(13,14)/max(w,1e-6);
        if(Number.isFinite(g)&&w>1e-4)raw.lip=g;
        // Mouth width over face width (cheek points 234/454).
        const fw=d(234,454);
        if(fw>1e-3&&w>1e-4){raw.mw=w/fw;geo.mw=true;}
        // Eye aspect ratio per eye. Subject's left eye: 362..263.
        const ear=(a,b1,b2,c,d1,d2)=>{const s=d(a,c);return s>1e-4?(d(b1,d2)+d(b2,d1))/(2*s):NaN;};
        const eL=ear(362,385,387,263,373,380),eR=ear(33,160,158,133,153,144);
        if(Number.isFinite(eL+eR)){raw.earL=eL;raw.earR=eR;geo.ear=true;}
        if(L.length>=478){
          // Iris centre in the eye's corner frame. Axis runs towards the
          // raw image right (= the subject's own left); up is image-up.
          // Normalised by half the eye width, so a blink cannot rescale it.
          const iris=(a,b,top,bot,c)=>{
            const ax=X(b)-X(a),ay=Y(b)-Y(a),s=hypot(ax,ay);
            if(s<1e-4)return null;
            const ux=ax/s,uy=ay/s,mx=(X(a)+X(b))/2,my=(Y(top)+Y(bot)+Y(a)+Y(b))/4;
            const px=X(c)-mx,py=Y(c)-my;
            return [(px*ux+py*uy)/(s/2),-(px*-uy+py*ux)/(s/2)];
          };
          const r=iris(33,133,159,145,468),l=iris(362,263,386,374,473);
          if(r&&l){geo.iris=true;geo.ix=(r[0]+l[0])/2;geo.iy=(r[1]+l[1])/2;}
        }
      }
      // Gaze towards the subject's own left, then mirrored to screen-left.
      const left=(bs.eyeLookOutLeft-bs.eyeLookInLeft+bs.eyeLookInRight-bs.eyeLookOutRight)/2;
      const up=(bs.eyeLookUpLeft+bs.eyeLookUpRight-bs.eyeLookDownLeft-bs.eyeLookDownRight)/2;
      // A closing lid drags the look scores downwards; freeze gaze meanwhile.
      const shut=smooth(ramp((rel('eyeBlinkLeft')+rel('eyeBlinkRight'))/2,o.blinkRamp));
      const keep=1-shut;
      let gx=-left*o.gazeGain.x,gy=up*o.gazeGain.y;
      if(o.enhanced&&geo.iris){
        const w=o.irisWeight,wy=o.irisWeightY;
        gx=w*-geo.ix*o.irisGain.x+(1-w)*gx;
        gy=wy*geo.iy*o.irisGain.y+(1-wy)*gy;
      }
      raw.gazeX+=keep*(sign.gazeX*gx-raw.gazeX);
      raw.gazeY+=keep*(sign.gazeY*gy-raw.gazeY);
    }

    function features(){
      const T=target,g=o.angleGain;
      T.yaw=clamp((raw.yaw-off.yaw)*g.yaw,-o.maxYaw,o.maxYaw);
      T.pitch=clamp((raw.pitch-off.pitch)*g.pitch,-o.maxPitch,o.maxPitch);
      T.roll=clamp((raw.roll-off.roll)*g.roll,-o.maxRoll,o.maxRoll);
      // Soft dead zone: fixation tremor and landmark noise stay at the centre.
      const dz=v=>{const a=abs(v),d=o.enhanced?o.gazeDead:0;return a<=d?0:Math.sign(v)*(a-d)*100/(100-d);};
      T.gazeX=clamp(dz(raw.gazeX-off.gazeX),-100,100);
      T.gazeY=clamp(dz(raw.gazeY-off.gazeY),-100,100);

      const avg=(a,b)=>(rel(a)+rel(b))/2;
      // Calibrating while talking must not raise the closed-lip rest much.
      const lipBase=min(off.lip,o.lipRest);
      T.mouth=max(ramp(rel('jawOpen')-o.mouthCloseK*rel('mouthClose'),o.mouth),
                  ramp(raw.lip-lipBase,o.lipGap));
      T.mouth=clamp(T.mouth*o.gain.mouth);
      const smileRaw=avg('mouthSmileLeft','mouthSmileRight');
      T.smile=ramp(smileRaw,o.smile);
      const cheekSq=avg('cheekSquintLeft','cheekSquintRight');
      // A laugh squints the eyes and lifts the cheeks; squinting alone is not.
      T.laugh=ramp((cheekSq+avg('eyeSquintLeft','eyeSquintRight'))/2,o.laughSquint)*
        smooth(ramp(smileRaw,o.laughGate));
      T.cheek=max(ramp(cheekSq,o.cheek),ramp(rel('cheekPuff'),o.puff));
      T.pout=ramp(rel('mouthPucker'),o.pout);
      T.u=ramp(rel('mouthFunnel'),o.u);
      // An open mouth narrower than at rest reads as a round "o".
      if(o.enhanced&&geo.mw&&off.mw>0)
        T.u=max(T.u,T.mouth*ramp(1-raw.mw/off.mw,o.roundRamp));
      T.brow_up=ramp(avg('browOuterUpLeft','browOuterUpRight'),o.browUp);
      T.brow_worry=ramp(rel('browInnerUp')-avg('browDownLeft','browDownRight'),o.worry);
      T.lidup=ramp(avg('eyeWideLeft','eyeWideRight'),o.lidup);
      T.wow=ramp(.4*T.lidup+.35*max(T.brow_up,ramp(rel('browInnerUp'),o.browUp))+.25*T.mouth,o.wow);

      let cL=ramp(rel('eyeBlinkLeft'),o.blinkRamp),cR=ramp(rel('eyeBlinkRight'),o.blinkRamp);
      if(o.enhanced&&geo.ear&&off.earL>0&&off.earR>0){
        // Lid distance against the calibrated open eye; robust where the
        // blink score saturates late (glasses, low light, small faces).
        const w=o.earWeight;
        cL=(1-w)*cL+w*ramp(1-raw.earL/off.earL,o.earRamp);
        cR=(1-w)*cR+w*ramp(1-raw.earR/off.earR,o.earRamp);
      }
      if(o.enhanced){
        const E=o.eyeComp;
        const shift=max(E.pitchShift*ramp(T.pitch,E.pitch),E.laughShift*max(T.laugh,ramp(T.smile,E.smileGate)));
        if(shift>0){cL=clamp((cL-shift)/(1-shift));cR=clamp((cR-shift)/(1-shift));}
      }
      const eL=smooth(cL),eR=smooth(cR);
      const diff=abs(eL-eR);
      if(!o.enhanced){if(winkActive?diff<o.winkOff:diff>o.winkOn)winkActive=!winkActive;}
      else if(winkActive){if(diff<o.winkOff){winkActive=false;winkSince=-1;}}
      else{
        // One eye opening a frame before the other is not a wink: the
        // difference must hold, with the head roughly frontal.
        const ok=diff>o.winkOn&&abs(T.yaw)<o.winkMaxYaw&&T.pitch>-o.winkMaxDown;
        if(!ok)winkSince=-1;
        else if(winkSince<0)winkSince=lastNow;
        if(ok&&lastNow-winkSince>=o.winkHoldMs)winkActive=true;
      }
      // Continuous: reaches 0 exactly where the hysteresis switches off.
      T.wink=winkActive?ramp(diff,[o.winkOff,o.winkOn]):0;
      T.blink=(eL+eR)/2*(1-T.wink)+min(eL,eR)*T.wink;

      const fg=o.gain.face;
      for(const k of ['smile','laugh','pout','u','cheek','brow_up','brow_worry','lidup','wow'])
        T[k]=clamp(T[k]*fg);
      if(o.enhanced)adapt();
      const hg=o.gain.head;
      T.yaw=clamp(T.yaw*hg,-o.maxYaw,o.maxYaw);
      T.pitch=clamp(T.pitch*hg,-o.maxPitch,o.maxPitch);
      T.roll=clamp(T.roll*hg,-o.maxRoll,o.maxRoll);
    }

    // Each user's strongest smile, brow raise... becomes full scale. The
    // peak decays slowly towards a floor, so the stretch is at most 1/floor.
    let adaptT=-1;
    function adapt(){
      const dt=adaptT<0?0:clamp((lastNow-adaptT)/1000,0,.25);adaptT=lastNow;
      if(tracker.calibrating)return;
      for(const k of o.adapt.keys){
        const v=target[k];
        peak[k]=max(o.adapt.floor,v,peak[k]-o.adapt.decay*dt);
        target[k]=clamp(v/peak[k]);
      }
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
        winkActive=false;winkSince=-1;
        if(cal)cal.prevT=-1;  // the gap does not count as calibration time
        return output(false);
      }
      if(!seen||lostAt>=0)acquiredAt=now;
      seen=true;lostAt=-1;
      readRaw(result);
      if(tracker.calibrating)accumulate(now);
      features();
      for(const c of CH)last[c]=fin(step(filt[c],fin(target[c]),now));
      // Extrapolate along the velocity of the *filtered* angle to hide the
      // detection and render latency. That velocity falls to zero as the
      // filter settles, so a step does not overshoot; a dead zone keeps the
      // still head from amplifying jitter. Off for a moment after re-acquire.
      const L=o.lead;
      for(const c of ['yaw','pitch','roll']){
        const s=vel[c],x=last[c];
        if(s.t>=0&&now>s.t){
          const dt=(now-s.t)/1000;
          s.v+=min(1,dt/.05)*((x-s.x)/dt-s.v);
        }
        s.x=x;s.t=now;
        if(!o.enhanced||!(L.ms>0)||now-acquiredAt<L.settle)continue;
        const a=abs(s.v),k=a<=L.dead?0:(a-L.dead)/a;
        last[c]=x+clamp(s.v*k*L.ms/1000,-L.max,L.max);
      }
      return output(true);
    }

    reset();
    return tracker;
  }

  return {create,SIGN,DEFAULTS};
})();
