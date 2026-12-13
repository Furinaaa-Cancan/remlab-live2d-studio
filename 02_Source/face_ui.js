// The two offline pages mount this panel independently. They may have separate file:// storage.
const FaceSettings=(()=>{
  'use strict';
  const STORE='sandrone-facecap-tune';
  const CHANNELS={
    mouth:['张嘴','唇间距或下颌开度'],blink:['闭眼','左右眼睑合拢程度'],gaze:['视线','眼珠偏离中心的距离'],
    yaw:['左右转头','左右转角 0–30°'],pitch:['抬头低头','俯仰角 0–30°'],roll:['歪头','倾斜角 0–15°']
  };
  const copy=value=>JSON.parse(JSON.stringify(value));
  const limit=x=>Math.min(1,Math.max(0,x));

  function markup(compact){
    const slider=(name,key,min,max,step,value,group='key')=>`
      <label>${name}<input type="range" data-${group}="${key}" min="${min}" max="${max}" step="${step}" value="${value}"><output></output></label>`;
    const basic=`<section class="card" id="tune">
      ${compact?'':'<h2>灵敏度 <span>保存在当前浏览器</span></h2>'}
      ${slider('转头幅度','head',.5,2,.05,1)}${slider('表情幅度','face',.5,2,.05,1)}
      ${slider('嘴巴灵敏','mouth',.5,2,.05,1)}${slider('平滑程度','smooth',.5,3,.05,1)}
      <label class="check"><input type="checkbox" data-key="enhanced" checked>增强算法</label>
      <p class="note">双击滑杆恢复默认值。曲线、眼睛和麦克风口型仅在增强算法下生效。</p>
    </section>`;
    const editors=Object.entries(CHANNELS).map(([key,[title,axis]])=>`
      <div class="curve" data-curve="${key}">
        ${compact?'':`<div class="head"><b>${title}</b><span>横轴为${axis}</span></div>`}
        ${Tracking.HEAD.includes(key)?`<p class="note">${compact?axis+'。':''}以校准姿势为零点，正反方向对称。</p>`:''}
        <canvas aria-label="${title}响应曲线"></canvas>
        <div class="foot"><span>平滑</span>
          <input type="range" aria-label="${title}平滑" data-smooth="${key}" min=".25" max="3" step=".05" value="1">
          <output></output><button>恢复默认</button></div>
      </div>`).join('');
    const picker=compact?`<select id="curveSelect" aria-label="选择响应曲线">${Object.entries(CHANNELS).map(
      ([key,[title]])=>`<option value="${key}">${title}</option>`).join('')}</select>`:'<span>横轴为识别量，纵轴为动作幅度</span>';
    const advanced=`<section class="card" id="curves">
      <h2>响应曲线${picker}</h2>${editors}
      <p class="note">拖动调整，点空白处加点，右键删点。绿点显示当前识别值。</p>
    </section>
    <section class="card" id="eyes">
      <h2>眼睛</h2>
      ${slider('左右同步','sync',0,1,.01,Tracking.DEFAULTS.sync)}
      <label class="check"><input type="checkbox" data-key="assist" checked>侧脸时双眼跟随近眼</label>
      <p class="note">同步越高，越难触发单眼眨。调到 1.00 时只会双眼一起眨。</p>
    </section>
    <section class="card" id="mic">
      <h2>麦克风口型</h2>
      <div class="mic-controls">
        <button id="micToggle" aria-pressed="false">开启麦克风</button>
        <label>张嘴来源<select data-key="mouthSource"><option value="camera">摄像头</option><option value="mix">混合</option><option value="mic">麦克风</option></select></label>
      </div>
      <div id="micMeter"><i></i><b></b></div>
      <div class="note" id="micInfo">未开启。声音只在本机处理。</div>
      ${slider('门限','threshold',-75,-20,1,-50,'mic')}
      ${slider('输入增益','boost',0,24,1,0,'mic')}
      ${slider('闭嘴时间','release',40,400,10,140,'mic')}
      <p class="note">混合模式用声音控制开合，摄像头补充大幅张嘴。关麦后由摄像头控制。</p>
    </section>`;
    return compact?basic+advanced:advanced+basic;
  }

  function mount(root,getTracker,compact=false){
    root.innerHTML=markup(compact);
    const $=q=>root.querySelector(q);
    const tune={curves:{},chSmooth:{},mic:{}};
    const mic=FaceEngine.microphone({},()=>stopMic('麦克风连接已断开，请重新开启。'));
    const save=()=>{try{localStorage.setItem(STORE,JSON.stringify(tune))}catch{}};
    const formats={threshold:v=>v+' dB',boost:v=>'+'+v+' dB',release:v=>v+' ms'};
    const fields=[...root.querySelectorAll('[data-key],[data-mic],[data-smooth]')];
    function paint(input){
      if(input.type!=='range')return;
      const key=input.dataset.mic;
      input.nextElementSibling.textContent=key?formats[key](input.value):(+input.value).toFixed(2);
      input.style.setProperty('--pct',100*(input.value-input.min)/(input.max-input.min)+'%');
    }
    for(const input of fields){
      const {key,mic:audio,smooth}=input.dataset;
      const apply=()=>{
        if(audio){
          mic.settings[audio]=tune.mic[audio]=+input.value;
          drawMic();
        }else if(smooth){
          tune.chSmooth[smooth]=+input.value;
          getTracker()?.tune({chSmooth:{[smooth]:+input.value}});
        }else{
          const value=input.type==='checkbox'?input.checked:input.type==='range'?+input.value:input.value;
          tune[key]=value;getTracker()?.tune({[key]:value});
        }
        paint(input);save();
      };
      if(input.type==='range'){
        input.oninput=apply;
        input.ondblclick=()=>{input.value=input.defaultValue;apply()};
      }else input.onchange=apply;
    }

    const selector=$('#curveSelect');
    const editors=[...root.querySelectorAll('[data-curve]')].map(box=>{
      const key=box.dataset.curve;
      return curveEditor(box,tune,(reset)=>{
        const patch={curves:{[key]:tune.curves[key]}};
        if(reset){
          const sm=box.querySelector('input');
          sm.value=tune.chSmooth[key]=1;paint(sm);
          patch.chSmooth={[key]:1};
        }
        getTracker()?.tune(patch);save();
      });
    });
    function selectCurve(){
      for(const editor of editors)editor.box.hidden=editor.key!==selector.value;
    }
    if(selector){selector.onchange=selectCurve;selectCurve()}
    let lastDraw=-Infinity;
    function drawCurves(now=performance.now()){
      if(compact&&!root.parentElement.open)return;
      if(getTracker()&&now-lastDraw<60)return;
      lastDraw=now;
      const c=tune.enhanced&&getTracker()?.debug().curveIn;
      for(const editor of editors)if(editor.visible)editor.draw(c);
    }

    function restore(){
      let saved;
      try{saved=JSON.parse(localStorage.getItem(STORE))}catch{}
      for(const input of fields){
        const {key,mic:audio,smooth}=input.dataset;
        const group=audio?'mic':smooth?'chSmooth':null,k=key||audio||smooth;
        const value=group?saved?.[group]?.[k]:saved?.[k];
        if(input.type==='range'){
          // Let the range control apply its own min/max/step to saved values.
          input.value=Number.isFinite(value)?value:input.defaultValue;
          (group?tune[group]:tune)[k]=+input.value;paint(input);
        }else if(input.type==='checkbox'){
          input.checked=tune[k]=typeof value==='boolean'?value:input.defaultChecked;
        }else input.value=tune[k]=['camera','mix','mic'].includes(value)?value:'camera';
      }
      for(const editor of editors){
        const key=editor.key,points=saved?.curves?.[key];
        const valid=Array.isArray(points)&&points.length>=2&&points.every((p,i)=>
          Array.isArray(p)&&p.length===2&&p.every(v=>Number.isFinite(v)&&v>=0&&v<=1)&&(!i||p[0]>points[i-1][0]));
        tune.curves[key]=valid?points:copy(Tracking.DEFAULTS.curves[key]);
        if(Tracking.HEAD.includes(key))tune.curves[key][0]=[0,0];
        editor.refresh();
      }
      Object.assign(mic.settings,tune.mic);
      getTracker()?.tune(tune);
      drawMic();drawCurves();
    }
    window.addEventListener('storage',e=>{if(e.key===STORE||e.key===null)restore()});

    const micBtn=$('#micToggle'),info=$('#micInfo'),source=$('[data-key=mouthSource]');
    const bar=$('#micMeter i'),threshold=$('#micMeter b');
    let meterTimer;
    function drawMic(){
      const pos=db=>limit((db+80)/80)*100+'%';
      bar.style.width=mic.running?pos(mic.db):'0%';
      threshold.style.left=pos(mic.settings.threshold);
      if(mic.running)info.textContent=`音量 ${mic.db.toFixed(0)} dB · 张嘴 ${mic.level.toFixed(2)}`;
    }
    function stopMic(message='已关闭。声音只在本机处理。'){
      clearInterval(meterTimer);mic.stop();getTracker()?.audio(null);
      micBtn.textContent='开启麦克风';micBtn.setAttribute('aria-pressed','false');
      info.textContent=message;drawMic();
    }
    micBtn.onclick=async()=>{
      if(mic.pending||mic.running){stopMic();return}
      micBtn.textContent='取消开启';info.textContent='正在启动，请允许麦克风权限…';
      try{if(!await mic.start())return}
      catch(e){
        const messages={NotAllowedError:'没有麦克风权限，请在浏览器中允许后重试。',
          TimeoutError:'启动超时，请检查权限和输入设备后重试。',NotFoundError:'没有找到麦克风。'};
        stopMic(messages[e.name]||'无法开启麦克风（'+e.name+'）');return;
      }
      if(!mic.running)return;
      micBtn.textContent='关闭麦克风';micBtn.setAttribute('aria-pressed','true');
      if(tune.mouthSource==='camera'){source.value='mix';source.onchange()}
      // Keep a live level meter even when testing without a camera.
      meterTimer=setInterval(()=>{if(!getTracker())mic.read();drawMic()},60);
    };
    const release=()=>{if(mic.pending||mic.running)stopMic()};
    document.addEventListener('visibilitychange',()=>{if(document.hidden)release()});
    window.addEventListener('pagehide',release);
    if(compact)matchMedia('(max-width:555px),(max-height:690px)').addEventListener('change',e=>{
      if(e.matches)release(); // The phone layout has no microphone button.
    });
    restore();
    return {tune,mic,drawCurves,sample(t){if(mic.running)getTracker()?.audio(mic.read(),t)}};
  }

  function curveEditor(box,tune,commit){
    const key=box.dataset.curve,cv=box.querySelector('canvas'),g=cv.getContext('2d');
    const points=()=>tune.curves[key];
    const locked=Tracking.HEAD.includes(key);
    let drag=-1,curve,visible=false;
    function refresh(){curve=Tracking.responseCurve(points())}
    function draw(c){
      const w=cv.clientWidth,h=cv.clientHeight,d=devicePixelRatio;
      if(w<=20||h<=20||!curve)return;
      const X=x=>10+x*(w-20),Y=y=>h-10-y*(h-20);
      if(cv.width!==Math.round(w*d)||cv.height!==Math.round(h*d)){
        cv.width=Math.round(w*d);cv.height=Math.round(h*d);
      }
      g.setTransform(d,0,0,d,0,0);g.clearRect(0,0,w,h);
      g.strokeStyle='#dfe5e9';g.lineWidth=1;g.beginPath();
      for(let i=0;i<=4;i++){
        g.moveTo(X(i/4),Y(0));g.lineTo(X(i/4),Y(1));
        g.moveTo(X(0),Y(i/4));g.lineTo(X(1),Y(i/4));
      }
      g.stroke();
      g.strokeStyle='#b93341';g.lineWidth=2;g.beginPath();
      for(let i=0;i<=100;i++){const x=i/100;g.lineTo(X(x),Y(curve(x)))}g.stroke();
      g.fillStyle='#fff';
      for(const [i,[x,y]] of points().entries()){
        if(locked&&i===0)continue;
        g.beginPath();g.arc(X(x),Y(y),4.5,0,7);g.fill();g.stroke();
      }
      if(!c)return;
      const live=key==='blink'?[[c.blinkL,'左'],[c.blinkR,'右']]:
        key==='gaze'?[[c.gazeX,'横'],[c.gazeY,'竖']]:[[c[key],'']];
      g.fillStyle='#18835a';g.font='10px sans-serif';
      for(const [x,label] of live){
        if(!Number.isFinite(x))continue;
        const px=X(x),py=Y(curve(x));
        g.beginPath();g.arc(px,py,4,0,7);g.fill();
        g.fillText(label,px+(px>w-18?-15:6),py+(py<15?14:-5));
      }
    }
    new ResizeObserver(()=>draw()).observe(cv);
    new IntersectionObserver(([entry])=>{visible=entry.isIntersecting;if(visible)draw()}).observe(cv);
    function changed(reset=false){refresh();commit(reset);draw()}
    function hit(e){
      const r=cv.getBoundingClientRect(),w=r.width-20,h=r.height-20;
      const x=limit((e.clientX-r.left-10)/w),y=limit((r.bottom-e.clientY-10)/h);
      let best=-1,distance=12;
      points().forEach(([px,py],i)=>{
        const d=Math.hypot((px-x)*w,(py-y)*h);
        if(d<distance){distance=d;best=i}
      });
      return {best,x:+x.toFixed(3),y:+y.toFixed(3)};
    }
    cv.onpointerdown=e=>{
      if(e.button!==0||!e.isPrimary)return;
      const {best,x,y}=hit(e),p=points();
      if(locked&&best===0)return;
      drag=best;
      if(drag<0){
        if(p.some(([px])=>Math.abs(px-x)<.01))return;
        const point=[x,y];
        p.push(point);p.sort((a,b)=>a[0]-b[0]);drag=p.indexOf(point);changed();
      }
      cv.setPointerCapture(e.pointerId);
    };
    cv.onpointermove=e=>{
      if(drag<0||!cv.hasPointerCapture(e.pointerId))return;
      const {x,y}=hit(e),p=points();
      if(!p[drag])return;
      const lo=drag?p[drag-1][0]+.01:0,hi=drag<p.length-1?p[drag+1][0]-.01:1;
      p[drag]=[+Math.min(hi,Math.max(lo,x)).toFixed(3),y];changed();
    };
    cv.onlostpointercapture=cv.onpointercancel=()=>{drag=-1};
    cv.oncontextmenu=e=>{
      e.preventDefault();
      const {best}=hit(e);
      if(best>=(locked?1:0)&&points().length>2){points().splice(best,1);changed()}
    };
    box.querySelector('button').onclick=()=>{
      tune.curves[key]=copy(Tracking.DEFAULTS.curves[key]);changed(true);
    };
    return {box,key,draw,refresh,get visible(){return visible}};
  }
  return {mount};
})();
