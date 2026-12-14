// Measure finger jitter of HandMapping versions on recorded tracking.
//
//   node 02_Source/tracking_tests/compare_smoothing.cjs replay.json rigs.json \
//     name=path/to/hand_capture.js ...
//
// Each version replays every recorded hand in order. A bone keeps its length,
// so most frame-to-frame change in a joint angle while the hand is still is
// tracker error; part of that error is new each frame. That white part is
// estimated from the first differences d of each joint angle series as
// sqrt(-cov(d[n], d[n+1])), which is unaffected by slower motion. "step" is
// the RMS frame-to-frame change. A version that exports model.SETTLE is also
// run with that second damping switched off ("<name> unsettled").
const fs=require('node:fs'),path=require('node:path');
const [replay,rigs,...versions]=process.argv.slice(2);
const frames=JSON.parse(fs.readFileSync(replay,'utf8'));
const rest=JSON.parse(fs.readFileSync(rigs,'utf8')).gloveRig.map(r=>r.joints);
const aspect=16/9,roots=[1,5,9,13,17];
const sub=(a,b)=>a.map((v,i)=>v-b[i]),dot=(a,b)=>a.reduce((s,v,i)=>s+v*b[i],0),len=a=>Math.hypot(...a);
const ang=(a,b)=>Math.acos(Math.max(-1,Math.min(1,dot(a,b)/(len(a)*len(b)))))*180/Math.PI;
const bends=q=>roots.flatMap(r=>[0,1,2].map(i=>ang(sub(q[r+i],i?q[r+i-1]:q[0]),sub(q[r+i+1],q[r+i]))));
function replayAll(M){
  const solve={Right:M.skeleton(rest[0]),Left:M.skeleton(rest[1])},out={Right:[],Left:[]};
  frames.forEach((frame,n)=>frame.forEach(h=>{
    const r=solve[h.side](structuredClone(h),n*1000/60,aspect);
    if(r)out[h.side][n]=bends(r.joints);
  }));
  let c1=0,c0=0,count=0;
  for(const side in out){const s=out[side];
    for(let n=0;n+2<s.length;n++){const a=s[n],b=s[n+1],c=s[n+2];if(!a||!b||!c)continue;
      for(let j=0;j<15;j++){const d1=b[j]-a[j],d2=c[j]-b[j];c1+=d1*d2;c0+=d1*d1;count++}}}
  return {white:Math.sqrt(Math.max(0,-c1/count)),step:Math.sqrt(c0/count)};
}
const row=(name,r)=>console.log(name.padEnd(22),'white',r.white.toFixed(2).padStart(6),'deg   step',r.step.toFixed(2).padStart(6),'deg');
for(const v of versions){
  const [name,file]=v.split('='),M=require(path.resolve(file));
  row(name,replayAll(M));
  const S=M.model&&M.model.SETTLE;
  if(S){const keep={...S};S.base=1e9;row(name+' unsettled',replayAll(M));Object.assign(S,keep)}
}
