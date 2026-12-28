// Check the optional expressions pack as shipped, without a camera or a GPU.
const fs=require('node:fs'),path=require('node:path'),zlib=require('node:zlib'),assert=require('node:assert/strict');
const {test}=require('node:test');
const dist=path.resolve(process.argv[2]);
const page=fs.readFileSync(path.join(dist,'index.html'),'utf8');
const other=fs.readFileSync(path.join(dist,'columbina/index.html'),'utf8');
const listed=html=>JSON.parse(html.match(/const files=(\{[^\n]+\});/)[1]);
const files=listed(page);
const open=name=>{
  const raw=zlib.gunzipSync(Buffer.concat(files[name].map(([url])=>fs.readFileSync(path.join(dist,url)))));
  const cut=4+raw.readUInt32LE(0);
  return {raw,data:raw.subarray(4,cut),head:JSON.parse(raw.subarray(cut).toString('utf8'))};
};
const {raw,head:pack}=open('expression');
const load=()=>import('data:text/javascript,'+encodeURIComponent(pack.code));

test('the pack is optional, small and complete',()=>{
  assert.ok(files.expression.reduce((n,[,size])=>n+size,0)<1.5e6);
  assert.equal(Object.keys(pack.art).length,13);
  for(const [name,[start,size]] of Object.entries(pack.art)){
    const image=raw.subarray(4+start,4+start+size);
    assert.equal(image.toString('latin1',0,4)+image.toString('latin1',8,12),'RIFFWEBP',name);
  }
  // Off by default, and both characters use the very same files.
  for(const html of [page,other])assert.ok(html.includes('id="trial-toggle" type="button" aria-pressed="false"'));
  const theirs=listed(other);
  for(const name of ['expression','head3d'])
    assert.deepEqual(theirs[name].map(([url,size])=>[path.basename(url),size]),files[name].map(([url,size])=>[path.basename(url),size]));
});

test('the 3D head is a small, whole mesh that follows the solver\'s frame',async()=>{
  assert.ok(files.head3d.reduce((n,[,size])=>n+size,0)<7e5);
  const {data,head}=open('head3d'),k=head.a.length,j=pack.tables;
  assert.equal(data.length,6*head.n*(1+k)+6*head.triangles+head.n);
  assert.equal(head.scale.length,1+k);
  assert.ok(head.d.every(row=>row.length===k));
  // One row of the head's table for every action the solver reports.
  const {createFaceSolver}=await load(),solver=createFaceSolver(j);
  const frame=solver.frame(1/30,{yaw:0,pitch:0});
  assert.equal(frame.actions.length,head.d.length);
  assert.equal(frame.head.length,3);
  assert.ok(frame.eye&&frame.oral);
  const {openHead}=await import('data:text/javascript,'+encodeURIComponent(head.code));
  // Without WebGL 2 it says so, and the card falls back to the skeleton.
  assert.throws(()=>openHead(new Uint8Array(data),head,{getContext:()=>null}),/WebGL 2/);
});

test('the public site ships without the research-only mood model',()=>{
  for(const id of ['ort-lib','ort-wasm','mood-model','glr-a','glr-b','glr-c'])assert.ok(!files[id],id);
});

test('its shader edits fit the player and leave the usual shader alone',async()=>{
  const {shaders}=await load();
  const text=name=>page.match(new RegExp('const '+name+'=(?:String\\.raw)?`([^`]+)`'))[1];
  const vertex=text('vertex'),fragment=text('fragment'),[vs,fs]=shaders(vertex,fragment);
  assert.ok(vs.includes('in vec4 slope;')&&fs.includes('uniform vec3 flesh;'));
  assert.ok(!vertex.includes('slope')&&!fragment.includes('flesh'));
  assert.throws(()=>shaders(vertex.replace('uv,offset;','uv;'),fragment),/着色器/);
});

