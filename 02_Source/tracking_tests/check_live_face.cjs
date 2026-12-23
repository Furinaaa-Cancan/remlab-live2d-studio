// Check the optional expressions pack as shipped, without a camera or a GPU.
const fs=require('node:fs'),path=require('node:path'),zlib=require('node:zlib'),assert=require('node:assert/strict');
const {test}=require('node:test');
const dist=path.resolve(process.argv[2]);
const page=fs.readFileSync(path.join(dist,'index.html'),'utf8');
const files=JSON.parse(page.match(/const files=(\{[^\n]+\});/)[1]);
const raw=zlib.gunzipSync(Buffer.concat(files.expression.map(([url])=>fs.readFileSync(path.join(dist,url)))));
const cut=4+raw.readUInt32LE(0),pack=JSON.parse(raw.subarray(cut).toString('utf8'));
const load=()=>import('data:text/javascript,'+encodeURIComponent(pack.code));

test('the pack is optional, small and complete',()=>{
  assert.ok(files.expression.reduce((n,[,size])=>n+size,0)<1.5e6);
  assert.equal(Object.keys(pack.art).length,13);
  for(const [name,[start,size]] of Object.entries(pack.art)){
    const image=raw.subarray(4+start,4+start+size);
    assert.equal(image.toString('latin1',0,4)+image.toString('latin1',8,12),'RIFFWEBP',name);
  }
  // Off by default, and only the page that has the switch lists the pack.
  assert.ok(page.includes('id="trial-toggle" type="button" aria-pressed="false"'));
  assert.ok(!fs.readFileSync(path.join(dist,'columbina/index.html'),'utf8').includes('expression-'));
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
