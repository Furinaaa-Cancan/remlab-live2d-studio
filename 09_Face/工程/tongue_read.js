// 看舌头。识别模型的 478 个点里没有舌头，这里另外用一个很小的网络，看 live_engine.js 摊平的那一小张嘴。
// 网络先用三维脸造的图练，再混着 10 个真人的嘴部照片补课（Multiface，CC BY-NC 4.0，只能非商用；见 真人标准_20261223/工程/舌头补课.py），输出三个数：像不像舌头伸出来、伸多长、偏哪边。
// 每个人的零点不同：认平常脸和平常说话时网络给多少分，就从那里算起。教过一次以后，再加上「和你自己的舌头像不像」。
function makeTongueRead(NET){
  'use strict';
  const clip=(v,a=0,b=1)=>v<a?a:v>b?b:v,step=(a,b,v)=>{const t=clip((v-a)/(b-a));return t*t*(3-2*t)},med=a=>{const s=Float64Array.from(a).sort(),n=s.length;return n?n%2?s[n>>1]:(s[n/2-1]+s[n/2])/2:0};
  const raw=Uint8Array.from(atob(NET.data),c=>c.charCodeAt(0)),I=new Int8Array(raw.buffer);let at=0;
  const take=(n,s)=>{const o=Float32Array.from(I.subarray(at,at+n),v=>v*s);at+=n;return o};
  const LAYER=NET.layers.map(l=>({...l,W:(()=>{const n=l.w/l.s.length,o=new Float32Array(l.w);l.s.forEach((s,k)=>o.set(take(n,s),k*n));return o})(),B:Float32Array.from(l.b)}));
  // 三种层：普通卷积、逐通道卷积、一乘一卷积。权重按输出通道排
  function conv(x,c,h,w,l){
    const k=l.k,s=l.st,p=k>>1,H=Math.ceil(h/s),Q=Math.ceil(w/s),o=new Float32Array(l.out*H*Q),W=l.W;
    if(k===1){const n=h*w;for(let a=0;a<l.out;a++){const y=o.subarray(a*n,a*n+n);y.fill(l.B[a]);for(let b=0;b<c;b++){const v=W[a*c+b],z=b*n;if(v)for(let i=0;i<n;i++)y[i]+=v*x[z+i]}for(let i=0;i<n;i++)if(y[i]<0)y[i]=0}return [o,l.out,h,w]}
    const dw=l.g>1,m=dw?1:c;
    for(let a=0;a<l.out;a++)for(let i=0;i<H;i++)for(let j=0;j<Q;j++){
      let v=l.B[a];const y=i*s-p,z=j*s-p,i0=Math.max(0,-y),i1=Math.min(k,h-y),j0=Math.max(0,-z),j1=Math.min(k,w-z);
      for(let b=0;b<m;b++){const X=(dw?a:b)*h*w,K=(a*m+b)*k*k;for(let e=i0;e<i1;e++){const r=X+(y+e)*w+z,q=K+e*k;for(let f=j0;f<j1;f++)v+=W[q+f]*x[r+f]}}
      o[(a*H+i)*Q+j]=v>0?v:0}
    return [o,l.out,H,Q];
  }
  const dense=(x,l,relu)=>{const o=new Float32Array(l.out),n=x.length;for(let a=0;a<l.out;a++){let v=l.B[a];for(let i=0;i<n;i++)v+=l.W[a*n+i]*x[i];o[a]=relu&&v<0?0:v}return o};
  function net(m){
    const w=m.w>>1,h=m.h>>1,n=w*h,d=m.rgba.length/(m.w*m.h),x=new Float32Array(3*n),q=m.rgba,g=new Float32Array(n);
    for(let i=0;i<h;i++)for(let j=0;j<w;j++){const p=d*(2*i*m.w+2*j),r=p+d*m.w;for(let c=0;c<3;c++){const v=(q[p+c]+q[p+d+c]+q[r+c]+q[r+d+c])/1020;x[c*n+i*w+j]=v;g[i*w+j]+=v/3}}
    let mg=0,sg=0;for(const v of g)mg+=v/n;for(const v of g)sg+=(v-mg)**2;sg=Math.max(.05,Math.sqrt(sg/(n-1)));
    for(let c=0;c<3;c++){let a=0;for(let i=0;i<n;i++)a+=x[c*n+i]/n;for(let i=0;i<n;i++)x[c*n+i]=(x[c*n+i]-a)/sg}
    let s=[x,3,h,w];for(const l of LAYER)if(l.k)s=conv(...s,l);const [f1,f2]=LAYER.slice(-2),e=dense(s[0],f1,true),o=dense(e,f2,false);return {z:o[0],len:o[1],side:o[2],e};
  }
  // ── 谷歌的点里有 29 个在舌头上（real_read.js 已经转回正面、减掉平静时的位置，每秒约 10 次）。伸没伸、往哪边，都是用 10 个真人学的（舌头合学.py）
  const TIP=NET.tip||null,dot=(w,v)=>{let o=0;for(let i=0;i<w.length;i++)o+=w[i]*v[i];return o};
  // 几条线索合起来：小图和舌头的点是不是都说偏向同一边（没伸的时候凑不到一起）、舌头的点、小图比平时高多少、整张脸的看法、抿没抿嘴、嘴张多大。大于 0 就是伸出来了
  function weigh(o,z,f,tip){const big=step(8,22,o.gap),c=tip?TIP.full:TIP.part,t=tip?2*dot(TIP.out,tip.d):0;return dot(c.b,[tip?Math.sqrt(clip(o.side*dot(TIP.side,tip.d),0,1.5)):0,t,clip(z,-4,9)/4,2*f.tongue,f.press,big,t*big,1])-c.th}
  // ── 这个人自己的零点和样子
  const GAP=[1.6,3.6],TALL=[2.2,4.5];
  // mine＝教过的样子（weak：小图认不出你的舌头，只记整张脸的读数）；good＝小图也认得的
  let good=null,zero=-2.5,rest=[],mine=null,busy=null,lesson=null,warm=[],p=0,seen=[],tick=0,on=false;
  const mean=a=>{const o=new Float64Array(a[0].length);for(const v of a)for(let i=0;i<o.length;i++)o[i]+=v[i]/a.length;return o};
  const alike=e=>{if(!good)return 0;let a=0;for(let i=0;i<e.length;i++)a+=good.w[i]*(e[i]-good.m[i]);return a};       // 平时约 −1，教的那个样子约 +1
  function calibrate(){warm=[];rest=[];seen=[];zero=-2.5;p=0;on=false}
  // 每认一帧来一次。sense 灵敏度 0–1，turn 头转了多少度。gap 嘴缝多宽、tall 嘴唇比平时高多少（毫米），face 整张脸的看法（face_read.js）
  function read(m,dt,{warming=false,sense=.4,turn=0,gap=9,tall=9,face=null,tip=null}={}){
    const o=m.e?m:net(m);if(warming){warm.push(o.z);rest.push(o.e);if(rest.length>40)rest.shift();if(warm.length>5)zero=med(warm);p=0;return {out:0,side:0,p:0,z:o.z,like:0}}
    // 平时就偏高的人，门槛跟着抬；转头越多越不可信，也抬。教过以后，门槛落在「平时」和「你的舌头」之间
    good=mine&&!mine.weak?mine:null;const like=alike(o.e),side=.05*Math.max(0,turn-22),lift=clip(zero+2,0,2.6)+side;let lo=.9-1.2*sense+lift,hi=2.6-1.4*sense+lift,q;
    if(good){const d=Math.max(1,good.z-zero);lo=clip(zero+(.42-.2*sense)*d,Math.min(lo,0),lo+1)+.5*side;hi=lo+clip(.28*d,.6,2)}
    q=step(lo,hi,o.z);if(good)q=Math.max(q*step(-1.7,-.8,like),step(.35,.75,like)*step(lo-1.2,lo+.4,o.z));
    // 舌头伸出来，嘴一定是撑开的。抿嘴、鼓腮时嘴缝是合着的、嘴唇还变薄，小图再像也不算
    const open=Math.max(step(GAP[0],GAP[1],gap),step(TALL[0],TALL[1],tall));q*=open;
    // 有整张脸的看法时两路一起判断：整张脸为主，小图按它比平时高多少加减一点（比例是用真人学的，见 真人_学.py）。
    // 张着大嘴又没有小图作证时要更像才算：大笑、喊叫时嘴里也看得到舌头。用力抿着嘴的往下压
    let len0=o.len,sum=null;if(face){
      const wide=Math.max(gap,tall/1.4),fit=Math.max(open,step(1.1,2.4,wide)),f=face.tongue;if(TIP){
      const s=sum=weigh({gap,side:o.side},o.z-zero,face,tip)+(good?1.2*like+.6:0),low=mine&&mine.s!=null?clip(1.2-.6*mine.s,0,1.2):0,line=-2*(sense-.4)-low-(on?.8:0)+.06*Math.max(0,turn-22);q=step(line-.7,line+.7,s)*fit*(1-step(.35,.6,face.press-Math.max(0,f)));
      len0=Math.max(len0,clip(.35+wide/22,.35,.85)*q);
    }else{const extra=clip(o.z-lift+(good?1.5*like+1:0),-5,7),doubt=step(5,11,gap)*(1-step(-.5,1.5,extra)),need=(mine&&mine.f?clip(.6*mine.f,.28,.46):.46)-.2*(sense-.4)+.16*doubt-(on?.05*(1-doubt):0),both=f+.018*extra;
      q=step(need-.07,need+.07,both)*fit*(1-step(.35,.6,face.press-Math.max(0,f)));
      len0=Math.max(len0,clip(.35+wide/22,.35,.85)*step(.35,.6,f))}
    }
    // 连着三帧里取中间那个：单独一帧冒高不算
    // 往哪边：小图每帧都看，舌头的点帮着定准。正中附近的小晃动不算
    const sd=TIP?(tip?TIP.mix*o.side+dot(TIP.side,tip.d):TIP.solo*o.side):1.6*o.side;seen.push([q,len0,TIP?Math.sign(sd)*Math.max(0,Math.abs(sd)-.15):sd]);if(seen.length>3)seen.shift();q=med(seen.map(v=>v[0]));p+=(1-Math.exp(-dt/(q>p?.045:.07)))*(q-p);on=on?p>.3:p>.55;
    // 没在吐舌头的时候，继续记平时的样子；光线慢慢变了，零点跟着走一点
    if(!busy&&p<.08&&o.z<1&&++tick%6===0){rest.push(o.e);if(rest.length>90)rest.splice(20,1);zero+=.02*(clip(o.z,-6,.6)-zero)}
    if(busy){busy.t+=dt;if(busy.t>.35)busy.a.push({...o,f:face?face.tongue:null,s:sum});if(busy.t>=busy.need)learn()}
    const full=good?clip(good.len,.45,1):1,len=med(seen.map(v=>v[1]))/full;
    return {out:clip(len*(good?.95:1.05),.24,1.1)*step(.25,.75,p),side:clip(med(seen.map(v=>v[2])),-1,1),sum,p,z:o.z,like,on,gap,tall,lift:zero};
  }
  function teach(sec=2){busy={t:0,need:sec+.35,a:[]}}
  function learn(){
    const a=busy.a;busy=null;if(a.length<8||rest.length<8)return void(lesson={ok:false,why:'没看清嘴，请正对镜头再试一次'});
    const T=mean(a.map(o=>o.e)),R=mean(rest),n=T.length,v=new Float64Array(n);for(const o of a)for(let i=0;i<n;i++)v[i]+=(o.e[i]-T[i])**2/a.length;for(const e of rest)for(let i=0;i<n;i++)v[i]+=(e[i]-R[i])**2/rest.length;
    let avg=0;for(const x of v)avg+=x/n;const w=new Float64Array(n);let d=0;for(let i=0;i<n;i++){w[i]=(T[i]-R[i])/(v[i]+.5*avg+.02);d+=w[i]*(T[i]-R[i])}
    const z=med(a.map(o=>o.z)),len=med(a.map(o=>o.len));
    // 和平时几乎没差别，多半是没伸出来
    const F=a.filter(o=>o.f!=null).map(o=>o.f),f=F.length>4?+med(F).toFixed(3):null,G=a.filter(o=>o.s!=null).map(o=>o.s),s=G.length>4?+med(G).toFixed(3):null,weak=!(d>5)||z<zero+.8;if(weak&&!(f>.18)&&!(s>-1.6))return void(lesson={ok:false,why:'没看到舌头，伸长一点、别用手挡着'});
    mine={w:Array.from(w,x=>2*x/d),m:Array.from(T,(x,i)=>(x+R[i])/2),len,z,f,s,weak};lesson={ok:true,why:'记住了'};
  }
  return {net,read,calibrate,teach,forget(){mine=null},get lesson(){return lesson},get teaching(){return busy&&{progress:clip(busy.t/busy.need)}},get taught(){return !!mine},get zero(){return zero},
    save:()=>mine&&JSON.stringify({v:NET.id,...mine,w:mine.w.map(x=>+x.toFixed(5)),m:mine.m.map(x=>+x.toFixed(4))}),load(s){try{const o=JSON.parse(s);if(o.v===NET.id&&o.w.length===o.m.length)mine=o}catch{}}};
}
if(typeof module!=='undefined')module.exports={makeTongueRead};
