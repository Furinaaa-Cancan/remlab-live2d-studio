// 三维舌头。中线、粗细来自 GNM 头模的舌头网格（每帧 7 个截面），这里重建成光滑的立体面，
// 再上色：软过渡的明暗、中间的沟、湿润高光、越往里越暗。不描线，边缘靠颜色变沉来收。没有任何贴图。
function makeTongue(w,h){
  const S=8,M=84,N=64,canvas=document.createElement('canvas');canvas.width=w*S;canvas.height=h*S;
  const g=canvas.getContext('webgl2',{antialias:true,alpha:true,premultipliedAlpha:true,preserveDrawingBuffer:true});if(!g)return null;
  const prog=g.createProgram();
  for(const [t,s] of [[g.VERTEX_SHADER,`#version 300 es
    in vec3 p,n;in vec2 a;uniform vec2 size;out vec3 P,Nn;out vec2 A;
    void main(){P=p;Nn=n;A=a;gl_Position=vec4(p.x/size.x*2.-1.,1.-p.y/size.y*2.,-p.z/160.,1.);}`],
  [g.FRAGMENT_SHADER,`#version 300 es
    precision highp float;in vec3 P,Nn;in vec2 A;uniform float time,lipY,rootY;out vec4 o;
    void main(){
      vec3 N=normalize(Nn),L=normalize(vec3(-.34,-.50,.80)),H=normalize(L+vec3(0,0,1));
      float d=dot(N,L)*.5+.5,edge=1.-clamp(N.z,0.,1.);
      // 肉的颜色：背光、常色、受光三段，之间是软过渡，不留硬边
      vec3 deep=vec3(.800,.405,.410),flesh=vec3(.925,.545,.540),lit=vec3(.985,.700,.672);
      vec3 c=mix(flesh,lit,smoothstep(.56,.97,d));c=mix(c,deep,.55*(1.-smoothstep(.22,.62,d)));
      // 边缘转过去的地方颜色变沉、偏红：靠颜色收边，不描线
      c=mix(c,vec3(.835,.415,.425),.80*smoothstep(.42,.98,edge));
      // 越往嘴里越暗，从上牙底下一路软过渡到下唇外面
      float into=1.-smoothstep(rootY,lipY+3.5,P.y+1.6*A.x*A.x);c=mix(c,vec3(.735,.335,.345),.78*into*into*(3.-2.*into)*.92+.10*into);
      // 中沟：两头淡、中间稍深的一道凹影，旁边带一点反光
      float t=clamp((A.y-.30)/.52,0.,1.),run=sin(3.14159*t),g0=exp(-pow(A.x/.13,2.)),g1=exp(-pow((A.x-.20)/.12,2.));
      c=mix(c,c*vec3(.90,.80,.81),g0*run*.85*step(0.,N.z));c+=vec3(.030,.034,.032)*g1*run*(1.-into);
      // 湿润的高光：左边一条圆头的长光，下面跟一小点，位置随舌头转动滑动，边缘是软的
      float wet=(1.-smoothstep(.15,.75,into))*smoothstep(.25,.55,N.z);vec2 q=vec2(A.x+.47-.22*N.x-1.1*(A.y-.835),A.y-.835);
      float bar=length(vec2(q.x/.115,max(0.,abs(q.y)-.034)/.036)),dot2=length(vec2((A.x+.31-.2*N.x)/.10,(A.y-.922)/.019));
      c=mix(c,vec3(1.,.955,.945),wet*(.80*(1.-smoothstep(.55,1.05,bar))+.60*(1.-smoothstep(.5,1.05,dot2))));
      c=mix(c,vec3(1.,.835,.815),.50*wet*smoothstep(.93,.995,dot(N,normalize(vec3(.40,-.18,1.)))));
      o=vec4(c,1.);
    }`]]){
    const k=g.createShader(t);g.shaderSource(k,s);g.compileShader(k);if(!g.getShaderParameter(k,g.COMPILE_STATUS))throw Error('舌头着色器 '+g.getShaderInfoLog(k));g.attachShader(prog,k);
  }
  g.linkProgram(prog);g.useProgram(prog);g.enable(g.DEPTH_TEST);g.clearColor(0,0,0,0);
  const cnt=(M+1)*(N+1),pos=new Float32Array(3*cnt),nor=new Float32Array(3*cnt),uv=new Float32Array(2*cnt),idx=[];
  for(let i=0;i<M;i++)for(let j=0;j<N;j++){const a=i*(N+1)+j,b=a+N+1;idx.push(a,b,a+1,a+1,b,b+1)}
  const attr=(name,a,n)=>{const b=g.createBuffer(),l=g.getAttribLocation(prog,name);g.bindBuffer(g.ARRAY_BUFFER,b);g.bufferData(g.ARRAY_BUFFER,a.byteLength,g.DYNAMIC_DRAW);g.enableVertexAttribArray(l);g.vertexAttribPointer(l,n,g.FLOAT,false,0,0);return b};
  const bufs=[attr('p',pos,3),attr('n',nor,3),attr('a',uv,2)];
  g.bindBuffer(g.ELEMENT_ARRAY_BUFFER,g.createBuffer());g.bufferData(g.ELEMENT_ARRAY_BUFFER,new Uint16Array(idx),g.STATIC_DRAW);
  const u=k=>g.getUniformLocation(prog,k),U={size:u('size'),rootY:u('rootY'),time:u('time'),lipY:u('lipY')};
  const cat=(P,t)=>{ // Catmull-Rom
    const n=P.length-1,x=Math.min(n-1e-6,Math.max(0,t*n)),i=x|0,f=x-i,p=k=>P[Math.max(0,Math.min(n,k))],[a,b,c,d]=[p(i-1),p(i),p(i+1),p(i+2)];
    return b.map((_,k)=>.5*(2*b[k]+(c[k]-a[k])*f+(2*a[k]-5*b[k]+4*c[k]-d[k])*f*f+(3*b[k]-a[k]-3*c[k]+d[k])*f*f*f));
  };
  // st: 截面 [x,y,z,半宽,半厚]，画布像素；根在前，尖在后
  return (st,lipY,time,rootY=lipY-14)=>{
    // 七个截面先抹平一遍，再细分；舌头的粗细只取大形，不要逐段的起伏
    const G=st.map((v,i)=>v.map((x,k)=>i&&i<st.length-1?.25*st[i-1][k]+.5*x+.25*st[i+1][k]:x)),full=Math.max(...st.map(v=>v[3])),thick=st.reduce((a,v)=>a+v[4],0)/st.length;
    const C=[],D=[0];for(let i=0;i<=M;i++){C.push(cat(G,i/M));if(i)D.push(D[i-1]+Math.hypot(C[i][0]-C[i-1][0],C[i][1]-C[i-1][1],.45*(C[i][2]-C[i-1][2])))}
    for(let i=0;i<=M;i++){
      const s=i/M,a=C[Math.max(0,i-1)],b=C[Math.min(M,i+1)],c=C[i];
      let t=[b[0]-a[0],b[1]-a[1],b[2]-a[2]];const tl=Math.hypot(...t)||1;t=t.map(v=>v/tl);
      let r=[1-t[0]*t[0],-t[0]*t[1],-t[0]*t[2]];const rl=Math.hypot(...r)||1;r=r.map(v=>v/rl);
      const up=[r[1]*t[2]-r[2]*t[1],r[2]*t[0]-r[0]*t[2],r[0]*t[1]-r[1]*t[0]],sg=up[2]<0?-1:1;   // 舌面朝镜头
      // 粗细：根部略收，往外慢慢饱满，舌尖按实际宽度收成一个圆头，伸长伸短都一样圆
      const w0=full*(.90+.10*smooth(0,.55,s)-.05*smooth(.55,1,s)),left=D[M]-D[i],q=1-Math.min(1,left/(w0*1.12)),cap=Math.pow(Math.max(0,1-Math.pow(q,2.25)),1/2.1),W=Math.max(.02,w0*cap),T=Math.max(.02,(.55*c[4]+.45*thick)*1.12*(.42+.58*cap)*Math.min(1,cap*1.6));
      const dip=smooth(.22,.55,s)*(1-smooth(.80,.98,s));
      for(let j=0;j<=N;j++){
        const th=j/N*2*Math.PI,co=Math.cos(th),si=Math.sin(th),x=co;
        let y=si;
        // 上表面：两侧鼓起，中间一道沟；下表面更圆
        if(si>0)y=Math.pow(y,.86)*(1+.10*Math.sin(Math.PI*Math.min(1,Math.abs(x)*1.2))*dip)-.26*dip*Math.exp(-Math.pow(x/.26,2));else y*=.9;
        const k=i*(N+1)+j;for(let m=0;m<3;m++)pos[3*k+m]=c[m]+r[m]*x*W+up[m]*sg*y*T;uv[2*k]=x*(si>0?1:3);uv[2*k+1]=s;
      }
    }
    const at=(i,j)=>3*(Math.max(0,Math.min(M,i))*(N+1)+(j+N)%N);
    for(let i=0;i<=M;i++)for(let j=0;j<=N;j++){
      const a=at(i-1,j),b=at(i+1,j),c=at(i,j-1),d=at(i,j+1),ux=pos[b]-pos[a],uy=pos[b+1]-pos[a+1],uz=pos[b+2]-pos[a+2],vx=pos[d]-pos[c],vy=pos[d+1]-pos[c+1],vz=pos[d+2]-pos[c+2];
      let n=[uy*vz-uz*vy,uz*vx-ux*vz,ux*vy-uy*vx];const k=3*(i*(N+1)+j),o=C[i],out=n[0]*(pos[k]-o[0])+n[1]*(pos[k+1]-o[1])+n[2]*(pos[k+2]-o[2]),l=(Math.hypot(...n)||1)*(out<0?-1:1);
      nor[k]=n[0]/l;nor[k+1]=n[1]/l;nor[k+2]=n[2]/l;
    }
    [pos,nor,uv].forEach((a,i)=>{g.bindBuffer(g.ARRAY_BUFFER,bufs[i]);g.bufferSubData(g.ARRAY_BUFFER,0,a)});
    g.viewport(0,0,canvas.width,canvas.height);g.clear(g.COLOR_BUFFER_BIT|g.DEPTH_BUFFER_BIT);g.uniform2f(U.size,w,h);g.uniform1f(U.time,time);g.uniform1f(U.lipY,lipY);g.uniform1f(U.rootY,rootY);
    g.drawElements(g.TRIANGLES,idx.length,g.UNSIGNED_SHORT,0);
    return canvas;
  };
  function smooth(a,b,v){const t=Math.max(0,Math.min(1,(v-a)/(b-a)));return t*t*(3-2*t)}
}
window.makeTongue=makeTongue;