test('live brow offsets follow the mirrored texture on both axes',()=>{
  const file=path.join(__dirname,'../../09_Face/工程/mesh.js');
  const source=fs.readFileSync(file,'utf8').replace('/*FLESH*/','null');
  const offsets=require('node:vm').runInNewContext(source+';faceOffsets');
  // The two renderers read the same map. The screen-left texture is 眉R.
  for(const [key,active,rest,dx] of [['L','眉R','眉L',3],['R','眉L','眉R',-3]]){
    const brow=offsets({fx:{},['browX'+key]:dx,['browY'+key]:-8}).brow;
    assert.deepEqual([...brow[active]],[dx,-8],active);
    assert.deepEqual([...brow[rest]],[0,0],rest);
  }
  const inward=offsets({browXL:2,browXR:-2});
  assert.deepEqual([...inward.brow['眉R']],[2,0]);
  assert.deepEqual([...inward.brow['眉L']],[-2,0]);
  assert.equal(offsets({}),null);
});

const {calm}=require('./live_face_frames.json');
const {stimulus,observation}=require('./expression_probe.js');
const rest=stimulus(calm,'still',0);
async function faceRun(fps=30){
  const {createFaceSolver}=await load(),solver=createFaceSolver(pack.tables);
  const video={videoWidth:640,videoHeight:480},dt=1/fps;
  let tick=0;
  function feed(sample,count,handFrame){
    const seen=observation(sample);
    if(sample.extra)seen.extra=sample.extra;
    return Array.from({length:count},()=>{
      const now=1000+tick++*1000/fps;
      solver.observe(seen,video,now,handFrame&&{t:now,...handFrame});
      return solver.frame(dt,{yaw:0,pitch:0}).face;
    });
  }
  solver.restart();
  return {feed,solver};
}
async function calibrated(seed=rest){
  const {feed,solver}=await faceRun();
  const neutral=feed(seed,90).at(-1);
  assert.ok(solver.ready);
  return {feed,neutral};
}

function gaze({left=1,right=1,open=1,up=0,peer=up,down=0,dy=0}={}){
  const {points,scores}=stimulus(calm,'still',0),px=calm.extra.px.slice();
  px[2]*=left;px[3]*=right;px[4]*=open;px[5]*=open;
  scores.eyeLookUpLeft+=up;scores.eyeLookUpRight+=peer;
  scores.eyeLookDownLeft+=down;scores.eyeLookDownRight+=down;
  for(const i of [468,473])points[3*i+1]+=dy/480;
  return {points,scores,matrix:calm.matrix,extra:{px}};
}
function handAtEye(a,b,palm=false,offset=0){
  const xy=k=>(calm.points[3*a+k]+calm.points[3*b+k])/2;
  const point=y=>({x:xy(0),y:xy(1)+(y+offset)/480,z:0});
  const raw=Array.from({length:21},()=>point(palm?-40:80));
  raw[0]=point(palm?40:160);
  if(!palm){raw[7]=point(40);raw[8]=point(-40)}
  return {raw,palmPx:80};
}
const rollEyes=gaze({left:.1,right:.1,up:.55,dy:-11});
function centred(frames){
  for(const f of frames)for(const s of 'LR')assert.ok(Math.abs(f.fx['ey'+s])<.1,s+' drift '+f.fx['ey'+s]);
}

test('iris loss, wider lids and noisy up scores cannot lift a resting gaze',async()=>{
  const {feed}=await calibrated(gaze());
  for(const change of [{left:0},{right:0},{left:0,right:0},{left:.5,right:.5},{open:1.9},
    {up:.7,peer:0,dy:-8},{up:0,peer:.7,dy:-8},{up:.35},{dy:-8}]){
    centred(feed(gaze(change),20));
  }
  centred([...feed(rollEyes,1),...feed(gaze(),8)]);
});

