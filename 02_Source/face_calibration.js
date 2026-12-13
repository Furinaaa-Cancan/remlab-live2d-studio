// Optional guided calibration. Feed the original (unmirrored) MediaPipe
// results to a new session. An incomplete session can simply be discarded.
// Only the final numeric profile is needed outside this module.
const FaceCalibration=(()=>{
  'use strict';
  const {abs,min,max,hypot}=Math;
  const between=(v,lo,hi)=>Number.isFinite(v)&&v>=lo&&v<=hi;
  const scale=(v,a,b)=>min(1,max(0,(v-a)/(b-a)));
  const neutralKeys=['yaw','pitch','roll','gazeX','gazeY','earL','earR','lip','mw'];
  const closedKeys=['earL','earR','eyeBlinkLeft','eyeBlinkRight'];
  const openKeys=['lip','jawOpen','mouthClose'];
  const fields={neutral:neutralKeys,base:Tracking.NAMES,closed:closedKeys,open:openKeys};
  const browKeys=['browOuterUpLeft','browOuterUpRight','browInnerUp'];
  const smileKeys=['mouthSmileLeft','mouthSmileRight'];
  const extendedFields={...fields,brow:browKeys,smile:smileKeys};
  const holdMs={neutral:900,closed:650,open:800,brow:750,smile:750};
  const instructions={
    neutral:'正对镜头，双眼自然睁开，轻合双唇',
    closed:'自然闭上双眼，保持头部不动',
    open:'睁开双眼，像说“啊”一样自然张嘴',
    brow:'轻合双唇，同时抬起两侧眉毛',
    smile:'放松眉毛，嘴角向两侧自然上扬'
  };
  const messages={
    noFace:'请将脸移入画面',multiple:'画面中请只保留一张脸',
    invalid:'未看清五官，请检查光线和遮挡',edge:'请让整张脸留在画面里',
    far:'请靠近镜头一些',near:'请离镜头远一些',center:'请将脸移到画面中央',
    front:'请正对镜头，保持头部端正',steady:'请保持头部和表情稳定',
    eyesOpen:'请自然睁开双眼，看向镜头',mouthClosed:'请轻轻闭嘴',
    eyesClosed:instructions.closed,mouthOpen:instructions.open,
    browUp:instructions.brow,smile:instructions.smile,done:'精细校准完成'
  };

  const frontal=n=>abs(n.yaw)<=12&&abs(n.pitch)<=14&&abs(n.roll)<=10;
  const eyesOpen=(n,b)=>min(n.earL,n.earR)>=.14&&max(b.eyeBlinkLeft,b.eyeBlinkRight)<=.4;
  const mouthClosed=(n,b)=>n.lip<=.075&&b.jawOpen<=.2;
  const eyesClosed=(n,b,c)=>c.earL<=min(.16,.55*n.earL)&&c.earR<=min(.16,.55*n.earR)&&
    n.earL-c.earL>=.07&&n.earR-c.earR>=.07&&
    c.eyeBlinkLeft-b.eyeBlinkLeft>=.2&&c.eyeBlinkRight-b.eyeBlinkRight>=.2;
  const mouthOpen=(n,o)=>o.lip>=.19&&o.lip-n.lip>=.17;
  const raised=(b,r)=>r.browOuterUpLeft-b.browOuterUpLeft>=.12&&r.browOuterUpRight-b.browOuterUpRight>=.12;
  const smiling=(b,r)=>r.mouthSmileLeft-b.mouthSmileLeft>=.18&&r.mouthSmileRight-b.mouthSmileRight>=.18;

  // The same checks guard both a new measurement and a JSON import. Keep
  // only known scalar fields, even if an import also contains landmarks.
  function clean(p){
    if(!p||typeof p!=='object'||Array.isArray(p)||p.version!==1)return null;
    const copy={version:1};
    const extended=Object.hasOwn(p,'brow')||Object.hasOwn(p,'smile');
    for(const [name,keys] of Object.entries(extended?extendedFields:fields)){
      const obj=p[name];
      if(!obj||typeof obj!=='object'||Array.isArray(obj))return null;
      const dst=copy[name]={};
      for(const k of keys){
        const v=obj[k];
        if(!Object.hasOwn(obj,k)||!(name==='neutral'?between(v,-150,150):between(v,0,1)))return null;
        dst[k]=v;
      }
    }
    const {neutral:n,base:b,closed:c,open:o}=copy;
    if(extended&&(!raised(b,copy.brow)||!smiling(b,copy.smile)))return null;
    return frontal(n)&&between(n.earL,.14,.75)&&between(n.earR,.14,.75)&&
      between(n.mw,.16,.68)&&n.lip>=0&&eyesOpen(n,b)&&mouthClosed(n,b)&&
      eyesClosed(n,b,c)&&mouthOpen(n,o)?copy:null;
  }
  const validate=p=>clean(p)!==null;

  function prepare(p){
    const profile=clean(p);
    if(!profile)return null;
    const {neutral,base,closed,open,brow,smile}=profile;
    function map(raw,bs,geo,options){
      const eye=(ear,blink)=>{
        const b=scale(bs[blink],base[blink],closed[blink]);
        if(!geo.ear)return b;
        const e=scale(raw[ear],neutral[ear],closed[ear]),w=options.earWeight;
        return max((1-w)*b+w*e,.85*max(b,e));
      };
      // Some cameras produce almost no jaw signal during speech. A small
      // difference must never turn jaw noise into a wide mouth.
      const jaw=v=>v.jawOpen-base.jawOpen-options.mouthCloseK*max(0,v.mouthClose-base.mouthClose);
      const lip=scale(raw.lip,neutral.lip,open.lip);
      const mouth=max(lip,scale(jaw(bs),0,max(.3,jaw(open))));
      const mapped={blinkL:eye('earL','eyeBlinkLeft'),blinkR:eye('earR','eyeBlinkRight'),mouth};
      if(brow){
        // A small dead zone around rest avoids amplifying idle fluctuations.
        const side=(name,top)=>scale(bs[name],base[name]+.025,top[name]);
        mapped.browLeft=side('browOuterUpLeft',brow);
        mapped.browRight=side('browOuterUpRight',brow);
        mapped.smileLeft=side('mouthSmileLeft',smile);
        mapped.smileRight=side('mouthSmileRight',smile);
      }
      return mapped;
    }
    return {neutral,base,map};
  }

  function boxOf(points){
    if(!Array.isArray(points)||points.length!==478)return null;
    let l=Infinity,t=Infinity,r=-Infinity,b=-Infinity;
    for(const p of points){
      if(!p||!Number.isFinite(p.x)||!Number.isFinite(p.y)||!Number.isFinite(p.z))return null;
      l=min(l,p.x);t=min(t,p.y);r=max(r,p.x);b=max(b,p.y);
    }
    return {x:l,y:t,w:r-l,h:b-t};
  }

  function complete(result){
    const pose=result.facialTransformationMatrixes?.[0],m=pose?.data||pose;
    if(m?.length!==16||!Array.from(m).every(Number.isFinite))return false;
    // Guard against a stale pose in Tracking when a matrix is missing or
    // degenerate. A face transform has a right-handed orthonormal basis.
    if(abs(m[3])+abs(m[7])+abs(m[11])+abs(m[15]-1)>.01||
       m[0]*(m[5]*m[10]-m[6]*m[9])-m[4]*(m[1]*m[10]-m[2]*m[9])+m[8]*(m[1]*m[6]-m[2]*m[5])<=0)return false;
    for(const a of [0,4,8]){
      if(abs(hypot(m[a],m[a+1],m[a+2])-1)>.05)return false;
      for(let b=0;b<a;b+=4)if(abs(m[a]*m[b]+m[a+1]*m[b+1]+m[a+2]*m[b+2])>.05)return false;
    }
    const cats=result.faceBlendshapes?.[0]?.categories;
    if(!Array.isArray(cats))return false;
    const keys=new Set();
    for(const c of cats){
      if(!c||typeof c.categoryName!=='string'||keys.has(c.categoryName)||!between(c.score,0,1))return false;
      keys.add(c.categoryName);
    }
    return Tracking.NAMES.every(k=>keys.has(k));
  }

  const median=values=>{
    values.sort((a,b)=>a-b);
    const i=values.length>>1;
    return values.length%2?values[i]:(values[i-1]+values[i])/2;
  };
  const summarize=(samples,keys)=>Object.fromEntries(keys.map(k=>[k,median(samples.map(s=>s[k]))]));

  function create({aspect=4/3,extended=false}={}){
    if(!between(aspect,.25,4))throw new RangeError('Invalid camera aspect ratio');
    // Reuse the tracker's raw geometry, score names and axis conventions.
    // The live tracker never sees this probe's provisional calibration.
    const probe=Tracking.create({aspect});
    let stage='neutral',samples=[],previous=-Infinity,seen=-Infinity,reference=null;
    let neutral,base,closed,open,brow,profile=null,box=null;
    let state;
    function status(){return state;}
    function report(reason,progress=0){
      const hint=reason==='hold'?instructions[stage]:messages[reason];
      return state={stage,reason,hint,progress,box,profile};
    }
    function reject(reason){samples=[];return report(reason);}
    function restart(){
      stage='neutral';reference=null;neutral=base=closed=open=brow=null;samples=[];
    }
    function finish(extra){
      profile=clean({version:1,neutral,base,closed,open,...extra});
      if(!profile){restart();return report('invalid');}
      stage='done';samples=[];
      return report('done',1);
    }
    function finishBasic(){return stage==='brow'||stage==='smile'?finish():state;}
    function checkPose(s){
      if(!frontal(s))return 'front';
      if(reference){
        if(abs(s.x-reference.x)>.10||abs(s.y-reference.y)>.10)return 'center';
        if(s.w<.8*reference.w)return 'far';
        if(s.w>1.25*reference.w)return 'near';
        if(abs(s.yaw-neutral.yaw)>8||abs(s.pitch-neutral.pitch)>10||abs(s.roll-neutral.roll)>8)return 'front';
      }
      if(stage==='closed'){
        if(!eyesClosed(neutral,base,s))return 'eyesClosed';
      }else if(!eyesOpen(s,s))return 'eyesOpen';
      if(stage==='open')return mouthOpen(neutral,s)?null:'mouthOpen';
      if(stage==='brow'&&!raised(base,s))return 'browUp';
      if(stage==='smile')return smiling(base,s)&&s.lip<min(.24,.8*open.lip)?null:'smile';
      return mouthClosed(s,s)?null:'mouthClosed';
    }
    function stable(s){
      const a=samples[0];
      const keys=stage==='brow'?browKeys:stage==='smile'?smileKeys:null;
      if(keys&&keys.some(k=>abs(s[k]-a[k])>.16))return false;
      return abs(s.x-a.x)<.023&&abs(s.y-a.y)<.023&&abs(s.w-a.w)<.075*a.w&&
        abs(s.yaw-a.yaw)<4&&abs(s.pitch-a.pitch)<4&&abs(s.roll-a.roll)<4&&
        abs(s.earL-a.earL)<.07&&abs(s.earR-a.earR)<.07&&abs(s.lip-a.lip)<.07&&
        (stage!=='neutral'||(abs(s.gazeX-a.gazeX)<25&&abs(s.gazeY-a.gazeY)<25));
    }
    function update(result,nowMs){
      if(profile)return state;
      if(!Number.isFinite(nowMs))return reject('invalid');
      if(nowMs<=previous)return state;
      if(nowMs-previous>220)samples=[];
      previous=nowMs;
      if(reference&&nowMs-seen>1000)restart();
      const faces=result?.faceLandmarks;
      box=null;
      if(!faces?.length)return reject('noFace');
      if(faces.length!==1)return reject('multiple');
      box=boxOf(faces[0]);
      if(!box||!complete(result))return reject('invalid');
      const {x,y,w,h}=box,cx=x+w/2,cy=y+h/2;
      if(x<.015||y<.015||x+w>.985||y+h>.985)return reject('edge');
      if(h<.30)return reject('far');
      if(h>.80)return reject('near');
      if(abs(cx-.5)>.14||abs(cy-.5)>.14)return reject('center');
      if(!between(w*aspect/h,.55,1.2))return reject('invalid');
      probe.update(result,nowMs);
      const {raw,geo,bs}=probe.debug();
      if(!geo.ear||!geo.mw||!geo.iris||!between(raw.mw,.16,.68)||
         !between(raw.earL,0,.75)||!between(raw.earR,0,.75)||!between(raw.lip,0,1))return reject('invalid');
      if(stage==='neutral'&&(!between(raw.gazeX,-150,150)||!between(raw.gazeY,-150,150)))return reject('eyesOpen');
      seen=nowMs;
      const sample={...raw,...bs,x:cx,y:cy,w,t:nowMs};
      const reason=checkPose(sample);
      if(reason)return reject(reason);
      if(samples.length&&!stable(sample))return reject('steady');
      // Both elapsed time and distinct, consecutive frames are required.
      // A stalled stream, a brief blink or a seek cannot complete a pose.
      if(!samples.length||nowMs-samples[samples.length-1].t>=8)samples.push(sample);
      const progress=min(1,(nowMs-samples[0].t)/holdMs[stage],samples.length/9);
      if(progress<1)return report('hold',progress);
      if(stage==='neutral'){
        neutral=summarize(samples,neutralKeys);base=summarize(samples,Tracking.NAMES);
        reference=summarize(samples,['x','y','w']);stage='closed';
      }else if(stage==='closed'){
        closed=summarize(samples,closedKeys);stage='open';
      }else if(stage==='open'){
        open=summarize(samples,openKeys);
        if(!extended)return finish();
        stage='brow';
      }else if(stage==='brow'){
        brow=summarize(samples,browKeys);stage='smile';
      }else return finish({brow,smile:summarize(samples,smileKeys)});
      samples=[];
      return report({closed:'eyesClosed',open:'mouthOpen',brow:'browUp',smile:'smile'}[stage]);
    }
    report('hold');
    return {status,update,finishBasic};
  }
  return {create,validate,clean,prepare};
})();
