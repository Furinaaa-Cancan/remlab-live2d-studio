// Performer measurements remain independent of the illustrated face.
const FaceFitUI=(()=>{
  const lines=[
    [10,338,297,332,284,251,389,356,454,323,361,288,397,365,379,378,400,377,152,148,176,149,150,136,172,58,132,93,234,127,162,21,54,103,67,109,10],
    [70,63,105,66,107],[300,293,334,296,336],
    [33,7,163,144,145,153,154,155,133,173,157,158,159,160,161,246,33],
    [263,249,390,373,374,380,381,382,362,398,384,385,386,387,388,466,263],
    [168,6,4,1,2],
    [61,146,91,181,84,17,314,405,321,375,291,409,270,269,267,0,37,39,40,185,61]
  ];
  // Draw from landmark coordinates only. Never upload camera pixels to a preview.
  function contour(g,face,left,top,w,h,unit,good=false){
    if(!face)return;
    g.save();
    g.strokeStyle=good?'#8ef7cd':'#e6f4ff';g.lineWidth=1.2*unit;g.lineJoin=g.lineCap='round';
    for(const ids of lines){
      g.beginPath();
      for(const i of ids){
        const p=face[i];
        if(p)g.lineTo(left+p.x*w,top+p.y*h);
      }
      g.stroke();
    }
    g.fillStyle='#ff9d99';
    for(const i of [468,473])if(face[i]){
      g.beginPath();g.arc(left+face[i].x*w,top+face[i].y*h,1.8*unit,0,2*Math.PI);g.fill();
    }
    g.restore();
  }
  const personalKey='live-face-calibration-v1';
  const $=id=>document.getElementById(id);
  const press=(el,on)=>el.setAttribute('aria-pressed',String(on));
  const write=(el,text)=>{if(el.textContent!==text)el.textContent=text};
  function read(key){
    try{return JSON.parse(localStorage.getItem(key))}catch{return null}
  }
  function store(key,data){
    try{
      if(data)localStorage.setItem(key,JSON.stringify(data));else localStorage.removeItem(key);
      return true;
    }catch{return false}
  }
  function mount(s,video,toggle){
    const panel=$('fit-panel'),stage=$('stage');
    const aside=document.querySelector('aside');
    const points=$('fit-points'),start=$('fit-start'),msg=$('fit-message');
    const cam=$('fit-video'),g=cam.getContext('2d',{alpha:false});
    const save=$('fit-save'),load=$('fit-load'),clear=$('fit-clear');
    const basic=$('fit-basic'),gaze=$('fit-gaze'),dialog=$('gaze-stage'),target=$('gaze-target');
    let session=null,sight=null,tracker=null,profile=FaceProfile.clean(read(personalKey));
    document.querySelector('main').append(panel);
    document.querySelector('.utility').insertAdjacentHTML('afterbegin',`
      <button id="fit-open" class="quiet" aria-controls="fit-panel" aria-expanded="false" aria-label="面部定位" title="五官定位和个人校准">
       <svg class="ico" viewBox="0 0 24 24"><path d="M3 8V4h5M16 4h5v4M3 16v4h5M16 20h5v-4M7 10h.5M16 10h.5M8 15q4 4 8 0"/></svg>
       <span>面部定位</span>
      </button>`);
    const open=$('fit-open');
    const zones={
      eyes:[33,133,159,145,468,263,362,386,374,473,70,105,107,300,334,336],
      nose:[168,6,4,1,2,98,327],lips:[0,13,14,17,61,291],
      face:[10,67,54,162,127,234,93,132,58,172,150,148,152,377,379,397,288,361,323,454,356,389,284,297,10]
    };
    const moving=new Set([...zones.eyes.slice(10),...zones.lips,159,145,468,386,374,473]);
    let zone='all';
    const bars=Object.entries({blinkLeft:'左眼闭合',blinkRight:'右眼闭合',browLeft:'左眉抬起',
      browRight:'右眉抬起',smileLeft:'左嘴角上扬',smileRight:'右嘴角上扬',mouth:'嘴唇开合'}).map(([key,label])=>{
      const el=document.createElement('div');
      el.innerHTML=label+'<output>—</output><i></i>';$('fit-bars').append(el);
      return {key,out:el.firstElementChild,bar:el.lastElementChild};
    });
    let meterTime=-Infinity;
    function meters(out){
      write($('fit-presence'),!tracker?'等待面捕':!out?.present?'未检测到脸':tracker.calibrating?'正在对中':'本人视角');
      for(const {key,out:label,bar} of bars){
        const n=out?.present?Math.round(out.face[key]*100):0;
        write(label,out?.present?n+'%':'—');bar.style.setProperty('--level',n+'%');
      }
    }
    // Render the diagnostic dots after the same frame's facial textures
    // have been projected. The overlay has no hit target and no camera input.
    const overlay=document.createElement('canvas');
    overlay.id='fit-dots';overlay.hidden=true;overlay.setAttribute('aria-hidden','true');stage.append(overlay);
    const ink=overlay.getContext('2d');
    function draw(p,m,crop){
      const w=stage.clientWidth,h=stage.clientHeight,dpr=Math.min(devicePixelRatio,2);
      if(!w||!h)return;
      const W=Math.round(w*dpr),H=Math.round(h*dpr);
      if(overlay.width!==W||overlay.height!==H){overlay.width=W;overlay.height=H}
      ink.setTransform(dpr,0,0,dpr,0,0);ink.clearRect(0,0,w,h);
      const xy=id=>{
        const [x,y]=p[id];
        return [(x*m[0]+y*m[3]+m[6]-crop[0])*w/crop[2],(x*m[1]+y*m[4]+m[7]-crop[1])*h/crop[3]];
      };
      const active=i=>zone==='all'||zones[zone].includes(+i);
      ink.lineWidth=1.2;
      for(const line of [[263,386,362,374,263],[33,159,133,145,33],[70,105,107],[300,334,336],
        [168,6,4,1],[61,0,291,17,61],[61,13,291,14,61],zones.face]){
        if(!line.every(i=>p[i]&&active(i)))continue;
        ink.beginPath();ink.strokeStyle='#006c799c';
        line.forEach((i,n)=>n?ink.lineTo(...xy(i)):ink.moveTo(...xy(i)));ink.stroke();
      }
      for(const id in p){
        if(!active(id))continue;
        const fixed=!moving.has(+id);
        ink.beginPath();ink.arc(...xy(id),fixed?1.85:2.8,0,2*Math.PI);
        ink.fillStyle=fixed?'#ad2e47':'#10777f';ink.fill();ink.strokeStyle='#fff';ink.stroke();
      }
    }
    function guides(on){
      overlay.hidden=!on;s.faceGuide(on?draw:null);press(points,on);
      write(points,on?'隐藏定位点':'显示定位点');
    }
    points.onclick=()=>guides(overlay.hidden);
    for(const el of panel.querySelectorAll('[data-zone]'))el.onclick=()=>{
      zone=el.dataset.zone;
      for(const btn of el.parentElement.children)press(btn,btn===el);
      guides(true);
    };
    const steps=[...$('fit-steps').children];
    function progress(status){
      const current=status?['neutral','closed','open','brow','smile','done'].indexOf(status.stage):profile?(profile.brow?5:3):-1;
      steps.forEach((li,i)=>{
        li.toggleAttribute('data-current',!!status&&i===current);
        li.style.setProperty('--filled',(i<current?100:i===current?Math.round(status.progress*100):0)+'%');
      });
    }
    function idle(text){
      basic.hidden=true;progress();
      write($('fit-badge'),profile?(profile.brow?'五官已校准':'眼嘴已校准'):'快速模式');
      gaze.disabled=!profile||!tracker;
      write(gaze,profile?.gaze?'重新校准':'校准视线');
      write($('fit-gaze-help'),profile?.gaze?'已保存上下左右独立的视线范围。':profile?
        '保持头部不动，只用眼睛跟随圆点。':'完成个人校准后，依次注视屏幕上的五个圆点。');
      write(start,!tracker?'开启摄像头':profile?'重新精细校准':'开始精细校准');
      clear.hidden=!profile;save.disabled=!profile;load.disabled=false;
      const scale=$('fit-scale');scale.hidden=!profile;
      if(profile){
        const range=k=>Math.round(100*(1-profile.closed[k]/profile.neutral[k]))+'%';
        write(scale,'眼睑收合量　左 '+range('earL')+'　右 '+range('earR'));
      }
      write(msg,text||(profile?'当前个人档案已生效。':'按提示完成五个动作，稳定后自动进入下一步。'));
    }
    function apply(p,imported=false){
      const next=FaceProfile.clean(p);
      if(!next||tracker&&!tracker.setCalibration(next)){
        idle('档案无效，原设置已保留。');return;
      }
      tracker?.setGazeMap(FaceProfile.gazeMap(next.gaze));
      if(imported)tracker?.calibrate();
      profile=next;
      idle(store(personalKey,next)?(imported?'已导入档案。正对镜头，保持自然表情。':'校准完成，已应用并保存在本机。'):'已应用。浏览器未能保存，请导出档案。');
    }
    function stopGaze(){
      sight=null;
      if(dialog.open)dialog.close();
    }
    function aim(i,hint,progress=0){
      const [x,y]=[[50,50],[10,50],[90,50],[50,11],[50,89]][i];
      target.style.left=x+'%';target.style.top=y+'%';target.style.setProperty('--step',100*progress+'%');
      write($('gaze-tip').querySelector('b'),'视线校准　'+(i+1)+' / 5');
      write($('gaze-tip').querySelector('p'),hint);
    }
    gaze.onclick=()=>{
      if(!tracker||!profile||session)return;
      if(!tracker.options.enhanced){write($('fit-gaze-help'),'请先在灵敏度里开启增强算法。');return}
      if(tracker.calibrating){write($('fit-gaze-help'),'正脸对中后再开始视线校准。');return}
      sight=FaceProfile.sight();aim(0,'保持头部不动，看向屏幕中心');dialog.showModal();
    };
    dialog.oncancel=$('gaze-cancel').onclick=stopGaze;
    function cancel(){
      stopGaze();
      if(session){session=null;idle('已取消，原设置未变。')}
    }
    function connect(t){
      tracker=t;
      if(profile&&tracker.setCalibration(profile)){
        tracker.setGazeMap(FaceProfile.gazeMap(profile.gaze));tracker.calibrate();
      }
      cam.hidden=false;$('fit-empty').hidden=true;idle();
    }
    function disconnect(){
      stopGaze();session=null;tracker=null;meters(null);cam.hidden=true;$('fit-empty').hidden=false;
      g.clearRect(0,0,cam.width,cam.height);idle();
    }
    start.onclick=()=>{
      if(!tracker){toggle.click();return}
      if(session){cancel();return}
      session=FaceCalibration.create({aspect:video.videoWidth/video.videoHeight,extended:true});
      gaze.disabled=true;
      progress(session.status());write(start,'取消校准');write($('fit-badge'),'正在校准');
      write(msg,session.status().hint);save.disabled=load.disabled=true;clear.hidden=true;
    };
    basic.onclick=()=>{
      const result=session?.finishBasic();
      if(result?.profile){session=null;apply(result.profile)}
    };
    clear.onclick=()=>{
      profile=null;tracker?.setGazeMap(null);tracker?.setCalibration(null);
      idle(store(personalKey,null)?'已恢复快速校准。':'本次已恢复快速校准，浏览器未能清除存储。');
    };
    save.onclick=()=>{
      if(!profile)return;
      const url=URL.createObjectURL(new Blob([JSON.stringify(profile,null,2)],{type:'application/json'}));
      const a=document.createElement('a');a.download='face-calibration.json';a.href=url;a.click();
      setTimeout(()=>URL.revokeObjectURL(url),1000);
    };
    load.onclick=()=>$('fit-file').click();
    $('fit-file').onchange=async e=>{
      const file=e.target.files[0];e.target.value='';
      if(!file||session)return;
      try{
        if(file.size>32768)throw Error('size');
        const json=JSON.parse(await file.text());
        if(!session)apply(json,true);
      }catch{if(!session)idle('无法读取档案，原设置已保留。')}
    };
    function openPanel(on){
      panel.hidden=!on;aside.inert=on;
      open.setAttribute('aria-expanded',String(on));press(open,on);
      if(!on){cancel();guides(false);open.focus({preventScroll:true})}
      else $('fit-close').focus({preventScroll:true});
    }
    open.onclick=()=>openPanel(panel.hidden);
    $('fit-close').onclick=()=>openPanel(false);
    $('b-clean').addEventListener('click',()=>{if(!panel.hidden)openPanel(false)});
    document.addEventListener('keydown',e=>{if(!dialog.open&&!panel.hidden&&e.key==='Escape')openPanel(false)});
    function sample(result,t,out){
      if(panel.hidden||!tracker)return;
      if(sight){
        const point=sight.update(tracker.debug(),out?.present,t);
        if(point.points){
          stopGaze();
          const next=FaceProfile.clean({...profile,gaze:point.points});
          if(!next){idle('视线范围不稳定，请重新校准。');return}
          tracker.setGazeMap(FaceProfile.gazeMap(next.gaze));profile=next;
          idle(store(personalKey,next)?'五点视线校准完成。':'已应用，请导出档案。');
        }else aim(point.index,point.hint,point.progress);
        return;
      }
      if(t-meterTime>=80||t<meterTime){meters(out);meterTime=t}
      const st=session?.update(result,t);
      if(st){
        progress(st);basic.hidden=st.stage!=='brow'&&st.stage!=='smile';
        write(msg,st.stage==='closed'&&['eyesClosed','hold'].includes(st.reason)?'闭眼约 1 秒，然后睁开。':st.hint);
        if(st.profile){session=null;apply(st.profile)}
      }
      // Fit the complete landmark space inside the calibration guide.
      const W=cam.width,H=cam.height,k=Math.min(W/video.videoWidth,H/video.videoHeight);
      const w=video.videoWidth*k,h=video.videoHeight*k,left=(W-w)/2,top=(H-h)/2;
      g.fillStyle='#182430';g.fillRect(0,0,W,H);
      if(st){
        g.save();
        g.beginPath();g.rect(0,0,W,H);g.ellipse(W/2,H/2,h*.221,h*.341,0,0,Math.PI*2);
        g.fillStyle='#12253242';g.fill('evenodd');
        g.beginPath();g.ellipse(W/2,H/2,h*.221,h*.341,0,0,Math.PI*2);
        g.lineWidth=2.5;g.setLineDash([10,10]);g.strokeStyle='#ffffffb0';g.stroke();g.restore();
      }
      const good=st?.reason==='hold'||st?.stage==='done';
      contour(g,result.faceLandmarks?.[0],left,top,w,h,2,good);
    }
    disconnect();
    return {sample,connect,disconnect,cancel,ready(){start.disabled=false}};
  }
  return {mount,contour};
})();
