// Shared, content-addressed resources. Workers transfer their input;
// give each consumer a copy while sharing one network request per asset.
const files=__MANIFEST__;
// Ordinary local builds remain self-contained. The downloaded launcher
// explicitly opts into the same verified assets as the public site.
const portable=location.protocol==='file:'&&window.remLabLauncher;
const mirrors=portable||location.href.startsWith(__PUBLIC_SITE__)?__MIRRORS__:{};
const cdnHosts=['https://cdn.jsdmirror.com','https://cdn.jsdelivr.net'];
let route;
const meter=document.getElementById('live-meter');
const text=meter.querySelector('span'),bar=meter.querySelector('progress');
const loading=new Map(),received=new Map(),done=new Set(),errors=new Set();
const main=document.querySelector('main[data-player]');
const columbina=main.dataset.player==='columbina';
// A navigation or a poster visit can leave the canvas alive but invisible.
// Keep exactly one pending callback and resume the existing pose.
const selected=['scene'];
// One budget for the two video workers and the WebGL stage. Normalise by the
// actual camera period, so a 15 Hz source isn't mistaken for a slow tracker.
function capturePacing(){
  let load=0,level=0,last=-Infinity,changed=0,frame=-1,bodyTurn=false,period=0;
  function reset(){
    load=level=period=0;last=-Infinity;frame=-1;
  }
  function observe(ms,interval,visible){
    const now=performance.now();
    if(now-last>450){reset();changed=now}
    if(!visible)return;
    last=now;period=interval;
    // A clipped EWMA rejects a one-off shader compile. Shed load in two steps:
    // drop surplus redraws first, then alternate face/body only if still late.
    load+=.16*(Math.min(2,ms/period)-load);
    if(now-changed>=500&&level<2&&load>(level?1.25:1.05)){
      level++;changed=now;
    }else if(level&&now-changed>=1200&&load<.80){
      level--;changed=now;
    }
  }
  return {
    observe,reset,
    get active(){return performance.now()-last<=450},
    get limitDraw(){return level>0&&this.active},
    skip(stamp,pose){
      if(level<2||period>40||!this.active)return false;
      if(frame!==stamp){frame=stamp;bodyTurn=!bodyTurn}
      return pose!==bodyTurn;
    }
  };
}
const pacing=capturePacing();
let lastDraw=-Infinity;
let inView=true,away=false,drawStage=null,stageFrame=null;
function stageVisible(){return inView&&!away&&!document.hidden}
function syncStage(){
  if(!stageVisible()){
    if(stageFrame!==null)cancelAnimationFrame(stageFrame);
    stageFrame=null;
  }else if(drawStage&&stageFrame===null){
    stageFrame=requestAnimationFrame(now=>{
      stageFrame=null;
      if(pacing.limitDraw&&now-lastDraw<31){syncStage();return}
      lastDraw=now;
      const draw=drawStage;
      drawStage=null;
      draw(now);
    });
  }
}
function requestStage(draw){drawStage=draw;syncStage()}
function cancelStage(){
  drawStage=null;
  if(stageFrame!==null)cancelAnimationFrame(stageFrame);
  stageFrame=null;
}
new IntersectionObserver(entries=>{
  inView=entries.at(-1).intersectionRatio>0;
  syncStage();
}, {threshold:[0,.001]}).observe(main.querySelector('.portrait'));
document.addEventListener('visibilitychange',syncStage);
window.addEventListener('pagehide',()=>{
  away=true;syncStage();
  // Discard the page's in-memory model copies. The browser HTTP cache
  // retains the hashed resources across the two player URLs.
  loading.clear();route=null;
  for(const key of ['face','body','hand'])done.delete(key);
  received.clear();
});
window.addEventListener('pageshow',()=>{away=false;syncStage()});
const labels={scene:'角色',face:'面部识别',body:'身体识别',hand:'双手识别',expression:'表情算法',head3d:'三维脸',mood:'情绪识别'};
const groups={scene:['scene'],face:['mp-bundle','mp-loader','mp-face','mp-wasm'],body:['mp-pose'],hand:['mp-hand'],
  // Optional packs, fetched with the camera on while their own switch is on.
  expression:['expression'],head3d:['head3d'],mood:['ort-lib','ort-wasm','mood-model','glr-a','glr-b','glr-c']};