test('a single false up frame is ignored even at low capture rates',async()=>{
  for(const fps of [10,15,60]){
    const {feed,solver}=await faceRun(fps);
    feed(gaze(),fps*3);
    assert.ok(solver.ready);
    centred([...feed(rollEyes,1),...feed(gaze(),8)]);
    assert.ok(feed(gaze({up:.35,dy:-6}),12).at(-1).fx.eyL<-8);
  }
});

test('looking down for seconds does not move the vertical baseline during automatic recentring',async()=>{
  const {feed}=await calibrated(gaze());
  feed(gaze(),6*30);
  const low=feed(gaze({down:.45,dy:7}),10*30);
  assert.ok(low.at(-1).fx.eyL>8);
  const back=feed(gaze(),60);
  assert.ok(back.every(f=>f.fx.eyL>-.1&&f.fx.eyR>-.1));
  centred(back.slice(-10));
});

test('a finger or palm over either eye blocks even a false bilateral roll, including brief hand loss',async()=>{
  const {feed}=await calibrated(gaze());
  for(const hand of [handAtEye(362,263),handAtEye(33,133,true)]){
    centred(feed(rollEyes,1)); // Face callback arrives before the hand.
    centred(feed(rollEyes,20,{hands:[hand]}));
    centred(feed(rollEyes,3));
    centred(feed(gaze(),10));
  }
});

test('uncovered upward gaze still works and a roll requires sustained bilateral iris loss',async()=>{
  const {feed}=await calibrated(gaze());
  const away=handAtEye(362,263,false,105);
  const look=feed(gaze({up:.35,dy:-6}),12,{hands:[away]});
  assert.ok(look[3].fx.eyL<-5&&look.at(-1).fx.eyR<-8);
  for(const change of [{left:0},{right:0},{left:0,right:0,open:.6}]){
    const normal=feed(gaze({...change,up:.55,dy:-11}),18);
    assert.ok(normal.every(f=>f.fx.eyL>-22&&f.fx.eyR>-22));
  }
  const hand=handAtEye(362,263);
  const roll=feed(rollEyes,20,{hands:[hand],t:0});
  assert.ok(roll[2].fx.eyL>-22&&roll.at(-1).fx.eyL<-26&&roll.at(-1).fx.eyR<-26);
  centred(feed(rollEyes,24,{hands:[hand]}).slice(-4));
  assert.ok(feed(rollEyes,24,{hands:[{...hand,held:true}]}).at(-1).fx.eyR<-26);
});

test('calibration waits for uncovered eyes and ordinary upward gaze works without pixel readings',async()=>{
  const {solver,feed}=await faceRun();
  feed(rollEyes,90,{hands:[handAtEye(33,133)]});
  assert.ok(!solver.ready);
  centred(feed(rest,90).slice(-10));
  assert.ok(solver.ready);
  const up=gaze({up:.35,dy:-6});
  assert.ok(feed({...up,extra:null},12).at(-1).fx.eyR<-8);
});

