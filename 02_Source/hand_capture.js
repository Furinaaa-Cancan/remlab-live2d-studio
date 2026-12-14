// Retarget the measured palm and 15 finger bones to the character's lengths.
// Handedness selects an arm. Mirroring changes the coordinate system only.
// All distances here are either ratios or local drawing units.
const HandMapping=(()=>{
  'use strict';
  const roots=[1,5,9,13,17];
  const clamp=(x,a,b)=>Math.max(a,Math.min(b,x));
  const sub=(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]];
  const add=(a,b,k=1)=>[a[0]+k*b[0],a[1]+k*b[1],a[2]+k*b[2]];
  const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2];
  const length=a=>Math.hypot(...a);
  const unit=a=>{const m=length(a);return m>1e-8?a.map(x=>x/m):null};
  const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
  function basis(forward,width){
    const y=unit(forward),z=y&&unit(cross(width,y));
    return z?[cross(y,z),y,z]:null;
  }
  const palm=q=>basis(sub(q[9],q[0]),sub(q[5],q[17]));
  const local=(axes,p)=>axes.map(a=>dot(a,p));
  const global=(axes,p)=>[0,1,2].map(i=>axes[0][i]*p[0]+axes[1][i]*p[1]+axes[2][i]*p[2]);

  // Exponential damping on the unit sphere, measured in palm space. A wrist
  // rotation must not itself bend a finger. Larger changes have less lag.
  function filterDir(a,b,dt,base=15,gain=110){
    if(!a||dt>.16)return b;
    const r=length(sub(a,b));
    const k=1-Math.exp(-dt*(base+gain*r));
    return unit(add(a,sub(b,a),k))||b;
  }
  // The image correction pulls each phalanx back to this frame's tracked
  // points and so reintroduces their per-frame jitter. A second, slower
  // damping of the corrected directions halves it on recorded tracking
  // (joint jitter 8.4 to 4.3 degrees) for about 0.3 degrees of added lag on
  // simulated motion (tracking_tests/compare_smoothing.cjs).
  const SETTLE={base:20,gain:30};

  // A side-on hand can lose the sign of its width for a single image.
  // Preserve the aiming direction and unwrap roll around that direction.
  function filterPalm(from,to,dt){
    if(!from||dt>.16)return to;
    const y=filterDir(from[1],to[1],dt);
    const old=basis(y,from[0]),next=basis(y,to[0]);
    if(!old||!next)return to;
    const angle=Math.atan2(dot(next[0],old[2]),dot(next[0],old[0]));
    const k=1-Math.exp(-dt*(15+110*Math.abs(angle)));
    const step=clamp(k*angle,-20*dt,20*dt);
    const radial=add(old[0].map(x=>Math.cos(step)*x),old[2],Math.sin(step));
    return basis(y,radial);
  }

  // World depth and image XY agree best on a broadside palm. In a tray
  // pose or a finger pointing towards the camera, perspective projects
  // depth onto image XY. Treating it as lateral motion bends a straight ray.
  function measure(hand,aspect){
    const metric=hand.world.map(p=>[-p.x,p.y,p.z]);
    const raw=metric.map(p=>sub(p,metric[0]));
    const axes=palm(raw);
    if(!axes)return null;
    const image=hand.raw.map(p=>[-p.x,p.y/aspect,p.z]);
    let xy=0,xx=0;
    for(const j of roots){
      const w=raw[j],p=sub(image[j],image[0]);
      xy+=w[0]*p[0]+w[1]*p[1];xx+=w[0]*w[0]+w[1]*w[1];
    }
    if(xx<1e-8||xy<=0)return raw;
    const factor=xx/xy;
    const frontal=clamp((Math.abs(axes[2][2])-.06)/.31,0,1);
    for(const base of roots){
      for(let i=base;i<=base+3;i++){
        const parent=i===base?0:i-1;
        const ray=sub(metric[i],metric[parent]);
        const screen=sub(image[i],image[parent]);
        const visible=1-ray[2]*ray[2]/Math.max(1e-12,dot(ray,ray));
        const dx=screen[0]*factor-ray[0],dy=screen[1]*factor-ray[1];
        const close=1+16*(dx*dx+dy*dy)/Math.max(1e-12,dot(ray,ray));
        const gain=i===base?frontal:
          frontal*Math.min(1,visible*1.6)+(1-frontal)*visible/close;
        const fused=ray.map((v,k)=>v+(screen[k]*factor-v)*gain*(k===2 ? .17 : .63));
        raw[i]=add(raw[parent],fused);
      }
    }
    return raw;
  }

  // Rotate v about a unit axis (Rodrigues).
  function rotate(v,axis,angle){
    const c=Math.cos(angle),s=Math.sin(angle),k=dot(axis,v)*(1-c),x=cross(axis,v);
    return v.map((u,i)=>u*c+x[i]*s+axis[i]*k);
  }

  // Finger pose. Each of the 15 phalanges is two swing angles relative to
  // its parent phalanx, or to the palm's forward axis for the first one.
  // Three sources are fused by their precision, and none is switched off:
  //  - this frame's measured direction. Its precision is the probability
  //    that the phalanx is a normal observation times (length / end-point
  //    error)^2. The probability compares the log of its length over the
  //    palm width with a fitted mixture: a Gaussian for normal phalanges
  //    and a uniform for squashed or stretched ones. The end-point error is
  //    a floor plus the distance the points were extrapolated beyond the
  //    image. A squashed phalanx therefore carries almost no weight;
  //  - the previous estimate of the same track, whose error grows with time;
  //  - a Gaussian over all 30 angles, fitted to clean tracking. It couples
  //    the joints of one finger strongly and neighbouring fingers weakly, so
  //    a weak phalanx is filled in from the phalanges it moves with.
  // The prior and the noise constants are written by
  // tracking_tests/fit_hand_prior.cjs from recorded tracking. Do not edit.
  // PRIOR-BEGIN
  const PRIOR={"mu":[-0.0204996,0.44881,0.0180282,-0.287091,-0.0119642,-0.0695149,0.0012414,0.120617,0.0530175,0.10914,-0.0169962,-0.162587,0.0895216,-0.10098,0.0514159,0.0791679,0.0445482,0.162498,0.127727,-0.198591,0.051512,0.183469,0.0165634,0.112246,0.145714,-0.277361,0.0655153,0.25145,0.0578817,0.154221],"prec":[11.816,0.353943,0.762791,-0.43592,-0.385938,-0.319178,0.111925,0.543581,0.0455863,0.684862,-1.22229,-0.152291,-0.930083,0.546059,-0.886277,-1.06081,0.578579,-0.647998,-0.81133,-0.134852,-0.504919,0.608831,0.491649,-0.139645,-1.25664,-0.569905,-0.0571018,-1.01734,-0.800061,-0.0275164,0.353943,12.0744,-0.1892,-1.11211,0.102003,-2.23738,0.584764,-0.573177,0.363723,0.107484,-0.380688,-0.810151,0.322848,-2.11172,-0.587173,-0.182585,0.582885,-0.239062,0.50335,-2.25333,-0.634742,-1.08905,0.383443,1.3163,-0.74263,2.55031,-0.315205,0.380115,0.441969,0.411715,0.762791,-0.1892,16.2581,-0.639237,1.14652,0.845014,-0.938247,-1.10472,2.28505,-0.840732,-1.44468,-0.590457,0.29957,0.878845,-1.6968,-0.552339,0.55979,0.416115,-0.565717,-0.322893,0.892537,0.660622,-0.723143,-1.08652,0.665621,0.147142,-0.35279,-0.444728,-0.0881459,0.180681,-0.43592,-1.11211,-0.639237,14.0018,0.266935,-2.62579,-0.70857,0.0887627,0.845375,-0.0898041,-0.0868719,-1.40044,0.484217,-0.657658,-1.05868,-1.79037,-0.347837,0.748438,-0.0525995,-1.77445,-0.205168,0.197722,-0.303958,0.467028,0.464044,2.41639,0.12326,1.39753,0.986631,-0.187615,-0.385938,0.102003,1.14652,0.266935,17.3929,0.744424,-0.0809206,0.328204,-0.592311,0.51549,-0.483466,0.871671,0.0680832,-0.639992,0.28788,0.140586,-0.450242,-0.710218,1.83788,0.349653,0.0889131,-0.618087,0.746166,0.33597,0.26764,1.14962,-0.323504,0.371394,0.155286,1.30019,-0.319178,-2.23738,0.845014,-2.62579,0.744424,13.223,-0.412115,-1.66563,0.191905,0.628141,0.223174,-0.223488,-0.512789,-1.71476,0.208131,1.28522,-0.179512,-1.18051,-0.199823,0.55732,0.188966,0.318271,-0.0350467,-0.224417,0.644797,1.58233,-0.298461,0.580758,0.164562,-0.107825,0.111925,0.584764,-0.938247,-0.70857,-0.0809206,-0.412115,9.79017,0.107174,-1.9564,-0.477505,-0.616115,-0.759058,-4.76146,-0.19931,-0.120141,0.667945,-0.230152,0.817418,-0.855671,-0.368976,1.04471,-0.249626,-0.36356,0.326555,-1.08096,0.0697082,-0.162949,0.126167,0.622426,0.165049,0.543581,-0.573177,-1.10472,0.0887627,0.328204,-1.66563,0.107174,11.2333,-0.875893,0.41573,0.580728,1.48104,0.722942,-4.81192,0.352706,0.132745,-0.202047,0.835871,0.0620451,-1.27552,0.119327,0.560725,-0.220377,-0.369698,-0.724864,1.30147,-0.236875,-0.436317,0.720256,0.431725,0.0455863,0.363723,2.28505,0.845375,-0.592311,0.191905,-1.9564,-0.875893,8.03827,-0.32284,-0.0265843,-0.417094,-0.604443,-0.106732,-3.99109,0.345289,-1.37251,0.455463,1.23667,-0.0925327,-0.471458,-0.259992,-0.40732,0.16709,0.315202,0.259231,-0.321159,0.540956,-0.126414,-0.159999,0.684862,0.107484,-0.840732,-0.0898041,0.51549,0.628141,-0.477505,0.41573,-0.32284,13.7066,-0.0780076,1.90604,0.0874024,-1.71227,0.305182,-4.11348,-0.35826,-1.43541,-0.511795,-0.310265,-0.0834864,-0.753679,1.21653,-1.82379,0.414067,0.00926381,-0.168601,-1.38397,-0.0823671,0.366393,-1.22229,-0.380688,-1.44468,-0.0868719,-0.483466,0.223174,-0.616115,0.580728,-0.0265843,-0.0780076,7.70645,-0.803349,1.50327,-0.029211,-2.91446,0.486333,0.767671,-0.013352,-0.552668,-0.319971,0.0911543,-0.181775,-0.39604,-0.503932,1.26171,-0.637591,-0.584029,0.123532,-1.56641,-0.107255,-0.152291,-0.810151,-0.590457,-1.40044,0.871671,-0.223488,-0.759058,1.48104,-0.417094,1.90604,-0.803349,14.1754,0.283758,1.27899,0.875802,-1.98398,-0.243095,-0.302249,0.226019,-0.6399,0.386964,-0.389982,-0.14733,0.155331,0.646198,1.17848,-1.03341,0.262972,0.312168,0.585695,-0.930083,0.322848,0.29957,0.484217,0.0680832,-0.512789,-4.76146,0.722942,-0.604443,0.0874024,1.50327,0.283758,13.572,-0.99775,-2.48607,-1.123,-1.79775,-1.01686,-4.77995,0.59815,1.3,0.648771,0.839246,1.58021,-0.954774,0.372416,0.301579,0.400809,-0.439072,0.222201,0.546059,-2.11172,0.878845,-0.657658,-0.639992,-1.71476,-0.19931,-4.81192,-0.106732,-1.71227,-0.029211,1.27899,-0.99775,17.7089,0.584298,0.0144822,-0.253908,-0.507841,0.780783,-6.45322,-0.353465,0.9937,-0.118156,0.414044,0.528099,-1.54474,0.289477,0.239629,-0.35536,0.170866,-0.886277,-0.587173,-1.6968,-1.05868,0.28788,0.208131,-0.120141,0.352706,-3.99109,0.305182,-2.91446,0.875802,-2.48607,0.584298,10.3151,-0.427481,-0.936348,-0.436248,-0.654374,0.533362,-1.60511,0.244104,-0.331634,-1.12622,1.14492,-0.0346438,-0.123375,-0.842934,-0.910558,0.625338,-1.06081,-0.182585,-0.552339,-1.79037,0.140586,1.28522,0.667945,0.132745,0.345289,-4.11348,0.486333,-1.98398,-1.123,0.0144822,-0.427481,12.0743,-0.124813,1.38299,0.565167,-1.16702,-0.30815,-2.66853,-1.0065,-0.574063,0.860274,-0.343093,0.610713,0.22029,-0.336643,-0.484388,0.578579,0.582885,0.55979,-0.347837,-0.450242,-0.179512,-0.230152,-0.202047,-1.37251,-0.35826,0.767671,-0.243095,-1.79775,-0.253908,-0.936348,-0.124813,7.36977,0.681755,-0.0291572,0.160507,-0.292944,1.05606,-3.67755,-0.658769,0.408287,-0.347819,0.44571,-1.20143,0.414441,-0.470965,-0.647998,-0.239062,0.416115,0.748438,-0.710218,-1.18051,0.817418,0.835871,0.455463,-1.43541,-0.013352,-0.302249,-1.01686,-0.507841,-0.436248,1.38299,0.681755,8.39279,0.286282,-0.402478,-0.498454,-0.794215,-1.1763,-4.17438,0.402999,-0.162713,0.36158,-1.31537,-0.142362,-0.893829,-0.81133,0.50335,-0.565717,-0.0525995,1.83788,-0.199823,-0.855671,0.0620451,1.23667,-0.511795,-0.552668,0.226019,-4.77995,0.780783,-0.654374,0.565167,-0.0291572,0.286282,15.112,-0.136002,-0.898425,-0.23539,-1.30897,-0.845284,-8.19044,-0.532846,-0.827709,0.633686,-0.389396,-0.642976,-0.134852,-2.25333,-0.322893,-1.77445,0.349653,0.55732,-0.368976,-1.27552,-0.0925327,-0.310265,-0.319971,-0.6399,0.59815,-6.45322,0.533362,-1.16702,0.160507,-0.402478,-0.136002,17.0133,0.835647,-1.52472,-0.334468,0.924102,-0.442979,-7.46162,-0.554379,0.419912,-0.368055,1.20086,-0.504919,-0.634742,0.892537,-0.205168,0.0889131,0.188966,1.04471,0.119327,-0.471458,-0.0834864,0.0911543,0.386964,1.3,-0.353465,-1.60511,-0.30815,-0.292944,-0.498454,-0.898425,0.835647,8.03868,-0.41839,-0.976087,-0.644877,-1.45044,-0.304704,-5.43584,0.289915,-0.0252073,-0.129743,0.608831,-1.08905,0.660622,0.197722,-0.618087,0.318271,-0.249626,0.560725,-0.259992,-0.753679,-0.181775,-0.389982,0.648771,0.9937,0.244104,-2.66853,1.05606,-0.794215,-0.23539,-1.52472,-0.41839,7.90446,-0.808857,0.391649,-0.28,-0.567356,-0.142155,-2.61113,0.0846621,-0.590025,0.491649,0.383443,-0.723143,-0.303958,0.746166,-0.0350467,-0.36356,-0.220377,-0.40732,1.21653,-0.39604,-0.14733,0.839246,-0.118156,-0.331634,-1.0065,-3.67755,-1.1763,-1.30897,-0.334468,-0.976087,-0.808857,12.4607,0.241845,-0.833153,-0.248444,0.266236,0.692101,-2.36157,-0.752423,-0.139645,1.3163,-1.08652,0.467028,0.33597,-0.224417,0.326555,-0.369698,0.16709,-1.82379,-0.503932,0.155331,1.58021,0.414044,-1.12622,-0.574063,-0.658769,-4.17438,-0.845284,0.924102,-0.644877,0.391649,0.241845,12.5596,-0.140944,0.868997,1.21387,0.507232,1.11457,-1.4971,-1.25664,-0.74263,0.665621,0.464044,0.26764,0.644797,-1.08096,-0.724864,0.315202,0.414067,1.26171,0.646198,-0.954774,0.528099,1.14492,0.860274,0.408287,0.402999,-8.19044,-0.442979,-1.45044,-0.28,-0.833153,-0.140944,11.2575,0.240534,0.243631,-0.466717,-0.905331,0.319786,-0.569905,2.55031,0.147142,2.41639,1.14962,1.58233,0.0697082,1.30147,0.259231,0.00926381,-0.637591,1.17848,0.372416,-1.54474,-0.0346438,-0.343093,-0.347819,-0.162713,-0.532846,-7.46162,-0.304704,-0.567356,-0.248444,0.868997,0.240534,9.12919,0.409815,-0.408911,0.535321,-0.137693,-0.0571018,-0.315205,-0.35279,0.12326,-0.323504,-0.298461,-0.162949,-0.236875,-0.321159,-0.168601,-0.584029,-1.03341,0.301579,0.289477,-0.123375,0.610713,0.44571,0.36158,-0.827709,-0.554379,-5.43584,-0.142155,0.266236,1.21387,0.243631,0.409815,8.07663,0.464315,-1.28482,0.302852,-1.01734,0.380115,-0.444728,1.39753,0.371394,0.580758,0.126167,-0.436317,0.540956,-1.38397,0.123532,0.262972,0.400809,0.239629,-0.842934,0.22029,-1.20143,-1.31537,0.633686,0.419912,0.289915,-2.61113,0.692101,0.507232,-0.466717,-0.408911,0.464315,7.46017,-0.308166,1.07864,-0.800061,0.441969,-0.0881459,0.986631,0.155286,0.164562,0.622426,0.720256,-0.126414,-0.0823671,-1.56641,0.312168,-0.439072,-0.35536,-0.910558,-0.336643,0.414441,-0.142362,-0.389396,-0.368055,-0.0252073,0.0846621,-2.36157,1.11457,-0.905331,0.535321,-1.28482,-0.308166,8.81771,-0.361337,-0.0275164,0.411715,0.180681,-0.187615,1.30019,-0.107825,0.165049,0.431725,-0.159999,0.366393,-0.107255,0.585695,0.222201,0.170866,0.625338,-0.484388,-0.470965,-0.893829,-0.642976,1.20086,-0.129743,-0.590025,-0.752423,-1.4971,0.319786,-0.137693,0.302852,1.07864,-0.361337,10.5976],"length":{"log":[-0.847048,-0.819168,-1.03742,-0.847918,-1.22702,-1.20253,-0.72956,-1.0873,-1.17127,-0.883608,-1.16643,-1.29793,-1.16211,-1.37857,-1.5643],"spread":[0.124915,0.141949,0.194529,0.206219,0.249893,0.31091,0.213027,0.22738,0.309826,0.23409,0.24373,0.280734,0.325551,0.271725,0.317936],"inlier":0.992299,"outlier":0.0943696},"noise":{"floor":0.011,"beyond":1.24304,"drift":8.27392}};
  // PRIOR-END
  const FORWARD=[0,1,0],LATERAL=[1,0,0],ANGLES=30;
  function swingBasis(p){
    const a=unit(add(LATERAL,p,-dot(LATERAL,p)))||unit(add([0,0,1],p,-p[2]));
    return [a,cross(p,a)];
  }
  function toSwing(p,d){
    const c=cross(p,d),s=length(c);
    if(s<1e-9)return [0,0];
    const [a,b]=swingBasis(p),k=Math.atan2(s,dot(p,d))/s;
    return [dot(c,a)*k,dot(c,b)*k];
  }
  function fromSwing(p,w){
    const [a,b]=swingBasis(p),axis=add(a.map(v=>v*w[0]),b,w[1]),angle=length(axis);
    return angle<1e-9?p:rotate(p,axis.map(v=>v/angle),angle);
  }
  // Phalanx k=3*finger+j runs from point roots[finger]+j to the next point.
  function phalanges(raw,frame,hand,aspect){
    const width=(length(sub(raw[5],raw[17]))+length(raw[9]))*.5;
    let beyond=()=>0;
    if(hand.points){
      const p=hand.points.map(v=>[v.x,v.y/aspect]),h=1/aspect;
      const d=(i,j)=>Math.hypot(p[i][0]-p[j][0],p[i][1]-p[j][1]);
      const size=Math.max(d(0,9),d(5,17),1e-6);
      beyond=j=>Math.hypot(Math.max(0,-p[j][0],p[j][0]-1),Math.max(0,-p[j][1],p[j][1]-h))/size;
    }
    const dirs=[],sizes=[],far=[];
    for(const root of roots)for(let i=root+1;i<=root+3;i++){
      const ray=sub(raw[i],raw[i-1]);
      dirs.push(unit(local(frame,ray)));
      sizes.push(length(ray)/width);
      far.push(Math.max(beyond(i),beyond(i-1)));
    }
    return {dirs,sizes,far};
  }
  // Probability that a phalanx of this length ratio is a normal observation.
  function normal(model,k,size){
    const {log,spread,inlier,outlier}=model.length,z=(Math.log(Math.max(size,1e-4))-log[k])/spread[k];
    const p=inlier*Math.exp(-.5*z*z)/(spread[k]*Math.sqrt(2*Math.PI));
    return p/(p+(1-inlier)*outlier);
  }
  // Measured relative swings (30) and their precisions, in radians.
  function measured(f,model){
    const {floor,beyond}=model.noise,z=Array(ANGLES).fill(0),w=Array(ANGLES).fill(0);
    for(let g=0;g<5;g++){
      let parent=FORWARD,error=0;
      for(let j=0;j<3;j++){
        const k=3*g+j,d=f.dirs[k];
        if(!d||!parent){parent=null;continue}
        const p=normal(model,k,f.sizes[k]);
        // Variance of the direction alone, and of it relative to its parent.
        const own=((floor+beyond*f.far[k])/Math.max(f.sizes[k],1e-4))**2/Math.max(p,1e-12);
        const s=toSwing(parent,d);
        z[2*k]=s[0];z[2*k+1]=s[1];w[2*k]=w[2*k+1]=1/(own+error);
        parent=d;error=own;
      }
    }
    return {z,w};
  }
  function cholesky(A,n){
    const L=new Float64Array(n*n);
    for(let i=0;i<n;i++)for(let j=0;j<=i;j++){
      let s=A[i*n+j];
      for(let k=0;k<j;k++)s-=L[i*n+k]*L[j*n+k];
      L[i*n+j]=i===j?Math.sqrt(Math.max(s,1e-12)):s/L[j*n+j];
    }
    return L;
  }
  function solveL(L,b,n){
    const y=Float64Array.from(b);
    for(let i=0;i<n;i++){for(let k=0;k<i;k++)y[i]-=L[i*n+k]*y[k];y[i]/=L[i*n+i]}
    for(let i=n-1;i>=0;i--){for(let k=i+1;k<n;k++)y[i]-=L[k*n+i]*y[k];y[i]/=L[i*n+i]}
    return y;
  }
  // Posterior mean and per-angle variance given the measurement, the
  // previous estimate (or null) and the time since it, in seconds.
  function estimate(f,prev,dt,model=PRIOR){
    const n=ANGLES,A=Float64Array.from(model.prec),r=new Float64Array(n);
    for(let i=0;i<n;i++)for(let j=0;j<n;j++)r[i]+=model.prec[i*n+j]*model.mu[j];
    const m=measured(f,model);
    for(let i=0;i<n;i++){A[i*n+i]+=m.w[i];r[i]+=m.z[i]*m.w[i]}
    if(prev)for(let i=0;i<n;i++){
      const v=prev.v[i]+model.noise.drift*dt;
      A[i*n+i]+=1/v;r[i]+=prev.z[i]/v;
    }
    const L=cholesky(A,n),z=Array.from(solveL(L,r,n)),v=Array(n);
    for(let i=0;i<n;i++){const e=new Float64Array(n);e[i]=1;v[i]=solveL(L,e,n)[i]}
    return {z,v};
  }
  // Palm-space unit directions of the 15 phalanges for 30 swing angles.
  function directions(z){
    const out=[];
    for(let g=0;g<5;g++){
      let parent=FORWARD;
      for(let j=0;j<3;j++){
        const k=3*g+j;
        parent=fromSwing(parent,[z[2*k],z[2*k+1]]);
        out.push(parent);
      }
    }
    return out;
  }

  // One backward and forward reach. The fingertip constraint is continuous:
  // affected only by measured distances, never by a gesture or a pinch flag.
  function reach(q,tip,target,sizes){
    const root=q[tip-3];
    q[tip]=target;
    for(let i=tip;i>tip-2;i--){
      const d=unit(sub(q[i-1],q[i]));
      if(d)q[i-1]=add(q[i],d,sizes[i]);
    }
    q[tip-3]=root;
    for(let i=tip-2;i<=tip;i++){
      const d=unit(sub(q[i],q[i-1]));
      if(d)q[i]=add(q[i-1],d,sizes[i]);
    }
  }
  function contacts(q,raw,sizes,span){
    const m=length(raw[9]);
    for(let j=8;j<=20;j+=4){
      const observed=length(sub(raw[4],raw[j]))/m;
      const k=clamp((.30-observed)/.15,0,1);
      if(!k)continue;
      // Fingertip centres sit inside the glove surface. Keep a pad thickness
      // between them and close just the gap due to different bone lengths.
      const target=Math.max(span*.135,observed*span);
      for(let iter=0;iter<4;iter++){
        const v=sub(q[4],q[j]),dist=length(v);
        if(dist<1e-5)break;
        const move=.5*k*(dist-target)/dist;
        reach(q,4,add(q[4],v,-move),sizes);
        reach(q,j,add(q[j],v,move),sizes);
      }
    }
  }
  const turnZ=([x,y,z],angle)=>{
    const c=Math.cos(angle),s=Math.sin(angle);
    return [c*x-s*y,s*x+c*y,z];
  };
  const angleXY=([x,y],[u,v])=>Math.atan2(x*v-y*u,x*u+y*v);
  const planar=p=>Math.hypot(p[0],p[1]);

  // The camera overlay uses the tracked image points. The world estimate
  // supplies depth, but cannot replace those directions on a side-on hand.
  // Fit in square pixels, before the common torso/crop transform.
  function projectHand(q,hand,aspect,span){
    if(!hand.points)return;
    const p=hand.points.map(v=>[-v.x,v.y/aspect,0]);
    const scale=Math.max(...roots.slice(1).map(i=>planar(sub(p[i],p[0]))));
    if(!(scale>1e-6))return;
    const axis=sub(p[9],p[0]);
    const spin=angleXY(q[9],axis)*ease(planar(q[9])/(.33*span))*ease(planar(axis)/(.25*scale));
    const src=q.map(v=>turnZ(v,spin));
    for(const root of roots){
      const reliable=hand.fingers[(root-1)/4].reliable;
      const bones=[];
      for(let i=root;i<=root+3;i++){
        const base=i===root,parent=base?0:i-1;
        const ray=sub(src[i],src[parent]),image=sub(p[i],p[parent]);
        const confidence=ease((planar(image)/scale-.012)/(base ? .18 : .065));
        let turn=reliable?angleXY(ray,image)*confidence:0;
        // The middle knuckle is the palm axis. Permit limited spreading
        // at the other knuckles without detaching them from the glove.
        if(base){
          const limit=root===1 ? .27 : root===9 ? 0 : .052;
          turn=clamp(turn,-limit,limit);
        }
        const v=turnZ(ray,turn);
        bones.push(v);
        q[i]=add(q[parent],v);
      }
      if(!reliable)continue;
      // Different bone proportions can still move the tip off the observed
      // ray. Minimize its perpendicular error with two damped Jacobian
      // steps on the three phalanges, keeping each bone's length exact.
      const tip=root+3,target=sub(p[tip],p[0]),d=planar(target);
      const weight=ease((d/scale-.12)/.25)*ease(planar(q[tip])/(.45*span));
      if(!weight)continue;
      const normal=[-target[1]/d,target[0]/d,0];
      for(let k=0;k<2;k++){
        let denom=.009*span*span;
        for(let j=1;j<=3;j++){
          const v=bones[j];
          denom+=dot(v,v)-dot(normal,v)**2;
        }
        const step=clamp(weight*dot(q[tip],normal)/denom,-1.08/span,1.08/span);
        for(let j=1;j<=3;j++){
          const v=bones[j],size=length(v);
          const adjusted=unit(add(v,normal,-step*size*size));
          if(adjusted){
            const angle=angleXY(v,adjusted);
            bones[j]=turnZ(adjusted,clamp(angle,-.21,.21)-angle).map(x=>x*size);
          }
          q[root+j]=add(q[root+j-1],bones[j]);
        }
      }
    }
  }

  // A fist seen knuckles-on can read its palm roll either way from one
  // image to the next: the index and little knuckles swap depth, and the
  // wrong reading can repeat for a few images. A wrist does not turn that
  // fast. Hold the last output while the palm is more than FLIP.angle
  // (FLIP.rate rad/s over a longer gap) from the last accepted reading.
  // Accept the new orientation after FLIP.confirm ms of readings within
  // FLIP.agree of each other, or after FLIP.give ms of held readings.
  // A real 180 degree turn in 0.3 s moves at most 31 degrees per image at
  // 30 Hz, 61 at 15 Hz: never held.
  const FLIP={angle:50*Math.PI/180,rate:16,agree:40*Math.PI/180,confirm:150,give:400};
  const turned=(a,b)=>Math.acos(clamp((dot(a[0],b[0])+dot(a[1],b[1])+dot(a[2],b[2])-1)/2,-1,1));

  function skeleton(rest,model=PRIOR){
    const neutral=palm(rest),base=rest.map(p=>local(neutral,sub(p,rest[0])));
    const sizes=rest.map((p,i)=>i?length(sub(p,rest[i-1])):0);
    const span=length(base[9]);
    let frame,last,trackId,stamp=-Infinity,seen=-Infinity,heading=-Math.PI/2,pose=null;
    let accepted=null,candidate=null,holding=-Infinity;
    const previous=[],settled=[];
    return (hand,t,aspect)=>{
      const raw=measure(hand,aspect),axes=raw&&palm(raw);
      if(!axes||length(raw[9])<1e-4)return null;
      // Never smooth a newly acquired hand against another person's or
      // the opposite hand's previous orientation after a correction.
      const gap=trackId===hand.trackId?(t-seen)/1000:Infinity;
      trackId=hand.trackId;seen=t;
      if(gap>.16)accepted=null;
      // A flipped reading also inverts all phalanx directions: hold it all.
      if(accepted&&last&&turned(accepted,axes)>Math.max(FLIP.angle,FLIP.rate*gap)){
        if(!(holding>-Infinity))holding=t;
        if(candidate&&turned(candidate.axes,axes)<FLIP.agree)candidate.axes=axes;
        else candidate={axes,since:t};
        if(t-candidate.since<FLIP.confirm&&t-holding<FLIP.give)return last;
      }
      accepted=axes;candidate=null;holding=-Infinity;
      // Time since the last reading used, at most .16 s along one track.
      const dt=gap>.16?Infinity:Math.min((t-stamp)/1000,.16);
      stamp=t;
      frame=filterPalm(frame,axes,dt);
      const q=Array(21);q[0]=[0,0,0];
      const f=phalanges(raw,frame,hand,aspect);
      pose=estimate(f,dt<Infinity?pose:null,dt,model);
      const want=directions(pose.z);
      for(const root of roots){
        q[root]=global(frame,base[root]);
        for(let i=root+1;i<=root+3;i++){
          const last=dt<=.16?previous[i]:null;
          const dir=filterDir(last,want[3*(root-1)/4+i-root-1],dt);
          previous[i]=dir;
          q[i]=add(q[i-1],global(frame,dir),sizes[i]);
        }
      }
      projectHand(q,hand,aspect,span);
      for(const root of roots)for(let i=root+1;i<=root+3;i++){
        const d=unit(local(frame,sub(q[i],q[i-1])));
        if(!d)continue;
        const dir=filterDir(dt<=.16?settled[i]:null,d,dt,SETTLE.base,SETTLE.gain);
        settled[i]=dir;
        q[i]=add(q[i-1],global(frame,dir),sizes[i]);
      }
      if(!hand.edge)contacts(q,raw,sizes,span);
      // At the optical axis the projected heading is undefined. Bound its
      // angular velocity as it reappears and tell the arm how much is visible.
      const projection=Math.hypot(q[9][0],q[9][1])/span;
      const angle=Math.atan2(q[9][1],q[9][0]);
      if(dt>.16)heading=projection<.1?-Math.PI/2:angle;
      else{
        const delta=angle-heading;
        const maxTurn=dt*20*clamp((projection-.10)/.20,0,1);
        heading+=clamp(Math.atan2(Math.sin(delta),Math.cos(delta)),-maxTurn,maxTurn);
      }
      last={joints:q,direction:heading,projection};
      return last;
    };
  }

  const ease=x=>{x=clamp(x,0,1);return x*x*(3-2*x)};

  // Fit a local similarity from the visible face to the animated drawing.
  // Mirror X here, exactly as for the wrist. Nearby facial landmarks matter
  // most so a fingertip can slide over a cheek without snapping to a marker.
  function faceMap(face,surface,aspect){
    if(!surface||!face.points)return null;
    // Landmarks move with the face reference since they were seen: while
    // the shoulders carry a covered face, shift, scale and turn them with it.
    const {seen}=face,k=face.width/seen.width,c=Math.cos(face.turn),sn=Math.sin(face.turn);
    const carry=p=>{
      const x=p.x-seen.x,y=(p.y-seen.y)/aspect;
      return {x:face.x+k*(c*x-sn*y),y:face.y+k*(sn*x+c*y)*aspect,z:k*p.z};
    };
    const anchors=[];
    for(const key in surface){
      const p=face.points[key],[x,y]=surface[key];
      if(p&&Number.isFinite(p.x+p.y+x+y))anchors.push({p:carry(p),x,y,visible:1});
    }
    if(anchors.length<6)return null;
    // In a turned face the far temple can project onto an eye corner.
    // Taper the deeper anchor only when both lie on nearly the same ray.
    for(const a of anchors)for(const b of anchors){
      const depth=(a.p.z-b.p.z)/face.width;
      if(!(depth>.1))continue;
      const gap=Math.hypot(a.p.x-b.p.x,(a.p.y-b.p.y)/aspect)/face.width;
      a.visible=Math.min(a.visible,1-ease((depth-.1)/.18)*ease((.08-gap)/.06));
    }
    return p=>{
      let sw=0,sx=0,sy=0,tx=0,ty=0,r=0,c=0,s=0,near=Infinity;
      for(const {p:{x:u,y:v},x,y,visible} of anchors){
        const dx=(p.x-u)/face.width,dy=(v-p.y)/(aspect*face.width);
        const d=dx*dx+dy*dy,w=visible*(d+.00002)**-1.5;
        near=Math.min(near,d);
        sw+=w;sx+=w*dx;sy+=w*dy;tx+=w*x;ty+=w*y;
        r+=w*d;c+=w*(dx*x+dy*y);s+=w*(dx*y-dy*x);
      }
      const coverage=ease((.33-Math.sqrt(near))/.19);
      if(!coverage)return null;
      sx/=sw;sy/=sw;tx/=sw;ty/=sw;
      // A weak scale prior keeps the fit finite at overlapping lip points.
      const denom=r/sw-sx*sx-sy*sy+.0001;
      const a=(c/sw-sx*tx-sy*ty+.0001*244)/denom,b=(s/sw-sx*ty+sy*tx)/denom;
      return {x:tx-a*sx+b*sy,y:ty-b*sx-a*sy,coverage};
    };
  }

  // A fingertip constraint changes the wrist goal, never finger lengths.
  // One extended finger can land exactly. Several visible, extended fingers
  // share the least-squares translation of the whole hand.
  function alignTips(h,goal,project){
    let sum=0,dx=0,dy=0,weight=0,primary=null;
    // The tips of two upright palms can project over the eyes while the
    // palms meet below the chin. A broad open hand is not a poke.
    if(project&&h.fingers.slice(1).filter(f=>f.reliable&&f.curl<.4).length>=3)
      return {x:0,y:0,primary:null};
    if(project)for(let i=0;i<5;i++){
      const tip=4*i+4,f=h.fingers[i];
      if(!f.reliable)continue;
      const p=h.points[tip],to=project(p);
      if(!to)continue;
      const q=goal.joints;
      const reach=length(sub(q[tip],q[tip-3]));
      let arc=0;
      for(let j=tip-2;j<=tip;j++)arc+=length(sub(q[j],q[j-1]));
      const straight=ease((reach/arc-.66)/.27)*ease((.72-(f.curl??0))/.46);
      const influence=to.coverage*straight;
      // A bent knuckle can leave its distal bones straight while the tip
      // sits back against the palm. Prefer the digit that actually protrudes.
      const reachRatio=length(q[tip])/(length(q[tip-3])+arc);
      const w=influence**4*reachRatio**10;
      if(!w)continue;
      dx+=w*(to.x-goal.x-q[tip][0]);dy+=w*(to.y-goal.y-q[tip][1]);
      sum+=w;
      if(influence>weight){
        weight=influence;
        primary={tip,x:to.x,y:to.y,weight};
      }
    }
    return sum?{x:dx*weight/sum,y:dy*weight/sum,primary}:{x:0,y:0,primary:null};
  }

  // Palm length or knuckle width, whichever is larger, in image widths.
  function handSize(p,aspect){
    const d=(a,b)=>Math.hypot(p[a].x-p[b].x,(p[a].y-p[b].y)/aspect);
    return Math.max(d(0,9),d(5,17));
  }

  // Halfway from the wrist to the centre of the four knuckles. Use the
  // same material point on the measured hand and on its shorter glove.
  function palmCentre(points,key){
    return points[0][key]*.5+(points[5][key]+points[9][key]+points[13][key]+points[17][key])*.125;
  }

  function create(bind,shoulders,pairPalms){
    let face=null,torso=null,bodyFrame=null,clasp=null,pair=null,together=null;
    const exits=[null,null];
    const alignment=[null,null];
    const solve=bind.map(r=>skeleton(r));
    function observe(points,t,aspect){
      const a=points?.[234],b=points?.[454];
      if(!a||!b)return;
      const width=Math.hypot(a.x-b.x,(a.y-b.y)/aspect,a.z-b.z);
      if(!Number.isFinite(width)||width<.04)return;
      const x=(a.x+b.x)/2,y=(a.y+b.y)/2;
      // After a dropout carried by the shoulders, settle on the observed
      // face instead of jumping to it.
      const last=face?Math.max(face.t,face.carried??-Infinity):-Infinity;
      if(!face||t-last>600)face={x,y,width,t};
      const k=1-Math.exp(-(t-Math.max(face.t,face.carried??-Infinity))/85);
      face.x+=(x-face.x)*k;face.y+=(y-face.y)*k;
      face.width+=(width-face.width)*k*.5;face.t=t;face.points=points;
      face.seen={x:face.x,y:face.y,width:face.width};face.turn=0;
    }
    // Keep a single shoulder frame for both hands. Sample in image-width
    // units so a tilted torso has the same axes in portrait and landscape.
    function observeTorso(hands,t,aspect){
      if(torso&&(t<torso.t||t-torso.t>=260||aspect!==torso.aspect))torso=null;
      const h=hands.find(h=>!h.held&&h.body?.length===6);
      if(!h)return;
      const [a,b]=h.body,age=h.bodyAge??0,stamp=t-age;
      if(!a||!b||!(age>=0&&age<95)||torso&&stamp<=torso.t+.5)return;
      const dx=a.x-b.x,dy=(a.y-b.y)/aspect,span=Math.hypot(dx,dy);
      const weight=ease((Math.min(a.visibility,b.visibility)-.48)/.30);
      if(!(weight>0&&span>1.2*face.width&&span<4.8*face.width&&dx>.6*span))return;
      const next={x:(a.x+b.x)/2,y:(a.y+b.y)/2,dx,dy,weight,t:stamp,aspect};
      if(torso){
        const k=1-Math.exp(-(stamp-torso.t)/55);
        for(const key of ['x','y','dx','dy'])next[key]=torso[key]+k*(next[key]-torso[key]);
      }
      torso=next;
      const f=face.width;
      // The face can drop out (head thrown back, turned away, covered by a
      // hand) while the body is in view. Carry the last face reference with
      // the shoulders, so hands on the body stay put while the person moves.
      // A lean turns and scales the shoulders: turn and scale the face
      // offset with them.
      if(t-face.t>120&&bodyFrame?.aspect===aspect&&stamp>bodyFrame.t){
        const {x:ox,y:oy,dx:bx,dy:by}=bodyFrame,span0=Math.hypot(bx,by)*f;
        const turn=Math.atan2(next.dy,next.dx)-Math.atan2(by,bx),c=Math.cos(turn),sn=Math.sin(turn);
        face.width=f*Math.hypot(next.dx,next.dy)/span0;
        const g=face.width,x=c*ox-sn*oy,y=sn*ox+c*oy;
        face.x=next.x-x*g;face.y=next.y-y*g*aspect;
        Object.assign(bodyFrame,{x,y,dx:next.dx/g,dy:next.dy/g,t:stamp,weight});
        face.carried=t;face.turn+=turn;
        return;
      }
      // Remember the shoulders relative to the face, in face widths. The
      // body model does not run every frame; the face does. Relative to the
      // face the shoulders move only when the person leans or shrugs:
      // smooth Pose noise out, which a raised arm would multiply, but follow
      // a real change quickly.
      const fresh={x:(next.x-face.x)/f,y:(next.y-face.y)/(f*aspect),dx:next.dx/f,dy:next.dy/f};
      if(t-face.t<50&&bodyFrame?.aspect===aspect&&stamp>bodyFrame.t&&stamp-bodyFrame.t<1000){
        const change=Math.hypot(fresh.x-bodyFrame.x,fresh.y-bodyFrame.y,fresh.dx-bodyFrame.dx,fresh.dy-bodyFrame.dy);
        const k=1-Math.exp(-(stamp-bodyFrame.t)/(60+240*ease((.3-change)/.25)));
        for(const key of ['x','y','dx','dy'])fresh[key]=bodyFrame[key]+k*(fresh[key]-bodyFrame[key]);
      }
      bodyFrame={...fresh,weight,t:stamp,aspect};
    }

    // Place the wrist in the user's own shoulder frame and carry it to the
    // model's shoulders. Face widths do not transfer: the model's shoulders
    // sit 1.1 face widths below her face and 1.47 apart, a person's about
    // 1.7 below and 2.5 apart, so face-scaled hands land past her hips or
    // far beyond her reach when raised. Her head is larger relative to her
    // shoulders, so on the head the face mapping stays exact for face
    // contact. Outside the head its correction keeps its size and fades
    // over about a head radius: the two mappings differ by a nearly
    // constant offset there, so motion never reverses.
    // The range slider extends only the free arm, away from the torso and
    // the head: a hand on the waist or cheek stays on her waist or cheek.
    function bodyMap(p,c,s,t,aspect,gain,toModel){
      if(!shoulders||!bodyFrame||bodyFrame.aspect!==aspect||t<bodyFrame.t)return null;
      const age=ease((4000-(t-bodyFrame.t))/1500)*bodyFrame.weight;
      if(!(age>0))return null;
      const f=face.width,dx=bodyFrame.dx*f,dy=bodyFrame.dy*f,span2=dx*dx+dy*dy;
      const [[rx,ry],[lx,ly]]=shoulders;
      function body(q){
        const px=q.x-face.x-bodyFrame.x*f,py=(q.y-face.y)/aspect-bodyFrame.y*f;
        const u=-(px*dx+py*dy)/span2,v=(py*dx-px*dy)/span2;
        return {u,v,x:(rx+lx)/2+u*(rx-lx)-v*(ry-ly),y:(ry+ly)/2+u*(ry-ly)+v*(rx-lx)};
      }
      const out=body(p);
      // Head ellipse in face widths: ears, crown and mouth. Her chin is
      // shorter than a person's; below the mouth the shoulder frame is
      // closer. On the head the palm centre lands where the face mapping
      // puts it and the wrist follows at body scale, which matches the
      // glove's own wrist to palm distance.
      // Her head is larger than the shoulder frame scales it, so the face
      // mapping runs ahead of the shoulder frame at the edge of the head.
      // Leaving the head, the hand gives that lead back: beside and above
      // the head spread it so the hand moves at least 80% of the shoulder
      // frame's rate, within 2.6 face widths. Where it leaves the head
      // below the eyes, shorten that to half a face width at the chin, so
      // the throat and chest stay on the body. The shortening follows the
      // point where the hand left the head outline, which moves slower than
      // the hand: passing the jaw the lead comes back over a longer way.
      const ex=(c.x-face.x)/f,ey=(c.y-face.y)/(f*aspect);
      const e=Math.hypot(ex/.72,ey/(ey<0?1.05:.45));
      const k=1/Math.max(1,e),q={x:face.x+(c.x-face.x)*k,y:face.y+(c.y-face.y)*k};
      const [fx,fy]=toModel(483+(face.x-q.x)*244/f,410+(q.y-face.y)*244/(f*aspect));
      const b=body(q),lead=Math.hypot(fx-b.x,fy-b.y),rate=359/Math.sqrt(span2)*f;
      const outside=Math.hypot(c.x-q.x,(c.y-q.y)/aspect)/f;
      const reach=clamp(lead/(.2*rate),.8,2.6),qy=(q.y-face.y)/(f*aspect);
      const head=Math.max(0,1-outside/(reach+(.5-reach)*ease((qy+.1)/.5)));
      if(head>0){out.x+=head*(fx-b.x);out.y+=head*(fy-b.y)}
      // The free arm: beside the shoulders, or raised above the head.
      if(gain!==1){
        const free=Math.max(ease((Math.abs(out.u)-.5)/.6),ease((-out.v-.3)/.5))*(1-head);
        const g=1+(gain-1)*free,[sx,sy]=shoulders[s];
        out.x=sx+(out.x-sx)*g;out.y=sy+(out.y-sy)*g;
      }
      return {x:out.x,y:out.y,w:age};
    }

    // Within the upper torso, map the palm in shoulder widths. A hand
    // crossing the sternum keeps its identity and can continue past it.
    function alignChest(h,s,goal,t,aspect,offset){
      if(!torso)return;
      const {dx,dy}=torso,span2=dx*dx+dy*dy;
      const px=palmCentre(h.points,'x')-torso.x,py=(palmCentre(h.points,'y')-torso.y)/aspect;
      const u=-(px*dx+py*dy)/span2,v=(py*dx-px*dy)/span2;
      const region=ease((.63-Math.abs(u))/.21)*ease((v+.02)/.14)*ease((.8-v)/.21);
      if(!region)return;
      // Dorsum towards the camera, fingers extended. An edge-on palm,
      // fist or open palm waved at the lens should remain free.
      const axes=palm(goal.joints);
      if(!axes)return;
      const flat=ease(((s?1:-1)*axes[2][2]-.22)/.44);
      // A single extended index can coexist with three curled fingers.
      // Count reliable straight rays continuously, ignoring the thumb.
      let straight=0;
      for(const f of h.fingers.slice(1))if(f.reliable)straight+=ease((.40-f.curl)/.19);
      const scale=Math.hypot(h.points[9].x-h.points[0].x,(h.points[9].y-h.points[0].y)/aspect);
      let weight=region*flat*ease((straight-2)/1.1)*ease((.48-scale/Math.sqrt(span2))/.15)
        *torso.weight*ease((260-(t-torso.t))/140)*(1-(offset.primary?.weight??0));
      // Veto a clearly outstretched arm only if its Pose wrist agrees
      // with this hand. Occluded or swapped wrists cannot supply depth.
      const b=h.body,w=b?.[5-s],p=h.points[0];
      if(w?.visibility>.6&&Math.hypot(w.x-p.x,(w.y-p.y)/aspect)<.22*Math.sqrt(span2)){
        const depth=(b[0]?.world?.z+b[1]?.world?.z)*.5-w.world?.z;
        if(Number.isFinite(depth))weight*=ease((.39-depth)/.16);
      }
      if(!(weight>0))return;
      const [[rx,ry],[lx,ly]]=shoulders;
      const x=(rx+lx)/2+u*(rx-lx)-v*(ry-ly),y=(ry+ly)/2+u*(ry-ly)+v*(rx-lx);
      offset.x+=weight*(x-goal.x-palmCentre(goal.joints,0));
      offset.y+=weight*(y-goal.y-palmCentre(goal.joints,1));
      goal.chest={x,y,weight};
    }
    const elbows=[null,null];
    let pairedPose=null;
    function forearm(h,s,aspect,t){
      // Pose runs less often than the hand detector. Repeated copies of
      // one pose must neither confirm a jump nor extend a missing elbow.
      const age=h.bodyAge??0,stamp=t-age;
      let last=elbows[s];
      if(last&&(last.id!==h.trackId||t<last.stamp||t-last.stamp>=250))
        last=elbows[s]=null;
      const p=h.raw?.[0]??h.points[0],b=h.body;
      const valid=v=>v&&Number.isFinite(v.x)&&Number.isFinite(v.y);
      const dist=(u,v)=>Math.hypot(u.x-v.x,(u.y-v.y)/aspect);
      // HandLandmarker resolves the wrist more precisely than the coarse
      // body crop. Aim at the observed elbow from that wrist while keeping
      // the measured bone projection. Near the lens the direction is weak.
      function aim(arm,e,w,trust){
        if(!trust||!valid(p))return arm;
        const dx=w.x-e.x+trust*(p.x-w.x),dy=(e.y-w.y+trust*(w.y-p.y))/aspect;
        const span=Math.hypot(dx,dy);
        if(span<.5*dist(w,e))return arm;
        const k=Math.hypot(arm.dx,arm.dy)/span;
        return {...arm,dx:dx*k,dy:dy*k};
      }
      function held(){
        if(!last)return null;
        const k=clamp((250-(t-last.stamp))/120,0,1);
        // A held pose is not a new observation. Only rotate its vector
        // during the same short sampling interval on this same track.
        if(age>0&&age<95&&Math.abs(stamp-last.stamp)<.5&&last.trust&&
          valid(p)&&dist(p,last.point)<.18*last.shoulders){
          return aim(last.arm,last.body[3-s],last.body[5-s],last.trust);
        }
        return {...last.arm,weight:k*last.arm.weight};
      }
      // Only compare joints captured together. A later hand frame may
      // move closer to an already rejected wrist, even on a new track.
      if(b?.length!==6||age!==0||last&&stamp<=last.stamp)return held();

      // Pose stores anatomical left/right pairs, rig slots are right/left.
      const a=b[1-s],e=b[3-s],w=b[5-s];
      if(![a,e,w,b[s],p].every(valid))return held();
      const shoulders=dist(a,b[s]),humerus=dist(a,e),span=dist(e,w);
      if(shoulders<.04||Math.max(humerus,span)>1.6*shoulders)return held();
      const mismatch=dist(w,p)/shoulders;
      const other=b[4+s];
      if(valid(other)&&other.visibility>.6&&dist(other,p)/shoulders+.1<mismatch)return held();
      const overlap=valid(other)&&dist(w,other)<.2*shoulders;
      // A sleeve can hide the Pose wrist while leaving a fully observed
      // hand. Only corroborate that joint, never a missing shoulder or elbow.
      const verified=!overlap&&!h.edge&&!h.sideUncertain&&mismatch<.16&&w.visibility>.25;
      const visible=Math.min(a.visibility,e.visibility,verified?Math.max(w.visibility,.72):w.visibility);
      let weight=clamp((visible-.48)/.34,0,1)*clamp((.54-mismatch)/.36,0,1);
      if(!(weight>0))return held();

      // Measure each bone in the same metric space. The two projected
      // lengths vary independently even with a stationary hand. A ratio
      // of zero is a valid end-on observation, unlike missing depth.
      function segment(u,v){
        if(!valid(u)||!valid(v)||!Number.isFinite(u.z)||!Number.isFinite(v.z))return;
        const x=v.x-u.x,y=u.y-v.y,z=u.z-v.z;
        const xy=Math.hypot(x,y),len=Math.hypot(xy,z);
        if(len<.06||len>.6)return null;
        return {projection:xy/len,x:x/len,y:y/len,z:z/len};
      }
      const upper=segment(a.world,e.world),lower=segment(e.world,w.world);
      if(upper===null||lower===null)return held();
      // Near the optical axis, projected endpoints can coincide. Accept
      // that shortening only when the measured 3D segment corroborates it.
      const endOn=span<.035*shoulders;
      if((endOn&&(!lower||lower.projection>.35))||
         (humerus<.06*shoulders&&(!upper||upper.projection>.35)))return held();
      const projection=lower?.projection??clamp(span/(.7*shoulders),0,1);
      const facing=lower?clamp(lower.z,0,1):e.z>w.z?Math.sqrt(1-projection*projection):0;
      if(!lower)weight*=.65;
      // The mirrored wrist→elbow direction comes from the image except
      // at vanishing spans, where dividing by pixel noise is unstable.
      const dx=endOn?lower.x:(w.x-e.x)*projection/span;
      const dy=endOn?lower.y:(e.y-w.y)*projection/(aspect*span);
      // The shoulder and elbow directly measure the upper arm's direction.
      // In the mirrored drawing its X is reversed, Y is in image-width
      // units. Suppress the ray near the lens or on a conflicting depth fit.
      let upperAxis;
      if(humerus>.06*shoulders){
        const x=(a.x-e.x)/humerus,y=(e.y-a.y)/(humerus*aspect);
        let confidence=ease((humerus/shoulders-.06)/.24);
        if(upper){
          const agreement=-(x*upper.x+y*upper.y)/Math.max(.001,upper.projection);
          confidence*=ease((upper.projection-.10)/.3)*ease((agreement-.25)/.55);
        }else confidence*=.6;
        if(confidence>0)upperAxis={x,y,confidence};
      }
      const trust=endOn||overlap||h.edge?0:clamp((.42-mismatch)/.22,0,1)*
        clamp((span/shoulders-.10)/.25,0,1)*(h.sideUncertain ? .35 : 1);
      const arm=aim({dx:340*dx,dy:340*dy,weight,facing,observation:{x:e.x,y:e.y,t},
        upper:upper?.projection,lower:lower?.projection,upperAxis},e,w,trust);
      if(last){
        const delta=q=>Math.hypot(arm.dx-q.dx,arm.dy-q.dy);
        const upperChange=q=>arm.upper==null||q.upper==null?0:Math.abs(arm.upper-q.upper);
        const turn=q=>upperAxis?.confidence>.7&&q.upperAxis?.confidence>.7?
          Math.hypot(upperAxis.x-q.upperAxis.x,upperAxis.y-q.upperAxis.y):0;
        if(weight<last.arm.weight*.5&&t-last.stamp<190)return held();
        const reversal=arm.dx*last.arm.dx+arm.dy*last.arm.dy<0;
        const jump=delta(last.arm)>(overlap?115:210)||upperChange(last.arm)>(overlap ? .35 : .65)||
          turn(last.arm)>(overlap ? .65 : 1.1);
        if((reversal||jump)&&
           (!last.pending||delta(last.pending.arm)>95||upperChange(last.pending.arm)>.25||
             turn(last.pending.arm)>.5)){
          // Confirm an apparent limb swap on the next independent pose.
          // Normal motion goes straight to the IK interpolator.
          last.pending={arm};
          return held();
        }
      }
      elbows[s]={id:h.trackId,stamp,arm,body:b,trust,point:p,shoulders};
      return arm;
    }
    // The two wrist-relative estimates lose the spacing between elbows
    // when the performer's arm lengths differ from the drawing. Measure
    // that relationship once, in the same shoulder frame for both arms.
    function pairElbows(goals,t,aspect,local){
      const [r,l]=elbows;
      // A goal following an arm out of frame has a forearm but no elbow.
      if(!goals.every(g=>g?.forearm)||!r||!l){pairedPose=null;return}
      // One noisy elbow may still be awaiting confirmation. Do not pair
      // it with the other elbow from a different instant, or jerk apart.
      if(Math.abs(r.stamp-l.stamp)<.5){
        // Projected overlap alone is ambiguous. Do not start a contact
        // without depth or refresh a previous contact using incomplete data.
        const [left,right]=r.body.slice(2,4);
        if(Number.isFinite(left.world?.z-right.world?.z))
          pairedPose={r:r.id,l:l.id,stamp:r.stamp,body:r.body};
      }
      if(!pairedPose||r.id!==pairedPose.r||l.id!==pairedPose.l)return;
      const age=t-pairedPose.stamp;
      if(age<0||age>=250)return;
      const [a,b,left,right]=pairedPose.body;
      const span=Math.hypot(a.x-b.x,(a.y-b.y)/aspect);
      const gap=Math.hypot(left.x-right.x,(left.y-right.y)/aspect)/span;
      const z=Math.abs(left.world?.z-right.world?.z);
      const depth=ease((.22-z)/.10);
      const quality=Math.min(...goals.map(g=>g.forearm.weight));
      const blend=ease((.60-gap)/.30)*depth*ease(quality/.50)*ease((250-age)/120);
      if(!(blend>0))return;
      // Like chest contact, use the measured shoulder line as the local
      // horizontal. This pair is not a pair of face-relative wrist vectors.
      const dx=local?(a.x-b.x)/span:1,dy=local?(a.y-b.y)/(aspect*span):0;
      for(const [s,e] of [right,left].entries()){
        const x=((a.x+b.x)/2-e.x)/span,y=(e.y-(a.y+b.y)/2)/(aspect*span);
        goals[s].elbow={x:dx*x-dy*y,y:dy*x+dx*y,blend};
      }
    }
    // A hand can disappear at the ear while Pose still sees the arm.
    // Only continue a real hand that arrived there on the same track.
    const rear=[null,null];
    function behind(s,h,goal,pose,t,aspect){
      let state=rear[s];
      if(state&&(t<state.seen||t-state.seen>4000||t-face.t>200||
         (h&&h.trackId!==state.id)))state=rear[s]=null;
      const rel=p=>[(p.x-face.x)/face.width,(p.y-face.y)/(face.width*aspect)];
      const near=p=>{
        const [x,y]=rel(p);
        return Math.abs(x)<1.22&&y> -1.35&&y<.68;
      };
      if(t-face.t>200)return false;
      if(h){
        if(!near(h.points[0])||h.trackId==null){rear[s]=null;return false}
        if(!state)state=rear[s]={id:h.trackId,stamp:-Infinity,confirmed:-Infinity,approached:-Infinity};
        state.goal={...goal};state.seen=t;state.point=h.points[0];
      }
      if(!state)return false;
      const b=pose?.body,age=pose?.bodyAge??0,stamp=t-age;
      if(b?.length===6&&age>=0&&age<95&&stamp>state.stamp+.5){
        state.stamp=stamp;
        const a=b[1-s],e=b[3-s],w=b[5-s];
        const ear=s?pose.head?.leftEar:pose.head?.rightEar;
        const nose=pose.head?.nose;
        const dist=(p,q)=>Math.hypot(p.x-q.x,(p.y-q.y)/aspect)/face.width;
        if(a?.visibility>.5&&e?.visibility>.48&&w?.visibility>.25&&near(w)){
          const [x,y]=rel(w),[ex,ey]=rel(e);
          const [px,py]=rel(state.point);
          const depth=w.world?.z-ear?.world?.z;
          const fromNose=w.world?.z-nose?.world?.z;
          const dz=Number.isFinite(depth)&&ear.visibility>.45?depth:fromNose-.09;
          // Use depths from Pose alone. Hand-model Z is wrist-relative
          // and cannot be compared to the depth of the ears.
          const raised=(e.y-a.y)/aspect<.55*face.width&&Math.hypot(ex,ey)>.75;
          const sideOrTop=Math.abs(px)>.34||py<-.48;
          const gap=dist(w,state.point);
          const recent=t-state.confirmed<230;
          const linked=h?gap<.48:recent||t-state.seen<400&&gap<.62;
          const occluded=!h&&t-state.approached<400&&w.visibility<.78;
          const deep=Number.isFinite(dz)?dz>(recent ? -.045 : h ? .018 : -.01):occluded;
          if(h&&raised&&sideOrTop&&linked)state.approached=t;
          const reach=dist(w,e);
          if(raised&&linked&&deep&&reach>.21&&reach<3.35&&
             (recent||sideOrTop&&(h||t-state.approached<400))){
            state.confirmed=stamp;
            // The observed wrist steers a held hand. Never extrapolate
            // fingers, pair the elbows, or trigger face contact in hiding.
            const gain=Math.min(244,340/reach);
            state.target={...state.goal,x:483-244*x,y:410+244*y,behindHead:true,
              inferred:true,contact:null,forearm:{dx:(x-ex)*gain,dy:(ey-y)*gain,
                weight:Math.min(1,e.visibility),observation:{x:e.x,y:e.y,t:stamp}}};
          }else if(dz<-.075||!raised||h&&!linked)state.confirmed=-Infinity;
        }else if(w?.visibility>.55&&!near(w))state.confirmed=-Infinity;
      }
      if(t-state.confirmed>=220)return false;
      if(h){
        goal.behindHead=true;
        goal.x=483+(face.x-h.points[0].x)*244/face.width;
        goal.y=410+(h.points[0].y-face.y)*244/(face.width*aspect);
      }
      return true;
    }

    // Pressed palms hide each other and the hand detector loses both. The
    // body model still sees the wrists. Keep the last pressed pose, moved
    // with the midpoint of the two body wrists, while they stay together.
    function pressPalms(goals,wrists,t,aspect,place){
      const fresh=wrists&&t-wrists.t<250&&
        [wrists.right,wrists.left].every(w=>Number.isFinite(w?.x)&&Number.isFinite(w?.y)&&(w.visibility??1)>=.3);
      const W=fresh?[wrists.right,wrists.left]:null;
      const apart=fresh?Math.hypot(W[0].x-W[1].x,(W[0].y-W[1].y)/aspect)/face.width:null;
      const at=W&&W.map((w,s)=>place(w,s));
      const mid=at&&[(at[0][0]+at[1][0])/2,(at[0][1]+at[1][1])/2];
      const both=goals[0]&&goals[1];
      // Hands seen apart, with their Pose wrists: they shape the gloves when
      // the palms meet and MediaPipe no longer separates them.
      if(both&&at&&!clasp)pair={targets:goals.map(g=>structuredClone(g)),at,t};
      if(goals[0]?.palmContact?.weight>.3&&goals[1]?.palmContact){
        clasp={targets:goals.map(g=>structuredClone(g)),mid,apart,t};
        return;
      }
      if(!clasp){
        // Palms pressed together: MediaPipe reports one hand, a fit merged
        // between both, or none, with unreliable labels. Pose still tells
        // the two wrists apart. Enter once they stay close for 150 ms with
        // one hand seen between them; each glove goes to its own wrist with
        // the shape it had before the hands met. Two hands still reported
        // separately are crossing or clapping, not pressed.
        const seen=mid&&!both&&goals.some(g=>g&&Math.hypot(g.x-mid[0],g.y-mid[1])<244);
        if(!(apart<.8&&seen&&pair&&t-pair.t<2000)){together=null;return}
        together??=t;
        if(t-together<150)return;
        clasp={targets:pair.targets.map((g,s)=>{
          const c=structuredClone(g);
          c.x+=at[s][0]-pair.at[s][0];c.y+=at[s][1]-pair.at[s][1];
          return c;
        }),mid,apart,t};
      }
      together=null;
      if(!at){if(t-clasp.t>400)clasp=null;return}
      if(!clasp.mid){clasp.mid=mid;clasp.apart=apart}
      // Separate wrists, or two hands seen again without touching, each
      // at its own Pose wrist, end the pressed pose; normal tracking takes
      // over. Two hands on the wrong wrists are swapped labels: hold.
      const d=(g,p)=>Math.hypot(g.x-p[0],g.y-p[1]);
      const sides=both&&d(goals[0],at[0])+d(goals[1],at[1])<=d(goals[0],at[1])+d(goals[1],at[0]);
      if(apart>Math.max(1.1,clasp.apart+.5)||sides){clasp=null;return}
      // Both gloves move with the wrists together, whatever MediaPipe
      // reports meanwhile.
      for(let s=0;s<2;s++){
        const g=goals[s]=structuredClone(clasp.targets[s]);
        g.x+=mid[0]-clasp.mid[0];g.y+=mid[1]-clasp.mid[1];g.pressed=true;
      }
      clasp.t=t;
    }

    function update(hands,t,aspect,gain,surface,pose,bodyRoll=0,faceCenter){
      const goals=[null,null];
      if(!face)return goals;
      if(shoulders)observeTorso(hands,t,aspect);
      // Without the face, map hands from its last reference: carried by the
      // shoulders while Pose sees them, otherwise for at most 3 s.
      const carried=t-(face.carried??-Infinity)<300;
      if(t-face.t>(carried?15000:3000)){rear.fill(null);return goals}
      const scale=244*gain/face.width;
      const c=Math.cos(bodyRoll),sn=Math.sin(bodyRoll);
      // Pose history and occluded hands stay in camera space. Convert only
      // the current output so a held sample follows a changing root exactly
      // once. The supplied face surface is already in drawing coordinates.
      function toModel(x,y){
        x-=483;y-=410;
        return [(faceCenter?.[0]??483)+c*x+sn*y,(faceCenter?.[1]??410)+c*y-sn*x];
      }
      function localize(g){
        if(!bodyRoll&&!faceCenter)return;
        const x=g.x-483,y=g.y-410;
        g.x=(faceCenter?.[0]??483)+c*x+sn*y;
        g.y=(faceCenter?.[1]??410)+c*y-sn*x;
        if(!bodyRoll)return;
        g.direction-=bodyRoll;
        g.joints=g.joints.map(([x,y,z])=>[c*x+sn*y,c*y-sn*x,z]);
        const f=g.forearm,u=f?.upperAxis;
        if(f)g.forearm={...f,dx:c*f.dx+sn*f.dy,dy:c*f.dy-sn*f.dx};
        if(u)g.forearm.upperAxis={...u,x:c*u.x+sn*u.y,y:c*u.y-sn*u.x};
      }
      // A hand over the cheek can hide the face. Its carried landmarks keep
      // the fingertip on the cheek; without the shoulders release it.
      const project=(t-face.t<200||carried)&&hands.length?faceMap(face,surface,aspect):null;
      for(const h of hands){
        // Hand size relative to the face, not in camera pixels: a hand at
        // the waist is foreshortened but still the user's own hand.
        if(h.held||handSize(h.points,aspect)<.25*face.width)continue;
        // There is exactly one authority for handedness: HandTracking.
        // A right wrist on the left half of the stage is still a right wrist.
        const s=h.side==='Right'?0:h.side==='Left'?1:-1;
        if(s<0||goals[s])continue;
        const p=h.points[0];
        // HandTracking keeps a hand only while its palm centre is in frame.
        // A wrist just past the edge is still estimated well; a hard edge
        // made a hand hovering at the bottom flicker on and off.
        const margin=handSize(h.points,aspect);
        if(p.x< -margin||p.x>1+margin||p.y< -margin*aspect||p.y>1+margin*aspect)continue;
        const motion=solve[s](h,t,aspect);
        if(!motion)continue;
        const dx=(face.x-p.x)*scale,dy=(p.y-face.y)*scale/aspect;
        // The arm solver enforces a radial reach from the actual shoulder.
        // An additional rectangular clamp here used to stop wide sweeps.
        const goal=goals[s]={x:483+dx,y:410+dy,
          ...motion,size:h.palmPx,uncertain:h.sideUncertain,trackId:h.trackId,
          forearm:forearm(h,s,aspect,t)};
        const hidden=pose&&behind(s,h,goal,pose,t,aspect);
        localize(goal);
        if(hidden){
          alignment[s]=null;goal.contact=null;continue;
        }
        const body=bodyMap(p,{x:palmCentre(h.points,'x'),y:palmCentre(h.points,'y')},s,t,aspect,gain,toModel);
        if(body){goal.x+=body.w*(body.x-goal.x);goal.y+=body.w*(body.y-goal.y)}
        const offset=alignTips(h,goal,project),last=alignment[s];
        if(offset.primary){
          // A finger can pass in front of the face without touching it.
          // Reject clearly separated depths only with a matching wrist.
          const nose=pose?.head?.nose,w=pose?.body?.[5-s];
          if(w?.visibility>.65&&nose?.visibility>.65&&
             Math.hypot(w.x-p.x,(w.y-p.y)/aspect)<.42*face.width){
            const dz=w.world?.z-nose.world?.z;
            if(Number.isFinite(dz)){
              const near=ease((.34+dz)/.12)*ease((.21-dz)/.10);
              offset.x*=near;offset.y*=near;offset.primary.weight*=near;
              if(!near)offset.primary=null;
            }
          }
        }
        alignChest(h,s,goal,t,aspect,offset);
        if(last&&last.id===h.trackId&&t>last.t&&t-last.t<180){
          const dist=Math.hypot(offset.x-last.x,offset.y-last.y);
          const alpha=Math.min(1-Math.exp(-(t-last.t)/36),1.55*(t-last.t)/Math.max(1,dist));
          offset.x=last.x+(offset.x-last.x)*alpha;
          offset.y=last.y+(offset.y-last.y)*alpha;
        }
        alignment[s]={...offset,t,id:h.trackId};
        goal.x+=offset.x;goal.y+=offset.y;
        goal.contact=offset.primary;
        const {w,e}=arm(s),ok=v=>Number.isFinite(v?.x)&&Number.isFinite(v?.y);
        exits[s]={id:h.trackId,goal:{...goal},t,centre:{x:palmCentre(h.points,'x'),y:palmCentre(h.points,'y')},
          point:p,ref:ok(w)&&Math.hypot(w.x-p.x,(w.y-p.y)/aspect)<1.2*face.width?{x:w.x,y:w.y}:null,last:null,
          fore:ok(e)?Math.hypot(e.x-p.x,(e.y-p.y)/aspect):null};
      }
      if(pose)for(let s=0;s<2;s++){
        if(goals[s]||!rear[s])continue;
        if(hands.some(h=>!h.held&&(h.trackId===rear[s].id||
           Math.hypot(h.points[0].x-rear[s].point.x,(h.points[0].y-rear[s].point.y)/aspect)<.24*face.width))){
          rear[s]=null;continue;
        }
        if(behind(s,null,null,pose,t,aspect)){
          goals[s]={...rear[s].target};
          localize(goals[s]);
        }
      }
      // The latest Pose wrist and elbow of slot s: from the hand engine
      // while it runs Pose, else from the body model running beside the face.
      function arm(s){
        const b=pose?.body,age=pose?.bodyAge??Infinity;
        if(age<95&&Number.isFinite(b?.[5-s]?.x))return {w:b[5-s],e:b[3-s],at:t-age};
        const r=pose?.wrists;
        if(r&&Math.abs(t-r.t)<250)return s?{w:r.left,e:r.leftElbow,at:r.t}:{w:r.right,e:r.rightElbow,at:r.t};
        return {};
      }
      // The model position of a wrist at image point q, as for a hand.
      function place(q,s){
        const [x,y]=toModel(483+(face.x-q.x)*scale,410+(q.y-face.y)*scale/aspect);
        const b=bodyMap(q,q,s,t,aspect,gain,toModel);
        return b?[x+b.w*(b.x-x),y+b.w*(b.y-y)]:[x,y];
      }
      // A hand that left through the top or a side of the frame follows its
      // Pose wrist from where it was last seen, for as long as Pose tracks
      // it. One lowered out through the bottom rests as before: the arm
      // hangs there.
      function follow(s){
        const ex=exits[s],m=.14,since=t-ex.t,c=ex.centre;
        if(since<0||since>8000||hands.some(h=>!h.held&&h.trackId===ex.id)){exits[s]=null;return}
        const {w,e,at}=arm(s);
        const ok=v=>Number.isFinite(v?.x)&&Number.isFinite(v?.y);
        const dist=(u,v)=>Math.hypot(u.x-v.x,(u.y-v.y)/aspect)/face.width;
        // Pose rates a joint outside the image as barely visible but still
        // places it. Accept it when the elbow is clearly seen and the
        // forearm keeps the length it had when the hand left.
        const forearm=ok(e)&&ok(w)&&ex.fore?dist(w,e)*face.width/ex.fore:0;
        const fresh=ok(w)&&((w.visibility??0)>=.35||
          (e?.visibility??0)>=.5&&forearm>.55&&forearm<1.45);
        if(fresh){
          // The same arm: close to the hand when it left, then continuous.
          // Pose lags a fast hand and catches up, so the step allowed grows
          // with the time between samples (about 3 m/s).
          if(!ex.ref&&dist(w,ex.point)<1.2)ex.ref={x:w.x,y:w.y};
          const step=.5+.02*Math.max(0,at-(ex.at??ex.t));
          if(ex.ref&&dist(w,ex.last??ex.ref)<step){ex.last={x:w.x,y:w.y};ex.seen=t;ex.at=at}
          else if(ex.last){exits[s]=null;return}
        }
        // Out through the top or a side: the last palm seen was at that
        // edge, or, after a fast exit, the Pose wrist followed there.
        const atEdge=p=>p.y<=1-m&&(p.y<m||p.x<m||p.x>1-m);
        ex.edge||=atEdge(c)||!!ex.last&&ex.last.y<=.94&&(ex.last.y<.06||ex.last.x<.06||ex.last.x>.94);
        if(!ex.edge){if(since>400)exits[s]=null;return}
        // Back inside the frame: keep following while the hand detector
        // picks it up, and let go if it has not within half a second.
        // Lowered to the bottom edge, the arm hangs there: rest as for a
        // hand that left through the bottom.
        const inside=fresh&&w.x>.06&&w.x<.94&&w.y>.06&&w.y<.94;
        ex.inside=inside?ex.inside??t:null;
        if(inside&&t-ex.inside>500||fresh&&w.y>.94){exits[s]=null;return}
        // Without a Pose wrist HandDrag holds, then releases, as before. An
        // exit Pose did not pick up at once is not revived later.
        if(!ex.last){if(since>300)exits[s]=null;return}
        // Pose skips frames, so a gap without its wrist is held; once
        // neither the face nor the shoulders carrying it are seen, the
        // person has left: let go soon.
        const gone=t-Math.max(face.t,face.carried??-Infinity)>250;
        if(t-ex.seen>(gone?100:300)){exits[s]=null;return}
        const [x0,y0]=place(ex.ref,s),[x1,y1]=place(ex.last,s);
        const g=goals[s]={...ex.goal,x:ex.goal.x+x1-x0,y:ex.goal.y+y1-y0,inferred:true,contact:null};
        delete g.chest;delete g.palmContact;
        if(fresh&&(e?.visibility??0)>.48&&Number.isFinite(e.x)){
          const reach=dist(w,e),k=Math.min(244,340/Math.max(reach,1e-3));
          g.forearm={dx:(w.x-e.x)/face.width*k,dy:(e.y-w.y)/(face.width*aspect)*k,
            weight:Math.min(1,e.visibility),observation:{x:e.x,y:e.y,t:at}};
        }
      }
      if(pairPalms&&bodyRoll&&goals[0]&&goals[1]){
        // PalmContact compares measured gaps with the local glove axes.
        // Its input points are unmirrored, so the rotation sign is reversed.
        const point=p=>{
          if(!p)return p;
          const x=p.x-face.x,y=(p.y-face.y)/aspect;
          return {...p,x:face.x+c*x-sn*y,y:face.y+(c*y+sn*x)*aspect};
        };
        hands=hands.map(h=>({...h,points:h.points.map(point),body:h.body?.map(point)}));
      }
      pairPalms?.(hands,goals,t,aspect);
      pressPalms(goals,pose?.wrists,t,aspect,place);
      for(let s=0;s<2;s++)if(!goals[s]&&exits[s])follow(s);
      if(!goals.some(g=>g?.behindHead))pairElbows(goals,t,aspect,!!(bodyRoll||faceCenter));
      else pairedPose=null;
      // The camera time of every target, for the arm's motion estimate.
      for(const g of goals)if(g)g.t=t;
      return goals;
    }
    return {observe,update,get face(){return face}};
  }
  // The model internals are exported for fitting and offline checks.
  const features=(hand,aspect)=>{
    const raw=measure(hand,aspect),axes=raw&&palm(raw);
    return axes?phalanges(raw,axes,hand,aspect):null;
  };
  return {create,skeleton,model:{PRIOR,SETTLE,features,measured,estimate,directions,toSwing,FORWARD}};
})();
if(typeof module!=='undefined')module.exports=HandMapping;
