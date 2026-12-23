// 2D 平涂 · 精修版。画面用 NB3 手绘的分件（NB3分件/），位置、弯曲、流动由这里算：每一件都贴在她自己的眼睑、脸颊和额头上。
// 全部用代码画的上一版在 代码画版/。
window.fineKit=(()=>{
  const TAU=Math.PI*2,c01=v=>Math.max(0,Math.min(1,v)),sm=(a,b,v)=>{const t=c01((v-a)/(b-a));return t*t*(3-2*t)},mix=(a,b,t)=>a+(b-a)*t;
  const back=u=>{u=c01(u);const c=1.9;return 1+(c+1)*Math.pow(u-1,3)+c*Math.pow(u-1,2)},frac=v=>v-Math.floor(v),rnd=i=>frac(Math.sin(i*91.7+3.1)*4375.85);
  const CREAM='#fff7ef',INK='#5a3634',WATER={line:'#4a82c0',base:'#b3e2fb',shade:'#82c5f1',light:'#eefaff'};
  // 两头尖、中间有笔压的一笔。W 是沿笔画的粗细
  const stroke=(P,W)=>{const n=P.length,L=[],R=[],o=new Path2D();
    P.forEach((p,i)=>{const a=P[Math.max(0,i-1)],b=P[Math.min(n-1,i+1)],dx=b[0]-a[0],dy=b[1]-a[1],l=Math.hypot(dx,dy)||1,t=Math.max(.02,W(i/(n-1))/2);L.push([p[0]-dy/l*t,p[1]+dx/l*t]);R.push([p[0]+dy/l*t,p[1]-dx/l*t])});
    L.forEach((q,i)=>i?o.lineTo(...q):o.moveTo(...q));for(let i=n-1;i>=0;i--)o.lineTo(...R[i]);o.closePath();return o};
  const quad=(a,b,c,n=18)=>Array.from({length:n+1},(_,i)=>{const u=i/n,v=1-u;return [v*v*a[0]+2*v*u*b[0]+u*u*c[0],v*v*a[1]+2*v*u*b[1]+u*u*c[1]]});
  const sprites=window.nbArt;
  function stamp(c,key,x,y,w,h,rot=0){
    if(w<.5||h<.5)return;
    c.save();c.translate(x,y);c.rotate(rot);c.imageSmoothingQuality='high';
    c.drawImage(sprites[key],-w/2,-h/2,w,h);c.restore();
  }
  function drop(c,x,y,r,{len=2.1,rot=0,bend=0,sq=1,fly=false}={}){
    if(r<.6)return;
    c.save();c.translate(x,y);c.rotate(rot);
    const w=r*(fly?1.82:2.38)/Math.sqrt(sq),h=r*(len+1.42)*Math.sqrt(sq);
    stamp(c,bend?'汗滴':fly?'飞泪':'泪珠',0,r*1.12-h/2,w,fly?h*1.17:h);c.restore();
  }
  function vein(c,x,y,size,t){
    const q=frac(t/.92)*.92,beat=Math.exp(-q*9)+.55*Math.exp(-Math.max(0,q-.20)*10)*(q>.20?1:0),w=size*2.7*(1+.13*beat);
    stamp(c,'怒筋',x,y,w,w,.24+.05*Math.sin(t*7)*beat);
  }
  function puff(c,x,y,dir,r,u,seed){
    const w=r*back(u/.24)*(1-sm(.62,1,u))*3.45;
    stamp(c,'蒸汽',x,y,w,w*.89,dir+.64+.12*Math.sin(6*u+seed));
  }

  // ── 画在最上层的符号。坐标以额头正中为原点，跟着歪头转
  const live=f=>f.vein>.03||f.steam>.03||f.sweat>.03||f.spiral>.03||f.tear>.55;
  function marks(ctx,f,roll,t,at){
    if(!at?.(10))return;ctx.save();ctx.translate(...at(10));ctx.rotate(roll*Math.PI/180);const s=ctx.canvas.width/392;ctx.scale(s,s);
    const heat=sm(.05,.9,f.steam);
    if(heat>0)for(const d of [-1,1])for(let j=0;j<3;j++){
      const T=1.16,u=frac(t/T+(d>0?.46:0)-j*.13),far=1-Math.pow(1-u,2.2),a=-.50-.16*j,r=[12.5,7.6,5.0][j]*mix(.55,1,heat);
      const x=d*(119+(30+6*j)*far),y=66-30*far-13*j-10*far*u;puff(ctx,x,y,d>0?a:Math.PI-a,r*sm(0,.35,heat),u,j*7+(d>0?3:0));
    }
    const v=sm(.34,.80,f.vein);if(v>0)vein(ctx,78,38,(13.6+2.6*heat)*back(v),t);
    const wet=sm(.24,.62,f.sweat);if(wet>0){
      const y=38+20*sm(.2,.95,f.sweat)+1.6*Math.sin(t*2.6),q=1+.05*Math.sin(t*5.2);
      // 画在怒筋对面，同时生气又尴尬时不会叠在一起
      ctx.save();ctx.scale(-1,1);drop(ctx,95,y-15,4.0*back(wet),{len:2.2,bend:.35,rot:.16,line:1.05,rim:1.3});drop(ctx,79,y+4,8.4*back(wet),{len:2.25,bend:.42,rot:.10,line:1.25,rim:1.5,sq:q});ctx.restore();
    }
    const dizzy=sm(.18,.6,f.spiral);if(dizzy>0){
      // 头顶绕圈的小星星：转到后面变小、变淡
      const RX=78,RY=11,Y=16;ctx.lineCap='round';
      for(let j=0;j<4;j++){const a=t*3.6+j*TAU/4,z=Math.sin(a),k=.66+.34*z,x=RX*Math.cos(a),y=Y+RY*z;ctx.globalAlpha=dizzy*(.45+.55*sm(-1,.1,z));
        ctx.fillStyle=CREAM;ctx.fill(stroke(Array.from({length:9},(_,i)=>{const b=a-.52*i/8;return [RX*Math.cos(b),Y+RY*Math.sin(b)]}),u=>3.4*k*(1-u)));
        const w=(j%2?15:18)*k*dizzy;stamp(ctx,j%2?'转晕粉星':'转晕金星',x,y,w,w,a*(j%2?.5:.7))}
      ctx.globalAlpha=1;
    }
    ctx.restore();
    // 大哭时从外眼角甩出去的小泪珠：抛物线，尾巴顺着飞的方向
    // 泪带淌到下颌，一滴一滴掉
    const run=sm(.86,.99,sm(.34,.96,c01(f.tear)));if(run>0)for(const S of EYES){const p=at(S.run[2]),d=S.d;if(!p)continue;const [x,y]=p;
      for(let j=0;j<2;j++){const u=frac(t*1.15+j/2+(d>0?.23:0)),z=s*4.6*run*sm(0,.22,u)*(1-sm(.80,1,u)),v=Math.max(0,u-.22)/.78;drop(ctx,x+d*s*(j?3:-3),y+s*(1+6*sm(0,.22,u)+66*v*v),z,{len:mix(1.25,2.3,sm(.2,.6,u)),line:.9*s,rim:.7*s})}}
    const sob=0;if(sob>0)for(const S of EYES){      // 从眼角甩出去的小泪珠看着像乱飞的逗号，12-22 去掉const d=S.d,p=at(S.low[LIDS-1]);if(!p)continue;
      for(let j=0;j<3;j++){const T=.86,u=frac(t/T+j/3+(d>0?.17:0)),vx=d*(74+34*rnd(j+5*d+9)),vy=-(118+46*rnd(j+2*d+4)),g=300,x=p[0]+d*2*s+s*vx*.42*u,y=p[1]-3*s+s*(vy*u*.42+.5*g*u*u*.42*.42),wx=vx,wy=vy+g*u*.42,r=s*(3.1+1.3*rnd(j+3))*sob*sm(0,.12,u)*(1-sm(.70,1,u));
        drop(ctx,x,y,r,{fly:true,len:2.3,rot:Math.atan2(-wx,wy),line:1.1*s*.8,rim:.9*s*.8})}}
  }

  // ── 眼泪。位置全部取自她自己的画：下眼睑那条线、脸颊、下颌，转头、眯眼、闭眼都跟着走（点在 接入.py 里绑）
  // 噙泪：水汪在眼眶里，外眼角挂一颗；滚下来的那颗从下眼睑出来。大哭：从整条眼睑漫出来，顺着脸颊直着淌到下颌
  const water=document.createElement('canvas');water.width=water.height=960;const wc=water.getContext('2d');water.wet=[0,0,0];
  const LIDS=11,EYES=[['L',1],['R',-1]].map(([q,d])=>({d,low:Array.from({length:LIDS},(_,i)=>q+'下'+i),top:Array.from({length:LIDS},(_,i)=>q+'上'+i),run:[0,1,2].map(i=>q+'淌'+i),roll:[0,1,2].map(i=>q+'滚'+i)}));
  const spline=(P,u)=>{const n=P.length-1,x=c01(u)*n,i=Math.min(n-1,x|0),f=x-i,q=j=>P[Math.max(0,Math.min(n,j))],[a,b,c,e]=[q(i-1),q(i),q(i+1),q(i+2)];return [0,1].map(m=>.5*(2*b[m]+(c[m]-a[m])*f+(2*a[m]-5*b[m]+4*c[m]-e[m])*f*f+(3*b[m]-a[m]-3*c[m]+e[m])*f*f*f))};
  // 一只眼睛这一帧的下眼睑：u 从内眼角 0 到外眼角 1；n 指向下巴
  function lidOf(at,S){
    const A=S.low.map(at),B=S.top.map(at);if([...A,...B].some(v=>!v))return null;
    const soft=P=>P.map((p,i)=>i&&i<LIDS-1?[0,1].map(m=>.25*P[i-1][m]+.5*p[m]+.25*P[i+1][m]):p),low=soft(A),top=soft(B),I=low[0],O=low[LIDS-1],w=Math.hypot(O[0]-I[0],O[1]-I[1])||1,e=[(O[0]-I[0])/w*S.d,(O[1]-I[1])/w*S.d],n=[-e[1],e[0]];
    const gap=low.map((p,i)=>Math.max(0,(p[0]-top[i][0])*n[0]+(p[1]-top[i][1])*n[1])),far=Math.max(...gap)/w,open=sm(.07,.19,far),clear=sm(.17,.27,far);   // clear：眼皮离得够远，水才能浮在睫毛前面
    return {n,w,open,clear,at:u=>spline(low,u),gap:u=>{const x=c01(u)*(LIDS-1),i=Math.min(LIDS-2,x|0);return mix(gap[i],gap[i+1],x-i)}};
  }
  const down=(p,n,k)=>[p[0]+n[0]*k,p[1]+n[1]*k];
  // 把一张手绘分件贴到弯曲的网格上：at(x,y) 给出画上这一点（0–1）落在脸上哪里
  const quilt=(()=>{
    let cv,g,U,pos,uv,idx;const tex={};
    function boot(size){
      cv=document.createElement('canvas');cv.width=cv.height=size;g=cv.getContext('webgl2',{alpha:true,premultipliedAlpha:true,antialias:true,preserveDrawingBuffer:true});if(!g)return false;
      const sh=(k,t)=>{const o=g.createShader(k);g.shaderSource(o,t);g.compileShader(o);if(!g.getShaderParameter(o,g.COMPILE_STATUS))throw Error(g.getShaderInfoLog(o));return o},p=g.createProgram();
      g.attachShader(p,sh(g.VERTEX_SHADER,`#version 300 es
      in vec2 pos;in vec3 uv;out vec3 q;uniform float size;void main(){q=uv;gl_Position=vec4(pos.x/size*2.-1.,1.-pos.y/size*2.,0,1);}`));
      // clear：水浮在眼珠前面时，水色透一点，线条和高光不透
      g.attachShader(p,sh(g.FRAGMENT_SHADER,`#version 300 es
      precision highp float;in vec3 q;out vec4 o;uniform sampler2D im;uniform float alpha,clear;
      void main(){vec4 c=texture(im,q.xy);float ink=smoothstep(.10,.34,distance(c.rgb/max(c.a,.01),vec3(.706,.898,.984)));
        o=c*(alpha*q.z*mix(1.,mix(.56,1.,ink),clear));}`));
      g.linkProgram(p);g.useProgram(p);U={};for(const k of ['size','im','alpha','clear'])U[k]=g.getUniformLocation(p,k);
      [pos,uv]=[['pos',2],['uv',3]].map(([k,m])=>{const b=g.createBuffer(),l=g.getAttribLocation(p,k);g.bindBuffer(g.ARRAY_BUFFER,b);g.enableVertexAttribArray(l);g.vertexAttribPointer(l,m,g.FLOAT,false,0,0);return b});idx=g.createBuffer();
      g.enable(g.BLEND);g.blendFunc(g.ONE,g.ONE_MINUS_SRC_ALPHA);g.pixelStorei(g.UNPACK_PREMULTIPLY_ALPHA_WEBGL,true);g.viewport(0,0,size,size);g.uniform1f(U.size,size);g.uniform1i(U.im,0);return true;
    }
    function bind(key){
      const im=sprites[key];if(!im?.complete||!im.naturalWidth)return false;if(tex[key]){g.bindTexture(g.TEXTURE_2D,tex[key]);return true}
      g.bindTexture(g.TEXTURE_2D,tex[key]=g.createTexture());g.texImage2D(g.TEXTURE_2D,0,g.RGBA,g.RGBA,g.UNSIGNED_BYTE,im);g.generateMipmap(g.TEXTURE_2D);
      for(const [a,b] of [[g.TEXTURE_MIN_FILTER,g.LINEAR_MIPMAP_LINEAR],[g.TEXTURE_MAG_FILTER,g.LINEAR],[g.TEXTURE_WRAP_S,g.CLAMP_TO_EDGE],[g.TEXTURE_WRAP_T,g.CLAMP_TO_EDGE]])g.texParameteri(g.TEXTURE_2D,a,b);return true;
    }
    return {
      begin(size){if(!g&&!boot(size))return false;g.clearColor(0,0,0,0);g.clear(g.COLOR_BUFFER_BIT);return true},
      lay(key,nx,ny,at,{alpha=1,clear=0,y0=0,y1=1,fade=null}={}){
        if(alpha<.004||!bind(key))return;const P=[],Q=[],I=[];
        for(let j=0;j<=ny;j++)for(let i=0;i<=nx;i++){const x=i/nx,y=mix(y0,y1,j/ny),p=at(x,y);P.push(p[0],p[1]);Q.push(x,y,fade?fade(y):1);if(i<nx&&j<ny){const k=j*(nx+1)+i;I.push(k,k+1,k+nx+1,k+1,k+nx+2,k+nx+1)}}
        g.bindBuffer(g.ARRAY_BUFFER,pos);g.bufferData(g.ARRAY_BUFFER,new Float32Array(P),g.DYNAMIC_DRAW);g.bindBuffer(g.ARRAY_BUFFER,uv);g.bufferData(g.ARRAY_BUFFER,new Float32Array(Q),g.DYNAMIC_DRAW);
        g.bindBuffer(g.ELEMENT_ARRAY_BUFFER,idx);g.bufferData(g.ELEMENT_ARRAY_BUFFER,new Uint16Array(I),g.DYNAMIC_DRAW);g.uniform1f(U.alpha,alpha);g.uniform1f(U.clear,clear);g.drawElements(g.TRIANGLES,I.length,g.UNSIGNED_SHORT,0);
      },
      get canvas(){return cv}
    };
  })();
  const BODY=/*泪带中线*/{};
  function paintWater(at,k,t){
    const c=wc,s=960/392;c.clearRect(0,0,960,960);const swell=sm(.02,.45,k),flow=sm(.42,.97,k),wet=[0,0,0],ready=quilt.begin(water.width),after=[];
    for(const S of EYES){
      const E=lidOf(at,S),run=S.run.map(at),roll=S.roll.map(at);if(!E||[...run,...roll].some(v=>!v))continue;
      const d=S.d,n=E.n,open=E.open,ph=d>0?0:1.7,lid=E.at;wet[0]+=.5*lid(0)[0];wet[d>0?2:1]=E.clear;const lap=1.5+.5*swell;
      // 泪带的中线：眼睑正中 → 脸颊 → 下颌
      const way=[down(lid(.52),n,s*mix(.6,lap,open)),...run],on=u=>spline(way,u);let Len=0;for(let j=1;j<=16;j++){const a=on((j-1)/16),b=on(j/16);Len+=Math.hypot(b[0]-a[0],b[1]-a[1])}
      if(!ready)continue;
      // 眼眶里的水：睁着眼时是一汪近乎水平的水面，透出虹膜；闭着眼时贴着睫毛底下露一条
      const deep=u=>{const p=lid(u),o=lid(.5);return (p[0]-o[0])*n[0]+(p[1]-o[1])*n[1]},D=Array.from({length:41},(_,i)=>deep(i/40)),floor=Math.max(...D),mid=D.indexOf(floor)/40,
        rise=s*(2.8+8.6*swell),face=u=>{const v=deep(u);return Math.max(mix(v-rise*.8,floor-rise,.80),v-E.gap(u)*.66)+s*(.55*Math.sin(u*9-t*5*d+ph)+.3*Math.sin(u*17+t*7.3))*swell},
        edge=to=>{let u=mid;for(let i=1;i<=30;i++){const w=mix(mid,to,i/30);if(deep(w)-face(w)<1.3*s)break;u=w}return u},
        a0=mix(Math.max(mix(.36,.035,swell),.17*(squeezed[d]||0)),Math.min(edge(.02),mid-.12),open),a1=mix(mix(.80,.985,swell),Math.max(edge(.985),mid+.12),open);
      const pool=()=>quilt.lay('眼角积泪',30,5,(x,y)=>{const u=d>0?mix(a0,a1,x):mix(a1,a0,x),p=lid(u),wave=1+.10*Math.sin(u*9-t*5*d+ph)+.05*Math.sin(u*17+t*7.3),
          up=mix(-1.6*s,face(u)-deep(u),open),low=s*mix((3.0+4.6*swell)*wave,2.0+2.4*swell+.5*Math.sin(u*8-t*4.2+ph),open);return down(p,n,mix(up,low,y))},{alpha:sm(.02,.16,k),clear:open});
      if(open<1)pool();
      // 睁着眼噙泪：水贴着下眼睑鼓成一弯，上沿一道亮边，底下露出虹膜。以前是一块平板横穿眼珠
      if(open>0)after.push(()=>{
        const M=28,a=.07,b=.94,v=j=>j/M,U_=j=>mix(a,b,v(j)),h=j=>Math.min(.46*E.gap(U_(j)),s*(2.4+6.4*swell)*Math.pow(Math.sin(Math.PI*mix(.03,.97,v(j))),.62)*(1+.07*Math.sin(v(j)*7-t*4.2*d+ph))),top=[],bot=[];
        for(let j=0;j<=M;j++){const p=lid(U_(j));top.push(down(p,n,-h(j)));bot.push(down(p,n,s*(1.1+.9*Math.sin(Math.PI*v(j)))))}
        const al=open*sm(.02,.16,k),m=lid(.5),g=c.createLinearGradient(...down(m,n,-s*(2.4+6.4*swell)),...down(m,n,s*2));g.addColorStop(0,'rgba(226,245,255,.34)');g.addColorStop(.55,'rgba(190,230,252,.66)');g.addColorStop(1,'rgba(150,212,247,.92)');
        c.save();c.globalAlpha=al;c.fillStyle=g;c.beginPath();top.forEach((p,i)=>i?c.lineTo(...p):c.moveTo(...p));for(let i=M;i>=0;i--)c.lineTo(...bot[i]);c.closePath();c.fill();
        c.fillStyle=WATER.line;c.globalAlpha=.85*al;c.fill(stroke(bot,u=>s*1.15*Math.pow(Math.sin(Math.PI*mix(.02,.98,u)),.7)));
        c.fillStyle='#fff';c.globalAlpha=.95*al;c.fill(stroke(top,u=>s*1.25*Math.pow(Math.sin(Math.PI*mix(.02,.98,u)),.8)));c.restore()});
      // 泪带：上口贴着眼睑的弧度，淡进眼眶里的水。水口和末端的水珠保持原样；中间那段按长度露出来，短的时候只露靠下的一截，不把画压扁
      if(flow>.015){
        const key=d>0?'泪带右':'泪带左',B=BODY[key],M=B.length-1,body=y=>{const f=c01(y)*M,i=Math.min(M-1,f|0),z=f-i;return [mix(B[i][0],B[i+1][0],z),Math.max(.02,mix(B[i][1],B[i+1][1],z))]},calmer=(p,L,H)=>{const v=c01(L/H),w=sm(.06,.2,v)*(1-sm(.80,.95,v));return [p[0]*mix(1,.30,w),mix(p[1],mix(.165,.205,sm(.62,.95,v)),.62*w)]},
          H=flow*Len+4*s,W=s*mix(25,46,Math.sqrt(flow)),e1=Math.min(.36*W,.34*H),e2=Math.min(.46*W,.42*H),VA=.14,VB=.78,midL=Math.max(.5*s,H-e1-e2),use=Math.min(VB-VA,midL/(1.42*W)),sc=midL/use,start=VB-use,
          off=s*mix(-3.4,lap-4,open),soft=Math.min(15*s,.55*H),amp=sm(.12,.8,flow),join=.09*sc,
          // 离上口 L 处的水身该有的中线和半宽：两截接起来的地方互相过渡
          shape=L=>{if(L<e1)return body(L/e1*VA);const a=body(VA+(L-e1)/sc),v=start+(L-e1)/sc,b=body(v<VB?v:VB+(L-e1-midL)/e2*(1-VB)),q=sm(0,2.2*join,L-e1);return use>VB-VA-.002?b:[mix(a[0],b[0],q),mix(a[1],b[1],q)]},
          land=(x,y,L)=>{const [m0,h0]=body(y),[m1,h1]=calmer(shape(L),L,H),v=c01(L/H),h=Math.sin(Math.PI*v)*amp,z=7.4*v-t*6.1+ph;
            const X=W*(m1+(x-.5-m0)/h0*h1)*(1+.05*h*Math.cos(z))+s*1.0*h*Math.sin(z+.6),l1=L+s*1.5*h*Math.sin(z*.9+2),w=c01((l1-4*s)/(H-4*s))*flow,p=on(w),a=on(Math.max(0,w-.03)),b=on(Math.min(1,w+.03)),l=Math.hypot(b[0]-a[0],b[1]-a[1])||1,r=[(b[1]-a[1])/l,-(b[0]-a[0])/l],
              q=down(lid(.52+d*X/E.w),n,off+l1),g=sm(0,1,l1/soft);return [0,1].map(m=>mix(q[m],p[m]+r[m]*X,g))},
          low=(x,y)=>land(x,y,y<VB?e1+(y-start)*sc:e1+midL+(y-VB)/(1-VB)*e2),up=(x,y)=>land(x,y,y<VA?e1*y/VA:e1+(y-VA)*sc),A=sm(.015,.09,flow);
        quilt.lay(key,10,36,low,{alpha:A,y0:start,y1:1});
        quilt.lay(key,10,16,up,{alpha:A,y0:0,y1:VA+.09,fade:y=>sm(.008,.052,y)*(1-sm(VA,VA+.09,y))});
        // 一段段往下淌的亮光，沿着水身的中线走
        after.push(()=>{c.fillStyle='#fff';for(let j=0;j<3;j++){const u=frac(j/3+t*.55+(d>0?.13:0)),L0=mix(.14,.80,u)*H,P=[];for(let i=0;i<=12;i++){const L=Math.min(.88*H,L0+.10*H*i/12),y=L<e1+midL?start+(L-e1)/sc:VB+(L-e1-midL)/e2*(1-VB),[m,h]=body(y);P.push(land(.5+m+h*(j===1?.30:-.34),y,L))}
          c.globalAlpha=.92*amp*sm(0,.14,u)*(1-sm(.82,1,u));c.fill(stroke(P,v=>W*.062*Math.pow(Math.sin(Math.PI*v),.7)))}c.globalAlpha=1});
      }
      if(open>0)after.push(()=>{
        // 水面上的亮点
        c.save();c.globalAlpha=open*swell;const z=1+.10*Math.sin(t*5+ph),glow=(u,h,a,b)=>{const p=down(lid(u),n,-Math.min(h,.40*E.gap(u)));c.save();c.translate(...p);c.rotate(Math.atan2(n[1],n[0])-Math.PI/2-.18*d);c.beginPath();c.ellipse(0,0,a*E.clear,b*E.clear,0,0,TAU);c.fillStyle='#fff';c.fill();c.restore()};
        glow(.72,3.6*s,2.9*s*z,1.7*s*z);glow(.60,2.6*s,1.1*s,.9*s);glow(.30,3.0*s,1.5*s,1.0*s*z);c.restore()});
      const calm=1-sm(.10,.45,flow),bead=(x,y,r,o)=>{c.globalAlpha=sm(1.1*s,2.4*s,r);drop(c,x,y,r,o);c.globalAlpha=1};
      after.push(()=>{
        // 滚下来的那颗：先在眼睑上鼓出来挂一会儿，再顺着脸颊滑，到下颌前收掉
        {const u=frac(t*.42+(d>0?.45:0)),q=Math.pow(c01((u-.26)/.74),1.5)*.96,g=sm(.16,.36,k)*calm,track=[down(lid(.66),n,1.2*s),...roll],p=spline(track,q),b=spline(track,Math.max(0,q-.04)),a=q>.01?Math.atan2(-(p[0]-b[0]),p[1]-b[1]):Math.atan2(-n[0],n[1]),r=s*4.5*g*back(u/.24)*(1-sm(.88,1,u));
          const z=down(p,n,r*.55);bead(z[0],z[1],r,{len:mix(1.15,2.0,sm(.26,.5,u)),rot:a})}
        // 外眼角噙着的一颗，一颤一颤
        {const r=s*4.1*sm(.10,.40,k)*calm*(1+.05*Math.sin(t*6.5+ph)),p=down(lid(mix(.80,.86,open)),n,r*mix(1.2,.50,open));bead(p[0],p[1],r*mix(1,1.08,open),{len:mix(1.28,1.02,open),rot:Math.atan2(-n[0],n[1])-.10*d,sq:1+.05*Math.sin(t*8+ph)})}
      });
    }
    if(ready)c.drawImage(quilt.canvas,0,0);for(const f of after)f();
    water.wet=wet;return water;
  }

  // ── 闭眼的两种画法。笔压、颜色都照她睁眼时的上睫毛：内眼角细，往外变厚，外眼角甩出两撮
  let fineLow=null;const squeezed={};
  // 闭眼、挤眼、蚊香眼：手绘分件逐列贴在眼睑线上
  function eye({k,X,VX,EX,out,base,flat,g,jy,ink,arc,weep=0}){
    // 旧底版不带笑眼的弧线，用一条默认的
    arc??=o=>{const u=c01((o-VX)/(EX-VX)),v=Math.pow(u,.94);return base+9.5-24*Math.pow(Math.sin(Math.PI*(.045+.91*v)),.92)+.6*u};
    squeezed[out]=g;const w=EX-VX+9,h=9+45*g,blend=sm(0,.21,g);
    k.save();k.imageSmoothingQuality='high';
    k.translate(X(VX),0);k.scale(out,1);
    const line=o=>mix(flat(o),arc(o),jy);
    fineLow=x=>{
      const o=(x-66)*out,t=c01((o-VX)/w);
      return mix(line(o)+mix(4.5,1.2,weep),base+4+h*(.29*t+.035),blend);
    };
    if(blend>0){
      // 刚开始挤时先贴着眼睑线弯，再张开成「＞」。和闭眼线交接时总有一张不透明，中间不会发白
      k.globalAlpha=ink*sm(0,.45,blend);
      const im=sprites.挤眼,cols=Math.round(w*4),bend=1-sm(0,.34,g),fat=2.6*(1-sm(.1,.6,g));    // 刚张开时整张图是压扁的，线条补回粗细
      for(let j=0;j<cols;j++){const x=j/4,y=base+1-.62*h+(line(VX+Math.min(x,EX-VX))-base)*bend,r=fat*Math.min(1,x/6,(w-x)/14),n=Math.ceil(r/.45);for(let m=-n;m<=n;m++)k.drawImage(im,j*im.width/cols,0,im.width/cols,im.height,x,n?y+m/n*r:y,.25,h)}
    }
    // 哭着闭眼：向下弯的一道睫毛，中段粗、两头尖，外侧垂下三撮短睫毛
    if(weep>.01){
      k.globalAlpha=ink*weep*(1-sm(.55,1,blend));k.fillStyle='#3b1a22';const L=EX-VX,P=Array.from({length:49},(_,i)=>{const u=i/48;return [u*L,line(VX+u*L)]});
      k.fill(stroke(P,u=>.7+5.4*Math.pow(Math.sin(Math.PI*Math.pow(mix(.03,.985,u),.86)),.8)));
      for(const [u,len,a] of [[.60,6.2,1.18],[.77,7.4,.92],[.93,8.2,.56]]){const p=P[Math.round(u*48)],e=[p[0]+len*Math.cos(a),p[1]+len*Math.sin(a)];k.fill(stroke(quad([p[0]-1.2,p[1]+.4],[p[0]+.55*len*Math.cos(a)+.4,p[1]+.62*len*Math.sin(a)+1.3],e,10),v=>3.2*(1-v)+.35))}
    }
    if(blend<1&&weep<.99){
      // 每一列沿着眼睑走，保持原来的闭眼程度与眼角落点。
      k.globalAlpha=ink*(1-sm(.55,1,blend))*(1-weep);
      const im=sprites.笑眼,cols=Math.round(w*4),hh=im.height*w/im.width;
      for(let j=0;j<cols;j++){
        const x=j/4,u=Math.min(1,(j+.5)/cols/.92),o=VX+u*(EX-VX);
        const mid=.957-.795*Math.pow(Math.sin(Math.PI*u),.83);
        k.drawImage(im,j*im.width/cols,0,im.width/cols,im.height,x,line(o)-hh*mid,.25,hh);
      }
    }
    k.restore();
  }
  function spiral(q,cx,cy,k,clock,mirror){
    const z=51*(1+.045*Math.sin(clock*7));
    q.save();q.translate(cx,cy);q.scale(mirror,1);q.globalAlpha=k;
    stamp(q,'蚊香眼',0,0,z,z,clock*6.2);q.restore();
  }

  // ── 表情本身：怒的时候眉毛压直、压陡，瞳孔收小；哭的时候眉头再提一点、嘴张大一点
  function face(b){
    const f=b.fx;if(!f)return b;const rage=sm(.45,.95,f.vein||0),roar=sm(.3,.9,f.steam||0),cry=sm(.35,.9,f.tear||0);if(rage+roar+cry<.001)return b;
    const n={...b,fx:{...f},l2d:b.l2d&&{...b.l2d}};
    for(const [s,g] of [['L',1],['R',-1]]){n['browSlope'+s]=(b['browSlope'+s]||0)+g*(.10*rage+.05*roar);n['arch'+s]=(b['arch'+s]||0)+3.0*rage+1.0*roar;n['browY'+s]=(b['browY'+s]||0)+1.5*rage;n['browX'+s]=(b['browX'+s]||0)+g*1.5*rage;n.fx['is'+s]=(f['is'+s]??1)*(1-.13*roar)}
    n.fx.weep=cry;n.cheek=Math.max(b.cheek||0,.55*cry);
    if(n.l2d){const q=n.l2d;q.rage=roar*sm(5,12,q.h);q.wail=cry*sm(3,9,q.h);q.h*=1+.22*q.wail;q.sag=mix(q.sag,Math.min(q.sag,-4.6),Math.max(q.rage,.8*q.wail));q.w*=1+.05*q.wail}
    return n;
  }
  return {marks,live,paintWater,eye,spiral,face,sm,get low(){return fineLow}};
})();