let ticker,hide,retrying=0,startTime=0;
function progress(){
  const stage=selected.find(key=>!done.has(key)&&!errors.has(key));
  const time=((performance.now()-startTime)/1000).toFixed(1)+' 秒';
  if(!stage){
    clearInterval(ticker);ticker=null;
    bar.hidden=true;
    if(errors.size){
      text.textContent=[...errors].map(k=>labels[k]).join('、')+'加载失败';
      if(!meter.querySelector('button')){
        const retry=document.createElement('button');retry.textContent='重新加载';
        retry.onclick=()=>location.reload();meter.append(retry);
      }
    }else{
      text.textContent='加载完成 · '+time;
      clearTimeout(hide);hide=setTimeout(()=>{meter.hidden=true},2300);
    }
    return;
  }
  const parts=groups[stage].flatMap(id=>files[id]);
  const size=parts.reduce((n,[,length])=>n+length,0);
  const bytes=groups[stage].reduce((n,id)=>{
    const local=files[id].reduce((sum,[url])=>sum+(received.get(url)||0),0);
    return n+(received.get(id)||local);
  },0);
  const percent=Math.min(100,Math.floor(bytes/size*100));
  text.textContent=(retrying?'重试中 · ':'')+labels[stage]+(percent===100?'准备中':'加载 '+percent+'%')+' · '+time;
  bar.value=percent;bar.hidden=false;
}
function show(){
  clearTimeout(hide);meter.hidden=false;
  if(!ticker)ticker=setInterval(progress,200);
  progress();
}
async function transfer(url,data,priority,id,signal,onStall){
  const size=data.byteLength;
  for(let attempt=0;;attempt++){
    const controller=new AbortController();
    const probe=id==='mp-bundle';
    let timer,stall,deadline;
    const watch=()=>{
      clearTimeout(timer);
      if(!probe)timer=setTimeout(()=>controller.abort(),id?12000:45000);
      if(onStall){
        clearTimeout(stall);
        stall=setTimeout(onStall,3000);
      }
    };
    if(attempt)retrying++;
    try{
      watch();
      // A peer trickling bytes can keep the idle timer alive forever.
      if(id)deadline=setTimeout(()=>controller.abort(),probe?9000:30000);
      const requestSignal=signal?AbortSignal.any([controller.signal,signal]):controller.signal;
      const response=await fetch(url,{signal:requestSignal,cache:attempt?'reload':'force-cache',
        priority, ...(id?{credentials:'omit',referrerPolicy:'no-referrer',redirect:'error'}:{})});
      if(!response.ok)throw Error(url+' HTTP '+response.status);
      // The manifest contains decoded lengths. HTTP gzip must not be
      // counted a second time in progress percentages.
      const reader=response.body.getReader();
      let pos=0;
      for(;;){
        const chunk=await reader.read();
        requestSignal.throwIfAborted();
        if(chunk.done)break;
        if(!chunk.value.length)continue;
        watch();data.set(chunk.value,pos);pos+=chunk.value.length;
        // The two copies overlap. Never add their byte counts together.
        if(!id)received.set(url,pos);
        else if(pos>(received.get(id)||0))received.set(id,pos);
      }
      if(pos!==size)throw Error(url+' 下载不完整');
      if(id){
        const digest=await crypto.subtle.digest('SHA-256',data);
        requestSignal.throwIfAborted();
        if(btoa(String.fromCharCode(...new Uint8Array(digest)))!==mirrors[id][1])throw Error('识别文件校验失败');
      }
      return;
    }catch(e){
      controller.abort();
      if(id)throw e;
      if(attempt||!navigator.onLine)throw new Error('资源下载失败，请检查网络后重试。',{cause:e});
      received.set(url,0);
    }finally{
      if(attempt)retrying--;
      clearTimeout(timer);clearTimeout(stall);clearTimeout(deadline);
    }
  }
}
// Three same-origin slots, separate from the CDN. Three chunks fit a
// tracker, so a free slot can start pose while the other hand chunks finish.
const queue=[];
let active=0;
async function download(url,bytes,priority){
  if(active===3)await new Promise(resolve=>{
    // A runtime fallback is needed by every detector, even if the model
    // queue has already filled while waiting for the CDN.
    if(priority==='high')queue.unshift(resolve);
    else queue.push(resolve);
  });
  else active++;
  try{await transfer(url,bytes,priority)}
  finally{
    if(queue.length)queue.shift()();
    else active--;
  }
}
// Reverse the byte shuffle once per shared model, before the workers take
// their own copies. Odd-length archives have one more even-indexed byte.
function restoreFile(id,data){
  if(id!=='mp-hand'&&id!=='mp-pose'&&id!=='mp-face')return data;
  const n=data.length>>>1,out=new Uint8Array(data.length);
  for(let i=0;i<n;i++){
    out[2*i]=data[n+i];out[2*i+1]=data[i];
  }
  if(data.length%2)out[2*n]=data[2*n];
  return out;
}
// Probe both hosts with the small shared module. For larger files, keep
// the first download alive and allocate a second buffer only if necessary.
async function fromCDN(id,size,priority,preferred){
  const race=new AbortController();
  async function read(host,onStall){
    const data=new Uint8Array(size);
    await transfer(host+mirrors[id][0],data,priority,id,race.signal,onStall);
    return {host,buffer:data.buffer};
  }
  let pace;
  try{
    if(!preferred)return await Promise.any(cdnHosts.map(host=>read(host)));
    let launch;
    const backup=new Promise(resolve=>{launch=resolve});
    const first=read(preferred,launch);
    first.catch(launch);
    // At this pace the primary would miss its 30 s deadline.
    pace=setTimeout(()=>{if((received.get(id)||0)<size/3)launch()},10000);
    return await Promise.any([first,backup.then(()=>read(cdnHosts.find(host=>host!==preferred)))]);
  }catch{
    received.delete(id);
    return null;
  }finally{
    clearTimeout(pace);
    race.abort();
  }
}
async function assemble(id){
  const parts=files[id],size=parts.reduce((n,[,length])=>n+length,0);
  const priority=id==='scene'||groups.face.includes(id)?'high':id==='mp-pose'?'low':'auto';
  if(mirrors[id]){
    const cdn=await (route??=fromCDN('mp-bundle',files['mp-bundle'][0][1],'high'));
    if(cdn){
      const result=id==='mp-bundle'?cdn:await fromCDN(id,size,priority,cdn.host);
      if(result)return result.buffer;
    }
  }
  // Only same-origin chunks need the byte shuffle reversed.
  const data=new Uint8Array(size);
  let offset=0;
  await Promise.all(parts.map(([url,length])=>{
    const start=offset;offset+=length;
    return download(url,data.subarray(start,offset),priority);
  }));
  return restoreFile(id,data).buffer;
}
function shared(id){
  if(!loading.has(id)){
    const job=assemble(id);
    loading.set(id,job);
    job.catch(()=>{if(loading.get(id)===job)loading.delete(id)});
  }
  return loading.get(id);
}
window.LiveAssets={
  get stageVisible(){return stageVisible()},
  pacing,
  async read(id){
    return (await shared(id)).slice(0);
  },
  beginCapture(){
    const hands=columbina||document.getElementById('hand-toggle').getAttribute('aria-pressed')==='true';
    selected.splice(1,selected.length,'face');
    if(hands)selected.push('hand');
    selected.push('body');
    errors.clear();meter.querySelector('button')?.remove();
    startTime=performance.now();show();
    // Queue in priority order after permission. A slow face response holds
    // just its own slot, so hands can download while it is still pending.
    for(const key of selected.slice(1))for(const id of groups[key])shared(id);
  },
  endCapture(){
    selected.splice(1);clearInterval(ticker);ticker=null;meter.hidden=true;
  },
  ready(key){done.add(key);progress()},
  failed(key){errors.add(key);progress()},
  has:key=>groups[key].every(id=>files[id]),
  size:key=>groups[key].flatMap(id=>files[id]??[]).reduce((n,[,length])=>n+length,0),
  addPack(key){
    if(!selected.includes(key))selected.push(key);
    if(!done.has(key)){
      if(!ticker)startTime=performance.now();
      show();
    }
  },
  dropPack(key){
    if(selected.includes(key))selected.splice(selected.indexOf(key),1);
    if(ticker)progress();
  },
  startHand(){this.addPack('hand')},
  stopHand(){this.dropPack('hand')},
  // A gzip file holding a length, that many bytes of binary, then JSON.
  async unpack(id){
    const buffer=await shared(id);
    loading.delete(id);
    return inflate(buffer);
  }
};

