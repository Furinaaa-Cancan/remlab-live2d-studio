// 复用原顶点着色器的 offset（属性 5）。九向插值之后、转头滚转之前
// 施加局部位移。贴图绘制器仍单独控制唇形、开口、眼睑和腮红浓度。
function faceOffsets(face){
  if(!face)return null;
  const v=[face.chinX,face.chinY,face.cheekLX,face.cheekLY,face.cheekRX,face.cheekRY,
           face.noseX,face.noseY,face.lipX,face.lipY].map(n=>n??0);
  if(!v.every(Number.isFinite))throw Error('面部位移须为有限数值');
  // 求解器按镜像画面分左右。画面左侧是原画的眉R，位移方向和眉形保持一致。
  const left=[face.browXL||0,face.browYL||0],right=[face.browXR||0,face.browYR||0];
  v.flesh=face.flesh||null;v.brow={'眉R':left,'眉L':right};
  return v.some(Boolean)||v.flesh||face.fx||left.some(Boolean)||right.some(Boolean)?v:null;
}

function bindFaceOffsets({name,nx,ny},vertices){
  // 颏下反光和投影覆盖中央 85 px，跟下巴一起走。鼻、唇用整层平移，
  // 避免在小尺寸的线稿上二次拉伸。mouth 不参与位移，避免重复张口。
  const channel={'颏下':0,'下颌投影':0,'鼻尖':6,'微笑':8}[name];
  if(channel!==undefined)return v=>{
    gl.disableVertexAttribArray(5);
    gl.vertexAttrib2f(5,v[channel],v[channel+1]);
  };
  if(name==='眉R'||name==='眉L')return v=>{gl.disableVertexAttribArray(5);gl.vertexAttrib2f(5,...v.brow[name])};
  if(name!=='脸部轮廓'&&name!=='腮红')return null;

  // 两张网格密度不同。以第 4 号正面姿态的原画位置求同一组权重，
  // 避免侧脸时顶点滑进另一侧的控制区域。上脸固定，左右按画面 x 划分。
  const count=nx*ny,weights=new Float32Array(count*5);
  function ramp(x,lo,hi){
    const t=Math.max(0,Math.min(1,(x-lo)/(hi-lo)));
    return t*t*(3-2*t);
  }
  for(let i=0;i<count;i++){
    const k=8*count+2*i,x=vertices[k]-486,y=vertices[k+1],r=Math.abs(x);
    const active=ramp(y,402,452),side=ramp(r,29,81),lower=ramp(y,462,500);
    // 颊部到下颌逐渐减弱，避免下巴抬高和双颊下压时挤出折角。
    const jaw=ramp(y,468,554)*(1-ramp(r,48,130));
    const middle=active*(1-jaw)*(1-side);
    weights[5*i]=jaw;
    weights[5*i+(x<0?1:2)]=active*(1-jaw)*side*(1-ramp(y,472,545));
    weights[5*i+3]=middle*(1-lower);
    weights[5*i+4]=middle*lower;
  }
  const flesh=Flesh&&Flesh.bind(vertices.subarray(8*count,10*count),count);
  const delta=new Float32Array(2*count),gpu=gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER,gpu);
  gl.bufferData(gl.ARRAY_BUFFER,delta.byteLength,gl.DYNAMIC_DRAW);
  return v=>{
    for(let i=0;i<count;i++){
      let dx=0,dy=0;
      for(let j=0;j<5;j++){
        const w=weights[5*i+j];
        dx+=w*v[2*j];
        dy+=w*v[2*j+1];
      }
      delta[2*i]=dx;
      delta[2*i+1]=dy;
    }
    if(v.flesh&&flesh)flesh(v.flesh,delta);
    gl.bindBuffer(gl.ARRAY_BUFFER,gpu);
    gl.bufferSubData(gl.ARRAY_BUFFER,0,delta);
    gl.enableVertexAttribArray(5);
    gl.vertexAttribPointer(5,2,gl.FLOAT,false,0,0);
  };
}

