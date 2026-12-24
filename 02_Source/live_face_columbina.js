// Columbina's drawing half of the optional expressions pack. The painters for
// eyes, brows, mouth and cheeks are the ones Sandrone uses; here they are fed
// Columbina's own artwork and laid on patches that turn with her face.
//
// Her stage draws layers back to front and accepts functions in that list, so
// the pack hides the layers it replaces and inserts its own draws. Free names
// are the same as in live_face_kit.js.
const LILY=(()=>{
  // Where the shared painters' windows sit on her drawing (960 x 1200).
  const EYES=[{x:323,y:373},{x:508,y:374}],MOUTH={x:444,y:474,w:81,h:50},BLUSH={x:341,y:420,w:282,h:98};
  const BROWS=[{id:31,w:104,h:54},{id:32,w:104,h:54}];
  return {EYES,MOUTH,BLUSH,BROWS};
})();

function columbinaProgram(gl){
  const vertex=`#version 300 es
layout(location=0) in vec2 p00;layout(location=1) in vec2 p10;
layout(location=2) in vec2 p01;layout(location=3) in vec2 p11;
layout(location=4) in vec2 uv;layout(location=5) in vec2 offset;layout(location=6) in vec4 slope;
uniform vec2 blend;uniform vec4 view;uniform mat3 bone;
out vec2 st,world;out vec4 hill;
void main(){
 vec2 xy=mix(mix(p00,p10,blend.x),mix(p01,p11,blend.x),blend.y)+offset;
 vec2 p=(bone*vec3(xy,1.)).xy;
 gl_Position=vec4(((p-view.xy)/view.zw-.5)*vec2(2.,-2.),0.,1.);
 st=uv;world=xy;hill=slope;
}`;
  const fragment=`#version 300 es
precision highp float;
uniform sampler2D tex;uniform vec3 flesh;uniform vec4 mood;
in vec2 st,world;in vec4 hill;out vec4 frag;
void main(){
 const int skin=0;vec4 base=texture(tex,st);
 ${TOON}
}`;
  const program=gl.createProgram();
  for(const [type,text] of [[gl.VERTEX_SHADER,vertex],[gl.FRAGMENT_SHADER,fragment]]){
    const shader=gl.createShader(type);
    gl.shaderSource(shader,text);gl.compileShader(shader);
    if(!gl.getShaderParameter(shader,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(shader));
    gl.attachShader(program,shader);gl.deleteShader(shader);
  }
  gl.linkProgram(program);
  if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program));
  return program;
}

