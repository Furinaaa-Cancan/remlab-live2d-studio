// Fit the finger pose prior and noise constants of hand_capture.js from
// recorded tracking, then write them between its PRIOR markers.
//
//   node 02_Source/tracking_tests/fit_hand_prior.cjs replay.json [--write]
//
// replay.json is a list of frames, each a list of tracked hands as the
// tracker passes them to HandMapping (points, raw, world, fingers, small,
// trackId, side), sampled at 60 Hz. check_hands.py's replay() records it
// from the reference clip with a fake camera.
//
// Every constant comes from the data:
//  length  per phalanx, the mean and spread of log(length / palm width)
//          for normal observations, and the share of normal observations
//          against a uniform over squashed and stretched ones, by EM over
//          every tracked hand
//  mu/prec mean and inverse covariance of the 30 swing angles, clean hands
//  drift   variance per second of the change between consecutive frames
//  beyond  extra end-point error per palm of extrapolation, from fingers
//          beyond the image against the same finger within 50 ms in frame,
//          by least squares of squared error on squared distance
//  ridge, floor
//          grid search, minimising the mean angular error of held-out
//          clean frames under simulated squashed and collapsed phalanges,
//          while unoccluded frames stay within 1 degree of their
//          measurement on average.
//          The simulated points carry the tracker's jitter, from second
//          differences of consecutive clean frames. The prior only fills in
//          what the measurement lacks; smoothing is filterDir's job, so the
//          fit bounds any pull on an unoccluded measurement.
// The prior is fitted on even frames and evaluated on odd frames.
const fs=require('node:fs'),path=require('node:path');
const SOURCE=path.join(__dirname,'..','hand_capture.js');
const Mapping=require(SOURCE),{features,estimate,directions,toSwing,FORWARD}=Mapping.model;
const [file,flag]=process.argv.slice(2);
if(!file)throw new Error('usage: fit_hand_prior.cjs replay.json [--write]');
const frames=JSON.parse(fs.readFileSync(file,'utf8')),aspect=16/9,HZ=60,N=30;
const sub=(a,b)=>a.map((v,i)=>v-b[i]),dot=(a,b)=>a.reduce((s,v,i)=>s+v*b[i],0);
const angle=(a,b)=>Math.acos(Math.max(-1,Math.min(1,dot(a,b))));
const median=a=>{const s=[...a].sort((x,y)=>x-y);return s[s.length>>1]};
const mean=a=>a.reduce((s,v)=>s+v,0)/a.length;

function swings(f){
  const z=[];
  for(let g=0;g<5;g++){let p=FORWARD;for(let j=0;j<3;j++){const d=f.dirs[3*g+j];z.push(...toSwing(p,d));p=d}}
  return z;
}
const samples=[];
for(const [n,frame] of frames.entries())for(const hand of frame){
  if(hand.small)continue;
  const f=features(hand,aspect);
  if(!f||f.dirs.some(d=>!d))continue;
  samples.push({n,hand,f,clean:hand.fingers.every(x=>x.reliable)&&!hand.edge,z:swings(f)});
}
const clean=samples.filter(s=>s.clean),train=clean.filter(s=>s.n%2===0),test=clean.filter(s=>s.n%2===1);

function gaussian(rows,ridge){
  const mu=Array(N).fill(0);
  for(const z of rows)z.forEach((v,i)=>mu[i]+=v/rows.length);
  const C=new Float64Array(N*N);
  for(const z of rows)for(let i=0;i<N;i++)for(let j=0;j<N;j++)C[i*N+j]+=(z[i]-mu[i])*(z[j]-mu[j])/(rows.length-1);
  for(let i=0;i<N;i++)C[i*N+i]+=ridge;
  return {mu,prec:invert(C)};
}
function invert(A){
  const n=N,M=Array.from({length:n},(_,i)=>[...A.slice(i*n,i*n+n),...Array.from({length:n},(_,j)=>+(i===j))]);
  for(let c=0;c<n;c++){
    let p=c;for(let r=c+1;r<n;r++)if(Math.abs(M[r][c])>Math.abs(M[p][c]))p=r;
    [M[c],M[p]]=[M[p],M[c]];
    const d=M[c][c];for(let k=0;k<2*n;k++)M[c][k]/=d;
    for(let r=0;r<n;r++)if(r!==c){const m=M[r][c];if(m)for(let k=0;k<2*n;k++)M[r][k]-=m*M[c][k]}
  }
  return M.flatMap(r=>r.slice(n));
}