for(const [side,other] of [['Left','Right'],['Right','Left']]){
  test('a light '+side.toLowerCase()+' raise does not lift the resting brow',async()=>{
    const {feed,neutral}=await calibrated(),key=side[0],peer=other[0];
    const held=feed(stimulus(calm,'gentle'+key,0),24);
    const lift=(f,s)=>neutral['browY'+s]-f['browY'+s];
    assert.ok(lift(held[1],key)>.01 && lift(held.at(-1),key)>.03,'lost the small raise');
    const motion=Math.max(...held.map(f=>Math.abs(lift(f,peer))));
    assert.ok(motion<.006,'resting brow moved by '+motion);
    const released=feed(rest,12).at(-1);
    for(const s of 'LR')assert.ok(Math.abs(lift(released,s))<.002,'release '+s);
  });

  test('a light '+side.toLowerCase()+' raise leaves both eyelids at rest',async()=>{
    const {feed,neutral}=await calibrated();
    const held=feed(stimulus(calm,'gentle'+side[0],0),24);
    const frames=held.concat(feed(rest,12));
    // The renderer moves the upper and lower contours even at zero blink.
    for(const s of 'LR')for(const part of ['lidUpA','lidUpB','lidLowA','lidLowB']){
      const key=part+s,drift=Math.max(...frames.map(f=>Math.abs(f[key]-neutral[key])));
      assert.ok(drift<.05,key+' moved by '+drift);
    }
  });

  test('blinks and winks still work with a light '+side.toLowerCase()+' raise',async()=>{
    const {feed}=await calibrated(),raised=stimulus(calm,'gentle'+side[0],0);
    feed(raised,12);
    for(const action of ['blink','winkL','winkR']){
      const eyes=stimulus(calm,action,0);
      const points=eyes.points.map((x,i)=>x===rest.points[i]?raised.points[i]:x);
      const scores={...eyes.scores,['browOuterUp'+side]:raised.scores['browOuterUp'+side]};
      const closed=feed({...eyes,points,scores},action==='blink'?4:24);
      for(const s of ['Left','Right']){
        const shut=action==='blink'||action==='wink'+s[0];
        assert.ok(closed.slice(2).every(f=>shut?f['blink'+s]>.95:f['blink'+s]<.1),action+' '+s);
      }
      const open=feed(raised,12).at(-1);
      assert.ok(open.blinkLeft<.1 && open.blinkRight<.1,action+' release');
    }
  });

  test('a held light '+side.toLowerCase()+' raise survives automatic recentring',async()=>{
    const {feed}=await calibrated(),key=side[0],peer=other[0];
    feed(rest,6*30); // Enter the faster neutral update before lifting the brow.
    const held=feed(stimulus(calm,'gentle'+key,0),6*30);
    assert.ok(held.slice(6).every(f=>-f['browY'+key]>.03),'relearned the raised brow');
    assert.ok(held.every(f=>Math.abs(f['browY'+peer])<.002),'other brow joined in');
    const released=feed(rest,12).at(-1);
    assert.ok(Math.max(Math.abs(released.browYL),Math.abs(released.browYR))<.002);
  });

  test('raising the '+side.toLowerCase()+' brow leaves the resting brow in place',async()=>{
    const {feed,neutral}=await calibrated(),key=side[0],peer=other[0];
    const held=feed(stimulus(calm,'brow'+key,0),24);
    assert.ok(held.at(-1)['browY'+key]<-3.5,'lost the raised brow');
    for(const [part,limit] of [['browY',.35],['browSlope',.01],['arch',.12]]){
      const field=part+peer;
      const drift=Math.max(...held.map(f=>Math.abs(f[field]-neutral[field])));
      assert.ok(drift<limit,field+' moved by '+drift);
    }
    const released=feed(rest,12).at(-1);
    assert.ok(Math.max(Math.abs(released.browYL),Math.abs(released.browYR))<.15);
  });

  test('a '+side.toLowerCase()+' wink after a long rest survives fast recentring',async()=>{
    const {feed}=await calibrated();
    feed(rest,20*30); // The stillness timer is full when the wink starts.
    const held=feed(stimulus(calm,'wink'+side[0],0),6*30);
    for(const [i,f] of held.entries()){
      if(i>=2)assert.ok(f['blink'+side]>.95,'reopened on frame '+(i+1));
      assert.ok(f['blink'+other]<.1,'opposite eye on frame '+(i+1));
    }
    const open=feed(rest,6).at(-1);
    assert.ok(open.blinkLeft<.1 && open.blinkRight<.1,'release after long rest');
  });

  test('the same partial '+side.toLowerCase()+' wink settles from open and closed',async()=>{
    const wink=stimulus(calm,'wink'+side[0],0);
    // Use the centre of the jitter test below, with the blink score still high.
    const partial={...wink,points:wink.points.map((x,i)=>rest.points[i]+.725*(x-rest.points[i]))};
    async function approach(start){
      const {feed}=await calibrated();
      feed(start,15);
      return feed(partial,180);
    }
    const closing=await approach(rest),opening=await approach(wink);
    for(const index of [44,179]){
      const a=closing[index],b=opening[index],key='blink'+side;
      assert.ok(Math.abs(a[key]-b[key])<.02,'different closure '+a[key]+' / '+b[key]);
      assert.ok(Math.max(a[key],b[key])<.9,'latched shut');
      // Eyelid contours also move when the blink channel is zero.
      for(const part of ['lidUpA','lidUpB','lidLowA','lidLowB']){
        const field=part+side[0];
        assert.ok(Math.abs(a[field]-b[field])<.1,field+' depends on approach');
      }
    }
  });

  test('a held '+side.toLowerCase()+' wink stays closed while the other eye blinks',async()=>{
    const {feed}=await calibrated(),wink=stimulus(calm,'wink'+side[0],0);
    const both=stimulus(calm,'blink',0),key='eyeBlink'+other;
    feed(wink,24);
    const frames=Array.from({length:11},(_,i)=>{
      const t=1-Math.abs(i-5)/5;
      const points=wink.points.map((x,j)=>x+t*(both.points[j]-x));
      const scores={...wink.scores,[key]:wink.scores[key]+t*(both.scores[key]-wink.scores[key])};
      return feed({...wink,points,scores},1)[0];
    });
    const minimum=Math.min(...frames.map(f=>f['blink'+side]));
    assert.ok(minimum>.95,'held eye reopened to '+minimum);
    assert.ok(Math.max(...frames.map(f=>f['blink'+other]))>.95,'lost the other blink');
    const end=feed(wink,4).at(-1);
    assert.ok(end['blink'+side]>.95&&end['blink'+other]<.1,'other eye did not reopen');
    const released=feed(rest,4).at(-1);
    assert.ok(released.blinkLeft<.1&&released.blinkRight<.1,'wink did not release');
  });

  test('a held '+side.toLowerCase()+' wink stays shut and releases with the lids',async()=>{
    const {feed,neutral}=await calibrated(),wink=stimulus(calm,'wink'+side[0],0);
    const held=feed(wink,24);
    for(const [i,face] of held.entries()){
      if(i>=2)assert.ok(face['blink'+side]>.95,'reopened on frame '+(i+1));
      assert.ok(face['blink'+other]<.1,'opposite eye on frame '+(i+1));
    }
    // The painter also deforms each lid independently of the blink channel.
    for(const part of ['lidUpA','lidUpB','lidLowA','lidLowB']){
      const key=part+other[0];
      assert.ok(Math.abs(held.at(-1)[key]-neutral[key])<1,'open eye drifted at '+key);
    }
    // Keep posing beyond the point where a still face normally recentres.
    assert.ok(feed(wink,6*30).every(f=>f['blink'+side]>.95),'wink became neutral');
    const open=feed(rest,6).at(-1);
    assert.ok(open.blinkLeft<.1&&open.blinkRight<.1,'release');
    // A high score alone must not pin a half-open lid shut.
    const half={...wink,points:wink.points.map((x,i)=>(x+rest.points[i])/2)};
    const squint=feed(half,24).at(-1);
    assert.ok(squint['blink'+side]<.8,'partial closure');
    // Less than half an input pixel of motion near the wink transition.
    feed(rest,15);
    const noisy=Array.from({length:42},(_,i)=>{
      const t=.725+.02*Math.sin(2*Math.PI*3*i/30);
      const points=wink.points.map((x,j)=>rest.points[j]+t*(x-rest.points[j]));
      return feed({...wink,points},1)[0]['blink'+side];
    }).slice(16);
    assert.ok(Math.max(...noisy)-Math.min(...noisy)<.15,'unstable partial wink');
    feed(rest,12);
    const both=feed(stimulus(calm,'blink',0),24).at(-1);
    assert.ok(both.blinkLeft>.95&&both.blinkRight>.95,'both shut');
  });
}

