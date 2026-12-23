// 新表情（试用）: the switch, the on-demand download and the way back.
// Nothing is fetched until the switch is on and the camera runs. The usual
// tracker keeps running underneath, so any failure returns to it at once.
const FaceTrial=(()=>{
  'use strict';
  const KEY='remlab-face-trial',$=id=>document.getElementById(id);
  const saved=(()=>{try{return JSON.parse(localStorage.getItem(KEY))||{}}catch{return {}}})();
  const keep=(k,v)=>{saved[k]=v;try{localStorage.setItem(KEY,JSON.stringify(saved))}catch{}};
  const size=key=>LiveAssets.size(key)/1048576,mb=n=>(n<10?n.toFixed(1):Math.round(n))+' MB';
  let on=saved.on===true,camera=null,parts=null,loading=null,state='off',slow=0,moods=null,warned=false;

  const box=document.createElement('div');
  box.id='face-trial';
  box.innerHTML='<button id="trial-toggle" type="button" aria-pressed="false">新表情（试用）</button>'+
    '<div id="trial-note" role="status"></div>'+
    '<div id="trial-options" hidden><label>灵敏度<input id="trial-sense" type="range" min="0" max="100" step="5" value="40"><output></output></label>'+
    '<div class="pair"><button id="trial-marks" type="button" aria-pressed="true" title="怒筋、眼泪、汗滴这类漫画符号">漫画符号</button>'+
    '<button id="trial-mood" type="button" aria-pressed="false" hidden>情绪识别</button></div></div>';
  $('cam-tune').before(box);
  const toggle=$('trial-toggle'),note=$('trial-note'),options=$('trial-options');
  const sense=$('trial-sense'),marks=$('trial-marks'),mood=$('trial-mood');
  mood.hidden=!LiveAssets.has('mood');
  if(Number.isFinite(saved.sense))sense.value=saved.sense;
  if(saved.marks===false)marks.setAttribute('aria-pressed','false');
  mood.setAttribute('aria-pressed',String(saved.mood===true));

  function say(text){if(note.textContent!==text)note.textContent=text}
  function paint(){
    toggle.setAttribute('aria-pressed',String(on));options.hidden=!on;box.dataset.state=state;
    if(state==='failed')return;
    say(!on?'':!camera?'开启摄像头后'+(parts?'开始。':'下载，约 '+mb(size('expression'))+'。'):state==='loading'?'正在下载…':
      state==='learning'?'看镜头放松脸，正在记住你平常的样子…':state==='on'?'新表情跟随中。':'');
  }
  function tune(){
    const v=+sense.value;
    sense.nextElementSibling.textContent=v<25?'沉稳':v<60?'适中':v<85?'灵敏':'很灵敏';
    sense.style.setProperty('--pct',v+'%');
    if(!parts)return;
    parts.solver.sense=v/100;parts.solver.marks=marks.getAttribute('aria-pressed')==='true';
  }
  // Decode, build the second painter, and hand its frames to the player.
  async function build(){
    const pack=await LiveAssets.unpack('expression');
    const url=URL.createObjectURL(new Blob([pack.head.code],{type:'text/javascript'}));
    let code;
    try{code=await import(url)}finally{URL.revokeObjectURL(url)}
    const art={};
    await Promise.all(Object.entries(pack.head.art).map(async([name,[start,length]])=>{
      const link=URL.createObjectURL(new Blob([pack.binary.subarray(start,start+length)],{type:'image/webp'}));
      const image=new Image();
      image.src=link;await image.decode();URL.revokeObjectURL(link);art[name]=image;
    }));
    const solver=code.createFaceSolver(pack.head.tables);
    const kit=await Sand.faceKit.build(code,art);
    kit.advance=(dt,turn)=>{
      kit.feed(solver.frame(dt,turn));
      // Software rendering can take a second a frame. Do not hold her hostage.
      slow=dt>.12?slow+dt:Math.max(0,slow-dt);
      if(slow>6)throw Error('这台设备画不动');
    };
    kit.failed=fail;
    return {solver,kit,probe:code.probe(),engine:code.moodEngine};
  }
  function release(){
    if(parts)Sand.faceKit.use(null);
    camera?.engine.probe(null);
    LiveAssets.dropPack('expression');LiveAssets.dropPack('mood');
  }
  function fail(e){
    console.error('新表情没有启动',e);
    release();state='failed';on=false;loading=null;
    const offline=/下载/.test(e.message);
    if(!offline)keep('on',false);
    paint();say((offline?'下载没有完成':/画不动/.test(e.message)?'这台设备跑不动新表情':'新表情没有启动')+'，已换回原来的表情。');
  }
  async function begin(){
    if(!on||!camera||state==='loading')return;
    const session=camera;
    slow=0;
    try{
      if(!parts){
        state='loading';paint();LiveAssets.addPack('expression');
        parts=await (loading||=build());loading=null;
        LiveAssets.ready('expression');tune();
      }
      if(!on||camera!==session){state='off';if(on&&camera)return begin();return paint()}
      state='learning';paint();
      parts.solver.restart();camera.engine.probe(parts.probe);
      if(mood.getAttribute('aria-pressed')==='true')feelings();
    }catch(e){fail(e)}
  }
  function end(){release();if(state!=='loading')state='off';paint()}

  // Optional, and only in builds that carry the mood model.
  async function feelings(){
    if(!parts||mood.hidden)return;
    if(mood.getAttribute('aria-pressed')!=='true'){parts.solver.engine=null;return}
    try{
      if(!moods){
        LiveAssets.addPack('mood');
        const raw=async id=>new Response(new Blob([await LiveAssets.read(id)]).stream()
          .pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
        moods=(async()=>{
          const engine=parts.engine.create({lib:()=>raw('ort-lib'),wasm:async()=>new Uint8Array(await raw('ort-wasm')),
            model:async()=>new Uint8Array(await raw('mood-model')),
            glr:async()=>({a:JSON.parse(new TextDecoder().decode(await raw('glr-a'))),b:await raw('glr-b'),c:new Uint8Array(await raw('glr-c'))})});
          await engine.load();return engine;
        })();
      }
      const engine=await moods;
      LiveAssets.ready('mood');
      if(mood.getAttribute('aria-pressed')!=='true'||!on||!camera)return;
      parts.solver.engine=engine;parts.solver.restart();
      Sand.faceKit.use(null);state='learning';paint();
    }catch(e){
      console.error('情绪识别没有启动',e);moods=null;LiveAssets.dropPack('mood');
      mood.setAttribute('aria-pressed','false');mood.title='情绪识别没有启动，新表情照常能用';
    }
  }

  toggle.onclick=()=>{
    on=!on;keep('on',on);state=state==='loading'?state:'off';
    if(on)begin();else end();
    paint();
  };
  sense.oninput=()=>{tune();keep('sense',+sense.value)};
  marks.onclick=()=>{
    const v=marks.getAttribute('aria-pressed')!=='true';
    marks.setAttribute('aria-pressed',String(v));keep('marks',v);tune();
  };
  mood.onclick=()=>{
    const v=mood.getAttribute('aria-pressed')!=='true';
    mood.setAttribute('aria-pressed',String(v));keep('mood',v);
    if(camera&&on)feelings();
  };
  tune();paint();

  return {
    // Called by the camera controller.
    start(c){camera=c;if(state==='failed')state='off';begin();paint()},
    stop(){release();camera=null;if(state!=='loading')state='off';paint()},
    calibrate(){
      if(!parts||state!=='on'&&state!=='learning')return;
      parts.solver.restart();Sand.faceKit.use(null);state='learning';paint();
    },
    observe(result,t){
      if(state!=='on'&&state!=='learning')return;
      try{
        if(result.extra?.error&&!warned){warned=true;console.warn('嘴和眼白量不到，只用面部点',result.extra.error)}
        parts.solver.observe(result,camera.video,t);
        if(state==='learning'&&parts.solver.ready){
          parts.kit.feed(parts.solver.frame(1/60,{yaw:0,pitch:0}));
          Sand.faceKit.use(parts.kit);state='on';paint();
        }
      }catch(e){fail(e)}
    },
    get state(){return state},get on(){return on},get solver(){return parts?.solver},get kit(){return parts?.kit},
    get mood(){return parts?.solver.engine}
  };
})();
window.FaceTrial=FaceTrial;
