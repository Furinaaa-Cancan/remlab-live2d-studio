// 声音：只取响度、音高、亮度和起伏，不录音、不识别说了什么。哭、吼、笑在脸上不一定明显，声音里往往很明显。
const VoiceSense=(()=>{
  const clip=(v,a=0,b=1)=>Math.max(a,Math.min(b,v));
  // 一帧波形 → 响度(dB)、音高(Hz，没有就是 0)、浊音程度、频谱重心(Hz)
  function frame(x,rate,spec,binHz){
    let e=0;for(const v of x)e+=v*v;const db=10*Math.log10(e/x.length+1e-10);let hz=0,voiced=0;
    if(db>-55){
      const lo=Math.floor(rate/620),hi=Math.min(x.length>>1,Math.ceil(rate/85)),n=x.length-hi,step=2,R=new Float32Array(hi+1);let best=0,at=0,e0=1e-9;for(let i=0;i<n;i+=step)e0+=x[i]*x[i];
      for(let k=lo;k<=hi;k++){let c=0,p=1e-9;for(let i=0;i<n;i+=step){c+=x[i]*x[i+k];p+=x[i+k]*x[i+k]}R[k]=c/Math.sqrt(e0*p);if(R[k]>best){best=R[k];at=k}}
      // 取第一个够高的峰，避免报低八度
      for(let k=lo+1;k<at;k++)if(R[k]>.94*best&&R[k]>=R[k-1]&&R[k]>=R[k+1]){at=k;break}
      voiced=clip((best-.45)/.35);if(voiced>.1)hz=rate/at;
    }
    let s=1e-9,c=0;if(spec)for(let i=2;i<spec.length;i++){const a=Math.pow(10,spec[i]/20);s+=a;c+=a*i*binHz}
    return {db,hz,voiced,bright:c/s};
  }
  function create(){
    let ctx=null,stream=null,node=null,buf,spec,floor=-60,base=null,first=[],H=[],last=null;const med=a=>[...a].sort((x,y)=>x-y)[a.length>>1];
    const api={on:false,
      async start(){if(api.on)return;stream=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:false,noiseSuppression:false,autoGainControl:false}});ctx=new AudioContext();await ctx.resume();node=ctx.createAnalyser();node.fftSize=2048;node.smoothingTimeConstant=0;ctx.createMediaStreamSource(stream).connect(node);buf=new Float32Array(2048);spec=new Float32Array(1024);api.on=true},
      stop(){api.on=false;stream?.getTracks().forEach(t=>t.stop());ctx?.close();ctx=stream=node=null;H=[];last=null},
      // 平时说话的响度和音高慢慢学，哭喊都是相对他自己平时的声音来判断
      feed(f,t){
        if(f.db<floor)floor+=.2*(f.db-floor);else floor+=.002*(f.db-floor);const speech=f.db>floor+14&&f.voiced>.3;
        if(speech&&!base){first.push(f);if(first.length>=24)base={db:med(first.map(h=>h.db)),hz:med(first.map(h=>h.hz).filter(v=>v>0)),bright:med(first.map(h=>h.bright))}}
        else if(speech){const k=.004;base.db+=k*(f.db-base.db);if(f.hz)base.hz+=k*(f.hz-base.hz);base.bright+=k*(f.bright-base.bright)}
        H.push({t,...f,speech});while(H.length&&t-H[0].t>1.6)H.shift();const V=H.filter(h=>h.speech),B=base||{db:0,hz:1e3,bright:9e3},mean=k=>V.length?V.reduce((s,h)=>s+h[k],0)/V.length:0;
        const level=clip((f.db-floor-10)/28),loud=V.length>4?clip((mean('db')-B.db-5)/11):0,high=V.length>4?clip(Math.log2(Math.max(1,mean('hz'))/B.hz-.15)/.6):0,edge=V.length>4?clip((mean('bright')-B.bright)/900):0;
        // 一抽一抽：响度在 1.5–6 赫兹上起伏的幅度
        let ac=0;if(H.length>20){const m=H.reduce((s,h)=>s+h.db,0)/H.length;let z=0,d=0,p=0;for(const h of H){const v=h.db-m;d+=v*v;if(p&&Math.sign(v)!==p&&Math.abs(v)>1.5)z++;if(Math.abs(v)>1.5)p=Math.sign(v)}const rate=z/2/(H.at(-1).t-H[0].t+1e-3);ac=clip(Math.sqrt(d/H.length)/9)*clip((rate-1)/1)*clip((7-rate)/2)}
        return last={db:f.db,bright:f.bright,level,loud,high,edge,burst:ac,voiced:f.voiced,shout:loud*Math.max(.35,edge),cry:clip(1.25*Math.sqrt(ac*high))*clip(V.length/8)*(1-.5*loud*edge),speech};
      },
      read(t){if(!api.on||!node)return null;node.getFloatTimeDomainData(buf);node.getFloatFrequencyData(spec);return api.feed(frame(buf,ctx.sampleRate,spec,ctx.sampleRate/2048),t)},
      get last(){return last}};
    return api;
  }
  return {create,frame};
})();
if(typeof module!=='undefined')module.exports={VoiceSense};
