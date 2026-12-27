// Deterministic face inputs for both live pages. L/R are the performer's sides
// in the mirrored preview (screen left/right). The layer names are reversed.
const ExpressionProbe=(()=>{
  'use strict';
  const brows=[[336,296,334,293,300,285,295,282,283,276],[107,66,105,63,70,55,65,52,53,46]];
  const lids=[[[398,382],[384,381],[385,380],[386,374],[387,373],[388,390],[466,249]],
              [[173,155],[157,154],[158,153],[159,145],[160,144],[161,163],[246,7]]];
  const corners=[[291,308,409,375,415,324,270,321],[61,78,185,146,191,95,40,91]];
  const lips=[61,185,40,39,37,0,267,269,270,409,291,375,321,405,314,17,84,181,91,146,
              78,191,80,81,82,13,312,311,310,415,308,324,318,402,317,14,87,178,88,95];
  const cases=['still','frozen','noise','browL','browR','winkL','winkR','blink','smileL','smileR','open','pucker','offsetL','offsetR'];
  const gentle=['gentleL','gentleR','gentleBoth','gentlePoints','gentleRamp'];
  const phase=(name,frame)=>name==='frozen'?1:frame;
  function stimulus(calm,name,i){
    if(!cases.includes(name)&&!gentle.includes(name))throw Error('Unknown probe '+name);
    const p=calm.points.slice(),s={...calm.scores};
    const shift=(ids,dy)=>{for(const j of ids)p[j*3+1]+=dy/480};
    for(const [k,side] of ['Left','Right'].entries()){
      const suffix=side[0];
      if(name==='noise')shift(brows[k],3*Math.sin(2*Math.PI*7*i/30));
      if(name==='brow'+suffix){
        shift(brows[k],-24);
        s['browOuterUp'+side]=.78;
      }
      // Same order of magnitude as the noise, but sustained. Include a
      // landmarks-only raise so a score threshold cannot hide lost motion.
      if(name==='gentle'+suffix||name==='gentleBoth'||name==='gentlePoints'){
        shift(brows[k],name==='gentleBoth'?-2:-3);
        if(name!=='gentlePoints')s['browOuterUp'+side]=name==='gentleBoth' ? .08 : .15;
      }
      if(name==='gentleRamp'){
        const px=i/4,key='browOuterUp'+side;
        shift(brows[k],-px);
        s[key]+=(.78-s[key])*px/24;
      }
      if(name==='wink'+suffix||name==='blink'){
        for(const [a,b] of lids[k])for(const axis of [1,2]){
          const u=3*a+axis,v=3*b+axis,d=(p[v]-p[u])*.97;
          p[u]+=.8*d;p[v]-=.2*d;
        }
        s['eyeBlink'+side]=.95;
      }
      if(name==='smile'+suffix){
        shift(corners[k],-14);
        s['mouthSmile'+side]=.65;
      }
    }
    if(name==='open'){
      shift([14,87,317,17,84,314,18,200,152,148,377],32);
      s.jawOpen=.5;
    }
    if(name==='pucker'){
      for(const j of lips){
        p[3*j]=p[39]+.72*(p[3*j]-p[39]);
        p[3*j+2]-=.012;
      }
      s.mouthPucker=.7;
    }
    // No stale eye-white/mouth pixel measurements from the resting image.
    return {points:p,scores:s,matrix:calm.matrix};
  }
  function observation({points,scores,matrix}){
    return {faceLandmarks:[Array.from({length:points.length/3},(_,i)=>
      ({x:points[i*3],y:points[i*3+1],z:points[i*3+2]}))],
      faceBlendshapes:[{categories:Object.entries(scores).map(([categoryName,score])=>({categoryName,score}))}],
      facialTransformationMatrixes:[{data:matrix}]};
  }
  function stats(xs){
    if(!xs.length||!xs.every(Number.isFinite))throw Error('Missing or invalid measurements');
    const mean=xs.reduce((a,b)=>a+b,0)/xs.length;
    return {mean,sd:Math.sqrt(xs.reduce((a,b)=>a+(b-mean)**2,0)/xs.length),
      span:Math.max(...xs)-Math.min(...xs)};
  }
  function centroid(data,w){
    let weight=0,moment=0;
    for(let i=3;i<data.length;i+=4){
      weight+=data[i];moment+=data[i]*(Math.floor(i/(4*w))+.5);
    }
    if(!weight)throw Error('Empty brow texture');
    return moment/weight;
  }
  // An eye's size depends on the artwork. Normalize to its own neutral
  // opening. Pair by frame to remove the painter's periodic idle motion.
  function summarize(rows){
    const grouped=Object.groupBy(rows,r=>r.case);
    const neutral=new Map(grouped.still.map(r=>[r.frame,r]));
    const reference=r=>neutral.get(phase(r.case,r.frame));
    return Object.entries(grouped).map(([name,series])=>{
      const last=series.at(-1),base=reference(last);
      const out={case:name,frames:series.length};
      for(const k of ['L','R']){
        const brow='browY'+k,eye='eye'+k,corner='corner'+k;
        const lift=series.map(r=>reference(r)[brow]-r[brow]);
        const closure=series.map(r=>{
          const rest=reference(r)[eye];
          if(!(rest>0))throw Error('Neutral eye is not open');
          return 100*(rest-r[eye])/rest;
        });
        const movement=stats(series.map(r=>r[brow]));
        out['span'+k]=movement.span;
        out['sd'+k]=movement.sd;
        out['residualSd'+k]=stats(lift).sd;
        out['lift'+k]=lift.at(-1);
        out['closure'+k]=closure.at(-1);
        out['peakClosure'+k]=Math.max(...closure);
        // Use the corner's own position, including the whole mouth layer.
        out['cornerLift'+k]=(base[corner]+base.mouthY)-(last[corner]+last.mouthY);
      }
      out.openDelta=last.open-base.open;
      out.widthDelta=last.width-base.width;
      return out;
    });
  }
  return {cases,gentle,phase,stimulus,observation,stats,centroid,summarize};
})();
if(typeof module!=='undefined')module.exports=ExpressionProbe;