test('small simultaneous raises retain both sides with and without outer scores',async()=>{
  for(const name of ['gentleBoth','gentlePoints']){
    const {feed}=await calibrated(),held=feed(stimulus(calm,name,0),24);
    for(const s of 'LR'){
      assert.ok(-held[1]['browY'+s]>.015,name+' onset '+s);
      assert.ok(-held.at(-1)['browY'+s]>.05,name+' held '+s);
    }
  }
});

test('movement on both sides counts even if only one outer brow has a strong score',async()=>{
  const left=stimulus(calm,'gentleL',0),right=stimulus(calm,'gentleR',0);
  const points=left.points.map((x,i)=>x+2/3*(right.points[i]-rest.points[i]));
  for(const browOuterUpRight of [.08,rest.scores.browOuterUpRight]){
    const {feed}=await calibrated();
    const pose={...left,points,scores:{...left.scores,browOuterUpRight}};
    const held=feed(pose,24).at(-1);
    assert.ok(held.browYL<-.08 && held.browYR<-.08,'lost the weaker side');
  }
});

test('small score changes cannot animate an otherwise resting brow',async()=>{
  const {feed}=await calibrated(),pose=stimulus(calm,'browL',0);
  for(const [key,base] of [['browInnerUp',.145],['browOuterUpRight',.22]]){
    const still=Array.from({length:40},(_,i)=>{
      const scores={...pose.scores,[key]:base+.025*Math.sin(2*Math.PI*3*i/30)};
      return feed({...pose,scores},1)[0].browYR;
    }).slice(10);
    assert.ok(Math.max(...still.map(Math.abs))<.35,'other brow followed '+key);
  }
});