// Normal phalanx lengths: a Gaussian in log(length / palm width) per
// phalanx, against a uniform over log(1e-4)..log(4) for squashed or
// stretched ones, with one shared share of normal observations. EM.
const LOW=Math.log(1e-4),HIGH=Math.log(4),outlier=1/(HIGH-LOW);
const logs=[...Array(15)].map((_,k)=>samples.map(s=>Math.log(Math.max(s.f.sizes[k],1e-4))));
let log=logs.map(a=>median(a)),spread=logs.map(()=>.3),inlier=.95;
for(let it=0;it<200;it++){
  let total=0,count=0;
  for(let k=0;k<15;k++){
    let sw=0,sx=0,sxx=0;
    for(const x of logs[k]){
      const z=(x-log[k])/spread[k],p=inlier*Math.exp(-.5*z*z)/(spread[k]*Math.sqrt(2*Math.PI));
      const r=p/(p+(1-inlier)*outlier);
      sw+=r;sx+=r*x;sxx+=r*x*x;total+=r;count++;
    }
    log[k]=sx/sw;spread[k]=Math.sqrt(Math.max(sxx/sw-log[k]**2,1e-6));
  }
  inlier=total/count;
}
const length={log,spread,inlier,outlier};
const ratio=log.map(Math.exp);
const byTrack=new Map();
for(const s of samples){const key=s.hand.side+':'+s.hand.trackId;(byTrack.get(key)||byTrack.set(key,[]).get(key)).push(s)}
const steps=[];
for(const list of byTrack.values())for(let i=1;i<list.length;i++){
  const a=list[i-1],b=list[i];
  if(b.n-a.n===1&&a.clean&&b.clean)steps.push(...a.z.map((v,k)=>(b.z[k]-v)**2*HZ));
}
const drift=mean(steps);
// Extrapolation error. The positional error of a phalanx beyond the image
// is its angular change against the nearest in-frame frame of the same
// track times its length, in excess of the same statistic for in-frame
// phalanges at the same gap.
const extra=[],inside=[];
for(const list of byTrack.values())for(const s of list){
  const near=list.filter(o=>o!==s&&Math.abs(o.n-s.n)<=3&&o.clean);
  if(!near.length)continue;
  const o=near.reduce((a,b)=>Math.abs(b.n-s.n)<Math.abs(a.n-s.n)?b:a);
  for(let k=0;k<15;k++){
    const e=angle(s.f.dirs[k],o.f.dirs[k])*ratio[k];
    if(s.f.far[k]>0)extra.push([s.f.far[k],e]);else if(s.clean)inside.push(e*e);
  }
}
const base=mean(inside);
// Least squares of e^2 = base + beyond^2 * far^2.
let sxx=0,sxy=0;
for(const [d,e] of extra){sxx+=d**4;sxy+=d*d*(e*e-base)}
const beyond=sxx?Math.sqrt(Math.max(0,sxy/sxx)):0;
if(process.env.FIT_DEBUG)console.log('beyond samples (far:error)',extra.map(([d,e])=>d.toFixed(3)+':'+e.toFixed(3)).join(' '),'base',Math.sqrt(base).toFixed(3));

// Positional jitter of a phalanx end relative to its parent, in palm
// widths per coordinate: the second difference over three consecutive clean
// frames removes uniform motion, and has 1.5 times the white-noise variance.
const second=[];
for(const list of byTrack.values())for(let i=1;i+1<list.length;i++){
  const [a,b,c]=[list[i-1],list[i],list[i+1]];
  if(c.n-a.n!==2||!a.clean||!b.clean||!c.clean)continue;
  const end=(s,k)=>s.f.dirs[k].map(v=>v*s.f.sizes[k]);
  for(let k=0;k<15;k++){
    const e=end(b,k).map((v,i)=>v-(end(a,k)[i]+end(c,k)[i])/2);
    second.push(dot(e,e)/3/1.5);
  }
}
const jitter=Math.sqrt(mean(second));

