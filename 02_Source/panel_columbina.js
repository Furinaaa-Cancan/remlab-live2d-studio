// Columbina's camera card, face positioning and hand bar, laid out and
// labelled like Sandrone's. They drive her own capture session through
// window.ColumbinaCam; her original launcher and bottom bar stay hidden.
window.Columbina.ready.then(()=>{
  'use strict';
  const $=id=>document.getElementById(id),cam=window.ColumbinaCam;
  const press=(el,on)=>el.setAttribute('aria-pressed',String(on));
  const start=$('cap-start'),toggle=$('cam-toggle'),status=$('cam-status');
  const view=$('cam-view'),tools=$('cam-tools'),show=$('cam-show'),bodyBtn=$('body-toggle');
  const say=html=>{status.innerHTML=html};
  const dots=$('cap-dots');
  view.append(dots);
  // Draw the skeleton at the size it is shown, so the small inset stays crisp.
  new ResizeObserver(()=>{
    const k=1.6*Math.min(2,devicePixelRatio||1),w=Math.round(view.clientWidth*k),h=Math.round(view.clientHeight*k);
    if(w&&h&&(dots.width!==w||dots.height!==h)){dots.width=w;dots.height=h}
  }).observe(view);
  let stopped=false;

  const settings=FaceSettings.mount($('face-settings'),()=>cam.session?.faceTrack||null,true);
  const fitting=FaceFitUI.mount({faceGuide(){}},cam.video,toggle);
  cam.onTracker=tracker=>{tracker.tune(settings.tune);fitting.connect(tracker)};
  let frames=0,recal=false;
  cam.onFace=(result,t,out)=>{
    settings.sample(t);fitting.sample(result,t,out);settings.drawCurves();
    if(++frames%10===0)report(out);
  };
  cam.onStop=(why,s)=>{
    fitting.disconnect();settings.drawCurves();stopped=!why;frames=0;
    bar.stop();
    if(why)say(failure(why,s));
  };
  // The same status line as Sandrone's: state, body, then recognition speed.
  function report(out){
    const s=cam.session,tracker=s?.faceTrack,stats=cam.stats;
    if(!s?.running||!tracker||!stats)return;
    const lost=!out||!out.present;
    const state=tracker.calibrating?'<b>校准中</b>，正对屏幕':lost?'<b>没看到脸</b>，保持后回正':'<b>跟随中</b>';
    const seen=p=>p&&p.visibility>=.5;
    const shoulders=s.body&&performance.now()-s.times.p<420&&seen(s.body[11])&&seen(s.body[12]);
    const body=!cam.bodyOn?'':s.bodyError?' · 身体识别不可用':!s.bodyReady?' · 身体加载中':
      !shoulders?' · 请露出双肩':s.bodyTrack?.calibrated?' · 身体跟随':' · 双肩校准中';
    say(`${state}${body}<br>识别 ${(stats.ms||0).toFixed(1)} ms · ${stats.fps||0} 帧/秒 · ${stats.delegate||''}${stats.mode==='main'?' · 主线程':''}`);
    if(s.handError&&cam.handsOn)bar.failed();
  }
  // Her error messages, in Sandrone's wording.
  function failure(why,s){
    if(/断开/.test(why))return '<b>摄像头已断开</b>，请重新开启摄像头';
    if(/无法访问摄像头/.test(why))return '这个浏览器不支持摄像头（需要 https 或本机打开）。';
    if(s?.errorName==='NotAllowedError'||/权限/.test(why))return '<b>没有摄像头权限</b>，请在浏览器地址栏允许后重试';
    if(s?.stream||/识别/.test(why))return '<b>识别载入失败</b>，请重新开启摄像头';
    return '<b>打不开摄像头</b>：'+(s?.errorName||why.replace(/。$/,''));
  }

  // Her launcher sets these attributes; mirror them on the shared card.
  let running=false;
  function sync(){
    toggle.disabled=start.disabled;
    const on=start.getAttribute('aria-pressed')==='true';
    press(toggle,on);toggle.textContent=on?'关闭摄像头':'开启摄像头';
    tools.hidden=!cam.session?.running;
    if(!!cam.session?.running!==running){running=!running;if(running)bar.started()}
    view.hidden=$('cap-view').hidden;
    press(show,$('cap-show').getAttribute('aria-pressed')==='true');
    if(!on&&stopped){say('摄像头已关闭。');stopped=false}
  }
  const watch=(el,options)=>new MutationObserver(sync).observe(el,options);
  for(const el of [start,$('cap-calibrate'),$('cap-show'),$('cap-view')])
    watch(el,{attributes:true,attributeFilter:['aria-pressed','disabled','hidden']});
  // Her own status line drives the start-up steps; running states come
  // from report() above.
  const steps={'等待摄像头授权':'请求摄像头…','正在载入本地识别模型':'正在载入识别模型…'};
  new MutationObserver(()=>{
    const text=$('cap-status').textContent;
    if(steps[text])say(steps[text]);
    else if(text.startsWith('校准中，请正视镜头并露出双肩')){
      say(!recal?'<b>校准中</b>，正对屏幕':
        cam.bodyOn?'<b>校准中</b>，正对屏幕，双肩自然放松':'<b>校准中</b>，正对屏幕，保持自然表情');
      recal=false;
    }
  }).observe($('cap-status'),{childList:true,characterData:true,subtree:true});

  toggle.onclick=()=>start.click();
  $('cam-calibrate').onclick=()=>{fitting.cancel();recal=true;$('cap-calibrate').click()};
  show.onclick=()=>$('cap-show').click();
  bodyBtn.onclick=()=>{
    const on=!cam.bodyOn;
    press(bodyBtn,on);bodyBtn.textContent=on?'身体开':'身体关';cam.body(on);
  };
  sync();
  if(!navigator.mediaDevices?.getUserMedia)say('这个浏览器不支持摄像头（需要 https 或本机打开）。');
  else{fitting.ready();say('点<b>开启摄像头</b>，正对镜头，双肩自然放松。')}

  // Hand bar: same buttons and meters as Sandrone's.
  const bar=(()=>{
    const handToggle=$('hand-toggle'),gain=$('hand-gain'),note=$('hand-state');
    const correct=$('hand-correct'),assign=$('hand-assignment');
    for(const id of ['hand-left','hand-right'])$(id).innerHTML='<i></i>'.repeat(5);
    function assignment(open){
      correct.setAttribute('aria-expanded',String(open));assign.hidden=!open;
      $('assign-tip').textContent='只举起一只手，指定它是你的哪只手。持续跟踪期间有效。';
    }
    correct.onclick=()=>assignment(assign.hidden);
    for(const side of ['Left','Right']){
      $('assign-'+side.toLowerCase()).onclick=()=>{
        if(!cam.anchor(side)){
          $('assign-tip').textContent='需要画面里有且只有一只手。请让另一只手离开画面再试。';return;
        }
        assignment(false);
      };
    }
    gain.oninput=()=>{
      cam.gain=+gain.value/100;
      $('hand-percent').textContent=gain.value+'%';
      gain.style.setProperty('--pct',((+gain.value-55)/.8)+'%');
    };
    gain.oninput();
    function meter(side,hand){
      const el=$('hand-'+side);
      el.classList.toggle('active',!!hand);
      el.classList.toggle('warn',!!hand?.sideUncertain);
      for(let i=0;i<5;i++){
        const f=hand?.fingers[i],b=el.children[i];
        b.classList.toggle('missing',!f?.reliable);
        b.style.height=(f?.reliable?6+14*f.curl:3)+'px';
      }
    }
    let count=0,fps=0,since=0;
    cam.onHands=(hands,t)=>{
      const s=cam.session;
      correct.disabled=false;count++;
      if(t-since>1000){fps=Math.round(1000*count/(t-since));count=0;since=t}
      const left=hands.find(h=>!h.held&&h.side==='Left'),right=hands.find(h=>!h.held&&h.side==='Right');
      meter('left',left);meter('right',right);
      const both=left&&right?'双手':right?'本人右手':left?'本人左手':'';
      const face=s&&performance.now()-s.times.f<650&&s.face;
      const text=!face?'请正对镜头':!both?'请举手':both+' · 逐指跟随';
      note.textContent=text+(fps?' · '+fps+' 帧/秒':'');
    };
    handToggle.disabled=false;
    handToggle.onclick=()=>{
      const on=!cam.handsOn;
      press(handToggle,on);handToggle.textContent=on?'手捕开':'手捕关';
      cam.hands(on);
      if(!on){meter('left');meter('right');correct.disabled=true;note.textContent='已关闭手部跟随'}
      else note.textContent=cam.session?'载入双手识别…':'请开启摄像头';
    };
    // 双臂全景 zooms the stage out; it and 特写 exclude each other.
    const wide=$('hand-wide'),zoom=$('b-zoom');
    const setWide=on=>{press(wide,on);cam.wide=on};
    wide.onclick=()=>{
      const on=wide.getAttribute('aria-pressed')!=='true';
      if(on&&window.Columbina.state().close)window.Columbina.close(false);
      setWide(on);
    };
    new MutationObserver(()=>{
      if(zoom.getAttribute('aria-pressed')==='true')setWide(false);
    }).observe(zoom,{attributes:true,attributeFilter:['aria-pressed']});
    return {stop(){meter('left');meter('right');assignment(false);correct.disabled=true;note.textContent='已停止';count=fps=0},
      started(){if(cam.handsOn)note.textContent='载入双手识别…'},
      failed(){if(note.textContent!=='手捕启动失败，面捕仍可用')note.textContent='手捕启动失败，面捕仍可用'}};
  })();
}).catch(()=>{});
