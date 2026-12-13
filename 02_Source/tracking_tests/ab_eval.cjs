// Offline A/B of tracking.js versions on recorded FaceLandmarker output.
// usage: node ab_eval.cjs raw.json versionA.js versionB.js
const fs=require('fs'),vm=require('vm');
const [,,rawFile,...versions]=process.argv;
const raw=JSON.parse(fs.readFileSync(rawFile,'utf8'));
function load(file){const ctx={Math,Number,Object,Array,JSON,console};vm.createContext(ctx);
  vm.runInContext(fs.readFileSync(file,'utf8')+';this.Tracking=Tracking;',ctx);return ctx.Tracking;}
function result(f){
  if(!f.lm)return {faceLandmarks:[],faceBlendshapes:[],facialTransformationMatrixes:[]};
  const L=[];for(let i=0;i<f.lm.length;i+=3)L.push({x:f.lm[i],y:f.lm[i+1],z:f.lm[i+2]});
  return {faceLandmarks:[L],faceBlendshapes:[{categories:f.bs.map(([n,s])=>({categoryName:n,score:s}))}],
    facialTransformationMatrixes:[{data:f.m}]};
}
// Reference head yaw: the raw (unfiltered) matrix angle, zero-phase smoothed.
const deg=r=>r*180/Math.PI;
const refYaw=raw.frames.map(f=>f.m?-deg(Math.atan2(f.m[8],f.m[10])):NaN);
function zsmooth(a,w){return a.map((_,i)=>{let s=0,n=0;for(let j=i-w;j<=i+w;j++)if(Number.isFinite(a[j])){s+=a[j];n++}return n?s/n:NaN})}
const ref=zsmooth(refYaw,2);
const sd=a=>{const b=a.filter(Number.isFinite),m=b.reduce((x,y)=>x+y,0)/b.length;return Math.sqrt(b.reduce((x,y)=>x+(y-m)**2,0)/b.length)};
const d2=a=>a.slice(2).map((x,i)=>x-2*a[i+1]+a[i]);
function lag(out){ // frames that best align output with the reference (positive = output late)
  let best=0,err=1e9;const m=ref.filter(Number.isFinite).reduce((a,b)=>a+b,0)/ref.filter(Number.isFinite).length;
  for(let k=-4;k<=10;k++){let e=0,n=0;
    for(let i=40;i<out.length-12;i++){const r=ref[i-k];if(Number.isFinite(r)&&Number.isFinite(out[i])){e+=(out[i]-(r-m)-0)**2;n++}}
    // compare against offset-free reference: subtract means
    e/=n; if(e<err){err=e;best=k}}
  return best;
}
const rows=[];
for(const file of versions){
  const T=load(file),tr=T.create({aspect:raw.w/raw.h});
  const o={yaw:[],gx:[],gy:[],mouth:[],blink:[],smile:[],u:[],present:[]};
  for(const f of raw.frames){const r=tr.update(result(f),f.t);
    o.yaw.push(r?r.yaw:NaN);o.gx.push(r?r.gazeX:NaN);o.gy.push(r?r.gazeY:NaN);
    o.mouth.push(r?r.face.mouth:0);o.blink.push(r?r.face.blink:0);o.smile.push(r?r.face.smile:0);o.u.push(r?r.face.u:0);}
  // Align output and reference means after calibration (offsets differ).
  const s=60,yo=o.yaw.slice(s),yr=ref.slice(s);
  const my=yo.filter(Number.isFinite).reduce((a,b)=>a+b,0)/yo.filter(Number.isFinite).length;
  const mr=yr.filter(Number.isFinite).reduce((a,b)=>a+b,0)/yr.filter(Number.isFinite).length;
  let best=0,err=1e9;
  for(let k=-4;k<=10;k++){let e=0,n=0;
    for(let i=s+12;i<o.yaw.length-12;i++){const r=ref[i-k];if(Number.isFinite(r)&&Number.isFinite(o.yaw[i])){e+=((o.yaw[i]-my)-(r-mr))**2;n++}}
    e/=n;if(e<err){err=e;best=k}}
  const events=a=>{let c=0,on=false;for(const x of a){if(!on&&x>.6){c++;on=true}else if(on&&x<.3)on=false}return c};
  const share=(a,t)=>a.filter(x=>x>t).length/a.length;
  rows.push({version:file.split('/').pop(),
    'yaw jitter (deg/frame²)':+sd(d2(o.yaw.slice(s))).toFixed(3),
    'yaw lag (ms)':Math.round(best*1000/30),'yaw rms err':+Math.sqrt(err).toFixed(2),
    'gazeX jitter':+sd(d2(o.gx.slice(s))).toFixed(2),'gazeX range sd':+sd(o.gx.slice(s)).toFixed(1),
    'gazeY jitter':+sd(d2(o.gy.slice(s))).toFixed(2),
    'blinks':events(o.blink),'mouth>0.1':+share(o.mouth,.1).toFixed(2),'mouth max':+Math.max(...o.mouth).toFixed(2),
    'smile>0.3':+share(o.smile,.3).toFixed(2),'u>0.2':+share(o.u,.2).toFixed(2)});
}
console.table(rows);