// Restore each mesh vertex from its 1/poseScale pixel grid, or each signed
// 16-bit displacement.
function unpack(binary,[offset,count],Type){
  const a=new Type(count);
  for(let p=0;p<Type.BYTES_PER_ELEMENT;p++)
    for(let i=0;i<count;i++)a[i]|=binary[offset+p*count+i]<<(8*p);
  return a;
}
function restore(layer,key,binary){
  const pose=key==='poses',Type=pose?Uint32Array:Uint16Array;
  const a=unpack(binary,layer[key],Type),w=layer.nx,n=w*layer.ny;
  // Undo ZigZag before accumulating the spatial deltas in each byte width.
  for(let i=0;i<a.length;i++)a[i]=(a[i]>>>1)^-(a[i]&1);
  for(let base=0;base<a.length;base+=n){
    for(let j=1;j<n;j++)if(j%w)a[base+j]+=a[base+j-1];
    for(let j=w;j<n;j++)a[base+j]+=a[base+j-w];
  }
  const channels=pose?layer.poseOrder.length:a.length/(2*n);
  const out=new Type(2*n*channels);
  for(let k=0;k<channels;k++){
    const j=(pose?layer.poseOrder[k]:k)*2*n;
    for(let i=0,q=k*2*n;i<n;i++){out[q++]=a[j+i];out[q++]=a[j+n+i]}
  }
  if(!pose){layer[key]=new Int16Array(out.buffer);return}
  const grid=new Int32Array(out.buffer),scale=layer.poseScale,v=new Float32Array(grid.length);
  for(let i=0;i<grid.length;i++)v[i]=grid[i]/scale;
  layer[key]=v;
}
async function inflate(buffer){
  const stream=new Blob([buffer]).stream().pipeThrough(new DecompressionStream('gzip'));
  const raw=await new Response(stream).arrayBuffer();
  const length=new DataView(raw).getUint32(0,true),binary=new Uint8Array(raw,4,length);
  return {binary,head:JSON.parse(new TextDecoder().decode(new Uint8Array(raw,4+length)))};
}
async function decode(buffer){
  const {binary,head:scene}=await inflate(buffer);
  for(const layer of scene.layers??scene.frontToBack){
    if(!layer.poses)continue;
    restore(layer,'poses',binary);
    if(layer.field)restore(layer,'field',binary);
  }
  if(columbina)restoreColumbina(scene,binary);
  return scene;
}

