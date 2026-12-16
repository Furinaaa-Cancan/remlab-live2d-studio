// Same 手部与动作 layout for both characters: shared rows first, in the same
// order and with the same labels, then the rows only one rig has. Moving
// nodes keeps each player's own bindings intact.
function unifyPanel(player){
  const q=s=>main.querySelector(s);
  const inside=q('#b-pose-group .inside');
  const block=(id,label,...rows)=>{
    const el=document.createElement('div');
    el.id=id;el.className='unify-block';
    const title=document.createElement('div');
    title.className='unify-title';title.textContent=label;
    el.append(title,...rows.filter(Boolean));return el;
  };
  if(!columbina){headGrid(player,q('#b-poses'));sandronePoses(player);sandroneReadouts(player)}
  const hint=[...inside.querySelectorAll(':scope > p.hint')].pop();
  if(hint)hint.textContent=(columbina?'拖动手掌摆姿势，拖动脸部转头，轻拨发梢。':'拖动手套摆姿势，拖动脸部转头。')+
    '开摄像头后，横伸或高举双臂可开「双臂全景」；起手判反时单独举手，点「校正左右」。';
  const rows=[q('.hand-opt'),block('head-block','头部方向',q('#b-poses')),q('#arm-demo'),q('#cap-motion'),
    q('#hand-options')&&block('gesture-block','手势',q('#hand-options'),q('#finger-controls')),hint];
  if(columbina){
    const hint=q('#arm-demo .hint');
    if(hint)hint.textContent='拖手腕绕圈，肩膀会跟着转。';
    const extra=document.createElement('div');
    extra.className='own-row';extra.append(q('#dress-arm'),q('#bones-arm'));
    rows.push(block('own-block','哥伦比娅专属',q('#wing-demo'),
      ...['flap','charms'].map(key=>q('.line[data-parameter="'+key+'"]')),extra,demoRow()));
  }
  for(const el of rows)if(el)inside.append(el);
  // The bottom bar is the hand bar on both pages. Her demo moves here.
  function demoRow(){
    const row=document.createElement('div');
    row.id='demo-row';
    const name=document.createElement('span');
    name.className='demo-name';name.textContent='互动演示';
    row.append(name,q('#b-play'),q('.seekline'),q('#b-speed'),q('#b-loop'));
    return row;
  }
}

// Sandrone's head grid sets her sliders, like Columbina's.
function headGrid(s,box){
  const dirs=[['左上',-30,30],['抬头',0,30],['右上',30,30],['向左',-30,0],['正面',0,0],
    ['向右',30,0],['左下',-30,-30],['低头',0,-30],['右下',30,-30]];
  const slider=key=>main.querySelector('#b-'+key);
  function put(key,value){
    const el=slider(key);
    if(!el||+el.value===value)return;
    el.value=value;
    el.dispatchEvent(new Event('input',{bubbles:true}));
    el.dispatchEvent(new Event('change',{bubbles:true}));
  }
  const buttons=dirs.map(([label,x,y])=>{
    const b=document.createElement('button');
    b.type='button';b.textContent=label;
    b.onclick=()=>{put('yaw',x);put('pitch',y);put('roll',0);mark()};
    box.append(b);return [b,x,y];
  });
  function mark(){
    const x=+slider('yaw')?.value,y=+slider('pitch')?.value,r=+slider('roll')?.value;
    for(const [b,bx,by] of buttons)b.setAttribute('aria-pressed',String(bx===x&&by===y&&!r));
  }
  for(const key of ['yaw','pitch','roll'])slider(key)?.addEventListener('input',mark);
  // The camera drives the head while it runs; the grid steps aside.
  s.onchange(v=>{main.classList.toggle('tracking',!!v.tracking);mark()});
  mark();
}

