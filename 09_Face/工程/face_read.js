// 看整张脸：情绪模型（真人照片练出来的）分类前有 1280 个特征，这里从中读四件事——右腮鼓、左腮鼓、抿嘴、吐舌。
// 都和你自己平静时比。权重用 Multiface 的真人表情学的（CC BY-NC 4.0，只能非商用），见 GLR对比_20261222/工程/真人_学.py。
// 情绪模型每秒算 10 次，这里取最近三次的中间值，一张糊掉的画面不会带出误判。没加载好或看不清时返回 null，由点位自己判断。
function makeFaceRead(NET){
  'use strict';
  const n=NET.dim,b=typeof atob==='function'?Uint8Array.from(atob(NET.w.b),c=>c.charCodeAt(0)):new Uint8Array(Buffer.from(NET.w.b,'base64')),I=new Int16Array(b.buffer,b.byteOffset,b.length>>1),W=NET.w.s.map((s,k)=>Float32Array.from(I.subarray(k*n,k*n+n),v=>v*s)),H=W.length;
  const med=a=>{const s=[...a].sort((p,q)=>p-q),m=s.length;return m%2?s[m>>1]:(s[m/2-1]+s[m/2])/2};
  let zero=null,first=[],spare=[],start=null,seen=[],last=null,at=-1e9;
  const set=a=>{zero=new Float32Array(n);for(let i=0;i<n;i++)zero[i]=med(a.map(v=>v[i]));first=[];spare=[]};
  // 校准结束时调一次。有人平时就半眯着眼、嘴角带笑，一直算不上「平静」，那就用校准时的样子
  function finish(){if(zero)return;const a=first.length>2?first:first.concat(spare);if(a.length>2)set(a)}
  // e：1280 个特征；calm：这一刻脸是不是平静的（还没记零点时用）；t：秒
  function feed(e,calm,t){
    if(!e||e.length!==n||!Number.isFinite(e[0]))return;if(start===null)start=t;last=e;
    if(!zero){if(calm||t-start>8){first.push(Float32Array.from(e));if(first.length>=6)set(first)}else{spare.push(Float32Array.from(e));if(spare.length>12)spare.shift()}return}
    seen.push(W.map(w=>{let v=0;for(let i=0;i<n;i++)v+=w[i]*(e[i]-zero[i]);return v}));if(seen.length>3)seen.shift();at=t;
  }
  const read=t=>{if(!zero||!seen.length||t-at>.6)return null;const [R,L,press,tongue]=Array.from({length:H},(_,k)=>med(seen.map(v=>v[k])));return {R,L,press,tongue}};
  // 脸停在平常样子时，零点跟着慢慢走一点
  const settle=k=>{if(zero&&last)for(let i=0;i<n;i++)zero[i]+=k*(last[i]-zero[i])};
  return {feed,read,settle,finish,calibrate(){zero=null;first=[];spare=[];start=null;seen=[];at=-1e9},get ready(){return !!zero}};
}
if(typeof module!=='undefined')module.exports={makeFaceRead};
