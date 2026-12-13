// Optional LibHand color layers share the vector cel's wrist, cuff and hit paths.
const Gloves=(()=>{
  function decode(pack,maskOnly=false){
    const raw=atob(pack.xy), bytes=new Uint8Array(raw.length);
    for(let i=0;i<bytes.length;i++)bytes[i]=raw.charCodeAt(i);
    const values=new Int16Array(bytes.buffer);
    return n=>{
      let j=pack.starts[n],x0=Infinity,y0=Infinity,x1=-Infinity,y1=-Infinity;
      function shape(open=false){
        const path=new Path2D();
        const count=values[j++];
        for(let segment=0;segment<count;segment++){
          const pts=values[j++], start=j;
          const X=k=>values[start+(k%pts)*2]/16;
          const Y=k=>values[start+(k%pts)*2+1]/16;
          if(open)path.moveTo(X(0),Y(0));
          else path.moveTo((X(0)+X(pts-1))/2,(Y(0)+Y(pts-1))/2);
          for(let i=0;i<pts;i++){
            const x=X(i),y=Y(i);
            x0=Math.min(x0,x);x1=Math.max(x1,x);y0=Math.min(y0,y);y1=Math.max(y1,y);
            if(open&&(i===0||i===pts-1)){
              if(i>0)path.lineTo(x,y);
              continue;
            }
            const r=Math.min(open?7:4.8,Math.hypot(x-X(i+pts-1),y-Y(i+pts-1))*.48,
                              Math.hypot(X(i+1)-x,Y(i+1)-y)*.48);
            const a=r/Math.max(.01,Math.hypot(x-X(i+pts-1),y-Y(i+pts-1)));
            const b=r/Math.max(.01,Math.hypot(X(i+1)-x,Y(i+1)-y));
            path.lineTo(x+(X(i+pts-1)-x)*a,y+(Y(i+pts-1)-y)*a);
            path.quadraticCurveTo(x,y,x+(X(i+1)-x)*b,y+(Y(i+1)-y)*b);
          }
          if(!open)path.closePath();
          j+=2*pts;
        }
        return path;
      }
      if(maskOnly)return shape();
      const body=shape(), gold=shape(), lines=shape(true);
      if(j!==pack.starts[n+1])throw Error('手套轮廓数据不完整');
      return {body,gold,lines,x0:Math.floor(x0-6),y0:Math.floor(y0-6),x1:Math.ceil(x1+6),y1:Math.ceil(y1+6)};
    };
  }

  function ink(ctx,cel,k){
    const {body,gold,lines}=cel;
    const weight=1/Math.sqrt(k);
    function stroke(path,color,width){
      ctx.strokeStyle=color;ctx.lineWidth=width*weight;ctx.stroke(path);
    }
    ctx.lineCap='round';ctx.lineJoin='round';
    ctx.fillStyle='#fffaf9';ctx.fill(body,'evenodd');
    ctx.save();
    ctx.clip(body,'evenodd');
    // A narrow flat shadow on the downstage edge, never a normal-based gradient.
    const shade=new Path2D();
    shade.rect(cel.x0-10,cel.y0-10,cel.x1-cel.x0+20,cel.y1-cel.y0+20);
    shade.addPath(body,new DOMMatrix().translate(-3.1*weight,-4.2*weight));
    ctx.fillStyle='#e6d9e9';ctx.fill(shade,'evenodd');
    ctx.save();ctx.translate(1.4*weight,2.1*weight);
    stroke(lines,'#e8dceb',3.5);
    ctx.restore();
    ctx.fillStyle='#ffe0a5';ctx.fill(gold,'evenodd');
    stroke(gold,'#b7794d',1.26);
    stroke(lines,'#875867',1.56);
    ctx.restore();
    stroke(body,'#62383b',2.02);
  }
  // The rear lining is already painted. Project the near rim into the hand
  // cel and reveal the silk only over the proximal wrist, never the fingers.
  function frontLip(side,m,k,turn){
    const c=Math.cos(turn)/k,b=Math.sin(turn)/k;
    const [,,,gold,wrist]=model.anchors[side],mirror=side?1:-1;
    const lip=new Path2D();
    function vertex(t,s,first=false){
      const u=gold[0]-wrist[0]+mirror*(.82*t-.572*s);
      const v=gold[1]-wrist[1]+.572*t+.82*s;
      const x=u*m[0]+v*m[3],y=u*m[1]+v*m[4];
      if(first)lip.moveTo(c*x+b*y,c*y-b*x);
      else lip.lineTo(c*x+b*y,c*y-b*x);
    }
    vertex(-72,-120,true);
    for(let i=-24;i<=24;i++){
      const q=i/24;
      vertex(13+84*q,99.65-11*Math.sqrt(1-q*q));
    }
    vertex(97,-120);
    lip.closePath();
    return lip;
  }
  function create(gl,data){
    const pending=[];
    const program=gl.createProgram();
    for(const [type,text] of [[gl.VERTEX_SHADER,`#version 300 es
      uniform mat3 root;
      uniform vec4 rect,crop;
      out vec2 uv;
      void main(){
        uv=vec2(float(gl_VertexID & 1),float(gl_VertexID >> 1));
        vec2 p=(root*vec3(rect.xy+uv*rect.zw,1.)).xy;
        gl_Position=vec4(((p-crop.xy)/crop.zw-.5)*vec2(2.,-2.),0.,1.);
      }`],[gl.FRAGMENT_SHADER,`#version 300 es
      precision highp float;
      in vec2 uv;
      uniform sampler2D art;
      out vec4 color;
      void main(){color=texture(art,uv);}`]]){
      const sh=gl.createShader(type);gl.shaderSource(sh,text);gl.compileShader(sh);
      if(!gl.getShaderParameter(sh,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(sh));
      gl.attachShader(program,sh);gl.deleteShader(sh);
    }
    gl.linkProgram(program);
    if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program));
    const [root,rect,crop]=['root','rect','crop'].map(id=>gl.getUniformLocation(program,id));
    const vao=gl.createVertexArray();
    const hands=data.map((pack,side)=>{
      const canvas=document.createElement('canvas');
      const ctx=canvas.getContext('2d');
      const texture=gl.createTexture(),target=gl.TEXTURE_2D;
      gl.bindTexture(target,texture);
      gl.texParameteri(target,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);
      gl.texParameteri(target,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
      gl.texParameteri(target,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR);
      gl.texParameteri(target,gl.TEXTURE_MAG_FILTER,gl.LINEAR);
      const read=decode(pack),mask=decode(pack.cuff,true);
      const renders=new Map();
      for(const [frame,{png,rect}] of Object.entries(pack.renders||{})){
        const image=new Image();
        image.src='data:image/png;base64,'+png;
        // A failed optional layer must not block playback; its matching paths remain usable.
        pending.push(image.decode().then(()=>renders.set(+frame,{image,rect}),
          ()=>console.warn('手套彩色层解码失败，使用轮廓',side,frame)));
      }
      let cel=null,shown=null,last=-1,joint,lip,lastBone,lastTurn;
      function paint(n,k,bone,turn){
        gl.bindTexture(target,texture);
        if(n===last&&turn===lastTurn&&bone.every((v,i)=>v===lastBone[i]))return shown;
        if(n!==last){cel=read(n);joint=mask(n)}
        lastBone=bone;lastTurn=turn;
        lip=frontLip(side,bone,k,turn);
        const render=renders.get(n);
        // The seated wrist reaches into the sleeve, past the traced silhouette.
        const box=render?{
          x0:Math.min(cel.x0,render.rect[0]), y0:Math.min(cel.y0,render.rect[1]),
          x1:Math.max(cel.x1,render.rect[0]+render.rect[2]),
          y1:Math.max(cel.y1,render.rect[1]+render.rect[3]),
          body:cel.body, gold:cel.gold, lines:cel.lines,
        }:cel;
        const res=2.6*k;
        canvas.width=Math.ceil((box.x1-box.x0)*res);
        canvas.height=Math.ceil((box.y1-box.y0)*res);
        ctx.setTransform(canvas.width/(box.x1-box.x0),0,0,canvas.height/(box.y1-box.y0),0,0);
        ctx.translate(-box.x0,-box.y0);
        if(render)ctx.drawImage(render.image,...render.rect);
        else ink(ctx,cel,k);
        ctx.save();ctx.clip(joint,'evenodd');
        ctx.globalCompositeOperation='source-atop';
        ctx.strokeStyle='rgba(132,83,103,.22)';ctx.lineWidth=5/k;ctx.stroke(lip);
        ctx.globalCompositeOperation='destination-out';
        ctx.fillStyle='#000';ctx.fill(lip);
        ctx.restore();
        ctx.resetTransform();
        gl.texImage2D(target,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,canvas);
        gl.generateMipmap(target);last=n;
        return shown=box;
      }
      function hit(n,x,y,pad){
        const b=n===last?cel:read(n);
        if(x<b.x0-pad||x>b.x1+pad||y<b.y0-pad||y>b.y1+pad)return false;
        if(n===last&&ctx.isPointInPath(joint,x,y,'evenodd')&&ctx.isPointInPath(lip,x,y))return false;
        if(ctx.isPointInPath(b.body,x,y,'evenodd'))return true;
        ctx.lineWidth=Math.max(2,pad*2);return ctx.isPointInStroke(b.body,x,y);
      }
      return {paint,hit};
    });
    function draw(s,n,x,y,scale,view,frame,bone,turn){
      const prev=gl.getParameter(gl.CURRENT_PROGRAM),last=gl.getParameter(gl.VERTEX_ARRAY_BINDING);
      const c=hands[s].paint(n,scale,bone,turn);
      gl.useProgram(program);gl.bindVertexArray(vao);
      gl.uniform4fv(crop,view);
      gl.uniform4f(rect,x+c.x0*scale,y+c.y0*scale,(c.x1-c.x0)*scale,(c.y1-c.y0)*scale);
      gl.uniformMatrix3fv(root,false,frame);
      gl.drawArrays(gl.TRIANGLE_STRIP,0,4);
      gl.bindVertexArray(last);gl.useProgram(prev);
    }
    return {ready:Promise.all(pending),draw,hit:(s,n,x,y,pad=0)=>hands[s].hit(n,x,y,pad)};
  }
  return {create};
})();
