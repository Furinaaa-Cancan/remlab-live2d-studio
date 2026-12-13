// Compare HandMapping versions on simulated occlusions of recorded hands.
//
//   node 02_Source/tracking_tests/compare_occlusion.cjs replay.json rigs.json \
//     name=path/to/hand_capture.js ...
//
// Every clean hand (all five fingers trusted) is the reference. Each case
// changes one finger, re-runs the tracker's own trust test on the result
// and solves a newly acquired track, as on the first frame or after a
// dropout. The error is the mean absolute difference of the finger's three
// joint angles from the reference; "others" is the same for the four
// untouched fingers. Cases:
//  squash    the last phalanx shrunk to 0.4% of its length
//  collapse  the last two phalanges shrunk to 0.4%
//  beyond    the hand moved until the fingertip is outside the image, the
//            extrapolated points carrying the fitted extrapolation error
// Moved points carry the tracker's jitter. The random seed is fixed.
const fs=require('node:fs'),path=require('node:path');
const [replay,rigs,...versions]=process.argv.slice(2);
const Tracking=require(path.join(__dirname,'..','hand_tracking.js'));
const frames=JSON.parse(fs.readFileSync(replay,'utf8'));
const rest=JSON.parse(fs.readFileSync(rigs,'utf8')).gloveRig.map(r=>r.joints);
const models=versions.map(v=>{const [name,file]=v.split('=');return [name,require(path.resolve(file))]});
// Jitter and extrapolation error per palm, as fit_hand_prior.cjs measures them.
const aspect=16/9,JITTER=.062,BEYOND=1.24;
const sub=(a,b)=>a.map((v,i)=>v-b[i]),dot=(a,b)=>a.reduce((s,v,i)=>s+v*b[i],0),len=a=>Math.hypot(...a);
const ang=(a,b)=>Math.acos(Math.max(-1,Math.min(1,dot(a,b)/(len(a)*len(b)))))*180/Math.PI;
const bends=(q,r)=>[ang(sub(q[9],q[0]),sub(q[r+1],q[r])),ang(sub(q[r+1],q[r]),sub(q[r+2],q[r+1])),ang(sub(q[r+2],q[r+1]),sub(q[r+3],q[r+2]))];
let seed=7;
const random=()=>{seed=(seed*1664525+1013904223)>>>0;return seed/2**32};
const normal=()=>Math.sqrt(-2*Math.log(1-random()))*Math.cos(2*Math.PI*random());
const roots=[1,5,9,13,17];

function retrack(h){
  const d=Tracking.measure({points:h.raw,world:h.world,label:h.side,score:.99},1280,720);
  if(!d)return null;
  h.fingers=d.fingers;h.edge=d.edge;h.small=d.small;
  return h;
}
function shrink(hand,root,from,k){
  const h=structuredClone(hand),w=h.world;
  const width=Math.hypot(w[5].x-w[17].x,w[5].y-w[17].y,w[5].z-w[17].z);
  const size=Math.hypot(h.points[9].x-h.points[0].x,(h.points[9].y-h.points[0].y)/aspect);
  for(let i=from+1;i<=root+3;i++){
    const n=[normal(),normal(),normal()].map(v=>v*JITTER);
    for(const key of ['points','raw','world']){
      const v=h[key],a=v[from],scale=key==='world'?width:size;
      [...'xyz'].forEach((c,d)=>v[i][c]=a[c]+(v[i][c]-a[c])*k+n[d]*scale*(key==='world'||d<2));
    }
  }
  return h;
}
function beyond(hand,root){
  const h=structuredClone(hand),tip=h.points[root+3],w=h.world;
  // Push the fingertip just past the nearest image edge.
  const gaps=[tip.x,1-tip.x,tip.y,1-tip.y],e=gaps.indexOf(Math.min(...gaps));
  const size=Math.hypot(h.points[9].x-h.points[0].x,(h.points[9].y-h.points[0].y)/aspect);
  const width=Math.hypot(w[5].x-w[17].x,w[5].y-w[17].y,w[5].z-w[17].z);
  const step=gaps[e]+.15*size,dx=[-step,step,0,0][e],dy=[0,0,-step,step][e];
  for(const key of ['points','raw'])for(const p of h[key]){p.x+=dx;p.y+=dy}
  for(let i=0;i<21;i++){
    const p=h.points[i],far=Math.hypot(Math.max(0,-p.x,p.x-1),Math.max(0,-p.y,p.y-1)/aspect)/size;
    if(!far)continue;
    const n=[normal(),normal(),normal()].map(v=>v*BEYOND*far);
    for(const key of ['points','raw'])[...'xy'].forEach((c,d)=>h[key][i][c]+=n[d]*size);
    [...'xyz'].forEach((c,d)=>w[i][c]+=n[d]*width);
  }
  return h;
}
const cases={squash:(h,r)=>shrink(h,r,r+2,.004),collapse:(h,r)=>shrink(h,r,r+1,.004),beyond};
const result={};
for(const [name] of models)result[name]=Object.fromEntries(Object.keys(cases).flatMap(c=>[[c,[]],[c+' others',[]]]));
let count=Object.fromEntries(Object.keys(cases).map(c=>[c,0]));
for(const frame of frames)for(const hand of frame){
  if(hand.small||!hand.fingers.every(f=>f.reliable)||hand.edge)continue;
  const s=hand.side==='Right'?0:1;
  const truth=models[0][1].skeleton(rest[s])(structuredClone(hand),0,aspect)?.joints;
  if(!truth)continue;
  for(const [label,make] of Object.entries(cases))for(const root of [5,9,13,17]){
    const h=retrack(make(hand,root));
    if(!h||h.small||h.fingers[(root-1)/4].reliable)continue;
    count[label]++;
    for(const [name,M] of models){
      const q=M.skeleton(rest[s])({...structuredClone(h),trackId:'sim'},0,aspect)?.joints;
      if(!q)continue;
      const ref=r=>bends(truth,r),got=r=>bends(q,r);
      const e=r=>ref(r).reduce((a,v,j)=>a+Math.abs(v-got(r)[j]),0)/3;
      result[name][label].push(e(root));
      for(const o of [5,9,13,17])if(o!==root)result[name][label+' others'].push(e(o));
    }
  }
}
const mean=a=>a.length?(a.reduce((x,y)=>x+y,0)/a.length).toFixed(1):'-';
const p90=a=>{if(!a.length)return '-';const s=[...a].sort((x,y)=>x-y);return s[Math.floor(.9*(s.length-1))].toFixed(1)};
console.log('cases',count,'\nmean / p90 absolute joint-angle error, degrees');
const keys=Object.keys(result[models[0][0]]);
console.log(['version',...keys].join(' | '));
for(const [name] of models)console.log([name,...keys.map(k=>mean(result[name][k])+' / '+p90(result[name][k]))].join(' | '));
