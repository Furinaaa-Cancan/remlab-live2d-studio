// 情绪模型（EmotiEffLib enet_b0_8_va_mtl）在后台线程里跑，不挡面部识别。每次给一帧画面和 478 个点，
// 按两眼连线把脸转正、贴着脸裁成 224×224，回来 8 种情绪的原始分数、愉悦和激动两个数，以及分类前的 1280 个特征（教她认个人表情用）。
// 同一帧还让谷歌的 GLR 小模型认 240 个点：前半段卷积在显卡上算（glr_gpu.js），和情绪模型同时进行，后半段在这个线程里算。没有显卡就不算这一项。
const EmotionEngine=(()=>{
  const NAMES=['anger','contempt','disgust','fear','happy','neutral','sad','surprise'];
  const CODE=`let ort,sess,cv,cx,buf,G=null,H=null,gv,gx;${typeof makeGlrFront==='function'?makeGlrFront.toString():''}
    const M=[.485,.456,.406],S=[.229,.224,.225];
    // 前半段的结果 → 240 个点（448 见方那张图里的像素坐标）
    const points=async f=>{const o=await H.run({[H.inputNames[0]]:new ort.Tensor('float32',await f,[1,256,28,28])});return Float32Array.from(o[H.outputNames[0]].data)};
    onmessage=async e=>{const d=e.data;try{
      if(d.init){ort=await import(URL.createObjectURL(new Blob([d.lib],{type:'text/javascript'})));ort.env.wasm.numThreads=1;ort.env.wasm.wasmBinary=d.wasm;ort.env.logLevel='error';
        sess=await ort.InferenceSession.create(d.model,{executionProviders:['wasm'],graphOptimizationLevel:'all'});
        cv=new OffscreenCanvas(224,224);cx=cv.getContext('2d',{willReadFrequently:true});cx.imageSmoothingQuality='medium';buf=new Float32Array(3*224*224);
        await sess.run({[sess.inputNames[0]]:new ort.Tensor('float32',buf,[1,3,224,224])});let gpu='';if(d.glr)try{
          G=await makeGlrFront(d.glr.a,d.glr.b);if(G){H=await ort.InferenceSession.create(d.glr.c,{executionProviders:['wasm'],graphOptimizationLevel:'all'});gv=new OffscreenCanvas(448,448);gx=gv.getContext('2d');gx.imageSmoothingQuality='medium';await points(G.run(gv));gpu=G.name||'显卡'}
        }catch(x){G=null;gpu='';console.warn('显卡这一路没有启动：'+(x&&x.message||x))}
        postMessage({ready:1,gpu});return}
      const t0=performance.now(),b=d.box,k=224/b.w,l=224/b.h;
      cx.setTransform(k*b.c,-l*b.s,k*b.s,l*b.c,-k*(b.x),-l*(b.y));cx.drawImage(d.img,0,0);let half=null;
      if(G&&!G.lost){const q=448/(1.2*Math.max(b.w,b.h));gx.setTransform(1,0,0,1,0,0);gx.fillRect(0,0,448,448);gx.setTransform(q*b.c,-q*b.s,q*b.s,q*b.c,224-q*(b.x+b.w/2),224-q*(b.y+b.h/2));gx.drawImage(d.img,0,0);half=G.run(gv);half.catch(()=>{})}
      d.img.close();
      const p=cx.getImageData(0,0,224,224).data,n=224*224;for(let i=0;i<n;i++)for(let c=0;c<3;c++)buf[c*n+i]=(p[4*i+c]/255-M[c])/S[c];
      const o=await sess.run({[sess.inputNames[0]]:new ort.Tensor('float32',buf,[1,3,224,224])}),y=o[sess.outputNames[0]].data,z=o[sess.outputNames[1]].data;
      const m={y:Array.from(y),emb:Float32Array.from(z),t:d.t};if(half)try{m.glr=await points(half)}catch(x){G=null;m.gpu=''}
      m.ms=performance.now()-t0;postMessage(m);
    }catch(x){postMessage({error:String(x&&x.message||x).slice(0,300)})}}`;
  // 旋正后贴脸的框：脸点先绕原点转 −roll，再取外接框
  function box(pts,w,h){
    const X=n=>pts[3*n]*w,Y=n=>pts[3*n+1]*h,a=Math.atan2(Y(263)-Y(33),X(263)-X(33)),c=Math.cos(a),s=Math.sin(a);let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
    for(let n=0;n<468;n++){const x=X(n)*c+Y(n)*s,y=-X(n)*s+Y(n)*c;if(x<x0)x0=x;if(x>x1)x1=x;if(y<y0)y0=y;if(y>y1)y1=y}
    return {x:x0,y:y0,w:Math.max(8,x1-x0),h:Math.max(8,y1-y0),c,s};
  }
  function create({lib,wasm,model,glr}){
    let W=null,busy=false,next=null;const api={names:NAMES,ready:false,error:'',ms:0,count:0,gpu:'',box,
      async load(){
        W=new Worker(URL.createObjectURL(new Blob([CODE],{type:'text/javascript'})));
        const [l,a,b,g]=await Promise.all([lib(),wasm(),model(),glr?glr().catch(()=>null):null]);await new Promise((ok,no)=>{W.onmessage=e=>e.data.ready?(api.gpu=e.data.gpu||'',ok()):no(Error(e.data.error));W.onerror=e=>{e.preventDefault?.();no(Error(e.message||'情绪线程没有启动'))};W.postMessage({init:1,lib:l,wasm:a,model:b,glr:g},[a.buffer||a,b.buffer||b,...(g?[g.b,g.c.buffer]:[])])});
        W.onmessage=e=>{busy=false;const d=e.data;if(d.error){api.error=d.error;next?.(null);return}if(d.gpu==='')api.gpu='';api.ms=api.ms?api.ms+.15*(d.ms-api.ms):d.ms;api.count++;next?.(d)};api.ready=true;
      },
      get busy(){return busy},
      // 忙的时候直接跳过这一帧，不排队
      async run(source,pts,w,h,t){if(!api.ready||busy)return null;busy=true;try{const img=await createImageBitmap(source),p=new Promise(r=>next=r);W.postMessage({img,box:box(pts,w,h),t},[img]);return await p}catch(x){busy=false;api.error=String(x);return null}},
      close(){W?.terminate();W=null;api.ready=false}};
    return api;
  }
  return {create,box,names:NAMES};
})();
