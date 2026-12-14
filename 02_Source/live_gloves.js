// Live glove meshes share a local depth buffer. The stage remains a painter's
// stack, so a hand cannot leave depth behind on another sleeve or the face.
const LiveGloves=(()=>{
  const size=512;

  // Red is coverage, green is the inlay, blue marks the wrist. Depth testing
  // uses a full depth attachment. Alpha only needs to detect finger overlaps.
  const surfaceVS=`#version 300 es
    layout(location=0) in vec3 point;
    layout(location=1) in float axis;
    uniform vec4 rect;
    out float along;
    void main(){
      along=axis;
      gl_Position=vec4(2.*(point.xy-rect.xy)/rect.zw-1.,point.z/320.,1.);
    }`;
  const surfaceFS=`#version 300 es
    precision highp float;
    uniform float gold;
    in float along;
    out vec4 data;
    void main(){
      data=vec4(1.,gold,1.-step(.009,along),gl_FragCoord.z);
    }`;

  const inkVS=`#version 300 es
    uniform vec4 rect;
    uniform mat3 lip;
    out vec2 cuff;
    void main(){
      vec2 uv=vec2(float(gl_VertexID & 1),float(gl_VertexID >> 1));
      cuff=(lip*vec3(rect.xy+uv*rect.zw,1.)).xy;
      gl_Position=vec4(2.*uv-1.,0.,1.);
    }`;
  const inkFS=`#version 300 es
    precision highp float;
    uniform sampler2D surface;
    uniform float density;
    in vec2 cuff;
    out vec4 color;
    void main(){
      vec2 pixel=1./vec2(textureSize(surface,0));
      vec2 uv=gl_FragCoord.xy*pixel, unit=pixel*density;
      vec4 p=texture(surface,uv);
      // Radius in artwork coordinates. Only depth jumps between two white
      // surfaces draw a crease, never triangle edges or material seams.
      float edge=0.,trim=0.,fold=0.,joint=p.b;
      const vec2 rays[8]=vec2[8](vec2(1,0),vec2(-1,0),vec2(0,1),vec2(0,-1),
        vec2(.707,.707),vec2(-.707,.707),vec2(.707,-.707),vec2(-.707,-.707));
      for(int i=0;i<8;i++){
        vec4 q=texture(surface,uv+unit*rays[i]);
        edge=max(edge,abs(p.r-q.r));
        trim=max(trim,abs(p.g-q.g));
        joint=max(joint,q.b);
        if(q.r>.99 && p.g+q.g<.1)
          fold=max(fold,smoothstep(5.,9.,abs(q.a-p.a)*640.));
      }
      float alpha=max(p.r,edge);
      if(alpha==0.){color=vec4(0.);return;}
      vec4 under=texture(surface,uv+unit*vec2(3.1,4.2));
      vec4 over=texture(surface,uv-unit*vec2(1.4,2.1));
      float shadow=max(1.-under.r,over.r>.99?smoothstep(7.,12.,(p.a-over.a)*640.):0.);
      vec3 ink=mix(vec3(255,250,249),vec3(230,217,233),shadow);
      ink=mix(ink,vec3(255,224,165),p.g);
      ink=mix(ink,vec3(183,121,77),trim);
      ink=mix(ink,vec3(135,88,103),fold);
      ink=mix(ink,vec3(98,56,59),p.r==0.?1.:edge);

      // The lining belongs to the sleeve painting. Reveal its front edge
      // over only the wrist, using the same arc as Gloves.frontLip.
      float q=(cuff.x-13.)/84.;
      if(abs(q)<1. && cuff.y>-120.){
        float d=cuff.y-99.65+11.*sqrt(1.-q*q);
        float mask=p.r==0.?step(.0001,joint):p.b;
        ink=mix(ink,vec3(132,83,103),mask*.22*(1.-smoothstep(2.,3.,d)));
        alpha*=1.-mask*(1.-smoothstep(-.5,.5,d));
      }
      color=vec4(ink*(alpha/255.),alpha);
    }`;

  const stageVS=`#version 300 es
    uniform mat3 root;
    uniform vec4 rect,crop;
    uniform vec2 span;
    out vec2 uv;
    void main(){
      vec2 corner=vec2(float(gl_VertexID & 1),float(gl_VertexID >> 1));
      uv=corner*span;
      vec2 p=(root*vec3(rect.xy+corner*rect.zw,1.)).xy;
      gl_Position=vec4(((p-crop.xy)/crop.zw-.5)*vec2(2.,-2.),0.,1.);
    }`;
  const stageFS=`#version 300 es
    precision highp float;
    uniform sampler2D art;
    in vec2 uv;
    out vec4 color;
    void main(){color=texture(art,uv);}`;

  // Inverse of the sleeve transform and the trim basis used by Gloves.frontLip.
  function cuffMatrix(s,m,gold,wrist){
    const det=m[0]*m[4]-m[1]*m[3],sign=s?1:-1;
    function basis(u,v){
      u*=sign;
      return [.82*u+.572*v,.82*v-.572*u,0];
    }
    return [...basis(m[4]/det,-m[1]/det),...basis(-m[3]/det,m[0]/det),
            ...basis(wrist[0]-gold[0],wrist[1]-gold[1])];
  }
  function project(hand,vertices,bone){
    const {s,points,axis,anchors}=hand,[,,elbow,gold,wrist]=anchors;
    const dx=wrist[0]-elbow[0],dy=wrist[1]-elbow[1];
    const ex=bone[0]*dx+bone[3]*dy,ey=bone[1]*dx+bone[4]*dy;
    const length=Math.max(1,Math.hypot(ex,ey)),u=ex/length,v=ey/length;
    hand.lip=cuffMatrix(s,bone,gold,wrist);
    let left=Infinity,top=Infinity,right=-Infinity,bottom=-Infinity;

    // At a right angle the palm's width points along the forearm. Simply
    // collapsing that component pinches the wrist closed. Gradually turn
    // the proximal cross-sections from the palm into the sleeve instead.
    const end=vertices.length-3,ox=vertices[end],oy=vertices[end+1];
    let px=0,py=0;
    for(const i of hand.palm){px+=vertices[i];py+=vertices[i+1]}
    // Do not choose between +pi and -pi as the projected palm crosses
    // behind the wrist. Fade out the turn when its direction is ambiguous.
    const across=v*px-u*py,axial=u*px+v*py,forward=Math.max(0,axial);
    const turn=Math.min(1,Math.hypot(across,forward)/Math.max(1,24*hand.palm.length));
    const bend=turn*Math.atan2(across,forward);
    const scale=length/Math.hypot(dx,dy),reach=49*scale;
    // When the fingers double back over the sleeve, the base of the
    // glove turns round the lip. Keep both ends of that turn fixed.
    const fold=Math.max(0,-axial/Math.max(1,Math.hypot(px,py)));
    const heel=(14+13*scale)*fold**6;
    for(let i=0,j=0;i<axis.length;i++,j+=3){
      let x=vertices[j],y=vertices[j+1],z=vertices[j+2];
      if(axis[i]<.018){
        const t=Math.min(1,(.018-axis[i])/.034),w=t*t*(3-2*t);
        const cos=Math.cos(bend*w),sin=Math.sin(bend*w);
        const dx=x-ox,dy=y-oy;
        x=cos*dx-sin*dy;y=sin*dx+cos*dy;
        const round=Math.max(.25,1-((x*v-y*u)/35)**2);
        const along=w*(reach+.85*(x*u+y*v)-4*(1-w)*heel*round);
        x+=(1-w)*ox-along*u;y+=(1-w)*oy-along*v;
      }
      points[j]=x;points[j+1]=y;points[j+2]=z;
      left=Math.min(left,x);right=Math.max(right,x);
      top=Math.min(top,y);bottom=Math.max(bottom,y);
    }
    const x0=Math.floor(left)-7,y0=Math.floor(top)-7;
    const w=Math.ceil(right)+7-x0,h=Math.ceil(bottom)+7-y0;
    hand.rect=[x0,y0,w,h];
  }

  // Intersect the last drawn triangles in wrist space. Avoid synchronous
  // readPixels on pointer events, including when a hand is behind a fingertip.
  function hitMesh(hand,x,y,pad){
    if(!hand.rect)return false;
    const {rect:[x0,y0,w,h],lip:m,points:p,triangles,axis}=hand;
    if(x<x0-pad||x>x0+w+pad||y<y0-pad||y>y0+h+pad)return false;
    const q=(m[0]*x+m[3]*y+m[6]-13)/84,s=m[1]*x+m[4]*y+m[7];
    const clipped=Math.abs(q)<1&&s>-120&&s<99.65-11*Math.sqrt(1-q*q);
    let front=Infinity,along=0,near=false;
    const r=Math.max(1,pad);
    function edge(ax,ay,bx,by){
      const dx=bx-ax,dy=by-ay;
      const t=Math.min(1,Math.max(0,((x-ax)*dx+(y-ay)*dy)/(dx*dx+dy*dy||1)));
      return (x-ax-dx*t)**2+(y-ay-dy*t)**2<=r*r;
    }
    for(let i=0;i<triangles.length;i+=3){
      const a=triangles[i]*3,b=triangles[i+1]*3,c=triangles[i+2]*3;
      const ax=p[a],bx=p[b],cx=p[c],ay=p[a+1],by=p[b+1],cy=p[c+1];
      if(x<Math.min(ax,bx,cx)-r||x>Math.max(ax,bx,cx)+r||
         y<Math.min(ay,by,cy)-r||y>Math.max(ay,by,cy)+r)continue;
      const det=(bx-ax)*(cy-ay)-(by-ay)*(cx-ax);
      if(Math.abs(det)<1e-7)continue;
      const u=((x-ax)*(cy-ay)-(y-ay)*(cx-ax))/det;
      const v=((bx-ax)*(y-ay)-(by-ay)*(x-ax))/det;
      if(u>=0&&v>=0&&u+v<=1){
        if(!clipped)return true;
        const z=p[a+2]*(1-u-v)+p[b+2]*u+p[c+2]*v;
        if(z<front){
          front=z;
          along=axis[a/3]*(1-u-v)+axis[b/3]*u+axis[c/3]*v;
        }
      }else if(!near&&(!clipped||Math.max(axis[a/3],axis[b/3],axis[c/3])>=.009)){
        near=edge(ax,ay,bx,by)||edge(bx,by,cx,cy)||edge(cx,cy,ax,ay);
      }
    }
    return front<Infinity?along>=.009:near;
  }

  function create(gl,rigs,anchors){
    const target=gl.TEXTURE_2D,fb=gl.DRAW_FRAMEBUFFER;
    function program(vs,fs,names){
      const id=gl.createProgram();
      for(const [type,source] of [[gl.VERTEX_SHADER,vs],[gl.FRAGMENT_SHADER,fs]]){
        const sh=gl.createShader(type);
        gl.shaderSource(sh,source);gl.compileShader(sh);
        if(!gl.getShaderParameter(sh,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(sh));
        gl.attachShader(id,sh);gl.deleteShader(sh);
      }
      gl.linkProgram(id);
      if(!gl.getProgramParameter(id,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(id));
      return {id,...Object.fromEntries(names.map(n=>[n,gl.getUniformLocation(id,n)]))};
    }
    const fill=program(surfaceVS,surfaceFS,['rect','gold']);
    const ink=program(inkVS,inkFS,['rect','lip','surface','density']);
    const stage=program(stageVS,stageFS,['rect','crop','root','span','art']);
    const quad=gl.createVertexArray();
    function buffer(kind,data,usage=gl.STATIC_DRAW){
      const id=gl.createBuffer();
      gl.bindBuffer(kind,id);gl.bufferData(kind,data,usage);
      return id;
    }
    function mesh({axis,triangles,materials},s){
      const vao=gl.createVertexArray();
      gl.bindVertexArray(vao);
      const points=new Float32Array(axis.length*3);
      const positions=buffer(gl.ARRAY_BUFFER,points.byteLength,gl.DYNAMIC_DRAW);
      gl.enableVertexAttribArray(0);gl.vertexAttribPointer(0,3,gl.FLOAT,false,0,0);
      buffer(gl.ARRAY_BUFFER,new Float32Array(axis));
      gl.enableVertexAttribArray(1);gl.vertexAttribPointer(1,1,gl.FLOAT,false,0,0);
      // The raised trim is a separate open surface. Keep it inside the
      // silhouette of the closed mesh even at a grazing viewing angle.
      const parent=Uint16Array.from(axis,(_,i)=>i);
      function find(i){
        while(parent[i]!==i)i=parent[i]=parent[parent[i]];
        return i;
      }
      for(let i=0;i<triangles.length;i+=3){
        const a=find(triangles[i]);
        parent[find(triangles[i+1])]=a;
        parent[find(triangles[i+2])]=a;
      }
      const wrist=find(axis.length-1),body=[],band=[],trim=[];
      for(let i=0;i<triangles.length;i+=3){
        const attached=find(triangles[i])===wrist,gold=materials[i/3]===2;
        if(!attached&&!gold)continue;
        const group=attached?(gold?band:body):trim;
        group.push(triangles[i],triangles[i+1],triangles[i+2]);
      }
      const shell=new Uint16Array(body.concat(band));
      buffer(gl.ELEMENT_ARRAY_BUFFER,new Uint16Array(body.concat(band,trim)));
      const palm=[];
      for(let i=0;i<axis.length;i++)if(axis[i]>.03&&axis[i]<.05)palm.push(3*i);
      return {s,vao,positions,points,palm,body:body.length,trim:trim.length,
              triangles:shell,axis,anchors:anchors[s]};
    }
    function layer(depth){
      const id=gl.createFramebuffer(),texture=gl.createTexture();
      gl.bindFramebuffer(fb,id);gl.bindTexture(target,texture);
      gl.texStorage2D(target,depth?1:Math.log2(size)+1,gl.RGBA8,size,size);
      gl.texParameteri(target,gl.TEXTURE_MIN_FILTER,depth?gl.LINEAR:gl.LINEAR_MIPMAP_LINEAR);
      gl.texParameteri(target,gl.TEXTURE_MAG_FILTER,gl.LINEAR);
      gl.texParameteri(target,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);
      gl.texParameteri(target,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
      gl.framebufferTexture2D(fb,gl.COLOR_ATTACHMENT0,target,texture,0);
      if(depth){
        const z=gl.createRenderbuffer();
        gl.bindRenderbuffer(gl.RENDERBUFFER,z);
        gl.renderbufferStorage(gl.RENDERBUFFER,gl.DEPTH_COMPONENT24,size,size);
        gl.framebufferRenderbuffer(fb,gl.DEPTH_ATTACHMENT,gl.RENDERBUFFER,z);
      }
      if(gl.checkFramebufferStatus(fb)!==gl.FRAMEBUFFER_COMPLETE)throw Error('手套绘制缓冲不可用');
      return {id,texture};
    }
    function bindings(){
      return {vao:gl.getParameter(gl.VERTEX_ARRAY_BINDING),buffer:gl.getParameter(gl.ARRAY_BUFFER_BINDING),
              frame:gl.getParameter(gl.DRAW_FRAMEBUFFER_BINDING),texture:gl.getParameter(gl.TEXTURE_BINDING_2D)};
    }
    function restore(old){
      gl.bindVertexArray(old.vao);gl.bindBuffer(gl.ARRAY_BUFFER,old.buffer);
      gl.bindFramebuffer(fb,old.frame);gl.bindTexture(target,old.texture);
    }
    const old=bindings(),renderbuffer=gl.getParameter(gl.RENDERBUFFER_BINDING);
    // Depth and colour masks are not cached on the client. Each query is a
    // synchronous round trip that waits for the GPU process, which is busy
    // with the camera workers: three per glove cost several ms per frame.
    // Only this renderer changes them, always restoring, so read them once.
    const func=gl.getParameter(gl.DEPTH_FUNC),mask=gl.getParameter(gl.DEPTH_WRITEMASK);
    const channels=gl.getParameter(gl.COLOR_WRITEMASK);
    const hands=rigs.map(mesh),surface=layer(true),art=layer(false);
    gl.bindRenderbuffer(gl.RENDERBUFFER,renderbuffer);restore(old);
    const clear=new Float32Array(4),far=new Float32Array([1]);
    function draw(s,vertices,x,y,view,root,bone){
      const hand=hands[s];
      project(hand,vertices,bone);
      const [left,top,w,h]=hand.rect;
      const density=Math.min(2.5,size/Math.max(w,h));
      const width=Math.round(w*density),height=Math.round(h*density);
      const prev=bindings(),program=gl.getParameter(gl.CURRENT_PROGRAM);
      const port=gl.getParameter(gl.VIEWPORT),unit=gl.getParameter(gl.ACTIVE_TEXTURE)-gl.TEXTURE0;
      const blend=gl.isEnabled(gl.BLEND),depth=gl.isEnabled(gl.DEPTH_TEST);
      const cull=gl.isEnabled(gl.CULL_FACE),scissor=gl.isEnabled(gl.SCISSOR_TEST);
      try{
        gl.colorMask(true,true,true,true);
        gl.disable(gl.BLEND);gl.disable(gl.CULL_FACE);gl.disable(gl.SCISSOR_TEST);
        gl.enable(gl.DEPTH_TEST);gl.depthFunc(gl.LESS);gl.depthMask(true);
        gl.bindFramebuffer(fb,surface.id);gl.viewport(0,0,width,height);
        gl.clearBufferfv(gl.COLOR,0,clear);gl.clearBufferfv(gl.DEPTH,0,far);
        gl.useProgram(fill.id);gl.bindVertexArray(hand.vao);
        gl.bindBuffer(gl.ARRAY_BUFFER,hand.positions);
        gl.bufferSubData(gl.ARRAY_BUFFER,0,hand.points);
        gl.uniform4fv(fill.rect,hand.rect);
        gl.uniform1f(fill.gold,0);
        gl.drawElements(gl.TRIANGLES,hand.body,gl.UNSIGNED_SHORT,0);
        gl.uniform1f(fill.gold,1);
        gl.drawElements(gl.TRIANGLES,hand.triangles.length-hand.body,gl.UNSIGNED_SHORT,hand.body*2);

        gl.colorMask(false,true,false,false);
        gl.drawElements(gl.TRIANGLES,hand.trim,gl.UNSIGNED_SHORT,hand.triangles.length*2);
        gl.colorMask(true,true,true,true);
        gl.disable(gl.DEPTH_TEST);
        gl.bindFramebuffer(fb,art.id);gl.clearBufferfv(gl.COLOR,0,clear);
        gl.useProgram(ink.id);gl.bindVertexArray(quad);
        gl.bindTexture(target,surface.texture);gl.uniform1i(ink.surface,unit);
        gl.uniform4fv(ink.rect,hand.rect);gl.uniformMatrix3fv(ink.lip,false,hand.lip);
        gl.uniform1f(ink.density,density);gl.drawArrays(gl.TRIANGLE_STRIP,0,4);

        // The stage already uses ONE, ONE_MINUS_SRC_ALPHA. Filter the ink
        // in premultiplied space to keep thin lines at full-body scale.
        gl.bindFramebuffer(fb,prev.frame);gl.viewport(...port);gl.colorMask(...channels);
        if(blend)gl.enable(gl.BLEND);
        if(scissor)gl.enable(gl.SCISSOR_TEST);
        gl.useProgram(stage.id);
        gl.bindTexture(target,art.texture);gl.generateMipmap(target);
        gl.uniform1i(stage.art,unit);gl.uniform2f(stage.span,width/size,height/size);
        gl.uniform4f(stage.rect,x+left,y+top,w,h);gl.uniform4fv(stage.crop,view);
        gl.uniformMatrix3fv(stage.root,false,root);gl.drawArrays(gl.TRIANGLE_STRIP,0,4);
      }finally{
        if(blend)gl.enable(gl.BLEND);
        if(cull)gl.enable(gl.CULL_FACE);
        if(scissor)gl.enable(gl.SCISSOR_TEST);
        if(depth)gl.enable(gl.DEPTH_TEST);else gl.disable(gl.DEPTH_TEST);
        gl.depthFunc(func);gl.depthMask(mask);gl.colorMask(...channels);
        gl.viewport(...port);gl.useProgram(program);restore(prev);
      }
    }
    return {draw,hit:(s,x,y,pad=0)=>hitMesh(hands[s],x,y,pad)};
  }
  return {create};
})();
