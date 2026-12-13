// A portable performer profile. All distances are dimensionless. Character
// mesh positions and texture names belong in FaceSurface, never in this file.
const FaceProfile=(()=>{
  'use strict';
  const {abs,min,max,hypot}=Math;
  const clamp=(x,lo=-1,hi=1)=>min(hi,max(lo,x));
  const dirs=[[0,0],[-1,0],[1,0],[0,1],[0,-1]];
  const cross=(a,b)=>a[0]*b[1]-a[1]*b[0];
  const delta=(a,b)=>[a[0]-b[0],a[1]-b[1]];
  const median=values=>values.sort((a,b)=>a-b)[values.length>>1];
  function aligned(v,i){
    const d=dirs[i],along=v[0]*d[0]+v[1]*d[1];
    // Reject reversed, almost parallel or low-excursion basis vectors.
    return along>=(i<=2?7:4)&&abs(cross(v,d))<.78*along;
  }
  function valid(points){
    return Array.isArray(points)&&points.length===5&&points.every((p,i)=>
      Array.isArray(p)&&p.length===2&&p.every(v=>Number.isFinite(v)&&abs(v)<=220)&&
      (i?aligned(delta(p,points[0]),i):hypot(...p)<75));
  }
  function clean(input){
    const out=FaceCalibration.clean(input);
    if(!out)return null;
    if(Object.hasOwn(input,'gaze')){
      if(!valid(input.gaze))return null;
      out.gaze=input.gaze.map(p=>[p[0],p[1]]);
    }
    return out;
  }

  // Four triangles share their axes at the measured centre. Different eye
  // travel left/right or up/down is retained. The affine solve corrects
  // cross-axis leakage, with bounded gain for small measured excursions.
  function gazeMap(points){
    if(!valid(points))return null;
    const v=points.map(p=>delta(p,points[0]));
    const sectors=[];
    for(const i of [1,2])for(const j of [3,4]){
      const a=v[i],b=v[j],det=cross(a,b);
      const gx=dirs[i][0]*min(88,3.5*abs(a[0])),gy=dirs[j][1]*min(88,4*abs(b[1]));
      sectors.push({a,b,det,gx,gy});
    }
    const [cx,cy]=points[0];
    return (x,y)=>{
      const p=[x-cx,y-cy];
      for(const {a,b,det,gx,gy} of sectors){
        const u=cross(p,b)/det,w=cross(a,p)/det;
        if(u>=-1e-6&&w>=-1e-6)return [clamp(u*gx,-100,100),clamp(w*gy,-100,100)];
      }
      return [0,0];
    };
  }

  function sight(){
    const points=[];
    let samples=[],previous=-Infinity,seen=-Infinity;
    const status=(hint,progress=0)=>({index:points.length,hint,progress,points:points.length===5?points:null});
    const reject=hint=>{samples=[];return status(hint)};
    function update(debug,present,t){
      if(points.length===5)return status('视线校准完成',1);
      if(!Number.isFinite(t)||t<=previous)return status('等待新的识别帧');
      if(t-previous>220){samples=[];seen=t}
      previous=t;
      const {raw:r,off,bs,geo}=debug;
      if(!present||!geo.iris||!geo.ear)return reject('没有看清虹膜，请让双眼完整入镜');
      if(max(bs.eyeBlinkLeft,bs.eyeBlinkRight)>.45||min(r.earL,r.earR)<.12)
        return reject('睁开双眼，再看圆点');
      if(abs(r.yaw-off.yaw)>5||abs(r.pitch-off.pitch)>5||abs(r.roll-off.roll)>5)
        return reject('头部保持正对，只移动眼睛');
      const x=r.gazeX-off.gazeX,y=r.gazeY-off.gazeY,i=points.length;
      if(!Number.isFinite(x+y)||abs(x)>220||abs(y)>220)return reject('等待有效视线');
      if(t-seen<300)return status('看向圆点');
      if(i?!aligned(delta([x,y],points[0]),i):hypot(x,y)>=75)
        return reject(i?'头部不动，将视线移到圆点':'请看正中，必要时重新校准正脸');
      if(!samples.length||t-samples.at(-1).t>=8)samples.push({t,x,y});
      while(samples.length>1&&t-samples[0].t>650)samples.shift();
      const mx=median(samples.map(q=>q.x)),my=median(samples.map(q=>q.y));
      const spread=median(samples.map(q=>hypot(q.x-mx,q.y-my)));
      if(spread>4.5)return reject('请把视线稳定在圆点上');
      const fraction=min(1,(t-samples[0].t)/420,samples.length/10);
      if(fraction<1)return status('保持注视',fraction);
      if(i&&!aligned(delta([mx,my],points[0]),i))return reject('请重新注视圆点');
      points.push([mx,my]);samples=[];seen=t;
      return points.length===5?status('视线校准完成',1):status('看向下一个圆点');
    }
    return {update};
  }

  // Cubism IDs use the model's own left/right. A mirrored human left is on
  // screen left, i.e. the illustrated character's right. Angles and gaze
  // have already been mirrored in Tracking. Use this adapter for other rigs.
  function parameters(sample){
    if(!sample)return null;
    const f=sample.face||{};
    const range=(v,lo=0,hi=1)=>clamp(Number.isFinite(v)?v:0,lo,hi);
    return {
      ParamAngleX:range(sample.yaw,-30,30),ParamAngleY:range(sample.pitch,-30,30),
      ParamAngleZ:range(sample.roll,-30,30),ParamEyeBallX:range(sample.gazeX/100,-1,1),
      ParamEyeBallY:range(sample.gazeY/100,-1,1),
      ParamEyeLOpen:1-range(f.blinkRight??f.blink),ParamEyeROpen:1-range(f.blinkLeft??f.blink),
      ParamBrowLY:range(f.browRight??f.brow_up,-1,1),ParamBrowRY:range(f.browLeft??f.brow_up,-1,1),
      ParamMouthOpenY:range(f.mouth),ParamMouthForm:range(f.smile)-range(f.pout),
      ParamCheek:range(f.cheek)
    };
  }
  return {clean,gazeMap,sight,parameters};
})();