// Sandrone's arm presets, gestures and finger sliders: the same buttons and
// hand shapes as Columbina's (her palms module), on Sandrone's glove rig.
// 左手 is drag side 1 on both pages.
function sandronePoses(s){
  const q=sel=>main.querySelector(sel);
  const gestures={
    palm:[.06,.04,.06,.08,.10],wave:[.11,.03,.06,.08,.12],
    victory:[.81,.03,.02,.99,.99],point:[.85,.03,.97,.99,1],
    fist:[.92,.96,1,1,.97],thumb:[.02,.95,.98,1,1],down:[.31,.11,.13,.16,.20]
  };
  const names={greet:'招呼',wave:'挥手',palm:'张掌',victory:'比 V',point:'指向',thumb:'点赞',fist:'握拳',down:'放下'};
  const shots=[[496,'张掌'],[399,'托腮'],[0,'胸前'],[300,'抬手'],[421,'举手'],[635,'垂手']];
  const styleOf={635:'down',399:'fist',421:'fist',300:'point',0:'greet'};
  const REST=635,rest=s.handRest(),presets=s.armPresets;
  const mix=(a,b,t)=>a+(b-a)*t;
  // Index 0 is 左手 (drag side 1), as in Columbina's finger pad.
  const hands=[1,0].map(side=>({side,curls:gestures.down.slice(),flex:[],spin:null,turn:0,fan:0}));
  let shot=REST,mode='down',recorded=false,editing=0,loop=0,last=0;

  const arm=document.createElement('div');
  arm.id='arm-demo';
  arm.innerHTML='<div class="arm-title">肩肘联动</div><div class="choices" id="arm-select"></div>'+
    '<p class="hint">拖手腕绕圈，肩膀会跟着转。</p>';
  for(const [n,label] of shots){
    const b=document.createElement('button');
    b.type='button';b.dataset.arm=n;b.textContent=label;
    b.onclick=()=>{shot=n;recorded=n!==REST;for(const h of hands){h.flex=[];h.spin=null}style(styleOf[n]||'palm',true)};
    arm.querySelector('#arm-select').append(b);
  }
  q('#b-poses').after(arm);
  const options=document.createElement('div');
  options.className='choices';options.id='hand-options';options.setAttribute('role','group');options.setAttribute('aria-label','手势');
  for(const key of Object.keys(names)){
    const b=document.createElement('button');
    b.type='button';b.dataset.hand=key;b.textContent=names[key];
    b.onclick=()=>{recorded=false;for(const h of hands){h.flex=[];h.spin=null}style(key)};
    options.append(b);
  }
  const fingers=document.createElement('div');
  fingers.id='finger-controls';
  fingers.innerHTML='<button id="finger-toggle" type="button" aria-expanded="false" aria-controls="finger-pad">逐指调节与翻掌</button>'+
    '<div id="finger-pad" hidden><div class="choices" id="finger-side"></div><div id="finger-rows"></div></div>';
  arm.after(options,fingers);

  // Columbina's manualJoints on the glove rest shape: three bends per finger,
  // spread closing with the curl, the thumb swinging across the palm.
  function joints(h,name,wave){
    const r=rest[h.side],j=r.map(v=>v.slice()),side=h.side?1:-1;
    for(let k=0;k<5;k++){
      const start=1+4*k,f=h.curls[k];
      const spread=side*([.8,.14,-.025,-.14,-.26][k]+h.fan*[0,.112,-.168,0,0][k])*(1-.9*f);
      for(let i=1;i<=3;i++){
        const a=start+i,len=Math.hypot(...r[a].map((v,t)=>v-r[a-1][t]));
        const theta=[0,1.27,2.98,4.11][i]*f+.06;
        let dx=Math.cos(theta)*Math.sin(spread),dy=-Math.cos(theta)*Math.cos(spread),dz=-Math.sin(theta);
        if(!k){
          const az=mix(.75,[0,-.08,-.90,-1.42][i],f),el=mix(.22,[0,.79,.58,-.04][i],f);
          dx=side*Math.sin(az)*Math.cos(el);dy=-Math.cos(az)*Math.cos(el);dz=-Math.sin(el);
        }
        j[a]=[dx,dy,dz].map((x,t)=>j[a-1][t]+len*x);
      }
    }
    const angle=wave*.24+(name==='thumb'?-side*.87:0);
    const c=Math.cos(angle),b=Math.sin(angle),u=Math.cos(h.turn),v=Math.sin(h.turn);
    return j.map(([x,y,z])=>{const x1=x*u+z*v;return [x1*c-y*b,x1*b+y*c,z*u-x*v]});
  }
  function home(h,shape){
    const p=presets[shot];
    return {pose:p.arms[h.side],palm:p.palms[h.side],live:shape};
  }
  function recordedShape(h){
    const p=presets[shot];
    return {joints:p.keys[h.side],direction:p.palms[h.side]};
  }
  function frame(now){
    loop=0;
    const dt=Math.min(.1,(now-(last||now))/1000);last=now;
    const f=1-Math.exp(-dt*22);
    let moving=false;
    for(const [i,h] of hands.entries()){
      const name=mode==='greet'?(i?'victory':'palm'):mode;
      const wave=name==='wave'?Math.sin(now/1000*6+i*.3):0;
      for(let k=0;k<5;k++){
        const goal=h.flex[k]??gestures[name][k];
        h.curls[k]=mix(h.curls[k],goal,f);
        if(Math.abs(h.curls[k]-goal)>.002)moving=true;
      }
      h.fan=mix(h.fan,name==='victory'?1:0,f);
      const turn=h.spin??wave*.85;
      h.turn=mix(h.turn,turn,f);
      if(Math.abs(h.turn-turn)>.002||Math.abs(h.fan-(name==='victory'?1:0))>.002||wave)moving=true;
      if(shot!==REST)s.armShape(h.side,recorded?recordedShape(h):{joints:joints(h,name,wave),direction:-Math.PI/2});
    }
    paint(false);
    if(moving&&shot!==REST)loop=requestAnimationFrame(frame);
    else last=0;
  }
  function wake(){if(!loop)loop=requestAnimationFrame(frame)}
  function style(key,arms=false){
    mode=key;
    if(key==='down'){shot=REST;arms=true}
    else if(shot===REST){shot=496;arms=true}
    if(arms){
      for(const [i,h] of hands.entries()){
        const name=mode==='greet'?(i?'victory':'palm'):mode;
        if(!recorded)for(let k=0;k<5;k++)h.curls[k]=gestures[name][k];
        s.armPreset(h.side,shot===REST?null:home(h,recorded?recordedShape(h):{joints:joints(h,name,0),direction:-Math.PI/2}));
      }
    }
    for(const b of options.children)b.setAttribute('aria-pressed',String(b.dataset.hand===mode));
    for(const b of arm.querySelectorAll('[data-arm]'))b.setAttribute('aria-pressed',String(+b.dataset.arm===shot));
    last=0;wake();paint(true);
  }

  const labels=['拇指','食指','中指','无名指','小指','翻掌'],rows=[];
  const toggle=fingers.querySelector('#finger-toggle'),pad=fingers.querySelector('#finger-pad');
  toggle.onclick=()=>{pad.hidden=!pad.hidden;toggle.setAttribute('aria-expanded',String(!pad.hidden));paint(true)};
  for(const [i,label] of ['左手','右手'].entries()){
    const b=document.createElement('button');
    b.type='button';b.textContent=label;b.onclick=()=>{editing=i;paint(true)};
    fingers.querySelector('#finger-side').append(b);
  }
  labels.forEach((text,i)=>{
    const row=document.createElement('div'),label=document.createElement('label');
    const slide=document.createElement('input'),read=document.createElement('output');
    row.className='line';slide.type='range';slide.id='finger-'+i;
    slide.step=1;slide.min=i===5?-175:0;slide.max=i===5?175:100;
    label.htmlFor=slide.id;label.textContent=text;
    slide.oninput=()=>{
      const h=hands[editing];
      if(shot===REST){shot=496;recorded=false;style(mode==='down'?'palm':mode,true)}
      recorded=false;
      if(i===5)h.spin=+slide.value*Math.PI/180;
      else h.flex[i]=+slide.value/100;
      show(rows[i],+slide.value);last=0;wake();
    };
    row.append(label,slide,read);fingers.querySelector('#finger-rows').append(row);rows.push({slide,read,i});
  });
  function show({slide,read,i},value){
    slide.value=value;read.value=value+(i===5?'°':'%');
    const pos=100*(value-+slide.min)/(slide.max-slide.min),zero=i===5?50:0;
    slide.style.setProperty('--start',Math.min(zero,pos)+'%');slide.style.setProperty('--pct',Math.max(zero,pos)+'%');
  }
  function paint(force){
    if(pad.hidden)return;
    [...fingers.querySelector('#finger-side').children].forEach((b,i)=>b.setAttribute('aria-pressed',String(i===editing)));
    const h=hands[editing];
    for(const row of rows){
      if(!force&&row.slide.matches(':active'))continue;
      show(row,Math.round(row.i===5?(h.spin??h.turn)*180/Math.PI:(h.flex[row.i]??h.curls[row.i])*100));
    }
  }
  // 姿态复位 and the camera both return the arms to rest.
  const toRest=()=>{shot=REST;mode='down';recorded=false;for(const h of hands){h.flex=[];h.spin=null}style('down')};
  q('#b-return').addEventListener('click',toRest);
  let tracking=false;
  s.onchange(v=>{if(v.tracking&&!tracking)toRest();tracking=!!v.tracking});
  style('down');
}