// 三维的肉。网格上每一点有高度和坡度，鼓气、笑、张嘴都改变它们；
// 位移按当前转头角度投影，坡度作为法线交给片元着色器分明暗。
const Flesh=(()=>{
  const D=/*FLESH*/;if(!D)return null;
  const {nx,ny,step,k}=D,size=nx*ny;
  const F=D.fields.map(([s,b])=>{const raw=atob(b),q=new Int16Array(size);for(let i=0;i<size;i++)q[i]=raw.charCodeAt(2*i)|raw.charCodeAt(2*i+1)<<8;return Float32Array.from(q,v=>v*s)});
  const grad=f=>{
    const x=new Float32Array(size),y=new Float32Array(size),l=new Float32Array(size);
    for(let j=0;j<ny;j++)for(let i=0;i<nx;i++){
      const a=Math.max(0,i-1),b=Math.min(nx-1,i+1),c=Math.max(0,j-1),d=Math.min(ny-1,j+1),n=j*nx+i;
      x[n]=(f[j*nx+b]-f[j*nx+a])/((b-a)*step);y[n]=(f[d*nx+i]-f[c*nx+i])/((d-c)*step);
      l[n]=(f[j*nx+b]+f[j*nx+a]+f[d*nx+i]+f[c*nx+i]-4*f[n])/step;
    }
    return [x,y,l];
  };
  const names=['z0','lx','ly','lz','rx','ry','rz'],G={};names.forEach((n,i)=>G[n]=F[i]);
  const comp=F.slice(7),gz=grad(G.z0),gl_=grad(G.lz),gr=grad(G.rz),gc=comp.map(grad);
  let pose=[0,0];const top=Math.max(...G.lz);
  function bind(xy,count){
    const at=(f,i)=>{
      const x=Math.min(nx-1.001,Math.max(0,(xy[2*i]-D.x)/step)),y=Math.min(ny-1.001,Math.max(0,(xy[2*i+1]-D.y)/step)),a=x|0,b=y|0,u=x-a,v=y-b,n=b*nx+a;
      return (f[n]*(1-u)+f[n+1]*u)*(1-v)+(f[n+nx]*(1-u)+f[n+nx+1]*u)*v;
    };
    const take=f=>Float32Array.from({length:count},(_,i)=>at(f,i));
    const p=['lx','ly','lz','rx','ry','rz'].map(n=>take(G[n])),c=comp.map(take);
    const sl=[gz,gl_,gr,...gc].map(g=>g.map(take)),slope=new Float32Array(4*count),buf=gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER,buf);gl.bufferData(gl.ARRAY_BUFFER,slope.byteLength,gl.DYNAMIC_DRAW);
    return (m,delta)=>{
      const sx=Math.sin(pose[0]),sy=Math.sin(pose[1]),cx=Math.cos(pose[0]),cy=Math.cos(pose[1]),w=[1,m.l,m.r,...m.c];
      for(let i=0;i<count;i++){
        const X=p[0][i]*m.l+p[3][i]*m.r,Y=p[1][i]*m.l+p[4][i]*m.r;let Z=p[2][i]*m.l+p[5][i]*m.r;
        for(let j=0;j<k;j++)Z+=c[j][i]*m.c[j];
        // 往前鼓的量在转头时变成侧向的凸出，离镜头近还会略微放大
        const near=1+Z/900;
        delta[2*i]+=X*cx+Z*sx+(xy[2*i]-D.cx)*(near-1);
        delta[2*i+1]+=Y*cy-Z*sy+(xy[2*i+1]-430)*(near-1);
        for(let a=0;a<3;a++){let s=0;for(let j=a===2?1:0;j<w.length;j++)s+=w[j]*sl[j][a][i];slope[4*i+a]=s}
        slope[4*i+3]=(p[2][i]*m.l+p[5][i]*m.r)/top;
      }
      gl.bindBuffer(gl.ARRAY_BUFFER,buf);gl.bufferSubData(gl.ARRAY_BUFFER,0,slope);
      gl.enableVertexAttribArray(6);gl.vertexAttribPointer(6,4,gl.FLOAT,false,0,0);
      const lit=gl.getUniformLocation(gl.getParameter(gl.CURRENT_PROGRAM),'flesh');
      gl.uniform3f(lit,pose[0],pose[1],1);
    };
  }
  return {bind,turn(x,y){pose=[x*Math.PI/180,y*Math.PI/180]}};
})();
