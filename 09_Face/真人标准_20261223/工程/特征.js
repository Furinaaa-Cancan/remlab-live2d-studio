// 把网页里 live.js 真正算出来的点位特征存下来给训练用，保证训练和网页看到的是同一份数。node 特征.js 人…  → sota/f_人.bin + .json
const fs=require('fs'),path=require('path'),V=path.resolve(__dirname,'../..')+'/',S='_tmp/',J=p=>JSON.parse(fs.readFileSync(p)),M=J(V+'_运行/live_model.json').model,mix=(a,b,k)=>a.map((v,i)=>v+(b[i]-v)*k);
for(const q of process.argv.slice(2)){const R=J(S+`mf/pts_${q}.json`),K=[],F=[];let BS=null;
 const CAM=['400016','400023'],of=c=>Object.keys(R).filter(k=>R[k]&&k.split('_')[2]===c);
 // 每张照片算两次：平静脸用同一台相机的；平静脸用另一台相机的（等于平静之后把头转了二十来度）
 for(const c0 of CAM){const rest=of(c0).filter(k=>k.split('_')[1]==='E001');if(!rest.length)continue;const z=rest[0];BS=BS||Object.keys(R[z].bs).filter(n=>n!=='_neutral');let now=null;const L=require(V+'工程/live.js').makeLiveFace(M);let t=100;
  L.real={feed(){},calibrate(){},settle(){},finish(){},read(g,b,turn){const f=new Float32Array(1405+BS.length);for(let i=0;i<468;i++){const v=g(i);f[3*i]=v[0];f[3*i+1]=v[1];f[3*i+2]=v[2]}BS.forEach((n,i)=>f[1404+i]=b(n));f[1404+BS.length]=turn;now=f;return null}};L.calibrate(.6);
  const go=(p,k,u)=>{const a=R[p],b=R[k],bs={};for(const n in a.bs)bs[n]=a.bs[n]+(b.bs[n]-a.bs[n])*u;t+=1/30;L.observe({pts:mix(a.pts,b.pts,u),mat:mix(a.mat,b.mat,u),px:a.px&&b.px?mix(a.px,b.px,u):null,bs,w:a.w,h:a.h},t)};
  for(let i=0;i<150;i++)go(z,z,0);for(const c of CAM)for(const k of of(c)){go(z,k,1);K.push(k+'@'+c0);F.push(now);go(z,z,0)}}
 fs.writeFileSync(S+`sota/f_${q}.bin`,Buffer.concat(F.map(f=>Buffer.from(f.buffer))));fs.writeFileSync(S+`sota/f_${q}.json`,JSON.stringify({k:K,bs:BS}));console.log(q,K.length)}
