// 左侧的 GNM 三维头：同一帧的表情系数和同一组头部角度，黏土材质。
// view：网页小窗自带画布、透明底、按显示大小画，scale、lift 把整个头放进窗口；不给就是原来的 960 方图。
function gnmHead(M,view=null){
  const bytes=b=>typeof b==='string'?Uint8Array.from(atob(b),c=>c.charCodeAt(0)).buffer:b;
  const un=([s,b])=>Float32Array.from(new Int16Array(bytes(b)),v=>v*s);
  const rest=un(M.rest),basis=M.basis.map(un),tri=new Uint32Array(bytes(M.tri)),n=M.n;
  const canvas=view?.canvas||document.createElement('canvas');if(!view)canvas.width=canvas.height=960;
  const g=canvas.getContext('webgl2',{antialias:true,preserveDrawingBuffer:!view});if(!g)return null;
  const prog=g.createProgram();
  for(const [t,s] of [[g.VERTEX_SHADER,`#version 300 es
    in vec3 p,n,e;in float k;uniform mat3 r;uniform vec3 fit;out vec3 N,P,I;out float D,Q;flat out int K;
    void main(){vec3 q=r*p;N=r*n;P=q;I=e;Q=k>6.5?1.:0.;D=p.z;K=int(k+.5);q.z-=K==7?5.:(K==4||K==5)&&e.y<231.?(K==5?2.2:0.)+7.*smoothstep(230.,221.5,e.y):K==5?-.8:0.;float w=1.-q.z/760.;gl_Position=vec4(q.x/104.*fit.x,(q.y+8.)/104.*fit.y+fit.z*w,-q.z/300.*w,w);}`],
    [g.FRAGMENT_SHADER,`#version 300 es
    precision highp float;in vec3 N,P,I;in float D,Q;flat in int K;out vec4 o;
    void main(){vec3 m=normalize(N);if(m.z<0.)m=-m;vec3 L=normalize(vec3(-.42,.52,.74));
      float d=max(0.,dot(m,L)),f=.5+.5*dot(m,L),s=pow(max(0.,dot(m,normalize(L+vec3(0,0,1)))),42.);
      vec3 c=mix(vec3(.50,.30,.29),vec3(.97,.83,.76),smoothstep(.18,.98,f));
      vec3 t=K>=1&&K<=3?vec3(1.02,1.12,1.2):K==4?vec3(1.04,1.12,1.16):K==5?vec3(.98,.70,.70):K==6?vec3(1.02,.64,.66):vec3(1.);c*=t;
      if(K==4||K==5){ // 粉白分界走一条平滑的龈线，不跟着网格的三角形走
        float x=abs(I.x),up=239.6-.9*smoothstep(8.,24.,x)+.35*cos(I.x*.78),lo=223.6+.9*smoothstep(8.,24.,x);
        float w=fwidth(I.y)+.12,pink=I.y>231.?smoothstep(up-w,up+w,I.y):1.-smoothstep(lo-w,lo+w,I.y);
        vec3 base=c/t;c=mix(K==5?mix(vec3(.90,.83,.80),base*vec3(1.04,1.10,1.13),.25):base*vec3(1.04,1.10,1.13),base*vec3(.98,.70,.70),pink);}
      // 口腔越往里越暗，喉咙才有深度
      if(K==0||K==7)c*=mix(vec3(1.),vec3(.62,.30,.32)*mix(vec3(.20,.12,.14),vec3(1.),smoothstep(28.,102.,D)),smoothstep(.15,.95,Q));
      else if(K>=4)c*=mix(vec3(.20,.12,.14),vec3(1.),K==4?smoothstep(12.,74.,D):smoothstep(28.,102.,D));
      if(K>=1&&K<=3&&I.z>0.){ // 虹膜和瞳孔按离视轴的距离画，边缘才是圆的
        float R=length(I.xy),w=fwidth(R)+.02;vec3 iris=mix(vec3(.46,.60,.84),vec3(.24,.32,.55),smoothstep(3.2,5.2,R))*(.75+.35*d);
        iris=mix(vec3(.10,.10,.15),iris,smoothstep(2.3-w,2.3+w,R));c=mix(iris,c,smoothstep(5.3-w,5.3+w,R));
        c=mix(c,vec3(1.),1.-smoothstep(.85-w,.85+w,length(I.xy-vec2(-1.7,1.9))));}
      c+=vec3(.16,.14,.13)*s;c*=.86+.14*m.z;o=vec4(c,1.);}`]]){
    const h=g.createShader(t);g.shaderSource(h,s);g.compileShader(h);
    if(!g.getShaderParameter(h,g.COMPILE_STATUS))throw Error(g.getShaderInfoLog(h));g.attachShader(prog,h);
  }
  g.linkProgram(prog);g.useProgram(prog);g.enable(g.DEPTH_TEST);if(view)g.clearColor(0,0,0,0);else g.clearColor(.957,.929,.902,1);
  const pos=new Float32Array(3*n),nor=new Float32Array(3*n),buf=[pos,nor].map((a,i)=>{
    const b=g.createBuffer(),l=g.getAttribLocation(prog,'pn'[i]);g.bindBuffer(g.ARRAY_BUFFER,b);g.bufferData(g.ARRAY_BUFFER,a.byteLength,g.DYNAMIC_DRAW);
    g.enableVertexAttribArray(l);g.vertexAttribPointer(l,3,g.FLOAT,false,0,0);return b});
  {const l=g.getAttribLocation(prog,'k');g.bindBuffer(g.ARRAY_BUFFER,g.createBuffer());g.bufferData(g.ARRAY_BUFFER,Float32Array.from(new Uint8Array(bytes(M.col))),g.STATIC_DRAW);g.enableVertexAttribArray(l);g.vertexAttribPointer(l,1,g.FLOAT,false,0,0)}
  {const l=g.getAttribLocation(prog,'e'),a=new Float32Array(3*n);M.eyes.flat().forEach((v,i)=>a.set(M.local[i],3*v));new Uint8Array(bytes(M.col)).forEach((c,v)=>{if(c===4||c===5)a.set([rest[3*v],rest[3*v+1]+262,rest[3*v+2]+40],3*v)});g.bindBuffer(g.ARRAY_BUFFER,g.createBuffer());g.bufferData(g.ARRAY_BUFFER,a,g.STATIC_DRAW);g.enableVertexAttribArray(l);g.vertexAttribPointer(l,3,g.FLOAT,false,0,0)}
  g.bindBuffer(g.ELEMENT_ARRAY_BUFFER,g.createBuffer());g.bufferData(g.ELEMENT_ARRAY_BUFFER,tri,g.STATIC_DRAW);
  const loc=g.getUniformLocation(prog,'r'),fit=g.getUniformLocation(prog,'fit');g.uniform3f(fit,1,1,0);
  const O=M.oral,NS=11;
  // 下牙随下颌转；舌头每个点按自己在中线上的位置和离中线的距离重新摆放
  function mouth(q){
    const R=q.slice(0,9),t=q.slice(9,12),line=i=>q.slice(12+3*i,15+3*i),W=q.slice(12+3*NS,12+4*NS),H=q.slice(12+4*NS);
    for(const v of O.low){const x=-rest[3*v],y=rest[3*v+1]+262,z=rest[3*v+2]+40;
      pos[3*v]=-(R[0]*x+R[1]*y+R[2]*z+t[0]);pos[3*v+1]=R[3]*x+R[4]*y+R[5]*z+t[1]-262;pos[3*v+2]=R[6]*x+R[7]*y+R[8]*z+t[2]-40}
    const C=Array.from({length:NS},(_,i)=>line(i)),at=(A,i)=>A[Math.max(0,Math.min(NS-1,i))];
    O.tongue.forEach((v,j)=>{
      const s=O.s[j]*(NS-1),i=Math.min(NS-2,s|0),f=s-i,p=[0,0,0],d=[0,0,0];
      for(let k=0;k<3;k++){const a=at(C,i-1)[k],b=C[i][k],c=C[i+1][k],e=i+2<NS?C[i+2][k]:2*c-b,g=i>0?a:2*b-c;
        p[k]=.5*(2*b+(c-g)*f+(2*g-5*b+4*c-e)*f*f+(3*b-g-3*c+e)*f*f*f);d[k]=.5*((c-g)+2*(2*g-5*b+4*c-e)*f+3*(3*b-g-3*c+e)*f*f)}
      const l=Math.hypot(...d)||1,[dx,dy,dz]=d.map(x=>x/l),w=W[i]+(W[i+1]-W[i])*f,h=H[i]+(H[i+1]-H[i])*f;
      // 横向 = 切线 × 竖直；厚度方向 = 横向 × 切线
      let X=[1-dx*dx,-dx*dy,-dx*dz];const m=Math.hypot(...X)||1;X=X.map(x=>x/m);const Y=[dy*X[2]-dz*X[1],dz*X[0]-dx*X[2],dx*X[1]-dy*X[0]];      // 舌面朝上、朝外
      const a=O.a[j]*w,u=O.s[j],groove=O.b[j]>0?1.5*Math.exp(-((a/2.6)**2))*Math.min(1,Math.max(0,(u-.3)*4))*Math.min(1,Math.max(0,(1-u)*9)):0,b=O.b[j]*h-groove;
      pos[3*v]=-(p[0]+X[0]*a+Y[0]*b);pos[3*v+1]=p[1]+X[1]*a+Y[1]*b-262;pos[3*v+2]=p[2]+X[2]*a+Y[2]*b-40;
    });
  }
  return (coef,[yaw,pitch,roll],eye,oral)=>{
    pos.set(rest);coef.forEach((c,j)=>{if(Math.abs(c)<1e-4)return;const b=basis[j];for(let i=0;i<pos.length;i++)pos[i]+=c*b[i]});if(oral)mouth(oral);
    // 眼球绕各自的关节转
    if(eye)M.eyes.forEach((list,e)=>{
      const [ax,ay]=[eye[2*e]*Math.PI/180,eye[2*e+1]*Math.PI/180],[X,Y,Z]=M.center[e],ca=Math.cos(ax),sa=Math.sin(ax),cb=Math.cos(ay),sb=Math.sin(ay);
      for(const v of list){let x=pos[3*v]-X,y=pos[3*v+1]-Y,z=pos[3*v+2]-Z;[y,z]=[y*cb+z*sb,z*cb-y*sb];[x,z]=[x*ca+z*sa,z*ca-x*sa];pos[3*v]=x+X;pos[3*v+1]=y+Y;pos[3*v+2]=z+Z}
    });
    nor.fill(0);
    for(let t=0;t<tri.length;t+=3){
      const a=3*tri[t],b=3*tri[t+1],c=3*tri[t+2],ux=pos[b]-pos[a],uy=pos[b+1]-pos[a+1],uz=pos[b+2]-pos[a+2],vx=pos[c]-pos[a],vy=pos[c+1]-pos[a+1],vz=pos[c+2]-pos[a+2];
      const x=uy*vz-uz*vy,y=uz*vx-ux*vz,z=ux*vy-uy*vx;
      for(const k of [a,b,c]){nor[k]+=x;nor[k+1]+=y;nor[k+2]+=z}
    }
    [pos,nor].forEach((a,i)=>{g.bindBuffer(g.ARRAY_BUFFER,buf[i]);g.bufferSubData(g.ARRAY_BUFFER,0,a)});
    const R=Math.PI/180,[a,b,c]=[yaw*R,-pitch*R,-roll*R],[ca,sa,cb,sb,cc,sc]=[Math.cos(a),Math.sin(a),Math.cos(b),Math.sin(b),Math.cos(c),Math.sin(c)];
    // 先左右、再俯仰、最后歪头
    const Y=[ca,0,sa,0,1,0,-sa,0,ca],X=[1,0,0,0,cb,-sb,0,sb,cb],Z=[cc,-sc,0,sc,cc,0,0,0,1];
    const mul=(A,B)=>A.map((_,k)=>{const r=k/3|0,q=k%3;return A[3*r]*B[q]+A[3*r+1]*B[3+q]+A[3*r+2]*B[6+q]});
    g.uniformMatrix3fv(loc,true,mul(Z,mul(X,Y)));
    g.viewport(0,0,canvas.width,canvas.height);if(view)g.uniform3f(fit,view.scale*canvas.height/canvas.width,view.scale,view.lift);g.clear(g.COLOR_BUFFER_BIT|g.DEPTH_BUFFER_BIT);g.drawElements(g.TRIANGLES,tri.length,g.UNSIGNED_INT,0);
    return canvas;
  };
}
