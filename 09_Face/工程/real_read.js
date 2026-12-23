// 真人毫米读数：眉、眼皮、嘴、下巴、腮、鼻翼各走了几毫米。权重是用 10 个真人的照片和每张照片真实的三维脸学的
// （Multiface，Meta，CC BY-NC 4.0，只能非商用），见 真人标准_20261223/00_说明.md。
// 快慢两路：468 个点加 52 个读数每帧都算，保证跟手；整张脸的特征和谷歌 GLR 小模型的 240 个点每秒约 10 次，用来把快的那路慢慢校准。
// 谷歌的点是平面的，先估出头转了多少、转回正面，再和本人平静时比。
// 最后把毫米数换成三维头的动作：量得准的地方听读数，说不清的地方留着原来的判断。
function makeRealRead(NET){
  'use strict';
  const clip=(v,a=0,b=1)=>Math.min(b,Math.max(a,v)),step=(a,b,v)=>{const t=clip((v-a)/(b-a));return t*t*(3-2*t)};
  const un=({s,b})=>{const u=typeof atob==='function'?Uint8Array.from(atob(b),c=>c.charCodeAt(0)):new Uint8Array(Buffer.from(b,'base64')),I=new Int16Array(u.buffer,u.byteOffset,u.length>>1),n=I.length/s.length;return s.map((v,k)=>Float32Array.from(I.subarray(k*n,k*n+n),x=>x*v))};
  const names=NET.names,R=names.length,BS=NET.bs,NP=468,NF=NP*3+BS.length,DIM=NET.dim,Wf=un(NET.fast),Mp=un(NET.mid.pb),Me=un(NET.mid.e),Wp=un(NET.full.pb),We=un(NET.full.e),Wg=un(NET.full.g),{T,w:RW,more:TK=[]}=NET.glr,NG=T.length,NK=TK.length;
  const med=a=>{const s=[...a].sort((p,q)=>p-q),m=s.length;return m%2?s[m>>1]:(s[m/2-1]+s[m/2])/2},dot=(w,f)=>{let v=0;for(let i=0;i<f.length;i++)v+=w[i]*f[i];return v};
  // ── 平面点 → 头转回正面
  function solve4(A,B){for(let i=0;i<4;i++){let p=i;for(let r=i+1;r<4;r++)if(Math.abs(A[r][i])>Math.abs(A[p][i]))p=r;[A[i],A[p]]=[A[p],A[i]];[B[i],B[p]]=[B[p],B[i]];for(let r=0;r<4;r++)if(r!==i){const f=A[r][i]/A[i][i];for(let c=i;c<4;c++)A[r][c]-=f*A[i][c];B[r][0]-=f*B[i][0];B[r][1]-=f*B[i][1]}}return B.map((b,i)=>[b[0]/A[i][i],b[1]/A[i][i]])}
  // 估出头怎么转以后，还可以拿同一个转法去看别的点（舌头）：X2＝那些点的位置，从第 NG 个往后数
  function back(X,p,X2){const A=[0,0,0,0].map(()=>[0,0,0,0]),B=[0,0,0,0].map(()=>[0,0]);for(let n=0;n<NG;n++){const w=RW[n]*RW[n],x=[X[n][0],X[n][1],X[n][2],1];for(let i=0;i<4;i++){const v=w*x[i];for(let j=0;j<4;j++)A[i][j]+=v*x[j];B[i][0]+=v*p[2*n];B[i][1]+=v*p[2*n+1]}}for(let i=0;i<4;i++)A[i][i]+=1e-6*NG;
    const M=solve4(A,B),a=M[0][0],b=M[1][0],c=M[0][1],d=M[1][1],D=a*d-b*c,Z=X2||X,at=X2?NG:0,o=new Float32Array(2*Z.length);for(let n=0;n<Z.length;n++){const x=Z[n],m=2*(n+at),u=p[m]-(a*x[0]+b*x[1]+M[2][0]*x[2]+M[3][0]),v=p[m+1]-(c*x[0]+d*x[1]+M[2][1]*x[2]+M[3][1]);o[2*n]=(d*u-b*v)/D;o[2*n+1]=(a*v-c*u)/D}return o}
  let zero=null,body=null,mouth=null,tip=null,first=[],spare=[],start=null,last=null,corr=null,past=[],pend=null,out=null;
  const mid=(a,n)=>{const o=new Float32Array(n);for(let i=0;i<n;i++)o[i]=med(a.map(v=>v[i]));return o};
  const set=a=>{const g=a.filter(v=>v.g);zero={e:mid(a.map(v=>v.e),DIM),g:g.length>2?mid(g.map(v=>v.g),g[0].g.length):null};body=mouth=tip=null;if(zero.g){const go=(X,d)=>X.map((x,n)=>[x[0]+d[2*n],x[1]+d[2*n+1],x[2]]);body=go(T,back(T,zero.g));if(NK&&zero.g.length>2*NG)mouth=go(TK,back(T,zero.g,TK))}first=[];spare=[]};
  function finish(){if(zero)return;const a=first.length>2?first:first.concat(spare);if(a.length>2)set(a)}
  // e：整脸特征；calm：这一刻是不是平静；at：这份特征是哪一刻的画面算出来的；g：谷歌的 240 个点（没有显卡时没有）
  function feed(e,calm,t,at=t,g=null){
    if(!e||e.length!==DIM||!Number.isFinite(e[0]))return;if(g&&((g.length!==2*NG&&g.length!==2*(NG+NK))||!Number.isFinite(g[0])))g=null;if(start===null)start=t;const v={e:Float32Array.from(e),g:g?Float32Array.from(g):null,at};last=v;
    if(!zero){if(calm||t-start>8){first.push(v);if(first.length>=6)set(first)}else{spare.push(v);if(spare.length>12)spare.shift()}return}
    pend=v;if(mouth&&v.g&&v.g.length>2*NG)tip={d:back(body,v.g,mouth),at};
  }
  // g(i)：第 i 个点离平静时走了多少（三个数，毫米）；b(名字)：读数变了多少；turn：头转开多少度
  function read(g,b,turn,dt,t){
    const f=new Float32Array(NF);for(let i=0;i<NP;i++){const v=g(i);f[3*i]=v[0];f[3*i+1]=v[1];f[3*i+2]=v[2]}for(let i=0;i<BS.length;i++)f[NP*3+i]=b(BS[i]);
    const fast=Wf.map(w=>dot(w,f));past.push([t,fast,f]);while(past.length>2&&past[0][0]<t-.5)past.shift();
    if(pend&&zero){let k=past[0];for(const p of past)if(Math.abs(p[0]-pend.at)<Math.abs(k[0]-pend.at))k=p;const E=pend.e.map((v,i)=>v-zero.e[i]),G=body&&pend.g?back(body,pend.g):null,d=G?Wp.map((w,r)=>dot(w,k[2])+dot(We[r],E)+dot(Wg[r],G)-k[1][r]):Mp.map((w,r)=>dot(w,k[2])+dot(Me[r],E)-k[1][r]);corr=corr||{now:d.map(()=>0)};corr.want=d;corr.at=t;corr.g=!!G;pend=null}
    let mm=fast;if(corr){const k=1-Math.exp(-dt/NET.tau),live=t-corr.at<.7?1:0;corr.now=corr.now.map((v,i)=>v+(live*corr.want[i]-v)*k);mm=fast.map((v,i)=>v+corr.now[i])}
    const air=mm.slice(R);mm=tidy(mm.slice(0,R),turn);
    return out={mm,ok:1-step(NET.turn[0],NET.turn[1],turn),fast,full:!!(corr&&corr.g),air,slow:!!corr};
  }
  // 左右差：头转得越多，单个镜头看出来的左右差越不可信，先扣掉一截再算数
  const PAIR=names.filter(n=>n.endsWith(' 右')).map(n=>[names.indexOf(n),names.indexOf(n.replace('右','左'))]),LEAN=['嘴歪','下巴歪'].map(n=>names.indexOf(n)),dead=(v,z)=>Math.sign(v)*Math.max(0,Math.abs(v)-z);
  function tidy(mm,turn){const o=mm.slice(),z=NET.dead[0]+NET.dead[1]*turn;for(const [a,b] of PAIR){const m=(o[a]+o[b])/2,d=dead(o[a]-o[b],z)/2;o[a]=m+d;o[b]=m-d}for(const a of LEAN)o[a]=dead(o[a],z);return o}
  // 腮帮子动了，是真含着气，还是嘴往一边扯、噘嘴带起来的：几条线索加起来过线才算。a：鼓腮识别给的 0–1
  let sure=0;const at=n=>names.indexOf(n),CL=['嘴角高 右','嘴角高 左','嘴宽','张嘴','下巴落'].map(at),SK=at('嘴歪'),CR=at('腮鼓 右'),CK=at('腮鼓 左');
  function puffed(a,dt){if(!out||!out.slow||!NET.puff)return 1;const m=out.mm,x=[...CL.map(i=>m[i]/3),Math.abs(m[SK])/3,Math.max(m[CR],m[CK])/3,2*(out.air[0]+out.air[1]),a,1],z=x.reduce((s,v,i)=>s+v*NET.puff.b[i],0)-NET.puff.th;sure+=(step(-.8,.2,z)-sure)*(1-Math.exp(-dt/.1));return a<.02?1:sure}
  const settle=k=>{if(!zero||!last)return;for(let i=0;i<DIM;i++)zero.e[i]+=k*(last.e[i]-zero.e[i]);if(body&&last.g){const d=back(body,last.g);if(mouth&&last.g.length>2*NG){const h=back(body,last.g,mouth);mouth.forEach((x,n)=>{x[0]+=k*h[2*n];x[1]+=k*h[2*n+1]})}for(let n=0;n<NG;n++){body[n][0]+=k*d[2*n];body[n][1]+=k*d[2*n+1]}}};
  // ── 毫米 → 动作。x0：原来的判断；keep：不许动的动作（合眼、腮、舌头另有专门的识别）
  let A=null;
  function fit(x0,mm,ok,id){
    const F=NET.fit;if(!A){const J=F.acts.length;A={J,H:Array.from({length:J},(_,a)=>Float64Array.from({length:J},(_,b)=>{let v=a===b?1/F.tau[a]**2:0;for(let r=0;r<R;r++)v+=F.G[r][a]*F.G[r][b]/F.sig[r]**2;return v})),ix:F.acts.map(k=>id[k])}}
    const {J,H,ix}=A,rest=mm.map((v,r)=>{for(const k in F.fixed)v-=F.fixed[k][r]*x0[id[k]];return v}),b=new Float64Array(J),y=new Float64Array(J);
    for(let a=0;a<J;a++){const p=x0[ix[a]];b[a]=p/F.tau[a]**2;for(let r=0;r<R;r++)b[a]+=F.G[r][a]*rest[r]/F.sig[r]**2;y[a]=p}
    for(let n=0;n<40;n++)for(let a=0;a<J;a++){let v=b[a];for(let c=0;c<J;c++)if(c!==a)v-=H[a][c]*y[c];y[a]=clip(v/H[a][a],F.lo[a],F.hi[a])}
    const o=Float64Array.from(x0);for(let a=0;a<J;a++)o[ix[a]]+=ok*(y[a]-x0[ix[a]]);return o;
  }
  // 给「判断情绪」用的动作：画面跟毫米走就够了，判断要知道的是「他有没有使劲」。1＝真人做足（10 个人各自最用力的那一下，取中位，毫米）
  // 眉毛和下眼皮直接看毫米：三维头闭眼会把眉毛带下来，真人不会，换算成动作时补的那点「提眉心」不能当成难过。嘴角和鼻子要先扣掉张嘴带动的，再把微动作并回大动作。整条眉毛都抬着的不是难过
  const FULL={'嘴角':7.5,'眉压':2.6,'眉内扬':3,'下睑':2.5,'皱鼻':3.8,'扯嘴':9.9};
  function judge(x,id,mm){
    const F=NET.fit,g=(r,a)=>F.G[at(r)][F.acts.indexOf(a)],o=x.slice(),pos=v=>clip(v,0,1.25);let nose=0;
    for(const [s,t,c] of [['L','R','左'],['R','L','右']]){
      const up=['嘴角扬'+s,'嘴角扬'+t,'嘴角撇'+s,'嘴角撇'+t,'微嘴角高 '+c].reduce((v,k)=>v+g('嘴角高 '+c,k)*x[id[k]],0)/FULL['嘴角'],[bi,bo,low]=['眉头 ','眉尾 ','下睑 '].map(k=>mm[at(k+c)]);
      o[id['嘴角扬'+s]]=pos(up);o[id['嘴角撇'+s]]=pos(-up);o[id['眉压'+s]]=pos(-bi/FULL['眉压']);o[id['眉内扬'+s]]=pos((bi-bo)/FULL['眉内扬'])*(1-step(1.4,3.2,bo));o[id['下睑'+s]]=pos(low/FULL['下睑']);
      nose+=(g('鼻翼 '+c,'皱鼻')*x[id['皱鼻']]+g('鼻翼 '+c,'微鼻翼 '+c)*x[id['微鼻翼 '+c]])/FULL['皱鼻']/2;
    }
    o[id['皱鼻']]=pos(nose);o[id['扯嘴']]=pos((g('嘴宽','扯嘴')*x[id['扯嘴']]+g('嘴宽','微嘴宽')*x[id['微嘴宽']])/FULL['扯嘴']);
    o.brow=['眉头','眉尾'].map(k=>(mm[at(k+' 左')]+mm[at(k+' 右')])/2/5.2);return o;
  }
  return {feed,read,settle,finish,fit,judge,puffed,names,get out(){return out},get id(){return NET.id},get tip(){return tip},calibrate(){zero=body=mouth=tip=null;first=[];spare=[];start=null;corr=null;past=[];pend=null;out=null},get ready(){return !!zero}};
}
if(typeof module!=='undefined')module.exports={makeRealRead};