test('subpixel noise on a weaker brow does not toggle the single-brow correction',async()=>{
  const {feed}=await calibrated(),left=stimulus(calm,'browL',0),right=stimulus(calm,'browR',0);
  const weaker=Array.from({length:40},(_,i)=>{
    const amount=.2+.02*Math.sin(2*Math.PI*3*i/30);
    const points=left.points.map((x,j)=>x+amount*(right.points[j]-rest.points[j]));
    return feed({...left,points},1)[0].browYR;
  }).slice(10);
  const span=Math.max(...weaker)-Math.min(...weaker);
  assert.ok(span<.01,'unstable second brow '+span);
});

for(const [weak,strong] of [['Right','Left'],['Left','Right']]){
  const full=stimulus(calm,'brow'+strong[0],0),other=stimulus(calm,'brow'+weak[0],0);
  const key='browOuterUp'+weak,field='browY'+weak[0];
  function paired(px,score){
    const points=full.points.map((x,i)=>x+px/24*(other.points[i]-rest.points[i]));
    return {...full,points,scores:{...full.scores,[key]:score}};
  }

  test('the smaller '+weak.toLowerCase()+' raise settles at the same height from either direction',async()=>{
    async function approach(start){
      const {feed}=await calibrated();
      feed(start,15);
      return -feed(paired(6.5,.22),54).at(-1)[field];
    }
    const up=await approach(full),down=await approach(paired(12,.39));
    assert.ok(Math.min(up,down)>.2,'lost the smaller raise');
    assert.ok(Math.abs(up-down)<.05,'different resting heights '+up+' / '+down);
  });

  test('a strong raise preserves a light '+weak.toLowerCase()+' raise',async()=>{
    const {feed}=await calibrated();
    const held=feed(paired(3,.15),24).at(-1);
    assert.ok(-held['browY'+strong[0]]>3.5,'lost the stronger side');
    assert.ok(-held[field]>.025 && -held[field]<.35,'weak lift '+(-held[field]));
    const released=feed(full,12).at(-1);
    assert.ok(Math.abs(released[field])<.01,'weak side stayed up');
  });

  test('noise near an uneven '+weak.toLowerCase()+' raise stays small',async()=>{
    const {feed}=await calibrated();
    const series=Array.from({length:70},(_,i)=>{
      const px=6.5+.8*Math.sin(2*Math.PI*3*i/30);
      return feed(paired(px,.22),1)[0][field];
    }).slice(-30);
    const span=Math.max(...series)-Math.min(...series);
    assert.ok(span<.2,'amplified jitter '+span);
  });
}

