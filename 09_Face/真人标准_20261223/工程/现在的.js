// 正式网页里的 live.js 读每张真人照片：先用本人放松的照片校准，再从放松过渡到这张、停住，记下它判断的 26 个动作。node 现在的.js 人… → act_人.json
const fs=require('fs'),path=require('path'),V=path.resolve(__dirname,'../..')+'/',S='_tmp/mf/',J=p=>JSON.parse(fs.readFileSync(p)),M=J(V+'_运行/live_model.json').model,LV=process.env.LIVE||V+'工程/live.js',mix=(a,b,k)=>a.map((v,i)=>v+(b[i]-v)*k);
for(const q of process.argv.slice(2)){const R=J(S+`pts_${q}.json`),O={};let seed=7;const rnd=()=>{seed=(seed*16807)%2147483647;return seed/2147483647-.5};
 for(const c of ['400016','400023']){const A=Object.keys(R).filter(k=>R[k]&&k.split('_')[2]===c),rest=A.filter(k=>k.split('_')[1]==='E001');if(!rest.length)continue;const z=rest[0],L=require(LV).makeLiveFace(M);let t=100;L.calibrate(1.2);
  const go=(p,k,u)=>{const a=R[p],b=R[k],bs={};for(const n in a.bs)bs[n]=a.bs[n]+(b.bs[n]-a.bs[n])*u;t+=1/30;L.observe({pts:mix(a.pts,b.pts,u).map(v=>v+.0002*rnd()),mat:mix(a.mat,b.mat,u),px:a.px&&b.px?mix(a.px,b.px,u):null,bs,w:a.w,h:a.h},t);L.frame(1/30,1.1)};
  for(let i=0;i<150;i++)go(z,z,0);
  for(const k of A){for(let i=1;i<=6;i++)go(z,k,i/6);for(let i=0;i<14;i++)go(z,k,1);O[k]=Object.values(L.actions).map(v=>+v.toFixed(4));O._=O._||Object.keys(L.actions);for(let i=1;i<=6;i++)go(z,k,1-i/6);for(let i=0;i<10;i++)go(z,z,0)}}
 fs.writeFileSync(S+`act_${q}.json`,JSON.stringify(O));console.log(q,Object.keys(O).length-1)}