async function createColumbinaKit(window,{gl,program,canvas,stage,layers,bodyMotion,cell}){
  const {EYES,MOUTH,BLUSH,BROWS}=LILY;
  const by=new Map(layers.map(l=>[l.id,l])),name=id=>by.get(id).name;
  const keys=l=>l.poses.map(p=>typeof p==='string'?
    new Float32Array(Uint8Array.from(atob(p),c=>c.charCodeAt(0)).buffer):p);
  const image=async src=>{
    if(typeof src!=='string')return createImageBitmap(src);
    const im=new Image();im.src=src;await im.decode();return im;
  };
  // Her eye, brow, mouth and blush layers. Decoded together: one at a time,
  // each would wait for another frame of the running page.
  const drawn=new Map(await Promise.all(layers.filter(l=>l.id>=15&&l.id<=41&&l.id!==39)
    .map(async l=>[l.id,await image(l.image)])));
  const canvasOf=(w,h)=>{const c=document.createElement('canvas');c.width=w;c.height=h;return c};
  // Several of her layers on one transparent sheet.
  function sheet(box,ids){
    // Kept in main memory: the painters read them back every frame.
    const c=canvasOf(box.w,box.h),pen=c.getContext('2d',{willReadFrequently:true});
    for(const id of ids){const l=by.get(id);pen.drawImage(drawn.get(id),l.x-box.x,l.y-box.y)}
    return c;
  }

  // One smooth surface through the nine poses of several layers, sampled on a
  // regular grid. Least squares, because each layer has its own small mesh.
  function follow(box,ids,nx,ny,part=null){
    const terms=(x,y)=>{
      const u=2*(x-box.x)/box.w-1,v=2*(y-box.y)/box.h-1;
      return [1,u,v,u*u,u*v,v*v,u*u*u];
    };
    const T=7,points=[];
    for(const id of ids){
      const k=keys(by.get(id));
      for(let i=0;i<k[4].length;i+=2)points.push([terms(k[4][i],k[4][i+1]),k,i]);
    }
    const A=Array.from({length:T},(_,r)=>Array.from({length:T+18},(_,c)=>c===r?1e-3*points.length:0));
    for(const [q,k,i] of points)for(let r=0;r<T;r++){
      for(let c=0;c<T;c++)A[r][c]+=q[r]*q[c];
      for(let p=0;p<9;p++)for(let a=0;a<2;a++)A[r][T+2*p+a]+=q[r]*(k[p][i+a]-k[4][i+a]);
    }
    for(let r=0;r<T;r++){
      let best=r;
      for(let j=r+1;j<T;j++)if(Math.abs(A[j][r])>Math.abs(A[best][r]))best=j;
      [A[r],A[best]]=[A[best],A[r]];
      for(let j=0;j<T;j++)if(j!==r){
        const f=A[j][r]/A[r][r];
        for(let c=r;c<T+18;c++)A[j][c]-=f*A[r][c];
      }
    }
    const n=nx*ny,out=part||new Float32Array(18*n);
    for(let j=0;j<ny;j++)for(let i=0;i<nx;i++){
      const x=box.x+box.w*i/(nx-1),y=box.y+box.h*j/(ny-1);
      if(part&&(x<481)!==(ids[0]===40))continue;
      const q=terms(x,y);
      for(let p=0;p<9;p++)for(let a=0;a<2;a++){
        let d=0;
        for(let r=0;r<T;r++)d+=q[r]*A[r][T+2*p+a]/A[r][r];
        out[2*(p*n+j*nx+i)+a]=(a?y:x)+d;
      }
    }
    return out;
  }

  // Lash centre lines and how far each lash thins on the way down, read from
  // the open and closed artwork at the 24 columns the eye painter expects.
  function lashes(open,shut){
    const read=c=>{
      const {width:w,height:h}=c,d=c.getContext('2d').getImageData(0,0,w,h).data,mid=[],tall=[];
      for(let x=0;x<w;x++){
        let s=0,m=0;
        for(let y=0;y<h;y++){const a=d[4*(y*w+x)+3]/255;s+=a;m+=a*(y+.5)}
        mid.push(s>1.2?m/s:NaN);tall.push(s);
      }
      const first=mid.findIndex(Number.isFinite),last=mid.findLastIndex(Number.isFinite);
      for(let x=0;x<w;x++)if(!Number.isFinite(mid[x]))mid[x]=mid[x<first?first:x>last?last:x-1];
      const soft=v=>v.map((_,x)=>{let s=0,k=0;for(let o=-5;o<=5;o++){const g=Math.exp(-o*o/12);s+=g*v[Math.max(0,Math.min(w-1,x+o))];k+=g}return s/k});
      return [soft(mid),soft(tall)];
    };
    const [a,ta]=read(open),[b,tb]=read(shut),at=(v,i)=>v[Math.min(v.length-1,8+5*i)];
    const row=f=>Array.from({length:24},(_,i)=>f(i));
    return [row(i=>at(a,i)),row(i=>at(b,i)),row(i=>Math.max(.4,Math.min(1,at(tb,i)/Math.max(1,at(ta,i)))))];
  }

  const WINDOW={w:132,h:88},eyes={};
  const add=(id,box,sheetCanvas)=>{eyes[id]={x:box.x,y:box.y,image:sheetCanvas}};
  const blank=canvasOf(1,1),lids=[],iris=[];
  for(let side=0;side<2;side++){
    const box={...EYES[side],...WINDOW},part=(id,ids)=>{const c=sheet(box,ids);add(id,box,c);return c};
    const upper=part(40+side,[19+side]),closed=part(36+2*side,[15+2*side]);
    part(37+2*side,[16+2*side]);part(42+side,[21+side]);
    part(52+side,[29+side]);part(48+2*side,[25+side]);
    part(49+2*side,[27+side]);part(44+2*side,[23+side]);
    eyes[45+2*side]={x:box.x,y:box.y,image:blank};
    lids.push(lashes(upper,closed).map((v,i)=>i<2?v.map(y=>y+box.y):v));
    const l=by.get(27+side);iris.push([l.x+l.width/2-box.x,l.y+l.height/2-box.y]);
  }
  for(const [id,own] of [[58,34],[59,35],[60,36],[61,37],[62,38]])add(id,MOUTH,sheet(MOUTH,[own]));

  const browBox=BROWS.map(({id,w,h})=>{
    const l=by.get(id);return {x:Math.round(l.x+l.width/2-w/2),y:Math.round(l.y+l.height/2-h/2),w,h,id};
  });
  const cheek=follow(BLUSH,[40],24,10,new Float32Array(18*240));follow(BLUSH,[41],24,10,cheek);
  const face42=by.get(42),nFace=face42.nx*face42.ny,contour=new Float32Array(18*nFace);
  keys(face42).forEach((k,p)=>contour.set(k,2*p*nFace));
  // The same layer names and layout the painters and the landmark table use.
  const L=(id,box,ids,nx,ny,art,poses)=>({name:id,scope:'face',nx,ny,box,image:art,poses:poses||follow(box,ids,nx,ny)});
  const eyeBox=EYES.map(e=>({...e,...WINDOW}));
  const own=[
    {name:'脸部轮廓',scope:'face',nx:face42.nx,ny:face42.ny,poses:contour},
    L('鼻尖',{x:474,y:454,w:22,h:22},[39],3,3,blank),
    L('腮红',BLUSH,null,24,10,sheet(BLUSH,[40,41]),cheek),
    L('眉R',browBox[0],[31],12,7,sheet(browBox[0],[31])),
    L('眉L',browBox[1],[32],12,7,sheet(browBox[1],[32])),
    L('眼R',eyeBox[0],[19,29,21,15],20,14,canvasOf(132,88)),
    L('眼L',eyeBox[1],[20,30,22,17],20,14,canvasOf(132,88)),
    L('微笑',MOUTH,[33,34,35,36,37,38],14,9,sheet(MOUTH,[33]))
  ];
  // Landmarks: the shared table, moved to her windows.
  const shift={'眼R':[-4,3],'眼L':[1,4],'微笑':[-3,-1],'腮红':[-2,1],'鼻尖':[0,3],'眉R':[-1,-3],'眉L':[-1,-1],'脸部轮廓':[-2,1]};
  const profile={pivot:[0,0],marks:Object.fromEntries(Object.entries(FaceSurface.sandrone.marks).map(([k,list])=>
    [k,list.map(([id,x,y,...role])=>[id,x+shift[k][0],y+shift[k][1],...role])]))};
  RIG={X:EYES.map(e=>e.x),Y:EYES.map(e=>e.y),lids,iris,mouth:[MOUTH.x,MOUTH.y],brow:'52,38,66',jelly:.35};
  const face=await Expressions.create(gl,own,{eyes});
  const surface=FaceSurface.create(own,profile);
  window.fine=window.fineKit;

  // ── GPU side: one vertex array per patch.
  const previous=gl.getParameter(gl.VERTEX_ARRAY_BINDING),inUse=gl.getParameter(gl.CURRENT_PROGRAM);
  const loc=Object.fromEntries(['blend','view','bone','tex','flesh','mood'].map(k=>[k,gl.getUniformLocation(program,k)]));
  const patches=new Map();
  for(const l of own){
    if(l.name==='鼻尖')continue;
    const vao=gl.createVertexArray(),n=l.nx*l.ny,uv=new Float32Array(2*n),idx=[];
    for(let j=0;j<l.ny;j++)for(let i=0;i<l.nx;i++){
      const a=j*l.nx+i;uv[2*a]=i/(l.nx-1);uv[2*a+1]=j/(l.ny-1);
      if(i+1<l.nx&&j+1<l.ny)idx.push(a,a+1,a+l.nx+1,a,a+l.nx+1,a+l.nx);
    }
    gl.bindVertexArray(vao);
    const buffer=(data,target=gl.ARRAY_BUFFER,use=gl.STATIC_DRAW)=>{
      const b=gl.createBuffer();gl.bindBuffer(target,b);gl.bufferData(target,data,use);return b;
    };
    const pos=buffer(l.poses);
    buffer(uv);gl.enableVertexAttribArray(4);gl.vertexAttribPointer(4,2,gl.FLOAT,false,0,0);
    const delta=new Float32Array(2*n),offset=buffer(delta,gl.ARRAY_BUFFER,gl.DYNAMIC_DRAW);
    gl.enableVertexAttribArray(5);gl.vertexAttribPointer(5,2,gl.FLOAT,false,0,0);
    for(let i=0;i<4;i++)gl.enableVertexAttribArray(i);
    buffer(new Uint16Array(idx),gl.ELEMENT_ARRAY_BUFFER);
    const whole=l.name==='脸部轮廓'||l.name==='腮红';
    patches.set(l.name,{vao,pos,offset,delta,n,count:idx.length,rest:l.poses.subarray(8*n,10*n),
      bend:whole?bindFaceOffsets(l,l.poses):null});
  }
  gl.bindVertexArray(previous);gl.useProgram(inUse);
  if(gl.getError()!==gl.NO_ERROR)throw Error('新表情的图层没有准备好');

  // Symbols and tears, on the same square canvas as Sandrone's.
  const SIZE=960,SPAN=392;
  const top=canvasOf(SIZE,SIZE),ink=top.getContext('2d'),shot=canvasOf(SIZE,SIZE),copy=shot.getContext('2d');
  top.id='face-marks';top.setAttribute('aria-hidden','true');top.hidden=true;
  canvas.after(top);window.fxFace=shot;

  let sample=null,shown=null,offsets=null,view=null,points=null,row=null,lag=null,clock=0;
  const clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
  // The 嘴巴开合 slider adds to the solved mouth.
  function trimmed(face,mouth){
    const q={...face.l2d},more=27*mouth/100;
    if(!more)return {...face};
    q.h=clamp(q.h+more,0,28.5);if(q.h<.35)q.h=0;
    if(more>0){q.g=Math.max(q.g,Math.min(1,more/14)*(1-q.c));q.t=Math.max(q.t,Math.min(.18*q.h,4.5))}
    q.t=Math.min(q.t,.45*q.h+.2);
    return {...face,l2d:q};
  }
  window.faceAt=id=>{
    if(!points)points=surface.project(view.x,view.y,0,0,0,face.landmarks);
    const p=points[id],r=view.root,k=SIZE/SPAN;
    if(!p)return null;
    const x=p[0]+view.sway[0],y=p[1]+view.sway[1];
    return [(r[0]*x+r[3]*y+r[6]-view.left)*k,(r[1]*x+r[4]*y+r[7]-view.top)*k];
  };

  // Draw one patch and hand the stage back as it was.
  function draw(id,texture,{lit=false,veil=0,drop=0}={}){
    const p=patches.get(id),step=8*p.n,old=gl.getParameter(gl.CURRENT_PROGRAM),array=gl.getParameter(gl.VERTEX_ARRAY_BINDING);
    gl.useProgram(program);gl.bindVertexArray(p.vao);
    gl.uniform2f(loc.blend,view.tx,view.ty);gl.uniform4fv(loc.view,view.crop);gl.uniformMatrix3fv(loc.bone,false,view.root);
    gl.uniform3f(loc.flesh,0,0,veil?-veil:0);
    const f=shown.fx||{};gl.uniform4f(loc.mood,f.red||0,f.blue||0,0,0);
    gl.disableVertexAttribArray(6);
    // `bend` leaves the shading slopes bound and turns the lighting on.
    let extra=null;
    if(p.bend&&offsets)extra=p.bend(offsets);
    if(p.body)p.delta.set(p.body);else p.delta.fill(0);
    if(extra)for(let i=0;i<extra.length;i++)p.delta[i]+=extra[i];
    const move=id==='眉R'||id==='眉L'?offsets?.brow[id]:id==='微笑'&&offsets?[offsets[8],offsets[9]]:null;
    if(move||drop)for(let i=0;i<p.delta.length;i+=2){p.delta[i]+=move?.[0]||0;p.delta[i+1]+=(move?.[1]||0)+drop}
    gl.bindBuffer(gl.ARRAY_BUFFER,p.offset);gl.bufferSubData(gl.ARRAY_BUFFER,0,p.delta);
    gl.enableVertexAttribArray(5);gl.vertexAttribPointer(5,2,gl.FLOAT,false,0,0);
    gl.bindBuffer(gl.ARRAY_BUFFER,p.pos);
    for(let i=0;i<4;i++)gl.vertexAttribPointer(i,2,gl.FLOAT,false,0,view.ids[i]*step);
    gl.bindTexture(gl.TEXTURE_2D,texture);
    gl.drawElements(gl.TRIANGLES,p.count,gl.UNSIGNED_SHORT,0);
    gl.bindVertexArray(array);gl.useProgram(old);
    return p.delta;
  }

  const HIDDEN=[...Array.from({length:18},(_,i)=>15+i),33,34,35,36,37,38,40,41,42].map(name);
  const kit={
    face,
    feed(next){sample=next},
    get sample(){return sample},
    // Before the neck shadow and the hands: solve the patches for this pose.
    dress(pose,p,params){
      const head=pose.frame[name(42)];row=pose.frame;
      shown=trimmed(sample.face,params.mouth);
      for(const s of params.brow?['L','R']:[])shown['browY'+s]=(shown['browY'+s]||0)-.06*params.brow;
      clock+=p.dt;
      const tune={blink:params.blink,mouth:0,jelly:10,gazeX:params.gazeX+sample.gazeX,gazeY:params.gazeY+sample.gazeY};
      lag=lag?lag.map((v,i)=>v+((i?tune.gazeY:tune.gazeX)-v)*(1-Math.exp(-p.dt*7))):[tune.gazeX,tune.gazeY];
      face.update(0,'live',pose.yaw,pose.pitch,null,tune,null,{...shown,clock,touch:null,
        lagX:(lag[0]-tune.gazeX)*.095,lagY:(lag[1]-tune.gazeY)*.057});
      offsets=faceOffsets(shown);
      Flesh.turn(pose.yaw,pose.pitch);
      const M=head.matrix,crop=pose.crop,at=cell(pose.yaw,pose.pitch),sway=new Float32Array(2);
      if(p.body)bodyMotion([481,430],sway,p,42);
      for(const q of patches.values()){
        q.body=p.body?(q.sway??=new Float32Array(q.delta.length)):null;
        if(q.body){q.body.fill(0);bodyMotion(q.rest,q.body,p,42)}
      }
      points=null;
      view={x:pose.yaw,y:pose.pitch,root:M,crop,sway,ids:at.ids,tx:at.tx,ty:at.ty,tilt:Math.atan2(M[1],M[0])*180/Math.PI};
      view.left=M[0]*(481+sway[0])+M[3]*(415+sway[1])+M[6]-SPAN/2;
      view.top=M[1]*(481+sway[0])+M[4]*(415+sway[1])+M[7]-202;
      const k=canvas.width/crop[2];
      view.region=[(view.left-crop[0])*k,(view.top-crop[1])*k,SPAN*k,SPAN*k];
      window.fxCrop=view.region;
      // The neck shadow follows her jaw line, so give it the same offsets.
      const jaw=patches.get('脸部轮廓'),bent=offsets&&quiet(()=>jaw.bend(offsets));
      if(head.motion){
        head.motion.fill(0);
        if(jaw.body)head.motion.set(jaw.body);
        if(bent)for(let i=0;i<bent.length;i++)head.motion[i]+=bent[i];
      }
      const nose=pose.frame[name(39)].motion;
      if(nose&&offsets)for(let i=0;i<nose.length;i+=2){nose[i]+=offsets[6];nose[i+1]+=offsets[7]}
      for(const id of HIDDEN)row[id].opacity=0;
    },
    // After the hands have arranged the drawing order.
    place(pose){
      const order=pose.orderBackToFront,skin=stage.layers.get(name(42)).tex,tex=id=>face.get(id);
      const before=(id,...steps)=>{const i=order.indexOf(name(id));if(i<0)throw Error('图层顺序变了');order.splice(i,0,...steps)};
      before(42,()=>draw('脸部轮廓',skin));
      before(41,()=>draw('腮红',tex('腮红')));
      before(38,()=>{
        draw('微笑',tex('微笑'));
        const y=tex('舌位');if(y!=null)draw('微笑',tex('舌'),{drop:y});
      });
      before(32,()=>{draw('眉R',tex('眉R'));draw('眉L',tex('眉L'))});
      before(30,()=>{draw('眼R',tex('眼R'));draw('眼L',tex('眼L'))});
      const fx=shown.fx||{},hair=order.indexOf(name(14));
      // A strongly moved brow shows faintly through the fringe.
      if(fx.brow>.02)order.splice(hair+1,0,()=>{
        const veil=.7*Math.min(1,fx.brow);
        draw('眉R',tex('眉R'),{veil});draw('眉L',tex('眉L'),{veil});
      });
      if(fx.tear>.03||fx.sweat>.03)order.splice(hair,0,()=>window.fxUnder(canvas));
    },
    finish(){
      const f=view&&shown?.fx;
      if(!f||!(f.tear>.03||f.vein>.03||f.steam>.03||f.sweat>.03||f.spiral>.03)){
        if(!top.hidden){top.hidden=true;ink.clearRect(0,0,SIZE,SIZE)}
        return;
      }
      if(f.tear>.02){copy.clearRect(0,0,SIZE,SIZE);copy.drawImage(canvas,...view.region,0,0,SIZE,SIZE)}
      ink.clearRect(0,0,SIZE,SIZE);
      drawFx(ink,f,view.tilt,shown.clock??clock);
      const [x,y,w]=view.region,sx=canvas.clientWidth/canvas.width,sy=canvas.clientHeight/canvas.height;
      Object.assign(top.style,{left:canvas.offsetLeft+x*sx+'px',top:canvas.offsetTop+y*sy+'px',
        width:w*sx+'px',height:w*sy+'px'});
      top.hidden=false;
    },
    hide(){
      top.hidden=true;view=null;lag=null;
      if(row)for(const id of [40,41,42])row[name(id)].opacity=undefined;
    },
    marks:top
  };
  // The bend also binds buffers; run it once outside a draw without leaving a trace.
  function quiet(run){
    const array=gl.getParameter(gl.VERTEX_ARRAY_BINDING),old=gl.getParameter(gl.CURRENT_PROGRAM);
    gl.useProgram(program);gl.bindVertexArray(patches.get('脸部轮廓').vao);
    const out=run();
    gl.bindVertexArray(array);gl.useProgram(old);
    return out;
  }
  Object.defineProperty(kit,'view',{get:()=>view});
  return kit;
}