// Simulated squashed and collapsed phalanges on one held-out clean hand.
// The moved points keep the tracker's own jitter, so a squashed phalanx
// has a random direction, as it does in tracking.
let seed=1;
const random=()=>{seed=(seed*1664525+1013904223)>>>0;return seed/2**32};
const normal=()=>Math.sqrt(-2*Math.log(1-random()))*Math.cos(2*Math.PI*random());
function occlude(hand,root,j,k){
  const h=structuredClone(hand);
  const w=h.world,width=Math.hypot(w[5].x-w[17].x,w[5].y-w[17].y,w[5].z-w[17].z);
  const img=h.points,size=Math.hypot(img[9].x-img[0].x,(img[9].y-img[0].y)/aspect);
  for(let i=root+j+1;i<=root+3;i++){
    const n=[normal(),normal(),normal()].map(v=>v*jitter);
    for(const key of ['points','raw','world']){
      const v=h[key],a=v[root+j],scale=key==='world'?width:size;
      [...'xyz'].forEach((c,d)=>v[i][c]=a[c]+(v[i][c]-a[c])*k+n[d]*scale*(key==='world'||d<2));
    }
  }
  return h;
}
function evaluate(model,rows){
  seed=1;
  const err={clean:[],squash:[],collapse:[],neighbour:[]};
  for(const s of rows){
    const truth=s.f.dirs;
    const fit=directions(estimate(s.f,null,0,model).z);
    fit.forEach((d,k)=>err.clean.push(angle(d,truth[k])));
    for(const [g,root] of [5,9,13,17].map((r,i)=>[i+1,r])){
      for(const [label,j,k] of [['squash',2,.004],['squash',2,.1],['squash',2,.4],['collapse',1,.004],['collapse',1,.1]]){
        const f=features(occlude(s.hand,root,j,k),aspect);
        const d=directions(estimate(f,null,0,model).z);
        for(let b=0;b<3;b++)err[label].push(angle(d[3*g+b],truth[3*g+b]));
        for(let o=0;o<15;o++)if(Math.floor(o/3)!==g)err.neighbour.push(angle(d[o],truth[o]));
      }
    }
  }
  const deg=a=>+(mean(a)*180/Math.PI).toFixed(2);
  return Object.fromEntries(Object.entries(err).map(([k,v])=>[k,deg(v)]));
}
// Unoccluded hands are the common case and must follow the measurement:
// at most FIDELITY degrees of mean deviation. Within that budget, minimise
// the error of the occluded fingers.
const FIDELITY=1;
const score=e=>(e.clean>FIDELITY||e.neighbour>FIDELITY?1e3:0)+e.squash+e.collapse;

let best=null;const table=[];
for(const ridge of [.004,.008,.016,.032,.064])for(const floor of [.004,.006,.008,.011,.016]){
    const model={...gaussian(train.map(s=>s.z),ridge),length,noise:{floor,beyond,drift}};
    const e=evaluate(model,test);
    table.push([score(e).toFixed(2),ridge,floor,JSON.stringify(e)]);
    if(!best||score(e)<score(best.e))best={ridge,model,e};
  }
table.sort((a,b)=>a[0]-b[0]);console.log(table.slice(0,8).map(r=>r.join("  ")).join("\n"));
console.log({hands:samples.length,clean:clean.length,train:train.length,test:test.length,
  beyondSamples:extra.length,jitter:+jitter.toFixed(4),inlier:+inlier.toFixed(4),drift:+drift.toFixed(3),beyond:+beyond.toFixed(3),ridge:best.ridge,
  noise:best.model.noise},'\nheld-out mean angular error (deg)',best.e);

// The shipped prior uses every clean frame with the selected constants.
const final={...gaussian(clean.map(s=>s.z),best.ridge),length,noise:best.model.noise};
if(flag==='--write'){
  const r=x=>+x.toPrecision(6);
  const json=JSON.stringify({mu:final.mu.map(r),prec:final.prec.map(r),
    length:{log:log.map(r),spread:spread.map(r),inlier:r(inlier),outlier:r(outlier)},
    noise:Object.fromEntries(Object.entries(final.noise).map(([k,v])=>[k,r(v)]))});
  const text=fs.readFileSync(SOURCE,'utf8');
  const a=text.indexOf('  // PRIOR-BEGIN\n'),b=text.indexOf('  // PRIOR-END');
  if(a<0||b<a)throw new Error('PRIOR markers not found');
  fs.writeFileSync(SOURCE,text.slice(0,a)+'  // PRIOR-BEGIN\n  const PRIOR='+json+';\n'+text.slice(b));
  console.log('wrote',SOURCE);
}
