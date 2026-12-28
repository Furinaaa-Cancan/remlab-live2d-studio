// The solving half of the optional expressions pack (see live_face.py): camera
// readings in, one frame of face channels out. The algorithm itself lives in
// 09_Face; this only wires its parts together for the web player.

// Hand and face landmarks share the unmirrored camera frame. Test the middle
// of each eye against the finger segments and the wider wrist-to-knuckle fan.
function handOverEye(face,handFrame,now,w,h){
  if(!handFrame?.hands?.length||!(Math.abs(handFrame.t-now)<160))return false;
  function covered(a,b){
    const x=(a.x+b.x)*w/2,y=(a.y+b.y)*h/2;
    const radius=.24*Math.hypot((a.x-b.x)*w,(a.y-b.y)*h);
    for(const {raw,palmPx,held} of handFrame.hands){
      if(held||raw?.length!==21||!(palmPx>0))continue;
      for(let i=1;i<21;i++){
        const palm=i%4===1,p=raw[palm?0:i-1],q=raw[i];
        const dx=(q.x-p.x)*w,dy=(q.y-p.y)*h,u=x-p.x*w,v=y-p.y*h;
        const t=Math.max(0,Math.min(1,(u*dx+v*dy)/(dx*dx+dy*dy||1)));
        if(Math.hypot(u-t*dx,v-t*dy)<radius+palmPx*(palm ? .18 : .10))return true;
      }
    }
    return false;
  }
  return covered(face[362],face[263])||covered(face[33],face[133]);
}

function createFaceSolver({head,tongue,puff,face,real}){
  const live=makeLiveFace(head),mood=makeEmotionFuse({names:live.names,order:EmotionEngine.names});
  live.tongue=makeTongueRead(tongue);live.puff=makePuffRead(puff);
  live.whole=makeFaceRead(face);live.real=makeRealRead(real);live.emotion=mood;
  const soft=y=>{const m=Math.max(...y),e=y.map(v=>Math.exp(v-m)),s=e.reduce((a,b)=>a+b,0);return e.map(v=>v/s)};
  let engine=null,seen=null,asked=-1e9,epoch=0,ready=false;
  const solver={
    marks:true,gain:1.1,
    get ready(){return ready},
    get sense(){return live.sense},set sense(v){live.sense=v},
    get engine(){return engine},set engine(v){engine=v;seen=null},
    get live(){return live},
    // Start over with a new resting face.
    restart(){epoch++;ready=false;seen=null;live.reset();live.calibrate();mood.calibrate()},
    // One tracker result. Returns calibration progress, or null with no face.
    observe(result,video,now,handFrame){
      const L=result.faceLandmarks?.[0],extra=result.extra,t=now/1000;
      if(!L||!result.facialTransformationMatrixes?.[0])return live.observe(null,t);
      const pts=new Float32Array(L.length*3);
      L.forEach((p,i)=>pts.set([p.x,p.y,p.z],3*i));
      const bs={};
      for(const c of result.faceBlendshapes[0].categories)bs[c.categoryName]=c.score;
      const w=video.videoWidth,h=video.videoHeight;
      const covered=handOverEye(L,handFrame,now,w,h);
      const mat=Float32Array.from(result.facialTransformationMatrixes[0].data);
      // The mood model looks about ten times a second and never queues.
      if(engine&&!engine.busy&&now-asked>95){
        asked=now;const id=epoch;
        engine.run(video,pts,video.videoWidth,video.videoHeight,now).then(d=>{
          if(d&&id===epoch)seen={p:soft(d.y.slice(0,8)),va:d.y.slice(8,10),emb:d.emb,glr:d.glr||null,at:d.t/1000};
        });
      }
      const s=live.observe({pts,bs,mat,px:extra?.px||null,mouth:extra?.mouth||null,w,h,covered},t,
        seen?{emo:seen,emb:seen.emb,glr:seen.glr,embAt:seen.at}:{});
      seen=null;ready=s.ready;
      return s;
    },
    // Advance the springs by dt seconds. `turn` is the head the player shows:
    // its yaw and pitch are taken out of the gaze, as the painter expects.
    // The last four move the 3D head in the camera card.
    frame(dt,turn){
      const {face,head,actions,eye,oral}=live.frame(dt,solver.gain,solver.marks);
      // The tracked brows already move with the performer. Keep the eye clock running.
      face.browDrift=false;
      return {face,gazeX:-1.1*turn.yaw,gazeY:.8*turn.pitch,head,actions,eye,oral};
    }
  };
  return solver;
}