function restoreColumbina(scene,binary){
  const textures=new Map();
  for(const layer of [...scene.frontToBack,...scene.armArt]){
    const [start,length]=layer.image;
    if(!textures.has(start)){
      textures.set(start,new Blob([binary.subarray(start,start+length)],{type:'image/webp'}));
    }
    layer.image=textures.get(start);
    const stride=layer.nx*layer.ny*2;
    if(layer.poses){
      const grid=layer.poses;
      layer.poses=layer.poseOrder.map((_,i)=>grid.subarray(i*stride,(i+1)*stride));
    }
    if(layer.field){
      const field=Float32Array.from(layer.field,x=>x/512);
      layer.drives.forEach((d,i)=>d.field=field.subarray(i*stride,(i+1)*stride));
      delete layer.field;
    }
  }
  const keys=unpack(binary,scene.sand.tracks,Int32Array);
  const stride=2*21*3;
  for(let i=stride;i<keys.length;i++)keys[i]+=keys[i-stride];
  let i=0;
  const hand=()=>Array.from({length:21},()=>[keys[i++]/1000,keys[i++]/1000,keys[i++]/1000]);
  scene.sand.handKeys=Array.from({length:keys.length/stride},()=>[hand(),hand()]);
}

// Keep shared controls in the same positions. The five compact tabs already
// own references to their groups. Moving the nodes keeps their bindings intact.
function arrangePanel(){
  const pose=main.querySelector('#b-pose-group');
  pose.before(main.querySelector('#b-faces').closest('details'));
  pose.querySelector('.inside').prepend(pose.querySelector('.hand-opt'));
  if(columbina){
    const wing=pose.querySelector('#wing-demo');
    wing.after(...['flap','charms'].map(key=>main.querySelector('.line[data-parameter="'+key+'"]')));
  }
}

async function mount(scene){
  /*PLAYER*/
}
/*PANEL*/
// In-page links do not emit pagehide. Release the active capture before
// navigating away from either player's controls, including the workflow.
for(const link of document.querySelectorAll('#roster a, .live-links a, [data-player-link], .wf-authors a[href$="#wf-hands"]')){
  link.addEventListener('click',()=>{
    const camera=document.getElementById(columbina?'cap-start':'cam-toggle');
    if(camera.getAttribute('aria-pressed')==='true')camera.click();
  });
}
// Both characters keep the hand bar under the stage.
document.querySelector('.preview').append(document.getElementById('hand-bar'));
show();
// No camera or poster download competes with the initial portrait.
const portrait=window.initialPortrait?Promise.resolve(window.initialPortrait):shared('scene');
delete window.initialPortrait;
portrait.then(decode).then(scene=>{
  const mounted=mount(scene);
  const player=columbina?window.Columbina:window.Sand;
  const ready=player.ready.then(()=>{
    arrangePanel();unifyPanel(player);
    document.getElementById('live-poster').remove();
    main.removeAttribute('data-loading');
    loading.delete('scene');
    LiveAssets.ready('scene');
  });
  return Promise.all([mounted,ready]);
}).catch(e=>{
  console.error(e);selected.splice(1);LiveAssets.failed('scene');
});
