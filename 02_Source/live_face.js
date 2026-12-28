// 新表情（试用） and 三维脸: the switches, the on-demand downloads and the way
// back. Nothing is fetched until the camera runs with one of them on. The usual
// tracker keeps running underneath, so any failure returns to it at once.
const FaceTrial=(()=>{
  'use strict';
  const KEY='remlab-face-trial',$=id=>document.getElementById(id);
  const saved=(()=>{try{return JSON.parse(localStorage.getItem(KEY))||{}}catch{return {}}})();
  const keep=(k,v)=>{saved[k]=v;try{localStorage.setItem(KEY,JSON.stringify(saved))}catch{}};
  const size=key=>LiveAssets.size(key)/1048576,mb=n=>(n<10?n.toFixed(1):Math.round(n))+' MB';
  const player=()=>window.Sand||window.Columbina;
  // `on` is 新表情 on the character, `head` the 3D head in the card. Either
  // one needs the solver; only `on` needs the second painter.
  let on=saved.on===true,head=saved.head!==false,camera=null,state='off',busy=false,solving=false;
  let parts=null,kit=null,shown=false,frame=null,slow=0,moods=null,warned=false,trouble='';

  const box=$('face-trial'),toggle=$('trial-toggle'),note=$('trial-note'),options=$('trial-options'),tuning=$('trial-tune');
  const sense=$('trial-sense'),marks=$('trial-marks'),mood=$('trial-mood'),headBtn=$('head-toggle');
  const moodRow=mood.closest('.cam-line');
  moodRow.hidden=!LiveAssets.has('mood');
  if(Number.isFinite(saved.sense))sense.value=saved.sense;
  if(saved.marks===false)marks.setAttribute('aria-pressed','false');
  mood.setAttribute('aria-pressed',String(saved.mood===true));

  function say(text){if(note.textContent!==text)note.textContent=text}
  function paint(){
    toggle.setAttribute('aria-pressed',String(on));options.hidden=tuning.hidden=!on;box.dataset.state=state;
    headBtn.setAttribute('aria-pressed',String(head));$('cam-screen').classList.toggle('no-head',!head);
    if(state==='failed')return;
    say(!on?'':!camera?(parts?'':'开启摄像头后下载，约 '+mb(size('expression'))+'。'):state==='loading'?'正在下载…':
      state==='learning'?'看镜头放松脸，正在记住你平常的样子…':'');
    if(!note.textContent)say(trouble);
  }
  function tune(){
    const v=+sense.value;
    sense.nextElementSibling.textContent=v<25?'沉稳':v<60?'适中':v<85?'灵敏':'很灵敏';
    sense.style.setProperty('--pct',v+'%');
    if(!parts)return;
    parts.solver.sense=v/100;parts.solver.marks=marks.getAttribute('aria-pressed')==='true';
  }
  // Decode the pack and start its solver.
  async function load(){
    LiveAssets.addPack('expression');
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
    parts={code,art,solver:code.createFaceSolver(pack.head.tables),probe:code.probe(),engine:code.moodEngine};
    LiveAssets.ready('expression');tune();
  }
  // Build the second painter. The player steps the solver once a frame.
  async function dress(){
    const next=await player().faceKit.build(parts.code,parts.art);
    next.advance=(dt,turn)=>{
      next.feed(frame=parts.solver.frame(dt,turn));
      // Software rendering can take a second a frame. Do not hold her hostage.
      slow=dt>.12?slow+dt:Math.max(0,slow-dt);
      if(slow>6)throw Error('这台设备画不动');
    };
    next.failed=fail;
    kit=next;
  }
  function wear(value){
    if(kit&&value!==shown){player().faceKit.use(value?kit:null);shown=value}
  }
  // While she wears the kit her own frames move the solver; otherwise the head does.
  const follow=dt=>shown?frame:frame=parts.solver.frame(dt,{yaw:0,pitch:0});
  function rest(){
    solving=false;camera?.engine.probe(null);
    LiveAssets.dropPack('expression');LiveAssets.dropPack('mood');
  }
  function fail(e){
    console.error('新表情没有启动',e);
    wear(false);state='failed';on=false;kit=null;shown=false;
    const offline=/下载/.test(e.message);
    if(!offline)keep('on',false);
    paint();say((offline?'下载没有完成':/画不动/.test(e.message)?'这台设备跑不动新表情':'新表情没有启动')+'，已换回原来的表情。');
    if(!(head&&HeadView.room&&parts))rest();
  }
  function failHead(e){
    console.error('三维脸没有启动',e);
    trouble=(/画不动/.test(e.message)?'这台设备跑不动三维脸':'三维脸没有启动')+'，点「三维脸」可以再试。';
    HeadView.stop();head=false;paint();
    if(!on)rest();
  }
  HeadView.failed=failHead;
  // Bring up whatever is switched on. Runs again if that changed meanwhile.
  async function begin(){
    const wanted=()=>camera&&(on||head&&HeadView.room);
    if(busy||!wanted())return paint();
    busy=true;slow=0;
    try{
      if(on&&!kit)state='loading';
      paint();
      if(!parts)await load();
      if(on&&!kit)await dress();
    }catch(e){
      busy=false;
      if(on)fail(e);
      if(!parts)failHead(e);
      return;
    }
    busy=false;
    if(!wanted()){if(state==='loading')state='off';return paint()}
    if(on&&!kit)return begin();
    if(!solving){
      solving=true;parts.solver.restart();camera.engine.probe(parts.probe);
    }
    if(on&&state!=='on')state='learning';
    paint();
    if(on&&mood.getAttribute('aria-pressed')==='true')feelings();
    if(head&&HeadView.room)HeadView.start(follow).then(()=>{if(!camera||!head)HeadView.stop()},failHead);
  }
  function relearn(){
    wear(false);parts.solver.restart();
    if(on)state='learning';
    paint();
  }

  // Optional, and only in builds that carry the mood model.
  async function feelings(){
    if(!parts||moodRow.hidden)return;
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
      parts.solver.engine=engine;relearn();
    }catch(e){
      console.error('情绪识别没有启动',e);moods=null;LiveAssets.dropPack('mood');
      mood.setAttribute('aria-pressed','false');mood.title='情绪识别没有启动，新表情照常能用';
    }
  }

  toggle.onclick=()=>{
    on=!on;keep('on',on);
    if(on)begin();
    else{
      wear(false);if(state!=='loading')state='off';
      if(solving&&!(head&&HeadView.room))rest();
    }
    paint();
  };
  headBtn.onclick=()=>{
    head=!head;trouble='';keep('head',head);paint();
    if(head)begin();
    else{HeadView.stop();if(solving&&!on)rest()}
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

  // The card grew back from the small-window layout.
  new ResizeObserver(()=>{if(camera&&head&&HeadView.room&&!HeadView.running)begin()}).observe($('cam-head'));
  // A lost graphics context takes the second painter with it.
  document.querySelector('#stage canvas').addEventListener('webglcontextlost',()=>{wear(false);kit=null;shown=false});

  return {
    // Called by the camera controller.
    start(c){camera=c;if(state==='failed')state='off';begin()},
    stop(){
      wear(false);HeadView.stop();rest();camera=null;
      if(state!=='loading')state='off';
      paint();
    },
    calibrate(){if(solving)relearn()},
    observe(result,t,handFrame){
      if(!solving)return;
      try{
        if(result.extra?.error&&!warned){warned=true;console.warn('嘴和眼白量不到，只用面部点',result.extra.error)}
        parts.solver.observe(result,camera.video,t,handFrame);
        if(state==='learning'&&kit&&parts.solver.ready){
          kit.feed(frame=parts.solver.frame(1/60,{yaw:0,pitch:0}));
          state='on';wear(true);paint();
        }
      }catch(e){if(on)fail(e);failHead(e)}
    },
    get state(){return state},get on(){return on},get head(){return head},get view(){return HeadView},get trouble(){return trouble},get solver(){return parts?.solver},
    get kit(){return kit},get mood(){return parts?.solver.engine}
  };
})();
window.FaceTrial=FaceTrial;
