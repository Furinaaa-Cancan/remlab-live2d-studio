// 实时版的识别线程。面部模型和运行库都内嵌在网页里，只在本机算，画面不离开浏览器。
// 沿用 02_Source/face_engine.js 的载入顺序：先试后台线程，不行再退回主线程。
// 每帧除了 478 个点和 52 个读数，还在同一张画面上量舌头和眼白（和离线版 pixels.py 同一套量法）。
const LiveEngine=(()=>{
  'use strict';
  const OPTIONS={runningMode:'VIDEO',numFaces:1,outputFaceBlendshapes:true,outputFacialTransformationMatrixes:true,minFaceDetectionConfidence:.5,minFacePresenceConfidence:.5,minTrackingConfidence:.5};
  // 嘴这一块摆正摊平：不管头怎么转、离镜头多远，都变成 92×116 的一小张，一格约一毫米，鼻底固定在同一个位置。
  // 整段会被转成文字放进后台线程，不能引用外面的东西。
  function mouthTool(){
    const MW=92,MH=116,OX=46,OY=8,USE=[2,152,61,291,0,37,267,39,269,13,82,312,81,311,14,87,317,17,84,314,181,405,18,200,205,425,214,434,176,400,148,377];let cv=null,cx=null;
    return (img,W,H,pts,mat)=>{
      const X=i=>pts[3*i]*W,Y=i=>pts[3*i+1]*H,e=Math.hypot(X(33)-X(263),Y(33)-Y(263),(pts[99+2]-pts[789+2])*W),k=Math.cbrt(Math.abs(mat[0]*(mat[5]*mat[10]-mat[9]*mat[6])-mat[4]*(mat[1]*mat[10]-mat[9]*mat[2])+mat[8]*(mat[1]*mat[6]-mat[5]*mat[2])))||1,m=e/90/k;
      if(e<24)return null;
      let ax=mat[0]*m,ay=-mat[1]*m,bx=-mat[4]*m,by=mat[5]*m;const det=ax*by-ay*bx;if(Math.abs(det)<.25*(e/90)*(e/90))return null;
      if(!cv){cv=typeof OffscreenCanvas==='function'?new OffscreenCanvas(MW,MH):document.createElement('canvas');cv.width=MW;cv.height=MH;cx=cv.getContext('2d',{willReadFrequently:true})}
      const x0=X(2),y0=Y(2),A=by/det,B=-ay/det,C=-bx/det,D=ax/det;
      // 画面 → 小图：先减鼻底，再乘逆矩阵，再挪到固定位置。
      cx.setTransform(1,0,0,1,0,0);cx.clearRect(0,0,MW,MH);cx.imageSmoothingEnabled=true;cx.imageSmoothingQuality='high';cx.setTransform(A,B,C,D,OX-(A*x0+C*y0),OY-(B*x0+D*y0));cx.drawImage(img,0,0,W,H);
      const P={};for(const i of USE){const x=X(i)-x0,y=Y(i)-y0;P[i]=[A*x+C*y+OX,B*x+D*y+OY]}
      return {w:MW,h:MH,rgba:cx.getImageData(0,0,MW,MH).data,P,mm:e/90};
    };
  }
  // 量像素。整段会被转成文字放进后台线程，不能引用外面的东西。
  function pixelTool(){
    let cv=null,cx=null;
    const EYES=[[263,249,390,373,374,380,381,382,362,398,384,385,386,387,388,466],[33,7,163,144,145,153,154,155,133,173,157,158,159,160,161,246]];
    const lin=Float32Array.from({length:256},(_,i)=>{const v=i/255;return v<=.04045?v/12.92:Math.pow((v+.055)/1.055,2.4)}),f=t=>t>.008856?Math.cbrt(t):7.787*t+16/116;
    return (img,W,H,pts)=>{
      const X=i=>pts[3*i]*W,Y=i=>pts[3*i+1]*H;let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;for(let i=0;i<468;i++){x0=Math.min(x0,X(i));x1=Math.max(x1,X(i));y0=Math.min(y0,Y(i));y1=Math.max(y1,Y(i))}
      const h=y1-y0;y1+=.18*h;x0=Math.max(0,x0-4);y0=Math.max(0,y0-4);x1=Math.min(W,x1+4);y1=Math.min(H,y1);if(x1-x0<40||y1-y0<40)return null;
      const k=Math.min(1,420/(y1-y0)),w=Math.round((x1-x0)*k),z=Math.round((y1-y0)*k);
      if(!cv){cv=typeof OffscreenCanvas==='function'?new OffscreenCanvas(w,z):document.createElement('canvas');cx=cv.getContext('2d',{willReadFrequently:true})}
      if(cv.width!==w||cv.height!==z){cv.width=w;cv.height=z}
      cx.drawImage(img,x0,y0,x1-x0,y1-y0,0,0,w,z);const D=cx.getImageData(0,0,w,z).data,px=i=>(X(i)-x0)*k,py=i=>(Y(i)-y0)*k;
      const lab=(x,y)=>{const p=4*(Math.min(z-1,Math.max(0,Math.round(y)))*w+Math.min(w-1,Math.max(0,Math.round(x)))),r=lin[D[p]],g=lin[D[p+1]],b=lin[D[p+2]],a=f((.412453*r+.357580*g+.180423*b)/.950456),e=f(.212671*r+.715160*g+.072169*b),c=f((.019334*r+.119193*g+.950227*b)/1.088754);return [(116*e-16)*2.55,500*(a-e)+128,200*(e-c)+128]};
      const mid=a=>{a.sort((p,q)=>p-q);const n=a.length;return n%2?a[n>>1]:(a[n/2-1]+a[n/2])/2},S=[50,280,205,425,117,346].map(i=>lab(px(i),py(i))),skin=[0,1,2].map(j=>mid(S.map(s=>s[j])));
      const mw=Math.hypot(px(291)-px(61),py(291)-py(61));let dx=px(152)-px(13),dy=py(152)-py(13);const l=Math.hypot(dx,dy)||1;dx/=l;dy/=l;let ax=dy,ay=-dx;if(ax*(px(291)-px(61))+ay*(py(291)-py(61))<0){ax=-ax;ay=-ay}
      const N=80,U=27,red=new Uint8Array(N*U),row=new Uint8Array(N);
      for(let i=0;i<N;i++){let n=0;for(let j=0;j<U;j++){const v=.012*i*mw,u=(-.26+.02*j)*mw,c=lab(px(13)+v*dx+u*ax,py(13)+v*dy+u*ay),r=c[1]>skin[1]+11&&c[0]>.52*skin[0]&&c[2]>skin[2]-14;red[i*U+j]=r;if(r&&j>=3&&j<U-3)n++}row[i]=n/(U-6)>.42?1:0}
      const lip=((px(14)-px(13))*dx+(py(14)-py(13))*dy)/mw,out=[0,0,0,0,0,0,0];     // 伸舌长度、偏向、左眼虹膜、右眼虹膜、左眼、右眼、红色一直连到哪里
      let a=Math.min(N-1,Math.max(0,Math.round(lip/.012)));
      if(lip>.10&&row[a]){let b=a;while(a>0&&row[a-1])a--;while(b+1<N&&row[b+1])b++;out[0]=.012*(b-a);out[6]=.012*b;let m=0,s=0;for(let i=(a+b)>>1;i<=b;i++)for(let j=0;j<U;j++)if(red[i*U+j]){m++;s+=-.26+.02*j}out[1]=s/Math.max(1,m)}
      EYES.forEach((ids,e)=>{
        const P=ids.map(i=>[px(i),py(i)]),ew=Math.hypot(P[0][0]-P[8][0],P[0][1]-P[8][1]),xs=P.map(p=>p[0]),ys=P.map(p=>p[1]),L=[],T=.6;
        // 往里收一个像素，不把睫毛算进来
        const inside=(x,y)=>{let c=false;for(let i=0,j=15;i<16;j=i++){const [a,b]=P[i],[q,r]=P[j];if(b>y!==r>y&&x<(q-a)*(y-b)/(r-b)+a)c=!c}return c};
        for(let y=Math.floor(Math.min(...ys));y<=Math.max(...ys);y++)for(let x=Math.floor(Math.min(...xs));x<=Math.max(...xs);x++)if(inside(x,y-T)&&inside(x,y+T)&&inside(x-T,y)&&inside(x+T,y))L.push(lab(x,y)[0]);
        out[4+e]=L.length/(ew*ew);if(L.length>=12){const t=L.slice().sort((p,q)=>p-q)[Math.floor(.92*(L.length-1))];out[2+e]=L.reduce((s,v)=>s+Math.min(1,Math.max(0,(t-v-18)/50)),0)/(ew*ew)}
      });
      return out;
    };
  }
  function workerMain(pixelSource,mouthSource,tongueSource){
    let lm=null,sent=false;const measure=(0,eval)('('+pixelSource+')')(),flat=(0,eval)('('+mouthSource+')')(),see=tongueSource?(0,eval)('('+tongueSource+')')().net:null,mouth=(...a)=>{const m=flat(...a);return m&&see?see(m):m},url=(buf,type)=>URL.createObjectURL(new Blob([buf],{type}));
    self.onmessage=async({data})=>{
      if(data.type==='init'){
        try{
          const vision=await import(url(data.bundle,'text/javascript'));
          try{importScripts(url(data.loader,'text/javascript'))}catch(e){(0,eval)(new TextDecoder().decode(data.loader))}
          const factory=self.ModuleFactory,files={wasmLoaderPath:'',wasmBinaryPath:url(data.wasm,'application/wasm')},model=new Uint8Array(data.model);
          const make=delegate=>{self.ModuleFactory=factory;return vision.FaceLandmarker.createFromOptions(files,{...data.options,baseOptions:{modelAssetBuffer:model,delegate}})};
          let delegate='GPU';try{if(data.cpu)throw Error('cpu');lm=await make('GPU')}catch(e){delegate='CPU';lm=await make('CPU')}
          self.postMessage({type:'ready',delegate});
        }catch(e){self.postMessage({type:'error',message:String(e?.message||e)})}
        return;
      }
      const {bitmap,ts,id}=data;
      try{
        const t0=performance.now(),r=lm.detectForVideo(bitmap,ts),L=r.faceLandmarks?.[0];
        if(!L)return self.postMessage({type:'result',id,ms:performance.now()-t0});
        const pts=new Float32Array(L.length*3);L.forEach((p,i)=>pts.set([p.x,p.y,p.z],3*i));
        const cats=r.faceBlendshapes?.[0]?.categories||[],msg={type:'result',id,pts,scores:Float32Array.from(cats,c=>c.score),mat:Float32Array.from(r.facialTransformationMatrixes[0].data),px:measure(bitmap,bitmap.width,bitmap.height,pts),mouth:mouth(bitmap,bitmap.width,bitmap.height,pts,r.facialTransformationMatrixes[0].data),w:bitmap.width,h:bitmap.height};
        if(!sent){msg.names=cats.map(c=>c.categoryName);sent=true}
        msg.ms=performance.now()-t0;self.postMessage(msg);
      }catch(e){self.postMessage({type:'error',id,message:String(e?.message||e)})}finally{bitmap.close()}
    };
  }
  // bytes(id) 返回内嵌资源
  function create({bytes,cpu=false,tongue=null}){
    // tongue：返回 {net(摊平的嘴)} 的一段函数文字。给了就在后台线程里把舌头也看完，不占画面的时间
    let worker=null,main=null,tool=null,flat=null,names=null,seq=0,last=0;const wait=new Map(),stats={ms:0,fps:0,delegate:'',mode:''};
    const get=()=>Promise.all(['mp-bundle','mp-loader','mp-wasm','mp-face'].map(bytes)),url=(b,type)=>URL.createObjectURL(new Blob([b],{type}));
    const shape=d=>{if(d.names)names=d.names;if(!d.pts)return null;const bs={};names.forEach((n,i)=>bs[n]=d.scores[i]);return {pts:d.pts,bs,mat:d.mat,px:d.px,mouth:d.mouth,w:d.w,h:d.h}};
    function background(type){return new Promise(async(ok,no)=>{
      let w,timer;const fail=e=>{clearTimeout(timer);w?.terminate();no(e instanceof Error?e:Error(e?.message||String(e)))};
      try{
        w=new Worker(url(`(${workerMain})(${JSON.stringify(pixelTool.toString())},${JSON.stringify(mouthTool.toString())},${JSON.stringify(tongue)})`,'text/javascript'),{type});w.onerror=e=>{e.preventDefault?.();fail(e)};
        w.onmessage=({data})=>{if(data.type==='error')return fail(data);clearTimeout(timer);stats.delegate=data.delegate;stats.mode='worker';worker=w;
          w.onmessage=({data})=>{const p=wait.get(data.id);wait.delete(data.id);if(!p)return;if(data.type==='error')p.no(Error(data.message));else{stats.ms+=.1*(data.ms-stats.ms);p.ok(shape(data))}};
          w.onerror=e=>{e.preventDefault?.();for(const p of wait.values())p.no(Error(e.message));wait.clear()};ok()};
        const [bundle,loader,wasm,model]=await get();timer=setTimeout(()=>fail(Error('后台线程启动超时')),45000);
        w.postMessage({type:'init',bundle,loader,wasm,model,options:OPTIONS,cpu},[bundle,loader,wasm,model]);
      }catch(e){fail(e)}
    })}
    async function foreground(){
      const [bundle,loader,wasm,model]=await get(),vision=await import(url(bundle,'text/javascript')),files={wasmLoaderPath:url(loader,'text/javascript'),wasmBinaryPath:url(wasm,'application/wasm')};
      const make=delegate=>vision.FaceLandmarker.createFromOptions(files,{...OPTIONS,baseOptions:{modelAssetBuffer:new Uint8Array(model),delegate}});
      try{main=await make('GPU');stats.delegate='GPU'}catch(e){main=await make('CPU');stats.delegate='CPU'}
      tool=pixelTool();flat=mouthTool();stats.mode='main';
    }
    async function load(){for(const t of ['classic','module'])try{return await background(t)}catch(e){console.warn('后台线程识别不可用',t,e)}await foreground()}
    // 认一张画面。source 是 video 或 ImageBitmap，返回 null 表示没有脸
    async function detect(source,now=performance.now()){
      const ts=last=Math.max(now,last+1),W=source.videoWidth||source.width,H=source.videoHeight||source.height;
      if(worker){
        const bitmap=await createImageBitmap(source,W>1280?{resizeWidth:1280,resizeHeight:Math.round(H*1280/W)}:undefined),id=++seq;
        return new Promise((ok,no)=>{wait.set(id,{ok,no});worker.postMessage({type:'frame',bitmap,ts,id},[bitmap])});
      }
      const t0=performance.now(),r=main.detectForVideo(source,ts),L=r.faceLandmarks?.[0];let out=null;
      if(L){const pts=new Float32Array(L.length*3);L.forEach((p,i)=>pts.set([p.x,p.y,p.z],3*i));out={pts,bs:Object.fromEntries(r.faceBlendshapes[0].categories.map(c=>[c.categoryName,c.score])),mat:Float32Array.from(r.facialTransformationMatrixes[0].data),px:tool(source,W,H,pts),w:W,h:H};out.mouth=flat(source,W,H,pts,out.mat)}
      stats.ms+=.1*(performance.now()-t0-stats.ms);return out;
    }
    return {load,detect,stats};
  }
  return {create};
})();
