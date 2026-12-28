// 实时版的表情算法。输入是 live_engine.js 每帧认出来的 478 个点、52 个读数和舌头眼白，输出是桑多涅的绑定参数。
// 三步：
//   一、求动作：这张脸相对你自己平静时的样子，等于 GNM 三维头做了哪几个基础动作、各做几成。
//   二、量三维脸：按这些成数摆出 GNM 三维头，量眉、眼、唇、舌、腮肉走了几毫米。和离线版 expressive.py / motion.py 同一套量法。
//   三、带弹性地跟：每个参数挂一根弹簧，屏幕刷多快就走多细。
// 离线版能看到后面的画面，这里只看得到过去，所以零点用开头校准的平静脸，满幅用你做过的最大动作慢慢学。
function makeLiveFace(M){
  const lerp=(a,b,t)=>a+(b-a)*t,clip=(v,a=0,b=1)=>Math.min(b,Math.max(a,v)),step=(a,b,v)=>{const t=clip((v-a)/(b-a));return t*t*(3-2*t)},hyp=Math.hypot,th=Math.tanh,sum=a=>a.reduce((s,v)=>s+v,0),mean=a=>sum(a)/a.length;
  const median=a=>{const b=a.slice().sort((p,q)=>p-q),n=b.length;return n?n%2?b[n>>1]:(b[n/2-1]+b[n/2])/2:0};
  const un=({s,b})=>Float32Array.from(new Int16Array(Uint8Array.from(atob(b),c=>c.charCodeAt(0)).buffer),v=>v*s);
  const J=M.n,names=M.names,id=Object.fromEntries(names.map((k,i)=>[k,i])),SEAL=names.length,GUM=SEAL+3;
  // 线性表：a 是平静时的值，d 是每个动作做满时带来的变化
  const table=({a,d})=>{const A=un(a),D=un(d),n=A.length;return w=>{const o=Float64Array.from(A);for(let j=0;j<J;j++){const v=w[j];if(v)for(let i=0;i<n;i++)o[i]+=v*D[j*n+i]}return o}};
  const REST=un(M.rest),P0=un(M.P0),P=un(M.P),points=table({a:M.P0,d:M.P}),lipT=Object.fromEntries(Object.entries(M.lip).map(([k,v])=>[k,table(v)])),biteT=table(M.bite),fleshD=un(M.flesh),C2=un(M.unit.coef),NU=M.unit.coef.shape[1];
  const pick=(w,D,n)=>{const o=new Array(n).fill(0);for(let j=0;j<J;j++)if(w[j])for(let i=0;i<n;i++)o[i]+=w[j]*D[j*n+i];return o};
  // OpenXR 的六个肌肉读数
  function units(w){
    const q=M.unit.mouth.map(j=>w[j]),f=[1,...q,...q.map(v=>v*v),...q.map(v=>Math.max(0,v-.5))];for(let i=0;i<q.length-1;i++)for(let j=i+1;j<q.length;j++)f.push(q[i]*q[j]);
    return Array.from({length:NU},(_,k)=>clip(f.reduce((s,v,i)=>s+v*C2[i*NU+k],0)));
  }
  function lips(w){
    const g={};for(const k in lipT)g[k]=lipT[k](w);
    const U=[],L=[];for(let i=0;i<7;i++){U.push(Math.max(g.up[i],g.up[7+i]));L.push(Math.min(g.lo[i],g.lo[7+i]))}
    const mid=a=>(a[1]+a[2]+a[3]+a[4]+a[5])/5,top=mid(U),low=mid(L),corner=(U[0]+L[0]+U[6]+L[6])/4;
    return {top,low,corner,width:g.x[1]-g.x[0],depth:g.depth[0],gap:low-top,teeth:M.ref.edge-top,bite:Math.min(...biteT(w))-M.ref.edge};
  }
  // 3x3 矩阵里的转动部分（牛顿法求极分解）
  function polar(H){
    let q=H.slice();const k=Math.cbrt(Math.abs(det(q)))||1;q=q.map(v=>v/k);
    for(let n=0;n<30;n++){const c=cof(q),d=q[0]*c[0]+q[1]*c[1]+q[2]*c[2];if(!(d>1e-9))return [1,0,0,0,1,0,0,0,1];const s=Math.sqrt(hyp(...c)/d/hyp(...q));let e=0;q=q.map((v,i)=>{const u=.5*(v*s+c[i]/d/s);e+=Math.abs(u-v);return u});if(e<1e-9)break}
    return q;
  }
  const cof=m=>[m[4]*m[8]-m[5]*m[7],m[5]*m[6]-m[3]*m[8],m[3]*m[7]-m[4]*m[6],m[2]*m[7]-m[1]*m[8],m[0]*m[8]-m[2]*m[6],m[1]*m[6]-m[0]*m[7],m[1]*m[5]-m[2]*m[4],m[2]*m[3]-m[0]*m[5],m[0]*m[4]-m[1]*m[3]],det=m=>{const c=cof(m);return m[0]*c[0]+m[1]*c[1]+m[2]*c[2]};

  // ── 口腔：下牙随下颌转，舌头沿一条绕过下牙和下唇的线伸出来。移植自 oral.py
  const O=M.oral,NS=11,SS=Array.from({length:NS},(_,i)=>i/(NS-1)),olip0=un(O.lip0),olip=un(O.lip),LN=olip0.length;
  const at1=(x,X,Y)=>{if(x<=X[0])return Y[0];const n=X.length;if(x>=X[n-1])return Y[n-1];let i=1;while(X[i]<x)i++;const f=(x-X[i-1])/(X[i]-X[i-1]);return Y[i-1]+f*(Y[i]-Y[i-1])};
  function curve(K){
    const e=[0,1,2].map(k=>2*K[0][k]-K[1][k]),f=[0,1,2].map(k=>2*K.at(-1)[k]-K.at(-2)[k]),Q=[e,...K,f];let P=[];
    for(let i=1;i<Q.length-2;i++)for(let j=0;j<12;j++){const t=j/12;P.push([0,1,2].map(k=>{const [a,b,c,d]=[Q[i-1][k],Q[i][k],Q[i+1][k],Q[i+2][k]];return .5*(2*b+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t*t*t)}))}
    P.push(Q.at(-2));P=P.map((p,i)=>i&&i<P.length-1?p.map((v,k)=>(P[i-1][k]+2*v+P[i+1][k])/4):p);
    const l=[0];for(let i=1;i<P.length;i++)l.push(l[i-1]+hyp(P[i][0]-P[i-1][0],P[i][1]-P[i-1][1],P[i][2]-P[i-1][2]));return [l,P];
  }
  function along([l,P],a){
    let i=1;const n=l.length;while(i<n-1&&l[i]<a)i++;const f=clip((a-l[i-1])/(l[i]-l[i-1]||1)),q=P[i].map((v,k)=>P[i-1][k]+f*(v-P[i-1][k]));
    if(a>l[n-1]){const e=P[n-1].map((v,k)=>v-P[n-3][k]),m=hyp(...e)||1;for(let k=0;k<3;k++)q[k]+=(a-l[n-1])*e[k]/m}return q;
  }
  const add=(a,b)=>a.map((v,i)=>v+b[i]),tipD=O.tip.flat();
  function tongueOut(w){const tip=add(O.tip0,pick(w,tipD,3));let front=-1e9;const p=lowerLip(w);for(let i=2;i<LN;i+=3)front=Math.max(front,p[i]);return {out:clip((tip[2]-front+3)/27,0,1.25),side:clip(tip[0]/15,-1.15,1.15),front,p}}
  // 要让舌尖越过下唇 long 这么远，「吐舌」该做几成：嘴唇往前撅着就要多伸一点，直接反解
  function stick(x,long){
    const t=id['吐舌'],k=O.tip.map(v=>v[2])[t]||27,far=()=>{const tip=add(O.tip0,pick(x,tipD,3)),p=lowerLip(x);let f=-1e9;for(let i=2;i<LN;i+=3)f=Math.max(f,p[i]);return (tip[2]-f+3)/27};
    x[t]=Math.max(0,long*27/k);let b=far();for(let n=0;n<4&&Math.abs(b-long)>.01;n++){const h=x[t];x[t]=clip(h+(long-b)*27/k*.95,0,2.2);const v=far(),g=(v-b)/((x[t]-h)||1e-6);b=v;if(g>.05&&n<3&&Math.abs(v-long)>.01){x[t]=clip(x[t]+(long-v)/g,0,2.2);b=far()}}
    x[t]*=step(.06,.2,long);info.stick=long;
  }
  const lowerLip=w=>{const o=Float64Array.from(olip0);for(let j=0;j<J;j++)if(w[j])for(let i=0;i<LN;i++)o[i]+=w[j]*olip[j*LN+i];return o};
  const hD=O.h.flat(),cD=O.c.flat();
  function oral(w){
    const R0=polar(add(O.h0,pick(w,hD,9))),R=[R0[0],R0[3],R0[6],R0[1],R0[4],R0[7],R0[2],R0[5],R0[8]],c=add(O.c0,pick(w,cD,3)),turn=v=>[0,1,2].map(r=>R[3*r]*v[0]+R[3*r+1]*v[1]+R[3*r+2]*v[2]),t0=turn(O.center),t=c.map((v,k)=>v-t0[k]);
    const move=v=>turn(v).map((x,k)=>x+t[k]),{out:p,side,front,p:L}=tongueOut(w),tooth=move([0,232.3,123.8]),gap=230.3-tooth[1],op=step(2,14,gap),L0=O.z1-O.z0;
    const flat=SS.map((s,i)=>move([0,O.mid[i]-op*(5.5*(1-s)+3*Math.sin(Math.PI*s)),O.z0+s*L0]));
    let top=-1e9;for(let i=1;i<LN;i+=3)top=Math.max(top,L[i]);const h=Math.min(3.1,Math.max(1.9,.5*gap-.5)),up3=(q,d)=>[q[0],q[1]+d,q[2]];
    const way=[flat[0],up3(flat[4],1.5),up3(flat[7],2.5),[0,Math.max(tooth[1]+h+.5,flat[7][1]),tooth[2]-6],[0,Math.max(tooth[1],top)+h+.7,tooth[2]+2],[0,top+h+.2,front-1],[0,top-2.8,front+h+1.2],[0,top-11,front+h+2.6],[0,top-22,front+h+1.2],[0,top-34,front+h-2]];
    const A=curve(way),B=curve(flat);let edge=0,best=1e9;A[1].forEach((q,i)=>{const d=hyp(q[0]-way[5][0],q[1]-way[5][1],q[2]-way[5][2]);if(d<best){best=d;edge=A[0][i]}});
    const end=B[0].at(-1),go=step(.02,.42,p),tip=(1-go)*end+go*(edge+4+27*Math.max(0,p-.12)),up=step(0,.30,p),line=[],wide=[],thick=[];
    SS.forEach((s,i)=>{
      const a=s*end+(tip-end)*Math.pow(step(0,1,s),.8)*(tip>end?1:s),x=along(B,Math.min(a,end)),y=along(A,a),q=x.map((v,k)=>(1-up)*v+up*y[k]);
      q[0]+=side*14*Math.pow(clip((a-(edge-9))/Math.max(6,tip-edge+9)),1.7)*step(.2,.7,p);line.push(q);
      wide.push(1-.22*up*step(.2,.6,s)*(1-step(.62,.95,s))+.16*up*step(.72,.95,s)-.10*op*(1-up));
      const thin=O.half[i]>1?Math.min(1,(h+.6*step(edge+1,edge+9,a))/Math.max(O.half[i],1)):1,f=up*step(.3,.62,s);thick.push((1-f)*(1-.42*op)+f*thin);
    });
    return {out:p,line,pack:[...R,...t,...line.flat(),...wide,...thick]};
  }

  // ── 时间上的小工具。t 一律是秒
  const wrap=()=>new Map(),filters={euro:wrap(),ema:wrap(),win:wrap(),peak:wrap(),spring:wrap()};
  let now=0,dt=1/30;
  const ema=(k,v,tau)=>{const m=filters.ema,p=m.has(k)?m.get(k):v,o=p+(v-p)*(1-Math.exp(-dt/tau));m.set(k,o);return o};
  function euro(k,v,min,beta){const m=filters.euro,s=m.get(k);if(!s){m.set(k,[v,0]);return v}const a=f=>1-Math.exp(-2*Math.PI*f*dt),d=s[1]+(((v-s[0])/dt)-s[1])*a(6);s[1]=d;return s[0]+=(v-s[0])*a(min+beta*Math.abs(d))}
  // 最近 sec 秒里的最小（或最大）值：「持续了一小会儿才算数」和「短暂断开不算断」
  function win(k,v,sec,max=false){const m=filters.win,a=m.get(k)||[];a.push([now,v]);while(a.length>1&&a[0][0]<now-sec)a.shift();m.set(k,a);let o=v;for(const [,x] of a)o=max?Math.max(o,x):Math.min(o,x);return o}
  const hold=(k,v,sec)=>win(k,v,sec),bridge=(k,v,sec)=>win(k,v,sec,true);
  // 慢慢漂走的零点：光线、坐姿会让读数整体挪一点，最多跟着挪 lim
  const settle=(k,v,lim,tau=14)=>{const m=filters.ema,z=clip((m.get(k)||0)+(v-(m.get(k)||0))*(1-Math.exp(-dt/tau)),-lim,lim);m.set(k,z);return v-z};
  // 这个人把动作做足是多少：见到更大的很快跟上去，之后非常慢地降回来
  function peak(k,v,lo,hi){const m=filters.peak;let p=m.has(k)?m.get(k):lo+.55*(hi-lo);v=Math.abs(v);p+=v>p?(v-p)*(1-Math.exp(-dt/.35)):(lo-p)*(1-Math.exp(-dt/90));p=clip(p,lo,hi);m.set(k,p);return p}
  const soft=u=>{const a=Math.abs(u);return Math.sign(u)*(a<.8?a:.8+.4*th((a-.8)/.4))},dead=(v,d)=>Math.sign(v)*Math.max(0,Math.abs(v)-d);
  const goal={},tune={};
  const to=(k,v,hz=5.5,z=.62)=>{goal[k]=v;tune[k]=[hz,z]};
  const val=k=>filters.spring.get(k)?.[0]??goal[k]??0;
  function relax(d){
    const n=Math.max(1,Math.ceil(d*240)),h=d/n;
    for(const k in goal){let s=filters.spring.get(k);if(!s){filters.spring.set(k,[goal[k],0]);continue}const [hz,z]=tune[k],w=2*Math.PI*hz;for(let i=0;i<n;i++){s[1]+=h*(w*w*(goal[k]-s[0])-2*z*w*s[1]);s[0]+=h*s[1]}}
  }

  // ── 一、求动作
  const MP68=[127,234,93,132,58,172,150,149,152,378,379,397,288,361,323,454,356,70,63,105,66,107,336,296,334,293,300,168,197,5,4,98,97,2,326,327,33,160,158,133,153,144,362,385,387,263,373,380,61,39,37,0,267,269,291,405,314,17,84,181,78,82,13,312,308,317,14,87];
  const RIG=[10,67,297,109,338,151,9,8,168,6,197,195,33,133,362,263,127,356,234,454,103,332,54,284],SPAN=hyp(...[0,1,2].map(k=>REST[3*45+k]-REST[3*36+k]));
  // 去掉头的转动和远近，换成毫米
  function canonical(r){
    const {pts,mat,w,h}=r,k=Math.cbrt(det([mat[0],mat[4],mat[8],mat[1],mat[5],mat[9],mat[2],mat[6],mat[10]])),m=[0,1,2].map(a=>[0,1,2].map(b=>mat[4*b+a]/k)),Q=new Float64Array(1434),o=[pts[504]*w,-pts[505]*h,-pts[506]*w];
    for(let i=0;i<478;i++){const x=pts[3*i]*w-o[0],y=-pts[3*i+1]*h-o[1],z=-pts[3*i+2]*w-o[2];for(let j=0;j<3;j++)Q[3*i+j]=x*m[0][j]+y*m[1][j]+z*m[2][j]}
    const s=SPAN/(hyp(...[0,1,2].map(j=>Q[99+j]-Q[789+j]))||1);for(let i=0;i<Q.length;i++)Q[i]*=s;
    const deg=180/Math.PI;return {Q,angle:[-deg*Math.atan2(m[0][2],m[2][2]),deg*Math.asin(clip(m[1][2],-1,1)),deg*Math.atan2(m[1][0],m[1][1])]};
  }
  // 从嘴里往下连着的红色停在哪里，离下巴还剩多少；第二个数是下唇到下巴。都以两外眼角的距离为单位
  function room({pts,px,w,h}){
    const v=i=>[pts[3*i]*w,pts[3*i+1]*h,pts[3*i+2]*w],d=(a,b)=>hyp(a[0]-b[0],a[1]-b[1],a[2]-b[2]),e=d(v(33),v(263)),a=v(13),b=v(152),l=d(a,b),m=v(61),n=v(291),q=v(17),t=[0,1,2].map(k=>(b[k]-a[k])/l);
    return [(l-(px?px[6]:0)*hyp(m[0]-n[0],m[1]-n[1]))/e,(l-t.reduce((s,x,k)=>s+x*(q[k]-a[k]),0))/e];
  }
  // 和平静脸对齐后，68 个点各走了多少
  function displace(Q,N){
    const c=A=>[0,1,2].map(k=>mean(RIG.map(i=>A[3*i+k]))),ca=c(Q),cb=c(N),H=new Array(9).fill(0);let aa=0;
    for(const i of RIG)for(let a=0;a<3;a++){const u=Q[3*i+a]-ca[a];aa+=u*u;for(let b=0;b<3;b++)H[3*a+b]+=u*(N[3*i+b]-cb[b])}
    const q=polar(H),s=q.reduce((t,v,i)=>t+v*H[i],0)/aa,D=new Float64Array(204);
    info.fit=[q,s,ca,cb];MP68.forEach((i,n)=>{for(let b=0;b<3;b++){let v=cb[b];for(let a=0;a<3;a++)v+=s*(Q[3*i+a]-ca[a])*q[3*a+b];D[3*n+b]=(v-N[3*i+b])*(b<2?-1:1)}});return D;
  }
  // 两边嘴角差多少毫米（正数＝左边低）。识别模型的「微笑」读数几乎总是左右一样，光看两个嘴角点又会把对称的笑看歪，
  // 所以把整个下半张脸左右成对地比，再扣掉头的角度带来的假差。权重是用二十几张三维脸学的，见 GLR对比_20261222/00_说明.md。
  // 用到的全是左右相反的量，两边完全一样的脸一定得 0。
  const UNEVEN=/*左右差*/{"l":[3,20,32,36,37,38,39,40,41,42,43,44,45,47,48,49,50,51,57,58,59,60,62,64,72,73,74,75,76,77,78,79,80,81,82,83,84,85,86,87,89,90,91,92,93,96,97,98,99,100,101,102,106,111,114,115,116,117,118,119,120,121,123,125,126,129,131,132,134,135,136,137,138,140,141,142,146,147,148,149,150,165,166,167,169,170,171,172,174,176,177,179,180,181,182,183,184,185,186,187,191,192,194,196,198,201,202,203,204,205,206,207,208,209,210,211,212,213,214,215,216,217,218,219,220,227,228,229,230,234,235,236,237,238,239,240,241,242],"r":[248,250,262,266,267,268,269,270,271,272,273,274,275,277,278,279,280,281,287,288,289,290,306,294,302,303,304,305,291,307,292,309,318,402,312,313,314,315,316,317,319,320,321,322,323,325,326,327,328,329,330,331,335,340,343,344,345,346,347,348,349,350,352,354,355,358,360,361,363,364,365,366,367,369,370,371,375,376,377,378,379,391,392,393,394,395,396,397,399,400,401,403,404,405,406,407,408,409,410,411,324,416,418,419,420,421,422,423,424,425,426,427,428,429,430,431,432,433,434,435,436,437,438,439,440,447,448,449,450,454,455,456,457,458,459,460,461,462],"m":[0,1,2,4,5,11,12,13,14,15,16,17,18,19,94,152,164,175,195,199,200],"b":["mouthSmile","mouthFrown","mouthDimple","mouthStretch","mouthPress","mouthUpperUp","mouthLowerDown","cheekSquint","noseSneer"],"w":{"s":5.10883e-05,"b":"yOhj+ZUAXwK49UD34vzw/LD8l/zc/t8B//ln+dMDHAUpAU/5+f3+/1EBQgEr+zQEYPbD/HL8dQQr+3r8zvqw9rUAmQB5+df/k/iy9wn51vdB/Ej8sfxMAAgAPfybB9ID0gagAGUA9gRbAL0DrfVqAt4AhgMpA68F+giRBQwA8eUX/7wEUwMmALQCy//L/zEAuv9bAHfs9QCD/BYAyQAKAOX/rQI3AUQCBQASAPIA0P/f+iwAEwCW+z78Q/wYAHT8Ifwk/M3++P/HAKT/ngBtvsP/kgHJ/xgDewA2AToBXwBXAecBJwBFAEP/7/+D//b/CQBA+Jj2TwKNBl8AegpbCnkPtv5FAoH/q/3EA6D7HgZYBHP9Of/b/7n/7f6j/8b/HgA7AO//HABkAMr/wf9j/+T/zv/u/p3/qQBGAA4A4v92AO7/rf/6/yoAAQBwAHYApwDQ/7QAlgAMAN7/GAAXACIABAB2AGwAXwCL/2AAfgDi/x8A4v89/53+0f/5/6EAqf+o/2MAHgFWAGz/Bf9z/1MAwP/o/9D/lP+hAGr/UgBkAOH/dgDO/wkAQP9yAGoA6////yAAiP8fAJ3/9P/R/9P/cgCB//b/dABYAE0APADJ/2EAawBkADoAxf+kARABs/8u/17/2v83AIH/yv/A/mL/gP/J/47/9P/F/5MAyACTAMUAAACc/6r/3//D/w3/ggE7ANv+uv7y/23/t/+5/6r/9/+k/+b/CP2D/jMA0f/p/5r7jwJwAhP/6wByACEAfgFx/S4BWQGs/pr5Rv+MAi0BUAAa/U8B2/1cAaYBhAAt+xgAPf/E/bkAcwAw9lAAFQNyARcAafWiAMgABAHIADABtv9Z/qIA6v9w/f/9ZAGTAMr/4/6h/4wAAQEWAbb+4P4WAWX/NfgR/kgBLQBuAXT9xQA/AXgARwEqAGIFPQCdANX/7/5rALAAvQFTAWr/iABXACL/fwL7AhMA4QB9AP0ArwJaAR8AwwBOAXD/e/9qAS4AmABsCMIAwv69ANkApAC3/2UAnv9//UsAlwCiANcAOgB1AJgBmP8A/b3+CQEL/q3/xP8B/0j8IwAsAbT81/8FAnj/pQAIAn//xf4wAA4AHAB5//X+Rf+x/9v/7v/O/8z/u/+7//z/4P+U/7z/Kv+o/7z//dibCkL2Duf6/IwP5wkAAAAAAIPDAgL/zP67/Q4CK/Gr/3D++v8+BQ=="},"on":0.6,"more":0.2}/*左右差*/,unevenW=un(UNEVEN.w);
  // 对齐以后，第 i 个点离平静位置几毫米
  const walk=(Q,N)=>{const [q,s,ca,cb]=info.fit;return i=>[0,1,2].map(k=>{let v=cb[k];for(let j=0;j<3;j++)v+=s*(Q[3*i+j]-ca[j])*q[3*j+k];return v-N[3*i+k]})};
  function lopsided(Q,N,b,a){
    const at=walk(Q,N),l=UNEVEN.l.map(at),r=UNEVEN.r.map(at),d=n=>(b[n]||0)-(B0[n]||0),y=i=>at(i)[1];let k=0,o=0;const add=v=>o+=v*unevenW[k++];
    r.forEach((p,i)=>add(p[1]-l[i][1]));r.forEach((p,i)=>add(p[0]+l[i][0]));r.forEach((p,i)=>add(p[2]-l[i][2]));UNEVEN.m.forEach(i=>add(at(i)[0]));UNEVEN.b.forEach(n=>add(5*(d(n+'Left')-d(n+'Right'))));add(5*(d('mouthLeft')-d('mouthRight')));
    const L=at(61),R=at(291),lift=(L[1]+R[1])/2,wide=(R[0]-L[0])/2,open=y(13)-y(14);for(const h of [-a[0],a[2]])for(const v of [1,lift,wide,open/3,a[1]/10])add(h/10*v);
    return [o,lift];
  }
  // 嘴部动作：非负最小二乘。矩阵固定，每帧只换右边
  const MOUTH=['嘴角扬L','嘴角扬R','嘴角撇L','嘴角撇R','大张口','收圆','噘嘴','扯嘴','歪嘴','皱鼻'].map(k=>id[k]),ROWS=[];
  for(let n=48;n<68;n++){const inner=n>=60;ROWS.push([n,1,inner?1.25:1],[n,0,.75],[n,2,.12])}for(const n of[7,8,9])ROWS.push([n,1,.22]);for(let n=27;n<36;n++)ROWS.push([n,1,1],[n,0,.8],[n,2,.2]);
  // 低头抬头时，单个镜头猜的前后深度会错一点，整个下半张脸看起来像一起挪了。
  // 所以除了十个动作，再加六个「整块挪动」一起解：左右、上下平移，三个方向的小转动，整体缩放。鼻子不会跟着说话动，正好用来分清两者。
  const CROSS=45,FREE=id['歪嘴'],COST={[id['扯嘴']]:3.,[id['皱鼻']]:2.4,[id['歪嘴']]:2.,[id['收圆']]:1.},RIDGE=6,at0=(n,k)=>P0[3*n+k]-P0[3*33+k];
  const SHIFT=[(n,k)=>+(k===0),(n,k)=>+(k===1),(n,k)=>[0,-at0(n,2),at0(n,1)][k]/20,(n,k)=>[at0(n,2),0,-at0(n,0)][k]/20,(n,k)=>[-at0(n,1),at0(n,0),0][k]/20,(n,k)=>at0(n,k)/20];
  const NM=MOUTH.length,NV=NM+SHIFT.length,ROWV=ROWS.map(([n,k,w])=>[...MOUTH.map(j=>w*P[j*210+3*n+k]),...SHIFT.map(f=>w*f(n,k))]),GRAM=Array.from({length:NV},(_,a)=>Array.from({length:NV},(_,b)=>ROWV.reduce((s,r)=>s+r[a]*r[b],0)));
  for(const [a,b] of [[0,2],[1,3],[0,3],[1,2]]){GRAM[a][b]+=CROSS;GRAM[b][a]+=CROSS}      // 嘴角上扬和下撇是一对反向动作，不让它们同时出力
  const OPEN=Array.from({length:J},(_,j)=>[[66,62,.6],[65,63,.2],[67,61,.2]].reduce((s,[a,b,k])=>s+k*(P[j*210+3*a+1]-P[j*210+3*b+1]),0));
  let last=new Array(NV).fill(0);
  function mouthActions(D,prior){
    const y=ROWS.map(([n,k,w])=>w*D[3*n+k]),rhs=Array.from({length:NV},(_,a)=>ROWV.reduce((s,r,i)=>s+r[a]*y[i],0)),x=last.slice();
    for(let it=0;it<150;it++){let move=0;for(let a=0;a<NV;a++){
      const j=MOUTH[a],[c,p]=(j!=null&&prior[j])||[0,0];let g=rhs[a]+c*p;for(let b=0;b<NV;b++)if(b!==a)g-=GRAM[a][b]*x[b];
      if(j==null){const v=g/(GRAM[a][a]+.6);move=Math.max(move,Math.abs(v-x[a])/8);x[a]=v;continue}
      const l=COST[j]||.6;g=j===FREE?dead(g,l):g-l;const v=clip(g/(GRAM[a][a]+c+RIDGE),j===FREE?-1.2:0,1.25);move=Math.max(move,Math.abs(v-x[a]));x[a]=v}if(move<2e-4)break}
    last=x;info.shift=x.slice(NM);return x.slice(0,NM);
  }
  let calDone=0,N=null,B0=null,A0=[0,0,0],PX0=null,warm=[],calibrating=false,calSeconds=1.5,seen=-1e9,hand={L:0,R:0},w=new Float64Array(J),info={},gaze=[[0,0],[0,0]];
  const neutral=new Float64Array(J),L0=lips(neutral),R0=M.ref,bend0=(L0.top+L0.low)/2-L0.corner,wide0=L0.width-R0.width;
  let sense=.4;                                                // 灵敏度 0–1：低＝只认做得明显的，高＝轻轻一动也认
  const WAIT={vein:[.45,.5],steam:[.3,.5],tear:[.4,.46],blue:[.24,.5],sweat:[.6,.5],gtL:[.16,.5],gtR:[.16,.5]};   // 每种符号：要持续几秒，要多明显
  let K=null;                                                  // 看舌头（tongue_read.js），没接上就退回按颜色量
  let C=null;                                                  // 看鼓腮（puff_read.js），没接上就只听页面上的按钮
  let RR=null;                                                  // 真人毫米读数（real_read.js），没接上就只用下面按规则求的动作
  let whole=null;                                              // 看整张脸（face_read.js），给舌头、鼓腮、抿嘴作证；没加载好就各看各的
  let E=null;                                                  // 情绪融合（emotion_fuse.js），没接上也能照常用
  const lidGap={};
  function calibrate(sec=1.5){K?.calibrate();C?.calibrate();whole?.calibrate();RR?.calibrate();warm=[];calDone=0;calibrating=true;calSeconds=sec}
  function finish(){
    const col=f=>median(warm.map(f)),n=warm[0].Q.length;N=new Float64Array(n);const a=new Array(warm.length);for(let i=0;i<n;i++){for(let j=0;j<a.length;j++)a[j]=warm[j].Q[i];N[i]=median(a)}
    B0={};for(const k in warm[0].bs)B0[k]=col(r=>r.bs[k]);A0=[0,1,2].map(k=>col(r=>r.angle[k]));
    // 虹膜面积和眼缝面积都已按眼宽的平方归一化。分眼记零点，睁大眼不会稀释虹膜读数。
    const pixels=warm.filter(r=>r.px);
    const eye=[0,1].map(k=>Math.max(.05,median(pixels.map(r=>r.px[4+k]))||.2));
    const iris=eye.map((open,k)=>median(pixels.filter(r=>r.px[4+k]>.7*open).map(r=>r.px[2+k])));
    // 久看屏幕下方时，脸部自动回正不能把下视学成平视，否则抬回正中就会向上飘。
    const vertical=['Left','Right'].map(s=>verticalLook(B0,s));
    const height=[irisHeight(N,362,263,473),irisHeight(N,33,133,468)];
    PX0={eye,iris,vertical,height,chin:col(r=>r.room[1])};
    calibrating=false;warm=[];for(const k in filters)if(k!=='spring')filters[k].clear();last.fill(0);
  }
  // 眼睛睁开多少：上下眼皮的距离比眼宽，和本人平时比。平常说话、抬眼看东西就会有一成多的起伏，所以要明显超过才算瞪眼
  const LID={L:[[386,374],[385,380],[263,362]],R:[[159,145],[158,153],[33,133]]};
  const slit=(A,s)=>{const d=([a,b])=>hyp(A[3*a]-A[3*b],A[3*a+1]-A[3*b+1],A[3*a+2]-A[3*b+2]),[u,v,e]=LID[s].map(d);return (u+v)/2/(e||1)};
  const EYE={L:[44,43,46,47],R:[38,37,40,41]},BROW={L:[[22,23],[26,25]],R:[[21,20],[17,18]]},SIDE={L:['Left',0],R:['Right',1]};
  let Q_=null;
  function actions(D,now_,yaw){
    const b=now_.bs,px=now_.px;
    const rel=(k,cap=.3)=>(b[k]||0)-Math.min(cap,B0[k]||0),still={L:(D[3*42+1]+D[3*45+1])/2,R:(D[3*36+1]+D[3*39+1])/2},y=(ids,s)=>mean(ids.map(n=>D[3*n+1]))-still[s],x=new Float64Array(J),turn=Math.abs(yaw);
    // 嘴：几何为主，识别模型对笑、噘、收圆的读数作参考
    const smile=s=>clip(1.15*rel('mouthSmile'+SIDE[s][0])),pr={};
    for(const s of'LR'){pr[id['嘴角扬'+s]]=[60,smile(s)];const fr=rel('mouthFrown'+SIDE[s][0]),sulk=step(.18,.55,rel('mouthShrugLower',.9))*(1-step(.1,.3,Math.max(smile('L'),smile('R'))))*(1-step(.15,.35,rel('mouthPucker',.12)))*(1-step(.05,.15,rel('jawOpen')));pr[id['嘴角撇'+s]]=[34*Math.max(step(.015,.08,fr),sulk),clip(Math.max(fr/.12,.85*sulk))]}
    const skew=rel('mouthRight')-rel('mouthLeft');pr[id['歪嘴']]=[40*step(.08,.3,Math.abs(skew)),clip(skew/.5,-1.1,1.1)];
    pr[id['大张口']]=[45,clip(rel('jawOpen')/.52,0,1.2)];
    const pucker=rel('mouthPucker',.12),funnel=rel('mouthFunnel',.1);pr[id['噘嘴']]=[160*step(.05,.3,pucker),clip(2.2*pucker,0,1.2)];info.round=clip(1.1*funnel+.5*pucker,0,.75);pr[id['收圆']]=[70*step(.05,.3,funnel),clip(funnel/.45)];
    const sneer=(rel('noseSneerLeft')+rel('noseSneerRight'))/2;pr[id['皱鼻']]=[sneer>.02?14:0,clip(sneer/.35)];
    info.inside=ema('口内',px?step(.14,.28,px[0]):0,.12);
    const m=mouthActions(D,pr);MOUTH.forEach((j,a)=>x[j]=m[a]);
    // 说话的小开口最容易被整体误差吃掉，单独按内唇间距校一遍
    const need=.6*(D[3*66+1]-D[3*62+1])+.2*(D[3*65+1]-D[3*63+1]+D[3*67+1]-D[3*61+1]),have=x.reduce((s,v,j)=>s+v*OPEN[j],0);
    if(need>.6)x[id['大张口']]=clip(x[id['大张口']]+(need*1.06-have)/OPEN[id['大张口']],0,1.25);
    // 眉：两边取更强的那个。识别模型对皱眉、哭眉更敏感，几何对挑眉更准
    const raised={},motion={},supportBySide={},gentle={},quiet={},inner=rel('browInnerUp',.8);
    let eyeMotion=0,maxTravel=0;
    for(const s of'LR'){
      const W=SIDE[s][0],outer=rel('browOuterUp'+W,.8),down=clip((rel('browDown'+W)-.03)/.22,0,1.1),lift=clip((inner-.7*outer-.08)/.20,0,1.1)*(1-clip(down)),rise=clip((outer-.12)/.45);
      const head=y(BROW[s][0],s),tail=y(BROW[s][1],s);
      // 小幅上挑需要同侧分数佐证，明显抬眉可以直接看眉尾。
      raised[s]=step(.8,2.6,-tail)*Math.max(step(.05,.45,rise),step(2.6,5,-tail));
      // 眉心分数是两侧共用的。只用本侧眉点判断它是否也在动，允许 0.25 毫米的测量波动。
      const travel=Math.max(Math.abs(head),Math.abs(tail));
      // 轻抬时 rise 还在死区附近。眉头、眉尾同向上移且同侧分数升高才采信。
      // 对侧即使分数低，只要眉点也在动，就保留双侧的动作。
      gentle[s]=step(.5,1.05,Math.min(-head,-tail))*step(.05,.12,outer);
      quiet[s]=1-step(.25,.7,travel);
      maxTravel=Math.max(maxTravel,travel);
      motion[s]=ema('眉程'+s,travel,.15);
      // 缺少同侧分数佐证时，用最近 0.35 秒的行程峰值限制响应。
      // 这样小幅噪声不会逐帧改变权重，之前的峰值也会在窗口外失效。
      const peakTravel=bridge('眉峰'+s,travel,.35);
      supportBySide[s]=Math.max(gentle[s],step(1.3,3.5,peakTravel-.25));
      let i=1.7*dead(settle('零内'+s,head,1.3),.35),o=1.7*dead(settle('零外'+s,tail,1.3),.35);// 校准那一刻眉毛本来就抬着的话，后来放松下来不算皱眉
      const calm=1-step(.01,.05,rel('browDown'+W));const ease=(v,k)=>v>0?Math.max(0,v-14*calm*Math.max(0,(B0[k]||0)-(b[k]||0))):v;i=ease(i,'browInnerUp');o=ease(o,'browOuterUp'+W);
      i=lerp(i,Math.max(i,6*down),step(0,.18,down));i=lerp(i,Math.min(i,-6*lift),step(0,.18,lift));o=lerp(o,1.7*lift,Math.min(1,1.4*lift)*(1-step(.1,.4,rise)));o=lerp(o,Math.min(o,-6.2*rise),step(0,.18,rise));i=lerp(i,Math.min(i,-5*rise),step(0,.18,rise)*(1-step(.03,.2,down)));
      const G=[[5.8,1.5],[-6,-6.5],[-5.7,1.8]],v=[0,0,0];for(let k=0;k<40;k++)G.forEach((g,a)=>{let ri=i,ro=o;G.forEach((h,c)=>{if(c!==a){ri-=h[0]*v[c];ro-=h[1]*v[c]}});v[a]=clip((g[0]*ri+g[1]*ro-.5)/(g[0]*g[0]+g[1]*g[1]+1.5),0,1.2)});
      const press=step(.35,.8,v[0]);x[id['眉压'+s]]=v[0];x[id['眉挑'+s]]=v[1]*(1-.7*press);x[id['眉内扬'+s]]=v[2]*(1-press);
      // 眼：合眼看读数，半睁和瞪大看眼皮走了几毫米。往下看和笑都会让读数虚高，先扣掉
      const e=EYE[s],gap=1.7*settle('零睑'+s,(D[3*e[2]+1]+D[3*e[3]+1]-D[3*e[0]+1]-D[3*e[1]+1])/2,.8),bl=(b['eyeBlink'+W]||0)-clip((B0['eyeBlink'+W]||0)-.05,0,.25);
      const soften=(1-step(.5,.68,bl))*(.45*Math.max(0,rel('eyeLookDown'+W,.5))+.3*step(.2,.7,smile(s)));
      // 眼眶在画面里剩多大：几乎没了就是合上；一只明显比另一只小就是单眼
      const j=SIDE[s][1],left=px?px[4+j]/PX0.eye[j]:1,other=px?px[5-j]/PX0.eye[1-j]:1,wink=other>.55?step(.38,.62,(other-left)/other-.4*step(8,24,turn)):0;
      x[id['闭眼'+s]]=Math.max(step(.30,.54,bl-soften),1-step(.12,.36,left),wink*step(.12,.3,bl),.9*clip((-gap-1.5)/9,0,.62)*(1-.6*step(.2,.7,smile(s))));
      const ratio=slit(Q_,s)/Math.max(.05,slit(N,s));
      // 任一眼的眼缝、眼白或表情分数有变化，就保留双眼原来的拟合。
      eyeMotion=Math.max(eyeMotion,Math.abs(ratio-1),Math.abs(left-1),
        Math.abs(rel('eyeBlink'+W,1)),Math.abs(rel('eyeWide'+W,1)),Math.abs(rel('eyeSquint'+W,1)));
      // 取最近 0.3 秒眼缝范围的中点来压住微动。大动作最多落后 3%，
      // 保持同一眼缝时，先前睁眼或闭眼的读数会退出窗口。
      const centre=(hold('眼缝小'+s,ratio,.3)+bridge('眼缝大'+s,ratio,.3))/2;
      lidGap[s]=clip(centre,ratio-.03,ratio+.03);
      const grow=ratio-1-.35*Math.max(0,rel('eyeLookUp'+W,.6)),lo=lerp(.16,.05,sense),hi=lerp(.55,.25,sense);
      x[id['瞪眼'+s]]=(.7*clip((grow-lo)/(hi-lo))+.3*clip((rel('eyeWide'+W)-lerp(.14,.04,sense))/lerp(.50,.25,sense)))*(1-step(.2,.5,x[id['闭眼'+s]]));
      x[id['下睑'+s]]=Math.max(.9*step(.05,.24,rel('eyeSquint'+W,.5)),clip(-(1.6*y([e[2],e[3]],s)+.7)/2.7,0,1));
    }
    // 两眉一高一低时，按平滑后的相对行程保留较弱一侧。小幅动作适当放大，
    // 免得被眉毛纹理内的位移抵消。松开时用当帧眉点立即识别静止侧。
    const full=Math.max(3.5,motion.L,motion.R);
    const moving=s=>(1-quiet[s])*Math.min(supportBySide[s],clip((motion[s]-.25)/(full-.25))**.58);
    const single=(s,t)=>Math.max(raised[s]*(1-moving(t)),gentle[s]*quiet[t]);
    info.browSide=(single('L','R')-single('R','L'))*(1-step(8,24,turn));
    info.browOnly=Math.abs(info.browSide)*(1-step(1.5,2.5,maxTravel))*(1-step(.015,.06,eyeMotion));
    // 龇牙大喊时嘴也咧得很开，光看嘴像在笑；两边眉毛都压着、鼻子又皱着，就不是笑
    const snarl=step(.3,.65,Math.min(x[id['眉压L']],x[id['眉压R']]))*step(.2,.45,x[id['大张口']])*step(.3,.6,x[id['皱鼻']]);
    for(const s of'LR'){x[id['嘴角扬'+s]]*=1-.9*snarl;x[id['嘴角撇'+s]]=Math.max(x[id['嘴角撇'+s]],.45*snarl)}
    // 左右差先过死区：转头越多，单眼看出来的左右差越不可信
    const doubt=1+step(8,24,turn)*2;
    for(const [k,n] of [['眉压',.18],['眉挑',.18],['眉内扬',.2],['瞪眼',.2],['下睑',.25],['嘴角扬',.10],['嘴角撇',.12],['闭眼',.24]]){const a=id[k+'L'],c=id[k+'R'],m=(x[a]+x[c])/2,d=x[a]-x[c],e=k[0]==='嘴'?0:d*step(n*doubt,2*n*doubt,Math.abs(d));x[a]=Math.max(0,m+e/2);x[c]=Math.max(0,m-e/2)}
    // 嘴角：两边一共动多少照上面解的，左右差听 lopsided。在笑就记在「扬」上，在撇就记在「撇」上
    {const s=info.side||0,A=id['嘴角扬L'],B=id['嘴角扬R'],C=id['嘴角撇L'],E_=id['嘴角撇R'],u=step(-.12,.12,x[A]-x[C]);x[A]=clip(x[A]-s*u/2,0,1.25);x[B]=clip(x[B]+s*u/2,0,1.25);x[C]=clip(x[C]+s*(1-u)/2,0,1.25);x[E_]=clip(x[E_]-s*(1-u)/2,0,1.25)}
    for(let j=0;j<names.length;j++){const k=names[j];x[j]=k.startsWith('闭眼')?euro(k,x[j],9,14):euro(k,x[j],k[0]==='眉'?1.1:k[0]==='下'||k[0]==='瞪'?1.4:2.4,k[0]==='眉'?1.0:k[0]==='下'||k[0]==='瞪'?1.6:3.2)}
    // 舌：478 个点里没有舌头，由 tongue_read.js 直接看嘴
    const tr=info.tongue,left=!tr&&px&&px[0]?room(now_)[0]/PX0.chin:9,run=tr?tr.out:px?at1(px[0],[.29,.38,.48],[0,.66,.90])*(1-step(.74,.88,left)):0,long=ema('long',tr?run:hold('long',run,.13),tr?.03:.05);
    info.stick=0;if(long>.05){
      // 识别模型会把舌头当成下嘴唇，嘴唇的圆、噘多半是假的，先收掉
      for(const k of['收圆','噘嘴'])x[id[k]]*=1-.7*step(.15,.5,long);
      x[id['大张口']]=Math.max(Math.min(x[id['大张口']],1-.35*step(.2,.6,long)),.6*clip(1.15*long));stick(x,long);
      x[id['舌偏']]=ema('side',(tr?tr.side:clip((px?px[1]:0)/.12,-1,1))*step(.2,.5,long),.08);
    }
    // 腮鼓：puff_read.js 从脸颊和下颌的点里看，页面上的按钮也能直接给。鼓着气嘴一定是闭着的
    for(const s of'LR')x[id['腮鼓'+s]]=Math.max(ema('腮'+s,hand[s],.05),info.puff?info.puff[s]:0);
    const air=clip(Math.max(x[id['腮鼓L']],x[id['腮鼓R']])*1.4);
    for(const j of [...MOUTH,id['吐舌']])x[j]*=1-air;
    // 该闭严的嘴闭严；笑开时不露一大截牙龈
    lipsMeet(x,x[id['吐舌']]>.05?0:Math.max(air,1-clip((need-.5)/.7)));return x;
  }
  function lipsMeet(x,shut){
    const want=[2.9,3.7,2.9],pair=[[61,67],[62,66],[63,65]];
    for(let it=0;it<2&&shut>0;it++){const q=points(x),over=pair.map(([a,c],i)=>shut*Math.max(0,q[3*c+1]-q[3*a+1]-want[i]));for(let k=0;k<3;k++)x[SEAL+k]-=over.reduce((s,v,i)=>s+v*M.seal[k][i],0)}
    let up=0;for(let j=0;j<J;j++)up-=x[j]*P[j*210+3*62+1];x[GUM]=.75*Math.max(0,up+M.up0-5.2)-.75*Math.max(0,M.up0-5.2);
  }
  // 用真人毫米读数把动作校准一遍。鼓着气的嘴是闭着的，嘴的动作照样收掉；舌头伸多长按新的嘴唇重新算
  const SIDE_HELP=[.2,2,1];
  const SKIN=names.map((k,j)=>j).filter(j=>!/^(闭眼|腮鼓|吐舌|舌偏)/.test(names[j]));
  const lidWay=s=>clip(18.7*slit(N,s)+1.58,3.5,8.5),lidHeld={};   // 这个人从平静到全闭，上眼皮一共走多少毫米：平静时眼睛越细，走得越少（10 个人量出来的）
  function refine(w0,real){
    // 两边嘴角：新读数为主；原来那套左右差（lopsided）看出同一个方向时，帮它把幅度补足
    const mm=real.mm.slice(),cr=RR.names.indexOf('嘴角高 右'),cl=RR.names.indexOf('嘴角高 左'),d0=mm[cr]-mm[cl],v=3*(info.side||0);if(v*d0>=0||Math.abs(d0)<SIDE_HELP[0]){const m=(mm[cr]+mm[cl])/2,d=Math.sign(v||d0)*Math.max(Math.abs(d0),Math.min(Math.abs(v),SIDE_HELP[1]*Math.abs(d0)+SIDE_HELP[2]));mm[cr]=m+d/2;mm[cl]=m-d/2}
    // 毫米估计会把抬眉分给两边。只扣掉静止侧的上抬，保留下压和原始情绪读数。
    if(info.browSide){
      const quiet=info.browSide>0?'右':'左';
      for(const part of ['眉头 ','眉尾 ']){
        const j=RR.names.indexOf(part+quiet);
        if(mm[j]>0)mm[j]*=1-Math.abs(info.browSide);
      }
      // 单侧轻抬眉会被回归成双眼微张。只在两眼都静止时，衰减拟合用的小偏移。
      if(info.browOnly)for(const part of ['睁眼 左','睁眼 右','下睑 左','下睑 右']){
        const j=RR.names.indexOf(part);
        mm[j]*=1-info.browOnly*(1-step(.18,.35,Math.abs(mm[j])));
      }
    }
    // 快速眨眼先用闭眼读数，持续闭眼后再按各自眼睑行程区分半眯和全闭。
    w0=w0.slice();
    const shut=['L','R'].map(k=>{
      const b=clip(w0[id['闭眼'+k]]);
      const m=real.mm[RR.names.indexOf('睁眼 '+(k==='L'?'左':'右'))],c=clip(1.12*Math.max(0,-m)/lidWay(k));
      // 本眼的闭眼读数和眼缝都确认闭合时，另一眼眨动也不能把它拉回半眯。
      const closed=step(.45,.75,b)*(1-step(.2,.4,lidGap[k]));
      return {blink:b,measured:lerp(c,1,step(.6,.85,c)*step(.6,.9,b)),closed};
    });
    const [left,right]=shut;
    if(Math.abs(left.blink-right.blink)<.3&&Math.abs(left.measured-right.measured)<.25)
      left.measured=right.measured=(left.measured+right.measured)/2;
    info.heldLid=left.closed>0||right.closed>0;
    const blended=['L','R'].map((k,i)=>{
      const {blink,measured,closed}=shut[i];
      const h=lidHeld[k]=Math.max(blink,measured)>.25?Math.min(1,(lidHeld[k]||0)+dt):0;
      // 单眼闭合时也保留另一眼的睁眼读数，避免毫米估计把两眼都画成半眯。
      const open=shut[1-i].closed*step(.55,.8,lidGap[k]);
      const go=real.ok*step(.2,.42,h)*(1-Math.max(closed,open));
      w0[id['闭眼'+k]]=lerp(w0[id['闭眼'+k]],measured,go);
      return lerp(blink,measured,go);
    });
    const x=RR.fit(w0,mm,real.ok,id),air=clip(Math.max(w0[id['腮鼓L']],w0[id['腮鼓R']])*1.4);
    ['L','R'].forEach((k,i)=>x[id['瞪眼'+k]]*=1-step(.06,.25,blended[i]));   // 闭着的时候不许「瞪眼」来抵消
    for(const j of SKIN){const k=names[j].replace('微',''),eye=k[0]==='下'||k[0]==='瞪';x[j]=euro('真'+names[j],x[j],k[0]==='眉'?1.3:eye?1.6:2.6,k[0]==='眉'?1.2:eye?1.8:3.4);if(!'眉瞪下皱鼻'.includes(k[0]))x[j]*=1-air}
    for(let k=0;k<3;k++)x[SEAL+k]=0;x[GUM]=0;const gap=real.mm[RR.names.indexOf('张嘴')];lipsMeet(x,info.stick>.05?0:Math.max(air,1-clip((gap-.5)/.7)));if(info.stick>.05)stick(x,info.stick);return x;
  }

  // ── 二、量三维脸，折成绑定参数的目标值
  function read(w,yaw){
    const p=points(w),X=n=>p[3*n]-P0[3*n],Y=n=>p[3*n+1]-P0[3*n+1],y=ids=>mean(ids.map(Y)),q={};
    const brow=(ids)=>y(ids)-['L','R'].reduce((s,k)=>s+w[id['闭眼'+k]]*mean(ids.map(n=>P[id['闭眼'+k]*210+3*n+1])),0);
    [['browIn',6],['browOut',6]].forEach(([k,full],j)=>{const l=brow(BROW.L[j]),r=brow(BROW.R[j]),g=peak(k,Math.max(Math.abs(l),Math.abs(r)),lerp(.9,.55,sense)*full,full),quiet=v=>v*step(0,lerp(.42,.03,sense),Math.abs(v));q[k+'L']=quiet(soft(l/g));q[k+'R']=quiet(soft(r/g))});
    const lid=[];for(const s of'LR'){
      const e=EYE[s];['upA','upB','lowA','lowB'].forEach((k,i)=>q[k.slice(0,-1)+s+k.at(-1)]=Y(e[i]));
      const gap=a=>(a[3*e[2]+1]+a[3*e[3]+1]-a[3*e[0]+1]-a[3*e[1]+1])/2,ref=Math.max(5,gap(P0));q['shut'+s]=clip(1-gap(p)/ref);q['wide'+s]=bridge('wide'+s,clip((gap(p)-ref)/4,0,1.2),.3);lid.push(step(.10,.86,q['shut'+s]));
    }
    const m=(lid[0]+lid[1])/2;let d=(lid[0]-lid[1])/2;d*=step(.16,.34,Math.abs(d));q.lidL=clip(m+d);q.lidR=clip(m-d);
    const mo=oral(w);q.tongue=step(.16,.5,mo.out);q.tongueLen=clip(mo.out,0,1.15);
    const l0=[p[198],p[199],p[200]],cut=O.cuts.map(s=>[0,1,2].map(k=>at1(s,SS,mo.line.map(v=>v[k]))*(k<2?-1:1)-l0[k]));q.tongueLine=cut;q.tongueX=clip(cut[6][0]/14,-1.2,1.2);
    let mx=0;for(let n=48;n<60;n++)mx+=X(n)/12;q.mouthX=dead(mx-X(30),1.2);q.nose=clip(-y([31,32,34,35])/2.4);q.gaze=gaze;q.oral=mo.pack;q.p=p;q.X=X;q.Y=Y;return q;
  }
  function mouth(w,yaw){
    const a=lips(w),au=units(w),[pull,pucker,funnel,drop]=au,gap=a.gap,shut=clip(L0.gap,-1,.9),full=clip(peak('gap',gap,11,20),10,22),sag0=clip(bend0,-3.2,.5);
    let o=clip((gap-shut-.45)/(full-shut-.45),0,1.15)**.78;const slow=ema('o1',o,.22),talk=1-step(.45,.8,ema('o2',o,.45));o=clip(o+.3*talk*(o-slow)*step(.02,.2,o));
    const speed=ema('v',Math.abs(gap-(info.gap??gap))/dt,.18);info.gap=gap;const idle=(1-step(2.5,7,speed))*(1-step(4,7,gap));o=o*(1-idle)+Math.min(o,.16+.55*o)*idle;if(gap-shut<.45)o=0;
    const bend=(a.top+a.low)/2-a.corner,wide=a.width-R0.width,lift=R0.corner-a.corner,closed=(bend-sag0)*1.9+.34*(wide-.6*wide0),down=Math.max(0,-(lift+1.2+.06*Math.max(gap,0))),fear=clip(down/3.5);
    let open=15*Math.max(0,pull-.05)+.42*wide*(1-fear)+.35*lift-2.2*down-5*Math.max(0,drop-.08);const mix=step(.04,.3,o),relY=(a.corner-a.top)/Math.max(gap,4),glum=step(.60,.92,relY)*(1-step(.08,.2,pull));
    open=Math.min(open,10*(1-glum)-1.8*glum);let sag=(1-mix)*closed+mix*open;sag=sag>0?9.6*th(sag/8.2):-5.8*th(-sag/6.2);
    let W=43+(wide>0?15.5*th(wide*1.2/13):-17*th(-wide*1.55/15));const front=a.depth-L0.depth,r=step(.42,1.1,(info.round||0)+.12*Math.max(0,-wide)+1.7*funnel+.10*Math.max(0,front)-.10*Math.max(0,wide)-2.2*pull);W-=r*(W-24)*.72;
    // 咬牙笑要停得住才算：最近 0.6 秒里嘴唇来回开合的路程减去净变化，大了就是在说话，不闪出一整排牙
    const tr=info.trail||(info.trail=[]);tr.push([dt,gap]);let len=tr.reduce((s,v)=>s+v[0],0);while(tr.length>2&&len-tr[0][0]>.6)len-=tr.shift()[0];
    const talking=ema('talk',step(1.2,3,tr.reduce((s,v,i)=>i?s+Math.max(0,Math.abs(v[1]-tr[i-1][1])-.6*v[0]):0,0)-Math.abs(gap-tr[0][1])),.1);
    let c=(1-(info.inside||0))*(1-step(1,3.2,a.bite))*step(2.2,4.2,gap)*step(2.2,5.2,sag)*(1-r)*(1-talking);info.bared=c>.25?(info.bared||0)+dt:0;c*=step(.05,.14,info.bared);          // 一晃而过的也不算
    let h=27.5*o,t=Math.min(clip(a.teeth,0,9)*1.05*step(.02,.2,o),.36*h+.3),p=(1-step(.01,.07,o))*step(.05,.12,pucker)*step(.5,4,-wide+.8)*(1-step(.5,3,sag));
    const push=[0,1].map(k=>M.puff.a[k]+w.reduce((s,v,j)=>s+v*M.puff.d[j][k],0)+2.5*au[4+k]),both=(push[0]+push[1])/2,side=dead(push[0]-push[1],2),blown=step(.05,.3,Math.max(w[id['腮鼓L']],w[id['腮鼓R']])),f=[1,-1].map(s=>blown*step(2.7,4.4,both+s*side*.75)*(1-step(.1,.3,o))),puffed=Math.max(...f);
    p=Math.max(p,puffed)*(1-step(.05,.2,o));sag*=1-.8*puffed;W-=(W-24)*p*.55;W+=(24-W)*puffed*.92;h*=1-puffed;
    const e=points(w),tilt=e[3*54+1]-e[3*48+1]-(P0[3*54+1]-P0[3*48+1]),k=clip(2.1*dead(tilt,.7),-7.5,7.5)*(1-.55*mix)*(1-p);
    to('w',W,6.2,.68);if(E&&sag>0)sag*=E.read(0).grin;to('sag',sag,5.2,.72);to('h',h,9.5,.82);to('r',r,6.5,.85);to('k',k,4,.9);to('t',t,8,.95);to('c',c,7,1);to('g',step(.03,.2,o)*(1-.25*r),7,1);to('p',p,5,.8);to('fl',f[0],3.3,.38);to('fr',f[1],3.1,.38);
    pick(w,fleshD,5).forEach((v,i)=>to('肉'+i,v,4.2,.42));info.jaw=clip(a.bite-R0.bite,0,14)/12;
  }
  function rig(q){
    for(const [s,sg] of [['L',1],['R',-1]]){
      const f=v=>v>0?11.5*v:13*v,i=f(q['browIn'+s]),o=f(q['browOut'+s]),shut=q['lid'+s];
      to('browY'+s,1.05*(.55*i+.45*o),4.6,.78);to('browSlope'+s,sg*clip((i-o)/36,-.42,.42),4.6,.78);to('browX'+s,sg*5.5*clip(q['browIn'+s]),4.6,.78);to('arch'+s,-2.6*clip(-o/13));
      to('shut'+s,Math.max(step(.45,.95,shut)*shut,step(.66,.86,shut)),10,.9);const half=.62*step(.10,.66,shut)*(1-step(.66,.92,shut));
      const press=clip(i,0,12)*.95,droop=clip(-(i-o),0,20)*.42,wide=9.5*clip(q['wide'+s]),tilt=1.5*(q['up'+s+'B']-q['up'+s+'A'])*(1-.7*shut),inner=press-wide+20*half,outer=droop-wide+.25*press+20*half,[A,B]=s==='L'?[outer,inner]:[inner,outer];
      to('lidUpA'+s,clip(A-tilt/2,-10,22));to('lidUpB'+s,clip(B+tilt/2,-10,22));for(const k of'AB')to('lidLow'+k+s,clip(2.6*q['low'+s+k],-9,5));
      const g=q.gaze[s==='L'?0:1],ex=th(g[0]/24);to('ex'+s,(ex*sg>0?13.5:17)*ex,7,.8);to('ey'+s,g[1]>0?-33*th(g[1]/26):-17*th(g[1]/22),7,.8);to('is'+s,1-.08*step(.7,1.2,(q.wideL+q.wideR)/2)-.38*step(.15,.8,val('blue')),6,.6);
    }
    to('brow',step(.3,.75,ema('brow',Math.max(...['browInL','browInR','browOutL','browOutR'].map(k=>Math.abs(q[k]))),.07)),9,1);
    to('tg',q.tongueLen*q.tongue,5.5,.5);to('tx',q.tongueX,3.4,.32);to('mx',clip(1.15*q.mouthX,-9,9));
    q.tongueLine.forEach((v,j)=>v.forEach((x,k)=>to(`舌${j}${k}`,x,6.5-3.2*j/6,.8-.5*j/6)));
  }
  // 一种情绪至少要有两处一起动：光睁大眼、光皱眉、光提眉心都不算。raw 是没有推过的动作
  function support(raw){
    const v=n=>raw[id[n]]??(raw[id[n+'L']]+raw[id[n+'R']])/2,min=Math.min,max=Math.max;
    const brow=max(v('眉挑'),.9*v('眉内扬')),mouth=v('大张口')+.4*v('收圆')+.5*v('扯嘴'),wide=v('瞪眼'),down=step(.2,.5,v('眉压')),mid=step(.15,.4,v('眉内扬')),frown=v('嘴角撇'),nose=v('皱鼻'),squeeze=max(v('下睑'),1.1*v('闭眼')),press=info.press||0,wince=raw.brow?max(v('下睑'),1.1*v('闭眼')*max(step(.08,.28,v('下睑')),step(.18,.34,v('扯嘴'))*step(.2,.4,mouth))):squeeze,still=1-step(.15,.45,E?E.talk:0),fierce=raw.brow?still*step(.8,1.1,v('眉压')):1;
    return {
      // 吓到：眉毛抬起来又张着嘴；只有眼睛和眉毛的话，两样都要很明显，因为睁大眼时眉毛本来就会跟着抬；眉毛被头发挡住时，瞪得很大又张着嘴也算
      blue:max(min(step(.2,.45,brow),step(.16,.42,mouth)),min(step(.45,.8,brow),step(.35,.7,wide)),min(step(.3,.6,wide),step(.3,.55,mouth))),
      // 生气：眉压着，同时嘴角、鼻子、下眼皮、嘴里至少有一处跟着使劲
      vein:max(min(down,max(step(lerp(.14,.04,fierce),lerp(.3,.14,fierce),frown),step(.25,.5,nose),step(.58,.9,squeeze),step(.25,.5,mouth),step(.08,.22,press))),min(step(.3,.6,nose),max(step(.2,.45,frown),step(.3,.55,mouth)))),
      // 难过：眉心、嘴角、眯紧的眼睛，三样里有两样；闭着眼嘟嘴是要亲亲，不是难过
      tear:(1-step(.5,.95,v('噘嘴'))*(1-step(.2,.45,frown))*(1-step(.2,.4,v('大张口')+.4*v('收圆'))))*max(min(mid,step(.13,.32,frown)),min(step(.13,.32,frown),step(.3,.6,wince)),min(mid,step(.4,.7,wince)),min(step(.25,.5,v('扯嘴')),step(.4,.7,wince)))};
  }
  const KIND={anger:'vein',sad:'tear',shock:'blue',fear:'blue'};
  // 脸色和漫画符号：几个读数一起变强，并且持续一小会儿才出来
  const W_=()=>w;
  function moods(q){
    const c=clip,w=q.judge||W_(),m=k=>(q[k+'L']+q[k+'R'])/2,sag=val('sag'),B=w.brow,down=B?(w[id['眉压L']]+w[id['眉压R']])/2:c(m('browIn')),upin=ema('upin',B?c(B[0]):c(-m('browIn')),.14),rise=c(B?B[1]:-m('browOut')),wide=m('wide'),shut=hold('shut',Math.min(q.shutL,q.shutR),.32),low=s=>c(-(q['low'+s+'A']+q['low'+s+'B'])/2/2.2);
    const frown=c(-sag/3.6),smile=c(sag/6)*step(B?.2:.12,B?.5:.4,(w[id['嘴角扬L']]+w[id['嘴角扬R']])/2),opened=c(val('h')/20),tight=c(-(q.lowLA+q.lowLB+q.lowRA+q.lowRB)/4/2.2),sadbrow=B?ema('sadbrow',c((w[id['眉内扬L']]+w[id['眉内扬R']])/2),.14):c(upin-.9*rise),gx=mean(q.gaze.map(g=>g[0])),gy=mean(q.gaze.map(g=>g[1]));
    const anger=c(1.25*down*(.65+.25*frown+.25*opened+.2*c(q.nose))*(1-smile))*(1-.45*step(.15,.55,shut))*(1-.55*step(.45,.8,Math.abs(gx)/26));
    // 哭：眉心提着、眼睛眯着、嘴往下撇。眉心看不清时，闭着眼使劲往下撇嘴、又没有皱眉，也算
    const sobbing=step(.42,.65,shut)*step(.25,.5,w[id['扯嘴']])*step(.35,.7,Math.max(opened,frown))*(1-step(.2,.45,(w[id['嘴角扬L']]+w[id['嘴角扬R']])/2)),calmEye=1-step(.05,.25,wide);
    // 没有情绪模型帮着看时，眉心提得不够就看不出在哭。放声大哭另有四样一起动：闭着眼、嘴张得很大、嘴角往下撇、下眼皮往上挤。只闭眼、只张嘴，下眼皮都不会动
    const wail=B&&info.unseen>1?step(.3,.5,shut)*step(.55,.85,opened)*step(.1,.28,(w[id['嘴角撇L']]+w[id['嘴角撇R']])/2)*step(0,.15,(w[id['下睑L']]+w[id['下睑R']])/2)*(1-smile):0;
    const sad=Math.max(hold('wail',wail,.3),hold('sadB',Math.max(sobbing,c(1.9*sadbrow*(.35+.65*Math.max(frown,opened))*(1-smile)*.8*step(.2,.6,frown)*step(.02,.10,tight)*calmEye)),.4),hold('sadC',step(.45,.80,tight)*step(.20,.50,frown)*(1-step(.12,.35,down))*calmEye*(1-step(.2,.5,q.nose))*(1-smile)*(1-step(.05,.3,opened)),.6),hold('sad',Math.max(c(1.9*sadbrow*(.35+.65*Math.max(frown,opened))*(1-smile)*Math.max(step(.18,.5,shut),step(.45,.85,tight))),step(.72,1.1,-sag/3.6)*step(.35,.58,shut)*step(.04,.18,upin)*(1-step(.15,.45,down))),.16)),shock=c(1.2*Math.max(c(wide*1.3)*(.4+.6*Math.max(rise,.8*upin))*(.45+.55*opened),.9*step(.35,.8,Math.max(rise,.9*upin))*step(.3,.7,opened)*(1-.8*(E?E.talk:0))*(1-smile)))*(1-q.tongue);
    // 转晕要看眼珠是不是真的在绕圈，来回看两边不算。用没有平滑过的眼神，转得快也跟得上
    const [ux,uy]=info.raw||[0,0],old=info.g||[ux,uy],speed=ema('spin',Math.min(500,hyp(ux-old[0],uy-old[1])/dt),.28),turn=Math.atan2(uy,ux),far=hyp(ux,uy)>5,da=far&&info.turn!=null?Math.atan2(Math.sin(turn-info.turn),Math.cos(turn-info.turn)):0;
    info.g=[ux,uy];info.turn=far?turn:null;const round=Math.abs(ema('round',clip(da/dt,-25,25),.45));
    const strain=Math.max(B?step(.25,.6,down):step(.35,.85,down),B?step(.3,.6,w[id['皱鼻']])*step(.05,.25,down):step(.45,.9,c(q.nose))*step(.1,.4,down))*(1-step(.4,.8,smile)),both=1-step(.12,.35,hold('apart',Math.abs(q.lidL-q.lidR),.3)),push=Math.min(low('L'),low('R')),fx={};
    for(const s of'LR'){const k=step(.60,.92,hold('lid'+s,q['lid'+s],.24));fx['gt'+s]=hold('gt'+s,k*step(B?.2:.45,B?.5:.9,both*push+(1-both)*low(s))*strain,.12);fx['joy'+s]=k*step(.22,.7,smile)*(1-strain)}
    fx.beam=hold('beam',step(.15,.62,smile)*(1-strain)*(1-step(.3,.6,anger)),.18);
    // 符号亮起来以后不容易灭：读数在边上晃时不跟着闪，做出相反的表情才马上收
    const cling=(k,v,on,full,off)=>{const p=info[k]||0,g=step(on-.22*p,full-.22*p,v);return info[k]=Math.max(g,p-dt/.9)*(1-off)};
    const steadyAnger=hold('anger',anger*(1-sobbing),.25),vein=cling('怒',steadyAnger,.35,.50,Math.max(step(.35,.7,smile),step(.5,1,wide)));
    Object.assign(fx,{red:Math.max(steadyAnger*step(.25,.5,steadyAnger),.6*vein),vein,steam:cling('汽',steadyAnger*step(.3,.6,opened),.55,.85,step(.3,.6,smile)),blue:hold('blue',step(.45,.95,shock),.4),tear:cling('泪',sad,.34,.66,Math.max(step(.3,.6,smile),step(.5,1,wide))),spiral:step(120,260,speed)*step(3,6.5,round),
      sweat:hold('sweat',step(.42,.75,c(Math.abs(gx)/24)*step(.3,.8,frown)*(1-step(.04,.2,opened)))*(1-.6*anger)*(1-smile),.4),flush:hold('flush',c(sadbrow*.35+.8*smile*c(-gy/16)),.2)});
    // 面部规则和情绪判断合起来：情绪那边认出来了就亮；面部规则自己想亮，要情绪那边不反对
    if(E){const e=E.read(0),up=.16*(.5-sense)-.14*c(e.why.taught),on=v=>step(.46+up,.76+up,v),sure=v=>step(.58+up,.9+Math.min(up,.05),v),A=on(e.anger),S=on(e.sad),B=Math.max(on(e.shock),on(e.fear)),J=1-on(e.joy),G=1-Math.max(on(e.smug),on(e.shy)),D=1-.8*on(e.disgust),y=e.agree,mad=y.anger*(1-S)*(1-B)*J*G*D;
      fx.vein=Math.max(fx.vein*mad,A);fx.red=Math.max(fx.red*mad,.8*A);fx.steam=Math.max(fx.steam*mad,on(e.rage));
      fx.tear=Math.max(fx.tear*y.sad*(1-A)*(1-B)*J*G,on(e.sob),.66*sure(e.sad));fx.blue=Math.max(fx.blue*y.shock*(1-A)*(1-S)*J*G,sure(e.shock),.8*sure(e.fear))*(1-c(fx.spiral))*(1-c(q.tongue));fx.tear*=1-step(13,22,gy);fx.flush=Math.max(fx.flush,.8*on(e.shy))}
    // 平常说话、看屏幕，脸上总有小起伏。符号要够明显、还得持续一会儿才出来；出来以后在边上晃也不闪
    const ok=info.ok||{};for(const k of ['blue','vein','tear'])fx[k]*=Math.max(ok[k]||0,step(.8,1,sense),E?c(1.4*E.read(0).why.taught):0,E&&E.heard?E.heard(k):0);fx.steam*=fx.vein>.2?1:step(.8,1,sense);
    const chat=E?E.talk:0,sure=E?c(E.read(0).why.taught):0,aside=step(12,26,info.away||0);
    for(const k in WAIT){const [sec,pass]=WAIT[k],v=c(fx[k]),bar=clip(lerp(pass+.2,pass-.2,sense)+(1-sense)*(.16*chat+.2*aside),.2,.85),need=sec*lerp(1.8,.2,sense)*(1+.9*chat+.9*aside)*(1-.45*sure);let a=info['攒'+k]||0;
      if(info['亮'+k]){a=clip(a+(v>.6*bar?dt/.2:-dt/.3));if(a<=0)info['亮'+k]=0}else{a=clip(a+(v>bar?dt/need:-dt/(.5*need)));if(a>=1)info['亮'+k]=1}
      info['攒'+k]=a;fx[k]=info['亮'+k]?v:0}
    fx.red*=info['亮vein']?1:lerp(.2,.7,sense);
    for(const k in fx)to(k,c(fx[k]),3.2,.75);
  }
  // 去掉头部转动后，量虹膜中心相对两眼角的上移量，单位为本眼宽度。
  function irisHeight(q,a,b,i){
    return (q[3*i+1]-(q[3*a+1]+q[3*b+1])/2)/Math.max(1,Math.abs(q[3*a]-q[3*b]));
  }
  function verticalLook(b,s){return (b['eyeLookUp'+s]||0)-(b['eyeLookDown'+s]||0)}
  // 低帧率时至少对照上一帧，刚校准完或跟踪中断后的第一帧也不能单独触发。
  function confirmedLook(key,value,seconds){
    const lowest=hold(key,value,Math.max(seconds,dt+.001));
    return filters.win.get(key).length>1?lowest:0;
  }
  function look(b,px,covered){
    const v=k=>(b[k]||0)-(B0[k]||0);
    let roll=0;
    if(covered||Math.max(b.eyeBlinkLeft,b.eyeBlinkRight)<.55){
      const l=v('eyeLookInLeft')-v('eyeLookOutLeft'),r=v('eyeLookOutRight')-v('eyeLookInRight');
      const m=covered?0:dead(34*(l+r)/2,2),c=covered?0:34*dead((l-r)/2,.22);
      const left=verticalLook(b,'Left')-PX0.vertical[0],right=verticalLook(b,'Right')-PX0.vertical[1];
      let u=covered?0:dead(17*(left+right),2.5);
      if(u>0){
        // 单侧分数跳高、正视时的暗部丢失都不能把双眼往上拉。
        const up=Math.min(left,right),rise=Math.min(irisHeight(Q_,362,263,473)-PX0.height[0],irisHeight(Q_,33,133,468)-PX0.height[1]);
        const lift=Number.isFinite(rise)?step(0,.04,rise):0;
        u=Math.max(0,34*up-2.5)*lift;
        // 翻白眼还需要两眼都睁着、虹膜同时明显减少，并且确实在上看。
        if(px&&up>.18&&lift>0){
          roll=step(.18,.38,up)*lift;
          for(let i=0;i<2;i++){
            const visible=PX0.iris[i]>0?px[2+i]/PX0.iris[i]:1;
            roll*=step(.75,.95,px[4+i]/PX0.eye[i])*(1-step(.42,.66,visible));
          }
        }
      }
      // 手刚抬到眼前时，面捕可能比手捕先到一帧。
      u=Math.min(0,u)+confirmedLook('上看',Math.max(0,u),.05);
      info.raw=[m,u];const g=[euro('gx',m,1.6,.05),euro('gc',c,1.2,.03),euro('gy',u,1.6,.04)];gaze=[[g[0]+g[1],g[2]],[g[0]-g[1],g[2]]];
    }else confirmedLook('上看',0,.05);
    roll=ema('roll',confirmedLook('roll',roll,.16),.06);
    return gaze.map(([x,y])=>[x*(1-.8*roll),y*(1-roll)+36*roll]);
  }

  // 收到一帧识别结果。r 为 null 表示这一帧没有脸
  function observe(r,t,more={}){
    dt=t-now;if(!(dt>0&&dt<.2))dt=clip(dt||.033,.008,.2);now=t;
    if(!r)E?.observe({face:null,audio:more.sound,t});
    if(!r){if(t-seen>.6&&N){w.fill(0);last.fill(0);const g=gaze;gaze=[[0,0],[0,0]];const q=read(w,0);mouth(w,0);rig(q);moods(q);chin();pose([0,0,0]);show(q);gaze=g}return state()}
    seen=t;
    if(r.covered&&(calibrating||!N))return state();
    const {Q,angle}=canonical(r);
    if(calibrating||!N){E?.observe({face:{act:null,bs:r.bs,mat:r.mat},emo:more.emo,audio:more.sound,t});if(!calibrating)calibrate(calSeconds);const b=r.bs,e={Q,bs:b,angle,px:r.px,room:room(r),t};if(K&&r.mouth)K.read(r.mouth,dt,{warming:true});e.calm=Math.max(b.eyeBlinkLeft,b.eyeBlinkRight)<.45&&b.jawOpen<.12&&b.mouthSmileLeft+b.mouthSmileRight<.7&&b.mouthPucker<.6;if(e.calm)e.calm=!warm.length||hyp(...angle.map((v,k)=>v-warm.at(-1).angle[k]))<4;
      whole?.feed(more.emb,e.calm,t);RR?.feed(more.emb,e.calm,t,more.embAt,more.glr);warm.push(e);const calm=warm.filter(v=>v.calm),long=t-warm[0].t;calDone=Math.min(1,calm.length*dt/calSeconds);if(warm.length<12||(calDone<1&&long<calSeconds+3))return state();if(calm.length>=10)warm=calm;whole?.finish();RR?.finish();finish()}
    Q_=Q;const D=displace(Q,N),a=angle.map((v,k)=>v-A0[k]);whole?.feed(more.emb,(info.top_??1)<.35,t);RR?.feed(more.emb,(info.top_??1)<.35,t,more.embAt,more.glr);info.real=RR?RR.read(walk(Q,N),n=>(r.bs[n]||0)-(B0[n]||0),Math.max(Math.abs(a[0]),1.2*Math.abs(a[1])),dt,t):null;const face_=info.face=whole?.read(t)||null,lipGap=(A,i,j)=>hyp(A[3*i]-A[3*j],A[3*i+1]-A[3*j+1]);
    // 嘴缝现在多宽、嘴唇从上到下比平时高多少（毫米）：舌头伸出来嘴一定是撑开的，抿嘴、鼓腮不会
    info.tongue=K&&r.mouth?K.read(r.mouth,dt,{sense,turn:Math.abs(angle[0]),gap:lipGap(Q,13,14),tall:lipGap(Q,0,17)-lipGap(N,0,17),face:face_,tip:RR?.tip&&t-RR.tip.at<.7?RR.tip:null}):null;info.puff=C?C.read(walk(Q,N),n=>(r.bs[n]||0)-(B0[n]||0),[-a[0],a[1],a[2]],-angle[0],dt,{sense,tongue:info.tongue?.out||0,face:face_,air:info.real&&info.real.slow&&info.real.ok>.5?[...info.real.air,info.real.mm[RR.names.indexOf('腮鼓 右')],info.real.mm[RR.names.indexOf('腮鼓 左')],info.real.full]:null}):null;if(info.puff&&info.real&&RR.puffed&&!C.taught){const g=lerp(1,RR.puffed(Math.max(info.puff.R,info.puff.L),dt),info.real.ok);info.puff={...info.puff,R:info.puff.R*g,L:info.puff.L*g}}{
      // 脸正对镜头才算；舌头伸出来时识别模型会把舌头当成下嘴唇、嘴角点跟着跑偏，也不算；笑得越开，要差得越多才算歪；要朝同一边持续 0.2 秒，再慢慢跟过去。一两帧的抖动不会闪出歪嘴
      const [mm,lift]=lopsided(Q,N,r.bs,a),face=clip((14-hyp(angle[0],.8*a[1]))/7)*(1-step(.04,.2,info.tongue?.out||0)),v=mm*face,bar=UNEVEN.on+UNEVEN.more*Math.max(0,Math.abs(lift)-3);
      info.mm=mm;const e=1.05*th(2.2*v*step(bar,1.5*bar,Math.abs(v))/3/1.05);info.side=ema('歪',Math.max(0,hold('歪+',e,.2))-Math.max(0,hold('歪-',-e,.2)),.13)}
    let q0=actions(D,r,Math.max(Math.abs(a[0]),Math.abs(angle[0])));const sharp=info.real&&RR.fit&&info.real.ok>0,rough=q0;if(sharp)q0=refine(q0,info.real);w=q0;const judged=x=>{if(!sharp||!RR.judge)return x;const y=RR.judge(x,id,info.real.mm),k=info.real.ok,o=x.map((v,i)=>lerp(v,y[i],k));o.brow=k>.5?y.brow:null;return o},J0=judged(q0);   // 先换成按真人毫米校准过的动作，再判断情绪、该不该冒符号
    info.press=((r.bs.mouthPressLeft||0)+(r.bs.mouthPressRight||0)+(r.bs.mouthShrugLower||0)-(B0.mouthPressLeft||0)-(B0.mouthPressRight||0)-(B0.mouthShrugLower||0))/2;{const n=support(J0);info.ok=info.ok||{blue:0,vein:0,tear:0};for(const k in n)info.ok[k]+=(1-Math.exp(-dt/(n[k]>info.ok[k]?.05:.25)))*(n[k]-info.ok[k])}
    // 真做了、但做得轻的表情，往同一种表情的清楚版推一点
    info.unseen=more.emo?0:(info.unseen||0)+dt;   // 多少秒没有情绪模型的结果了
    if(E){E.observe({face:{act:J0,bs:r.bs,mat:r.mat},emo:more.emo,audio:more.sound,t});E.read(dt);const e=E.read(0),kd=KIND[e.top],back=kd?Math.max(info.ok[kd],step(.8,1,sense),clip(1.4*e.why.taught)):1,o=E.assist(q0);w=q0.slice();for(const k in o)if(o[k])w[id[k]]=clip(w[id[k]]+back*lerp(.35,1,sense)*o[k],-.3,1.25);if(info.stick>.05)stick(w,info.stick)}
    if(sharp){const push=w.map((v,j)=>v-q0[j]);w=refine(rough.map((v,j)=>v+push[j]),info.real)}
    // 手捕和面捕异步返回，短暂丢手时也不采信被挡住的眼睛。
    const covered=bridge('遮眼',r.covered?1:0,.12)>0;
    info.away=Math.max(Math.abs(a[0]),1.2*Math.abs(a[1]));const g=look(r.bs,r.px,covered),raw=gaze;gaze=g;const q=read(w,a[0]);q.judge=judged(w);mouth(w,a[0]);rig(q);moods(q);chin();gaze=raw;q.gaze=g;
    // 平静的时候慢慢跟上光线、坐姿带来的小变化，零点不会越用越偏
    let most=0;for(let j=0;j<names.length;j++)most=Math.max(most,Math.abs(w[j]));// 鼓着腮、抿着嘴、舌头伸着的时候不算平静，免得停久了被当成平常脸
    // 闭眼或单侧抬眉保持不动时，不能把这个表情学成新零点。
    const heldPose=covered||sharp&&(Math.abs(info.browSide)>.8||info.heldLid);
    const plain=!heldPose&&!(info.puff&&Math.max(...info.puff.raw)>.18)&&!(face_&&Math.max(face_.R,face_.L,face_.press,face_.tongue)>.3);
    if(plain&&most<.22&&hyp(...a)<7){const k=1-Math.exp(-dt/25);for(let i=0;i<Q.length;i++)N[i]+=k*(Q[i]-N[i]);for(const n in B0)B0[n]+=k*(r.bs[n]-B0[n]);whole?.settle(k);RR?.settle(k)}
    // 换了坐姿、低头看别处，脸会一直停在和校准时不一样的样子。几秒都没怎么动、也没做很重的表情，就当成新的平常脸，慢慢认过去
    let move=0,top=0;for(let j=0;j<names.length;j++){if(names[j].startsWith('闭眼'))continue;move=Math.max(move,Math.abs(q0[j]-(info.was?info.was[j]:q0[j]))/dt);top=Math.max(top,Math.abs(q0[j]))}
    info.top_=top;info.was=q0.slice();const restless=ema('坐不住',Math.min(move,6),.7),still=info.still=plain&&restless<.9&&top<.8&&!E?.teaching&&!K?.teaching&&!C?.teaching&&!(info.tongue?.p>.2)?Math.min(20,(info.still||0)+dt):Math.max(0,(info.still||0)-3*dt);
    // 久静后刚开始闭单眼或抬眉时，still 还没降到 4 秒以下，快速校准也要暂停。
    if(still>4&&!heldPose){const k=1-Math.exp(-dt/lerp(3.5,7,sense));for(let i=0;i<Q.length;i++)N[i]+=k*(Q[i]-N[i]);for(const n in B0)B0[n]+=k*(r.bs[n]-B0[n]);for(let i=0;i<3;i++)A0[i]+=.5*k*a[i];E?.settle?.(k);whole?.settle(k);RR?.settle(k)}
    pose(a);show(q);info.D=D;return state();
  }
  const pose=a=>{const L=[17,13,11],s=[.95,.95,.85];a.forEach((v,k)=>to('头'+k,L[k]*th(euro('头'+k,v,1.2,.07)*s[k]/L[k]),4.4,.9))};
  const chin=()=>to('chinY',clip(8.6*clip(.45*clip(goal.h,0,28)/27.5+.6*info.jaw),-10,10),5.4,.7);
  function show(q){
    for(let j=0;j<J;j++)to('动'+j,w[j],names[j]?.startsWith('闭眼')?11:8,.9);q.gaze.forEach((g,i)=>g.forEach((v,k)=>to(`眼${i}${k}`,v,7,.9)));q.oral.forEach((v,i)=>to('口'+i,v,7.5,.9));
    // 脸颊、鼻子
    for(const [s,n,sg] of [['L',68,-1],['R',69,1]]){const x=(q.X(68)*(s==='L'?1:-1)+q.X(69)*(s==='L'?-1:1))/2,z=((q.p[206]-P0[206])+(q.p[209]-P0[209]))/2,y=(q.Y(68)+q.Y(69))/2,vx=x+sg*.5*z;to(`cheek${s}X`,5.2*th(vx/peak('cx',vx,2.8,5)),5,.7);to(`cheek${s}Y`,5.3*th(y/peak('cy',y,2.8,5)),5,.7)}
    const nx=.65*q.X(30)+.175*(q.X(31)+q.X(35)),ny=.65*q.Y(30)+.175*(q.Y(31)+q.Y(35));to('noseX',2.7*th(nx/1.5)*.5,5,.7);to('noseY',2.7*th(ny/1.5),5,.7);
  }
  const state=()=>({ready:!!N&&!calibrating,progress:calibrating?calDone:N?1:0,face:now-seen<.6});

  // ── 三、按屏幕刷新走弹簧，拼成播放器要的一帧。g 是夸张程度，on 是漫画符号开关
  const LIP=['w','sag','h','r','k','t','c','g','p','fl','fr'],ZONE=['browY','browSlope','browX','arch','lidUpA','lidUpB','lidLowA','lidLowB'],LIMIT={chinY:10,cheekLX:6,cheekLY:6,cheekRX:6,cheekRY:6,noseX:4,noseY:4};
  let clock=0;
  function frame(d,g=1,on=true){
    relax(Math.max(1e-4,Math.min(.1,d)));clock+=d;const s=val,e=.4+.6*g,b=Object.fromEntries(M.face.map(k=>[k,0]));b.xr=1;b.clock=clock;b.shapeOn=1;
    for(const z of ZONE)for(const k of'LR')b[z+k]=e*s(z+k);for(const k in LIMIT)b[k]=clip(e*s(k),-LIMIT[k],LIMIT[k]);b.blinkLeft=clip(s('shutL'));b.blinkRight=clip(s('shutR'));
    const q={x:0,y:0};for(const k of LIP)q[k]=s(k);q.c=step(.22,.72,q.c);q.h=(q.h<.35?0:q.h)*(1-.18*q.c);q.w=clip(q.w,17.5,60);for(const k of ['r','c','g','p'])q[k]=clip(q[k]);for(const k of ['fl','fr'])q[k]=(q[k]<0?.22*th(q[k]/.22):Math.min(q[k],1.35))*(Math.abs(q[k])>.004);q.t=clip(q.t,0,.45*q.h+.2);
    const tg=clip(s('tg'),0,1.25);q.x=s('mx');if(tg>.03){q.h=Math.max(q.h,5.5*Math.min(1,1.4*tg));q.c*=1-Math.min(1,2*tg)}
    q.w=clip(43+(q.w-43)*g,18,62);q.sag*=g;q.k*=g;q.h=clip(q.h*(.3+.7*g),0,28.5);q.t=clip(q.t*(.3+.7*g),0,.45*q.h+.2);if(q.h<.35)q.h=0;
    const f=clip(Math.max(q.fl,q.fr));b.flesh={l:q.fl,r:q.fr,c:[0,1,2,3,4].map(i=>g*s('肉'+i))};b.browYL+=1.6*f;b.browYR+=1.6*f;b.browSlopeL+=.07*f;b.browSlopeR-=.07*f;
    const fx=b.fx={tg,tx:s('tx'),brow:clip(s('brow'))};for(const k of['exL','exR','eyL','eyR','isL','isR'])fx[k]=s(k);for(const k of['gtL','gtR','joyL','joyR','beam'])fx[k]=clip(s(k));for(const k of['red','vein','steam','blue','tear','spiral','sweat','flush'])fx[k]=on?clip(s(k)):0;
    const head=[s('头0'),s('头1'),s('头2')];b.l2d=q;q.tg=tg;q.line=tg>.015?Array.from({length:7},(_,j)=>[0,1,2].map(k=>s(`舌${j}${k}`))):null;q.yaw=head[0];q.tx=fx.tx;q.wv=Math.max(fx.tear,.9*fx.spiral,.8*Math.min(fx.gtL,fx.gtR));q.clock=clock;b.cheek=clip(.36*f+.8*fx.flush);
    return {face:b,head,actions:Array.from({length:J},(_,j)=>s('动'+j)),eye:[s('眼00'),s('眼01'),s('眼10'),s('眼11')],oral:Array.from({length:67},(_,i)=>s('口'+i))};
  }
  // 还没开摄像头时：平静地待着，偶尔眨眼
  function rest(d){d=Math.max(1e-3,d);now+=d;dt=d;const t=now%4.2;w.fill(0);const b=clip(1.25-Math.abs(t-3.9)/.09);w[id['闭眼L']]=w[id['闭眼R']]=b;const q=read(w,0);mouth(w,0);rig(q);moods(q);chin();pose([2.2*Math.sin(now*.7),1.2*Math.sin(now*.9+1),1.4*Math.sin(now*.5)]);show(q)}
  rest(1/60);
  return {set emotion(v){E=v},set tongue(v){K=v},get tongue(){return K},set puff(v){C=v},get puff(){return C},set whole(v){whole=v},set real(v){RR=v},get real(){return RR},get whole(){return whole},get feeling(){return E&&E.read(0)},observe,frame,rest,calibrate,hand,get actions(){return Object.fromEntries(names.map((k,i)=>[k,w[i]]))},get info(){return info},get calibrating(){return calibrating},support:k=>KIND[k]?Math.max((info.ok||{})[KIND[k]]||0,step(.8,1,sense)):1,get sense(){return sense},set sense(v){sense=clip(+v||0)},reset(){for(const k of ['怒','汽','泪','still'])info[k]=0;info.ok=null;info.was=null;for(const k in WAIT)info['攒'+k]=info['亮'+k]=0;N=null;calibrating=false;warm=[];seen=-1e9;now=0},names,lips,oral,units,points};
}
if(typeof module!=='undefined')module.exports={makeLiveFace};