test('the live solver supplies brow motion without the scripted idle cycle',async()=>{
  const {feed}=await calibrated();
  for(const face of feed(rest,60)){
    assert.equal(face.browDrift,false);
    assert.ok(Math.abs(face.browYL)<.001&&Math.abs(face.browYR)<.001);
  }
});

test('both brows can rise together or by different amounts',async()=>{
  const {feed}=await calibrated();
  const left=stimulus(calm,'browL',0),right=stimulus(calm,'browR',0);
  function raise(amount){
    const points=left.points.map((v,i)=>v+amount*(right.points[i]-rest.points[i]));
    const base=rest.scores.browOuterUpRight;
    const scores={...left.scores,browOuterUpRight:base+amount*(right.scores.browOuterUpRight-base)};
    return feed({...rest,points,scores},24).at(-1);
  }
  const both=raise(1);
  assert.ok(both.browYL<-6&&both.browYR<-6);
  const uneven=raise(.4);
  assert.ok(uneven.browYL<uneven.browYR&&uneven.browYR<-1);
});

test('the solver learns a resting face, then follows a shout and a tongue on finite numbers',async()=>{
  const {createFaceSolver}=await load();
  // Readings of a rendered 3D head, with and without the extra measurements.
  const heads=JSON.parse(fs.readFileSync(path.join(__dirname,'live_face_frames.json'),'utf8'));
  const result=({points,scores,matrix,extra})=>({extra,
    faceLandmarks:[Array.from({length:points.length/3},(_,i)=>({x:points[3*i],y:points[3*i+1],z:points[3*i+2]}))],
    faceBlendshapes:[{categories:Object.entries(scores).map(([categoryName,score])=>({categoryName,score}))}],
    facialTransformationMatrixes:[{data:matrix}]});
  const finite=(v,at)=>{
    if(typeof v==='number')assert.ok(Number.isFinite(v),at);
    else if(v&&typeof v==='object')for(const k of Object.keys(v))finite(v[k],at+'.'+k);
  };
  for(const extra of [true,false]){
    const solver=createFaceSolver(pack.tables),video={videoWidth:640,videoHeight:480};
    let t=1000;
    const step=(name,n)=>{
      const seen=name?result({...heads[name],...!extra&&{extra:null}}):{faceLandmarks:[]};
      let out;
      for(let i=0;i<n;i++){solver.observe(seen,video,t+=33);out=solver.frame(1/30,{yaw:.1,pitch:-.1})}
      finite(out,name||'lost');
      return out;
    };
    solver.restart();
    assert.ok(!solver.ready);
    const calm=step('calm',90);
    assert.ok(solver.ready);
    assert.equal(calm.gazeX,-1.1*.1);
    assert.ok(calm.face.l2d.h<1.5,'resting mouth '+calm.face.l2d.h);
    const shout=step('shout',45);
    assert.ok(shout.face.l2d.h>8,'shout '+shout.face.l2d.h);
    const tongue=step('tongue',45);
    if(extra)assert.ok(tongue.face.fx.tg>.5,'tongue '+tongue.face.fx.tg);
    assert.ok(step(null,150).face.l2d.h<2);
    // Without the mood model, 1.5 s of crying brings tears and laughing does not.
    step('calm',60);
    let tears=0;
    for(let i=0;i<45;i++)tears=Math.max(tears,step('cry',1).face.fx.tear);
    assert.ok(tears>.4,'tears '+tears);
    step('calm',90);tears=0;
    for(let i=0;i<70;i++)tears=Math.max(tears,step('laugh',1).face.fx.tear);
    assert.ok(tears<.1,'tears while laughing '+tears);
    // Recalibrating starts over instead of keeping the old resting face.
    solver.restart();assert.ok(!solver.ready);
  }
});
