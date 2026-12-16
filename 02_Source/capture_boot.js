// Same-origin, content-addressed resources. Workers transfer their input;
// give each consumer a copy while sharing one network request per asset.
const files=__MANIFEST__;
const meter=document.getElementById('live-meter');
const text=meter.querySelector('span'),bar=meter.querySelector('progress');
const loading=new Map(),received=new Map(),done=new Set(),errors=new Set();
const main=document.querySelector('main[data-player]');
const columbina=main.dataset.player==='columbina';
// Columbina loads recognition models on the first explicit camera request.
const selected=columbina?['scene']:['scene','face','body'];
const labels={scene:'角色',face:'面部识别',body:'身体识别',hand:'双手识别'};
const groups={scene:['scene'],face:['mp-bundle','mp-loader','mp-wasm','mp-face'],body:['mp-pose'],hand:['mp-hand']};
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
  const ids=groups[stage],size=ids.reduce((n,id)=>n+files[id][1],0);
  const bytes=ids.reduce((n,id)=>n+(received.get(id)||0),0);
  const percent=Math.min(100,Math.floor(bytes/size*100));
  text.textContent=(retrying?'重试中 · ':'')+labels[stage]+(percent===100?'准备中':'加载 '+percent+'%')+' · '+time;
  bar.value=percent;bar.hidden=false;
}
function show(){
  clearTimeout(hide);meter.hidden=false;
  if(!ticker)ticker=setInterval(progress,200);
  progress();
}
async function transfer(id){
  const [url,size]=files[id];
  for(let attempt=0;;attempt++){
    const controller=new AbortController();
    let timer;
    const watch=()=>{
      clearTimeout(timer);
      timer=setTimeout(()=>controller.abort(),25000);
    };
    if(attempt)retrying++;
    try{
      watch();
      const response=await fetch(url,{signal:controller.signal,cache:attempt?'reload':'force-cache',
        priority:id==='scene'?'high':id==='mp-pose'?'low':'auto'});
      if(!response.ok)throw Error(url+' HTTP '+response.status);
      // The manifest contains decoded lengths. HTTP gzip must not be
      // counted a second time in progress percentages.
      const reader=response.body.getReader(),data=new Uint8Array(size);
      let pos=0;
      for(;;){
        const chunk=await reader.read();
        if(chunk.done)break;
        watch();data.set(chunk.value,pos);pos+=chunk.value.length;
        received.set(id,pos);
      }
      if(pos!==size)throw Error(url+' 下载不完整');
      return data.buffer;
    }catch(e){
      if(attempt||!navigator.onLine)throw e;
      received.set(id,0);
    }finally{
      if(attempt)retrying--;
      clearTimeout(timer);
    }
  }
}
function shared(id){
  if(!loading.has(id))loading.set(id,transfer(id));
  return loading.get(id);
}
window.LiveAssets={
  async read(id){
    if(id==='mp-pose')await faceFiles;
    return (await shared(id)).slice(0);
  },
  ready(key){done.add(key);progress()},
  failed(key){errors.add(key);progress()},
  startHand(){
    if(!selected.includes('hand'))selected.push('hand');
    if(!done.has('hand')){
      if(!ticker)startTime=performance.now();
      show();
    }
  },
  stopHand(){
    if(selected.includes('hand'))selected.splice(selected.indexOf('hand'),1);
    if(ticker)progress();
  }
};

// Restore each mesh vertex from its 1/poseScale pixel grid, or each signed
// 16-bit displacement.
function restore(layer,key,binary){
  const pose=key==='poses',Type=pose?Uint32Array:Uint16Array;
  const [offset,count]=layer[key],w=layer.nx,n=w*layer.ny;
  const a=new Type(count);
  for(let p=0;p<Type.BYTES_PER_ELEMENT;p++)
    for(let i=0;i<count;i++)a[i]|=binary[offset+p*count+i]<<(8*p);
  for(let base=0;base<count;base+=n){
    for(let j=1;j<n;j++)if(j%w)a[base+j]+=a[base+j-1];
    for(let j=w;j<n;j++)a[base+j]+=a[base+j-w];
  }
  const channels=pose?layer.poseOrder.length:layer.modes.length;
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
async function decode(buffer){
  const stream=new Blob([buffer]).stream().pipeThrough(new DecompressionStream('gzip'));
  if(columbina)return new Response(stream).json();
  const raw=await new Response(stream).arrayBuffer();
  const length=new DataView(raw).getUint32(0,true),binary=new Uint8Array(raw,4,length);
  const scene=JSON.parse(new TextDecoder().decode(new Uint8Array(raw,4+length)));
  for(const layer of scene.layers){
    restore(layer,'poses',binary);
    if(layer.field)restore(layer,'field',binary);
  }
  return scene;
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
// In-page links do not emit pagehide. Release the active capture before
// navigating away from either player's controls, including the workflow.
for(const link of document.querySelectorAll('#roster a, .live-links a, [data-player-link], .wf-authors a[href="#wf-hands"]')){
  link.addEventListener('click',()=>{
    const camera=document.getElementById(columbina?'cap-start':'cam-toggle');
    if(camera.getAttribute('aria-pressed')==='true')camera.click();
  });
}
if(!columbina)document.querySelector('.preview').append(document.getElementById('hand-bar'));
show();
// Keep large downloads off the critical path of the interactive portrait.
// Begin the small loader scripts immediately and overlap face downloads
// with decoding. The arm and torso workers share a single pose download.
const portrait=shared('scene');
if(!columbina)for(const id of ['mp-bundle','mp-loader'])shared(id).catch(()=>{});
const faceFiles=columbina?null:portrait.then(()=>Promise.all(groups.face.map(shared))).catch(()=>{});
portrait.then(decode).then(scene=>{
  const mounted=mount(scene);
  const player=columbina?window.Columbina:window.Sand;
  const ready=player.ready.then(()=>{
    arrangePanel();
    document.getElementById('live-poster').remove();
    main.removeAttribute('data-loading');
    loading.delete('scene');
    LiveAssets.ready('scene');
  });
  return Promise.all([mounted,ready]);
}).catch(e=>{
  console.error(e);selected.splice(1);LiveAssets.failed('scene');
});
