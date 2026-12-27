// Loaded by measure_expressions.py in a disposable test page.
async calm=>{
  const {cases,phase,centroid,stimulus,observation,stats}=ExpressionProbe;
  const player=window.Sand||window.Columbina;
  const canvas=document.querySelector('#stage canvas'),gl=canvas.getContext('webgl2');
  player.play(false);player.calm(true);player.resetParams();
  for(const key of ['hair','cloth','ribbon'])window.Sand?.set(key,0);
  const {head,binary}=await LiveAssets.unpack('expression');
  const url=URL.createObjectURL(new Blob([head.code],{type:'text/javascript'}));
  const code=await import(url);
  URL.revokeObjectURL(url);
  const art={};
  for(const [name,[at,len]] of Object.entries(head.art)){
    const img=new Image();
    img.src=URL.createObjectURL(new Blob([binary.subarray(at,at+len)],{type:'image/webp'}));
    await img.decode();URL.revokeObjectURL(img.src);
    art[name]=img;
  }
  const kit=await player.faceKit.build(code,art);
  const front={yaw:0,pitch:0,roll:0,gazeX:0,gazeY:0,face:{}};
  const dt=1/30,video={videoWidth:640,videoHeight:480};

  // Keep the same clock phase across cases, independently of the monitor's
  // refresh rate. Only this clock and the pose are controlled at draw time.
  const update=kit.face.update.bind(kit.face);
  let time;
  kit.face.update=(...args)=>{
    if(args[7])args[7]={...args[7],clock:time};
    return update(...args);
  };

  // A brow moves inside its transparent texture AND as a whole in WebGL.
  // Sandrone uploads a constant offset. Columbina uses a per-vertex buffer.
  const names=new Map([['眉R','L'],['眉L','R'],['微笑','mouth']].map(([id,key])=>[kit.face.get(id),key]));
  const bind=gl.bindTexture.bind(gl),upload=gl.texImage2D.bind(gl),draw=gl.drawElements.bind(gl);
  let bound,textures,offsets;
  gl.bindTexture=(type,tex)=>{if(type===gl.TEXTURE_2D)bound=tex;return bind(type,tex)};
  gl.texImage2D=(...a)=>{
    if(textures&&names.has(bound))textures[names.get(bound)]=a.at(-1);
    return upload(...a);
  };
  function vertical(){
    if(!gl.getVertexAttrib(5,gl.VERTEX_ATTRIB_ARRAY_ENABLED))
      return gl.getVertexAttrib(5,gl.CURRENT_VERTEX_ATTRIB)[1];
    const target=gl.COPY_READ_BUFFER,prev=gl.getParameter(gl.COPY_READ_BUFFER_BINDING);
    gl.bindBuffer(target,gl.getVertexAttrib(5,gl.VERTEX_ATTRIB_ARRAY_BUFFER_BINDING));
    const offsets=new Float32Array(gl.getBufferParameter(target,gl.BUFFER_SIZE)/4);
    gl.getBufferSubData(target,0,offsets);
    gl.bindBuffer(target,prev);
    const y=stats(Array.from(offsets.filter((_,i)=>i%2)));
    if(y.span>1e-4)throw Error('Non-rigid layer in the frontal view');
    return y.mean;
  }
  gl.drawElements=(...args)=>{
    const side=names.get(bound);
    if(offsets&&side)offsets[side]??=vertical();
    return draw(...args);
  };

  function measure(name,frame,sample){
    time=phase(name,frame)*dt;offsets={};textures={};
    kit.feed(sample);probeDraw();
    if(!kit.view||gl.getError()!==gl.NO_ERROR)throw Error('Missing live expression draw');
    const marks=kit.face.landmarks,mouth=marks['微笑'];
    const row={case:name,frame,mouthY:offsets.mouth,innerTop:mouth('innerTop')[1]};
    for(const [side,part] of [['L','R'],['R','L']]){
      const tex=textures[side],{width:w,height:h}=tex;
      const rgba=tex.getContext('2d').getImageData(0,0,w,h).data;
      row['commandY'+side]=sample.face['browY'+side];
      row['offsetY'+side]=offsets[side];
      row['browY'+side]=centroid(rgba,w)+offsets[side];
      const eye=marks['眼'+part];
      row['eye'+side]=stats([55,66,77].map(x=>eye('lower',x)[1]-eye('upper',x)[1])).mean;
      row['shut'+side]=sample.face[side==='L'?'blinkLeft':'blinkRight'];
      row['corner'+side]=mouth(side==='L'?'left':'right')[1];
    }
    row.open=mouth('innerBottom')[1]-mouth('innerTop')[1];
    row.width=mouth('right')[0]-mouth('left')[0];
    for(const [k,v] of Object.entries(row))
      if(k!=='case'&&!Number.isFinite(v))throw Error('Non-finite '+k+' in '+name);
    return row;
  }
  function picture(){
    const [x,y,w,h]=kit.view.region;
    const shot=document.createElement('canvas');
    shot.width=shot.height=392;
    shot.getContext('2d').drawImage(canvas,x,y,w,h,0,0,392,392);
    return shot.toDataURL();
  }

  // A stable centre alone would also pass if the painter discarded all
  // small rotations. The two halves must move relative to one another.
  function checkBrowTilt(base){
    function difference(slope){
      measure('still',1,{...base,face:{...base.face,browSlopeL:slope,browSlopeR:slope}});
      return ['L','R'].map(side=>{
        const tex=textures[side],ctx=tex.getContext('2d'),w=tex.width>>1;
        const centre=x=>centroid(ctx.getImageData(x,0,w,tex.height).data,w);
        return centre(tex.width-w)-centre(0);
      });
    }
    const negative=difference(-.002),positive=difference(.002);
    for(const i of [0,1]){
      if(positive[i]-negative[i]<.04)throw Error('Lost small tilt on brow '+('LR'[i]));
    }
  }

  window.replayCase=async (name,checkBrows=false)=>{
    const solver=code.createFaceSolver(head.tables),images={},rows=[];
    solver.restart();
    let tick=0;
    function step(data){
      solver.observe(observation(data),video,1000+(tick++)*1000/30);
      return solver.frame(dt,front);
    }
    const rest=stimulus(calm,'still',0);
    let base;
    for(let n=0;n<90;n++)base=step(rest);
    if(!solver.ready)throw Error('Rest calibration failed');
    kit.feed(base);
    window.Sand?.track(front);
    player.faceKit.use(kit);
    const duration=['still','frozen','noise'].includes(name)?60:24;
    const input=Array.from({length:duration},(_,i)=>stimulus(calm,name,i));
    for(let i=0;i<duration;i++){
      const out=step(input[i]);
      // Independent renderer check: move one brow up 8 drawing units.
      if(name.startsWith('offset'))out.face['browY'+name.at(-1)]=-8;
      const frame=i+1;
      rows.push(measure(name,frame,out));
      if(frame===24)images[name]=picture();
      if(frame===4&&name.startsWith('wink'))images[name+'-early']=picture();
    }
    if(checkBrows){
      checkBrowTilt(base);
      // A positive solver lift can still be cancelled by motion inside the
      // painted texture. Compare both mixed poses to the same neutral draw.
      const neutral=rows.at(-1);
      for(const [strong,weak] of [['L','R'],['R','L']]){
        solver.restart();
        for(let i=0;i<90;i++)step(rest);
        const pose=stimulus(stimulus(calm,'brow'+strong,0),'gentle'+weak,0);
        let out;
        for(let i=0;i<24;i++)out=step(pose);
        const row=measure('still',neutral.frame,out),key='browY'+weak;
        if(neutral[key]-row[key]<.015)throw Error('Lost light raise beside strong brow '+strong);
      }
    }
    player.faceKit.use(null);window.Sand?.track(null);
    const payload=JSON.stringify({name,dt,rest,input});
    const digest=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(payload));
    const id=Array.from(new Uint8Array(digest),v=>v.toString(16).padStart(2,'0')).join('');
    for(const r of rows)r.input=id;
    return {rows,images};
  };
  return cases;
}