// Live readouts while the camera runs, as on Columbina's page: the same
// grids, labels and arm-lift formula, read from Sandrone's own trackers.
function sandroneReadouts(s){
  const q=sel=>main.querySelector(sel),$=id=>document.getElementById(id);
  const motion=document.createElement('div');
  motion.className='cap-grid';motion.id='cap-motion';motion.setAttribute('aria-label','实时动作');
  motion.innerHTML='<div>肩部倾斜<output id="live-roll">0°</output></div><div>身体转向<output id="live-turn">0°</output></div>'+
    '<div>左臂抬起<output id="live-liftL">0%</output></div><div>右臂抬起<output id="live-liftR">0%</output></div>'+
    '<div>左手<output id="live-left">—</output></div><div>右手<output id="live-right">—</output></div>'+
    '<p>手腕与五指实时跟随，手掌出框后自动放下。画面仅在本机处理。</p>';
  q('#b-poses').after(motion);
  const features=document.createElement('div');
  features.className='inside cap-grid';features.id='cap-features';features.setAttribute('aria-label','实时表情');
  features.innerHTML='<div>左眼闭合<output id="live-blinkL">0%</output></div><div>右眼闭合<output id="live-blinkR">0%</output></div>'+
    '<div>微笑<output id="live-joy">0%</output></div><div>张口<output id="live-mouth">0%</output></div>';
  q('#b-faces').after(features);
  const summary=q('#b-pose-group summary');
  const label={palm:'张开',pinch:'捏合',victory:'比 V',two:'两指',point:'指向',thumb:'点赞',fist:'握拳'};
  const clamp=(x,a=0,b=1)=>Math.max(a,Math.min(b,x)),mix=(a,b,k)=>a+(b-a)*k;
  // The face sample Facecap hands the player, and the body points it
  // passes to the hand tracker. Both are looked up on every call.
  let face=null,body=null,bodyAt=-Infinity,timer=0,last=0;
  const track=s.track;
  s.track=sample=>{face=sample;return track.call(s,sample)};
  const hook=()=>{
    const hand=window.Handcap;
    if(!hand||hand.observeBody.wrapped)return;
    const observe=hand.observeBody;
    hand.observeBody=(pts,...rest)=>{body=pts||null;bodyAt=performance.now();return observe(pts,...rest)};
    hand.observeBody.wrapped=true;
  };
  const arms=[{lift:0},{lift:0}];
  function update(){
    const now=performance.now(),dt=Math.min(.25,(now-(last||now))/1000);last=now;
    const video=$('cam-video'),aspect=(video?.videoWidth||16)/(video?.videoHeight||9);
    const pts=now-bodyAt<420?body:null;
    const hands=(window.Handcap?.last()?.hands||[]).filter(h=>!h.held);
    const visible=p=>p&&p.visibility>=.48&&Number.isFinite(p.x+p.y);
    const inside=p=>visible(p)&&p.x>0&&p.x<1&&p.y>0&&p.y<1;
    const shoulders=!!(visible(pts?.[11])&&visible(pts?.[12]));
    const span=shoulders?Math.max(.2,Math.abs(pts[11].x-pts[12].x)*aspect):.5;
    for(const [i,a] of arms.entries()){
      const dir=i?-1:1,hand=hands.find(h=>h.side===(i?'Right':'Left'));
      const el=pts?.[13+i],wrist=pts?.[15+i];
      const arm=shoulders&&inside(el)&&el.visibility>.64;
      const wr=hand?.points[0]||(arm&&inside(wrist)&&wrist.visibility>.70?wrist:null);
      const shoulder=shoulders?pts[11+i]:{x:.5+dir*.18,y:.72};
      const elbow=arm&&(wr||el.visibility>.82)?el:null;
      const liftW=wr?clamp((shoulder.y-wr.y)/span+.42):0,liftE=elbow?clamp((shoulder.y-elbow.y)/span+.65):0;
      const lift=elbow&&wr?.69*liftW+.31*liftE:Math.max(liftW,.48*liftE);
      a.lift=mix(a.lift,lift,1-Math.exp(-dt*(elbow||wr?13:6)));
    }
    const f=face?.face||{},value=k=>f[k]||0;
    const val={liftL:arms[0].lift,liftR:arms[1].lift,blinkL:value('blinkLeft'),blinkR:value('blinkRight'),
      mouth:value('mouth'),joy:Math.max(value('smile'),value('laugh'))};
    for(const k of ['liftL','liftR','blinkL','blinkR','mouth','joy']){
      const el=$('live-'+k);
      el.value=Math.round(val[k]*100)+'%';el.parentNode.style.setProperty('--v',el.value);
    }
    const torso=s.bodyPose();
    for(const k of ['turn','roll'])$('live-'+k).value=Math.round((torso?.[k]||0)*180/Math.PI)+'°';
    for(const k of ['Left','Right']){
      const hand=hands.find(h=>h.side===k),el=$('live-'+k.toLowerCase());
      el.value=hand?(label[hand.gesture]||'跟随'):'—';
      el.classList.toggle('present',!!hand);
    }
  }
  function clear(){
    for(const el of main.querySelectorAll('.cap-grid output')){el.value='—';el.parentNode.style.setProperty('--v','0%')}
    for(const a of arms)a.lift=0;
    face=body=null;last=0;
  }
  s.onchange(v=>{
    const on=!!v.tracking;
    summary.textContent=on?'动作捕捉':'手部与动作';
    if(on&&!timer){hook();timer=setInterval(update,92)}
    else if(!on&&timer){clearInterval(timer);timer=0;clear()}
  });
}
