// 面部动作只依赖当前帧，可乱序拖动和离线逐帧导出。
// 05 原画 36…53 / 58…62 在打包时存入 reference.eyes；眉、腮红、闭口直接读当前网格。
const Expressions = (() => {
  'use strict';
  const modes = [
    ['auto','跟随舞蹈'], ['neutral','自然'], ['smile','甜笑'], ['laugh','眯眼笑'],
    ['pout','嘟嘴'], ['wow','惊讶'], ['wink','眨单眼'], ['jelly','果冻眼']
  ].map(([id,label]) => ({id,label}));
  const clamp = a => Math.max(0, Math.min(1,a));
  const mix = (a,b,t) => a+(b-a)*t;
  function lift(a,b,v) {
    const t = clamp((v-a)/(b-a));
    return t*t*(3-2*t);
  }
  const gate = (t,a,b,c,d) => lift(a,b,t)*(1-lift(c,d,t));
  const wave = dt => dt>0 ? Math.exp(-dt/9)*Math.sin(dt*0.39) : 0;
  function read(track,t) {
    const u = Math.max(0,Math.min(track.length-1,t)), n = Math.floor(u);
    return mix(track[n],track[Math.min(n+1,track.length-1)],u-n);
  }

  // The contact detector owns attack and release. React to this frame
  // alone so seeking, replay and loss of tracking cannot leave a wink stuck.
  // Screen left is 眼R / 眉R, screen right is 眼L / 眉L.
  function react(p,touch) {
    if(!touch)return p;
    const read=k=>clamp(touch[k]||0);
    const nose=read('nose'),chin=read('chin'),forehead=read('forehead');
    const cheek=Math.max(read('leftCheek'),read('rightCheek'));
    if(!Math.max(cheek,read('leftEye'),read('rightEye'),nose,chin,forehead))return p;
    p.smile+=(1-p.smile)*Math.max(.84*cheek,.48*chin);
    p.wide+=(1-p.wide)*.82*forehead;
    p.touch=['left','right'].map(side=>{
      const blush=read(side+'Cheek'),eye=read(side+'Eye');
      return {
        blush,
        squint:Math.max(eye,.44*blush,.76*nose,.16*chin),
        joy:Math.max(.32*blush,.24*chin),
        browY:Math.max(4*eye,3.6*nose,1.5*blush)-5.4*forehead-1.5*chin,
        tilt:.05*blush+.05*chin-.115*nose
      };
    });
    p.sulk=nose;
    return p;
  }

  // In the mirrored player the performer's left is screen left (眼R/眉R).
  // Tracking already synchronises ordinary blinks. Wink affects the shape
  // of the closing lash, never which eye gets closed.
  function winkAt(p,side) {
    if(!p.lids)return side?0:p.wink;
    return Math.max(0,Math.min(p.wink,p.lids[side]-p.lids[1-side]));
  }
  function eyelid(p,side) {
    const wink=winkAt(p,side),base=p.lids?.[side]??Math.max(p.close,wink);
    const touch=p.touch?.[side];
    return {
      c:base+(1-base)*(touch?.squint||0),
      happy:clamp(.94*p.laugh+wink+(touch?.joy||0))
    };
  }

  function pose(ref,t,mode,x,y,live=null) {
    // 'live' reads the same face-capture channels from a camera tracker,
    // already normalised to 0..1, and drops every scripted dance cue.
    const L = mode==='live' && !!live, auto = mode==='auto' || L;
    const key = k => L ? (live[k]||0) : read(ref[k],t);
    const cue = (a,b,c,d) => L ? 0 : gate(t,a,b,c,d);
    function pair(left,right,common){
      if(!L)return null;
      const a=live[left],b=live[right];
      if(!Number.isFinite(a)&&!Number.isFinite(b))return null;
      return [clamp(Number.isFinite(a)?a:key(common)),clamp(Number.isFinite(b)?b:key(common))];
    }
    const lids=pair('blinkLeft','blinkRight','blink');
    const brows=pair('browLeft','browRight','brow_up');
    const corners=pair('smileLeft','smileRight','smile');
    // 双 V、手套碰颊、张掌等落点。面捕的半闭量保留为眯眼，完整版闭合留给重音。
    const wink = L ? clamp(key('wink')) : auto ? cue(123,130,139,149) : +(mode==='wink');
    const pout = auto ? key('pout') : +(mode==='pout');
    const smile = L ? clamp((corners&&!Number.isFinite(live.smile)?
      (corners[0]+corners[1])/2:key('smile'))*1.1) : auto ? clamp(key('smile')*1.26) :
      ({smile:1,laugh:1,wink:1,jelly:.7})[mode] || 0;
    const wow = L ? clamp(key('wow')+.35*key('u')) : auto ? clamp(cue(86,101,112,124)*.78 + cue(539,552,562,578)*.84
        + key('u')*2) * (.74+.26*key('wow')/.55) : +(mode==='wow');
    const laugh = L ? clamp(key('laugh')) : auto ? clamp(key('laugh')*2.4 + cue(197,204,213,220)*.3) :
      +(mode==='laugh') + .27*wink;
    const cheek = auto ? key('cheek') : .85*pout+.35*laugh;
    const brow = L ? key('brow_up') : auto ? key('brow_up')*4 : 0;
    const worry = L ? key('brow_worry') : auto ? key('brow_worry')*3 : .72*pout;
    const open = auto ? clamp(key('mouth')*1.05+.09*key('laugh')) :
      ({smile:.24,laugh:.84,wink:.51,wow:.83,jelly:0})[mode] || 0;
    const jelly = auto ? clamp(.38+.47*cheek+.25*(lids?0:wink)+.28*wow+cue(470,485,534,556)*.5) :
      mode==='jelly' ? 1 : mode==='neutral' ? .17 : .53;
    const shut = auto ? key('blink') : 0;
    // 落眼快、睁眼稍慢。第二次贴颊在 419 和 445 帧各自合眼，二者中间能睁开。
    const blink = Math.max(cue(69,74,76,83),cue(268,273,275,282),
      auto ? 0 : Math.max(cue(407,412,413,421),cue(588,592,593,601)));
    const close = L ? clamp(shut) : auto ? Math.max(blink,.39*shut+.61*lift(.63,.88,shut),
      cue(199,205,211,219),cue(340,345,347,355)*.64) : Math.max(blink,+(mode==='laugh'));
    // 跟视手势并轻微反向补偿转头。高光取滞后视线，变向时有短暂余振。
    function look(f) {
      const g = (a,b,c,d) => gate(f,a,b,c,d);
      return [4.1*g(54,68,89,106)-4.9*g(211,232,256,277)+3.4*g(281,298,313,328)
              -2.2*g(376,387,402,418)+2.6*g(512,527,534,550),
              1.8*g(3,10,24,43)-2.1*g(83,92,99,110)+1.9*g(159,170,192,215)
              +1.6*g(287,305,317,330)-1.6*g(475,488,501,524)+1.4*g(580,596,608,627)];
    }
    const [gx,gy] = L ? [0,0] : look(t), [lx,ly] = L ? [live.lagX||0,live.lagY||0] : look(t-5);
    // Idle drift follows the live clock, not the (frozen) frame number.
    if (L) t = (live.clock||0)*60;
    let recoil = 0;
    if (!L) for (const at of (auto ? [26,77,142,160,213,249,276,319,349,423,451,500,565,596] :
                           [26,77,142,213,276,349,414,500,565,594])) recoil += wave(t-at);
    const radius = .45+.7*jelly;
    const p={t,smile,wow,pout,wink,laugh,open,cheek,brow,worry,jelly,close,
      wide:clamp(wow+.25*jelly+(auto ? .54*key('lidup') : 0)),
      dx:gx-.096*x+.54*Math.sin(.077*t)+.31*Math.cos(.132*t),
      dy:gy+.053*y+.36*Math.cos(.093*t)-.83*pout,
      hx:radius*(.81*(lx-gx)+1.46*Math.sin(.126*t)+1.86*recoil),
      hy:radius*(.8*(ly-gy)+1.29*Math.sin(.161*t+.87)+2.87*recoil), recoil};
    if(lids)p.lids=lids;
    if(brows)p.brows=brows;
    if(L&&live.browDrift===false)p.browDrift=false;
    if(corners)p.smileBias=corners[0]-corners[1];
    return L?react(p,live.touch):p;
  }

  function surface(w,h) {
    const canvas = document.createElement('canvas');
    canvas.width=w; canvas.height=h;
    return canvas.getContext('2d',{willReadFrequently:true});
  }
  async function decode(src) {
    const image = new Image();
    image.src = src; await image.decode();
    return image;
  }
  // 纵向重采样只在预乘颜色上做，避免睫毛和唇线的半透明边缘发黑。
  function pixels(ctx) {
    const {width,height}=ctx.canvas;
    const d=ctx.getImageData(0,0,width,height).data;
    for (let i=0; i<d.length; i+=4) {
      const a=d[i+3]/255;
      d[i]*=a; d[i+1]*=a; d[i+2]*=a;
    }
    return d;
  }
  function over(out,src,w,x,y,opacity) {
    if (opacity<=0 || y<0 || y>=src.length/(w*4)-1) return;
    const iy=y|0, i=(iy*w+x)*4, j=i+4*w, b=(y-iy)*opacity, a=opacity-b;
    const alpha=src[i+3]*a+src[j+3]*b;
    if (alpha<.01) return;
    const m=1-alpha/255;
    out[0]=out[0]*m+src[i]*a+src[j]*b;
    out[1]=out[1]*m+src[i+1]*a+src[j+1]*b;
    out[2]=out[2]*m+src[i+2]*a+src[j+2]*b;
    out[3]=out[3]*m+alpha;
  }
  function write(dst,i,v) {
    const k=v[3]>0 ? 255/v[3] : 0;
    dst[i]=v[0]*k; dst[i+1]=v[1]*k; dst[i+2]=v[2]*k; dst[i+3]=v[3];
  }

  // 06/eye.py 的原画睫毛中心线和外眼角压缩率，横坐标每隔 5 px 采一处。
  const lids=[
    [[415,415,416,417,416,412,409,407,405,403,402,401,400,399,399,399,400,402,404,406,409,412,419,422],
     [422,424,425,427,429,429,429,430,430,430,431,432,432,432,432,432,431,431,430,429,428,427,427,427],
     [.57,.49,.43,.42,.37,.42,.46,.5,.77,.89,.93,.93,.95,.96,.98,.98,.96,.92,.9,.88,.8,.69,.67,.65]],
    [[419,417,410,406,402,400,398,396,395,394,394,395,395,396,397,399,401,403,407,410,410,409,408,407],
     [425,425,425,425,426,426,427,428,428,428,428,428,427,426,426,425,424,424,423,422,420,418,416,414],
     [.67,.66,.7,.81,.88,.89,.92,.96,.98,.98,.96,.95,.93,.93,.89,.77,.5,.46,.42,.37,.42,.43,.49,.57]]
  ];
  function water(ctx,x,y,r,a,star=false) {
    ctx.save(); ctx.translate(x,y); ctx.scale(r,r);
    ctx.globalAlpha=clamp(a); ctx.fillStyle='#fffefa';
    ctx.beginPath();
    if (star) {
      ctx.moveTo(0,-1.22);
      for(let i=0;i<4;i++){
        ctx.quadraticCurveTo(.1,-.1,1.22,0);
        ctx.rotate(Math.PI/2);
      }
    } else ctx.arc(0,0,1,0,Math.PI*2);
    ctx.fill(); ctx.restore();
  }
  function eyePainter(ctx,parts,side) {
    const w=132,h=88, X=327+180*side, Y=370;
    const iris=surface(w,h), frame=ctx.createImageData(w,h), rgba=new Float32Array(4);
    const put = (c,id) => {
      const p=parts[id];
      c.drawImage(p.image,p.x-X,p.y-Y);
    };
    function flat(...ids) {
      const c=surface(w,h);
      for (const id of ids) put(c,id);
      return pixels(c);
    }
    const white=flat(52+side), lower=flat(42+side), upper=flat(40+side);
    const closed=flat(37+2*side,36+2*side);
    const bottom = new Float32Array(w);
    for(let x=0;x<w;x++) {
      for(let y=h-1;y>0;y--) if(white[(y*w+x)*4+3]>90) {bottom[x]=y;break;}
    }
    const columns=Array.from({length:w},(_,x)=>{
      const u=(x-8)/5;
      const [open,shut,squeeze]=lids[side].map(v=>
        .22*read(v,u-.37)+.56*read(v,u)+.22*read(v,u+.37));
      const arc=clamp(1-((x-66)/55)**2), edge=lift(0,.35,.88-squeeze);
      const low=(bottom[x-1]||bottom[x])*.25 + bottom[x]*.5 + (bottom[x+1]||bottom[x])*.25;
      return {top:open-Y, shut:shut-Y, squeeze, arc, edge, low};
    });
    // The painted pupils are slightly off the scaling pivots. Measure their
    // alpha centroids once and apply both nested Canvas transforms each frame.
    const cx=side?49:82, cy=side?43:47;
    const pupilImage=flat(48+2*side);
    let px=0,py=0,total=0;
    for(let y=0;y<h;y++)for(let x=0;x<w;x++){
      const a=pupilImage[(y*w+x)*4+3];
      px+=a*(x+.5);py+=a*(y+.5);total+=a;
    }
    px=px/total-cx;py=py/total-cy-2;
    const topLine=new Float32Array(w),bottomLine=new Float32Array(w);
    let pupilXY;
    function landmark(role,x){
      if(role==='pupil')return pupilXY;
      if(role==='upper')return [x,topLine[Math.floor(x)]];
      if(role==='lower')return [x,bottomLine[Math.floor(x)]];
    }
    function jellyIris(p,show) {
      const {t,dx,dy,hx,hy,recoil,jelly,wide}=p;
      const bob=recoil*(.45+jelly), expand=.016*Math.sin(t*.11)+.029*jelly;
      const tx=cx+dx,ty=cy+dy+.58*bob;
      const sx=1+expand-.028*bob,sy=1+expand+.055*bob+.043*wide;
      const pupil=1+.083*p.pout+.09*jelly-.11*p.wow+.026*Math.sin(t*.084)-.037*bob;
      // Closed eyes still have a gaze target, hidden behind the eyelids.
      pupilXY=[tx+sx*pupil*px,ty+sy*(2+pupil*py)];
      if(!show)return null;
      iris.clearRect(0,0,w,h); iris.save();
      iris.translate(tx,ty);
      iris.scale(sx,sy);
      iris.translate(-cx,-cy);
      put(iris,49+2*side);
      iris.globalCompositeOperation='source-atop';
      iris.save(); iris.translate(cx,cy+2); iris.scale(pupil,pupil);
      iris.translate(-cx,-cy-2); put(iris,48+2*side); iris.restore();
      // 上下两组原画反光沿相反方向轻弹，同一光源，两眼亮峰稍有先后。
      iris.save(); iris.translate(-.58*hx,-.64*hy); put(iris,45+2*side); iris.restore();
      iris.save(); iris.translate(hx,hy); put(iris,44+2*side); iris.restore();
      const glint=(.5+.5*Math.sin(t*.186+side*.49))**3;
      // 虹膜底部透光渐变和一条沿球面滑动的反光带，严格受虹膜 alpha 遮罩约束。
      const fx=cx-.64*hx, fy=cy+12-.75*hy;
      const glass=iris.createRadialGradient(fx,fy+6,2,fx,fy+6,22);
      glass.addColorStop(0,'rgba(197,255,255,.79)');
      glass.addColorStop(.55,'rgba(101,215,255,.43)');
      glass.addColorStop(1,'rgba(121,163,255,0)');
      iris.globalAlpha=jelly;
      iris.fillStyle=glass; iris.fillRect(cx-26,cy-6,52,36);
      iris.globalAlpha=1;
      iris.save(); iris.globalAlpha=jelly*(.44+.3*glint);
      iris.fillStyle='#f6ffff'; iris.beginPath();
      iris.moveTo(fx-10,fy+6); iris.bezierCurveTo(fx-2,fy+4,fx+8,fy+6,fx+16,fy);
      iris.bezierCurveTo(fx+10,fy+9,fx-1,fy+10,fx-10,fy+6);iris.fill(); iris.restore();
      water(iris,cx-1.8+hx,cy-7+hy,1.36+1.47*jelly,.63+.28*glint);
      water(iris,cx+12-.65*hx,cy+10-.53*hy,1.22+1.21*jelly,.9);
      water(iris,cx+9+.72*hx,cy-3+.89*hy,(3.63+2.28*glint)*jelly,.69+.31*glint,true);
      iris.restore();
      return iris.getImageData(0,0,w,h).data;
    }
    return p => {
      const {c,happy}=eyelid(p,side);
      const show=1-lift(.81,.983,c), ir=jellyIris(p,show);
      const d=frame.data;
      d.fill(0);
      for(let x=7;x<125;x++){
        const {top,shut,squeeze,arc,edge,low}=columns[x];
        const raise=arc*(5.7*p.wide+1.6*p.jelly)*(1-c);
        const joy=happy*c*arc*19.6;
        const line=mix(top,shut,c)-raise-joy;
        const pinch=Math.max(.17,mix(1,squeeze,c)-.43*edge*lift(.27,.78,c));
        const swap=lift(.53,.85-.12*edge,c);
        const rim=c*Math.min(10,Math.max(0,low-shut-3))+joy*.94;
        const lowAlpha=1-lift(.49,.92,c);
        // Both eyelids meet on the closed lash when the aperture fades out.
        topLine[x]=line+.5;
        bottomLine[x]=line+.5+show*Math.max(0,low-rim-line);
        // 交叠睫线的中段保持实色，眼角逐渐从朝上过渡为朝下。
        const topOpacity=1-lift(.28,1,swap), shutOpacity=lift(0,.71,swap);
        for (let y=3;y<h-1;y++) {
          rgba[0]=rgba[1]=rgba[2]=rgba[3]=0;
          const i=(y*w+x)*4;
          if (show>0 && y>=line-3 && y<low-rim+3) {
            const cut=lift(line-3,line-1,y)*show;
            const sy=y+rim+raise*(1-lift(top,low,y));
            over(rgba,white,w,x,sy,cut);
            const a=ir[i+3]*cut*lift(0,1.35,low-rim+1.4-y)*Math.min(1,rgba[3]/120);
            if(a>0) {
              const blend=a/255;
              rgba[0]=mix(rgba[0],ir[i],blend);
              rgba[1]=mix(rgba[1],ir[i+1],blend);
              rgba[2]=mix(rgba[2],ir[i+2],blend);
              rgba[3]+=a*(1-rgba[3]/255);
            }
            const shadow=1-.33*c*(1-lift(line+2,line+19,y));
            rgba[0]*=shadow; rgba[1]*=shadow; rgba[2]*=shadow;
          }
          if(y+rim>=60) over(rgba,lower,w,x,y+rim,lowAlpha);
          if(swap<1) over(rgba,upper,w,x,top+(y-line)/pinch,topOpacity);
          if(swap>0) over(rgba,closed,w,x,shut+y-line,shutOpacity);
          write(d,i,rgba);
        }
      }
      ctx.putImageData(frame,0,0);
      return landmark;
    };
  }

  function mouthChannels(p) {
    // 只接管嘴形。停顿时连惊讶的附加开口和嘟嘴也淡出，保留眼眉表情。
    const speech=p.speech, weight=speech ? clamp(speech.weight) : 0;
    const base=clamp((p.open+.18*p.wow)*(1-p.pout));
    const e=weight ? mix(base,clamp(speech.open),weight) : base;
    const a=lift(.107-.055*weight,.167+.085*weight,e);
    // Reuse the closed pout only during a pause. It does not feed back
    // into the captured p.pout, which would shrink the spoken aperture.
    const sulk=p.sulk&&!weight ? .78*p.sulk*(1-lift(.01,.105,e)) : 0;
    const k=Math.max(lift(.01,.88,p.pout*(1-weight)),sulk);
    return {weight,e,a,k};
  }

  function mouthPainter(ctx,parts,closed) {
    const {width:w,height:h}=ctx.canvas;
    const art=surface(w,h);
    // Read the supplied artwork once. Coordinates below include the half
    // texel offset only when converting a sampled row to Canvas coordinates.
    function outline(src){
      return Array.from({length:w},(_,x)=>{
        let lo=h, hi=0;
        for (let y=0;y<h;y++) if (src[(y*w+x)*4+3]>92) {
          lo=Math.min(lo,y); hi=y;
        }
        return {mid:(lo+hi)*.5, half:Math.max(1,(hi-lo+1)*.5), visible:lo<=hi};
      });
    }
    art.drawImage(closed,0,0);
    const closedInk=pixels(art),seam=outline(closedInk),left=seam.findIndex(c=>c.visible);
    let right=w-1;
    while(right>0&&!seam[right].visible)right--;
    function put(id){
      const part=parts[id];
      art.drawImage(part.image,part.x-447,part.y-475);
    }
    // The inner edges of the two ink strokes are asymmetric. Sample them
    // separately before compositing the teeth, tongue and mouth interior.
    const [upper,lower]=[58,59].map(id=>{
      art.clearRect(0,0,w,h);put(id);
      return outline(pixels(art))[39];
    });
    art.clearRect(0,0,w,h);
    for (const id of [62,61,60,59,58])put(id);
    const source=pixels(art), frame=art.createImageData(w,h), rgba=new Float32Array(4);
    // 在原画上下唇之间取纵向曲线，使笑口到圆口的变化只有一条轮廓。
    const lip=outline(source);
    return p => {
      const pulse=.5+.5*Math.sin(.18*p.t);
      const speech=p.speech,{weight,e,a,k}=mouthChannels(p);
      const smile=weight ? mix(p.smile,clamp(.11+.37*p.smile+.62*speech.wide),weight) : p.smile;
      const round=lift(.23,.68,p.wow);
      const oval=(weight ? mix(round,clamp(speech.round),weight) : round)*lift(.12,.32,e);
      // 同为圆唇，开口较小的「乌」比「哦」更收拢。
      const narrow=weight*(1-lift(.24,.56,e));
      const cx=w*.5,cy=h*.5+p.cheek*.87+p.recoil*.55;
      const sx=mix(.74+.26*smile,mix(.365+.022*pulse,.54,weight)-.18*narrow,oval);
      // Shear about the centre so asymmetric smiles keep the central speech
      // aperture intact. Fade it out on rounded vowels and pursed lips.
      const tilt=.09*(p.smileBias||0)*(1-oval)*(1-k);
      // Blend the three painted shapes with their actual draw opacities.
      // At a closed seam the two inner lip points share the same position.
      const marks={},opacity=1-a+a*(1-k);
      function add(role,x,y,alpha){
        const xy=marks[role]??=[0,0];
        xy[0]+=alpha*x/opacity;xy[1]+=alpha*(y+tilt*(x-cx))/opacity;
      }
      function middle(y,half,alpha,top=y,bottom=y,base=y+half){
        add('outerTop',cx,y-half,alpha);add('innerTop',cx,top,alpha);
        add('innerBottom',cx,bottom,alpha);add('outerBottom',cx,base,alpha);
      }
      ctx.clearRect(0,0,w,h);
      ctx.save();
      ctx.translate(cx,cy);
      if(tilt)ctx.transform(1,tilt,0,1,0,0);
      ctx.scale(sx,1);
      if(a<1 && k<.15) {
        const alpha=(1-a)*(1-lift(0,.15,k));
        ctx.globalAlpha=alpha;
        const scaleY=.48+.52*smile;
        const mid=Math.floor(cx);
        // The painted closed lip is itself a smile. Relax its corners for
        // the neutral pose and blend back into the painting as a smile starts.
        const relax=p.restLip?(1-lift(0,.5,smile))*(1-weight)*(1-k):0;
        const shift=x=>{
          const edge=x<mid?left:right;
          const u=clamp((x-mid)/(edge-mid));
          return relax*(seam[mid].mid-seam[edge].mid)*u*u;
        };
        if(relax){
          for(let x=0;x<w;x++){
            const dy=shift(x);
            for(let y=0;y<h;y++){
              rgba.fill(0);over(rgba,closedInk,w,x,y-dy,1);
              write(frame.data,(y*w+x)*4,rgba);
            }
          }
          art.putImageData(frame,0,0);
        }
        ctx.drawImage(relax?art.canvas:closed,-w*.5,-h*.5*scaleY,w,h*scaleY);
        const y=x=>cy+(seam[x].mid+shift(x)+.5-h*.5)*scaleY;
        middle(y(mid),seam[mid].half*scaleY,alpha);
        add('left',cx+(left+.5-cx)*sx,y(left),alpha);
        add('right',cx+(right+.5-cx)*sx,y(right),alpha);
      }
      if(a>0) {
        // 逐列弯曲上下唇，开到一半仍保留上扬的嘴角。窄口惊讶保留牙齿和舌尖。
        const sy=.15+.79*e-.09*weight*(1-e);
        const d=frame.data; d.fill(0);
        let first,lastX,lastY;
        for (let x=0;x<w;x++) {
          const u=(x-39)/30, bend=(1-e)*(.56+.44*smile)*(4.2-10.8*u*u);
          const {mid,half}=lip[x];
          const center=mix(25+bend+1.45*e+(mid-31)*sy,26,oval);
          const stretch=mix(sy,(6.6+7.4*e-2*narrow)*Math.sqrt(clamp(1-u*u))/half,oval);
          if(stretch<.01)continue;
          if(lip[x].visible){
            // art is drawn one pixel right, centred on source column 39.
            const y=cy+center+.5-h*.5;
            if(!first)first=[cx+(x+1.5-cx)*sx,y];
            lastX=cx+(x+1.5-cx)*sx;lastY=y;
            if(x===39)middle(y,half*stretch,a*(1-k),
              y+(upper.mid+upper.half-mid)*stretch,y+(lower.mid-lower.half-mid)*stretch);
          }
          for (let y=0;y<h;y++) {
            rgba[0]=rgba[1]=rgba[2]=rgba[3]=0;
            over(rgba,source,w,x,mid+(y-center)/stretch,1);
            write(d,(y*w+x)*4,rgba);
          }
        }
        art.putImageData(frame,0,0);
        ctx.globalAlpha=a*(1-k);
        ctx.drawImage(art.canvas,-w*.5+1,-h*.5);
        add('left',...first,a*(1-k));
        add('right',lastX,lastY,a*(1-k));
      }
      ctx.restore();
      if(k>0) {
        // 收口至小猫嘴的过程中，嘴角、唇峰和下唇影沿同一条曲线运动。
        const y=h*.5+.88*pulse*k,alpha=lift(0,.15,k)*(1-a);
        ctx.save(); ctx.translate(cx,y);
        if(tilt)ctx.transform(1,tilt,0,1,0,0);
        ctx.globalAlpha=alpha;
        const width=mix(20+7*smile,14*(.93+.09*pulse),k);
        const mid=mix(3,-1.7,k), corner=mix(-3.3,-2.2,k);
        ctx.lineWidth=1.82+.38*k; ctx.lineCap='round'; ctx.lineJoin='round';
        add('left',cx-width,y+corner,alpha);
        add('right',cx+width,y+corner-.4,alpha);
        // At full pout the lower lip is the short quadratic stroke at y≈8.4.
        middle(y+mid,ctx.lineWidth/2,alpha,y+mid,y+mid,
          y+mix(mid+ctx.lineWidth/2,8.4,k));
        ctx.strokeStyle='#9f534b';
        ctx.beginPath(); ctx.moveTo(-width,corner);
        ctx.bezierCurveTo(-.9*width,1+2.8*k,-.3*width,3+1.4*k,0,mid);
        ctx.bezierCurveTo(.3*width,3+1.5*k,.9*width,1+2.2*k,width,corner-.4); ctx.stroke();
        ctx.globalAlpha*=k;ctx.lineWidth=1.7; ctx.strokeStyle='rgba(226,149,131,.49)';
        ctx.beginPath(); ctx.moveTo(-4,7.6); ctx.quadraticCurveTo(-1,9.1,3.4,7.7);ctx.stroke();
        ctx.restore();
      }
      return role=>marks[role];
    };
  }

  function browPainter(ctx,img,side) {
    const {width:w,height:h}=ctx.canvas;
    const i=side<0?0:1;
    return p => {
      const wink=winkAt(p,i),blink=p.lids?p.lids[i]-wink:p.close;
      ctx.clearRect(0,0,w,h); ctx.save();
      const up=5.8*p.wow+2*(p.brows?.[i]??p.brow)+1.8*p.laugh+1.3*p.cheek;
      const touch=p.touch?.[i];
      const dy=touch?Math.max(up-11,touch.browY):0;
      const drift=p.browDrift===false?0:.59*Math.sin(.12*p.t+side);
      ctx.translate(w*.5-side*(p.worry*2.5+(p.sulk||0)*2),h*.5-up+dy+3.4*wink+2.7*blink+drift);
      ctx.rotate(side*(.115*p.worry+.04*p.laugh-.062*wink+.05*p.pout+(touch?.tilt||0)));
      const {a,b,c,d,e,f}=ctx.getTransform();
      ctx.drawImage(img,-w*.5,-h*.5); ctx.restore();
      return (role,x,y)=>role==='brow' ?
        [e+a*(x-w*.5)+c*(y-h*.5),f+b*(x-w*.5)+d*(y-h*.5)] : null;
    };
  }
  function cheekPainter(ctx,img) {
    const {width:w,height:h}=ctx.canvas;
    return p => {
      const lift=p.cheek*1.2+p.laugh;
      ctx.clearRect(0,0,w,h); ctx.drawImage(img,0,-lift);
      ctx.globalAlpha=clamp(.59*p.cheek+.25*p.laugh+.13*p.wink);
      ctx.drawImage(img,0,-lift);
      // Both cheeks occupy a single texture with a clear gap in the middle.
      if(p.touch)for(let side=0;side<2;side++){
        const {blush}=p.touch[side];
        if(!blush)continue;
        const half=w/2,x=side*half;
        ctx.globalAlpha=.86*blush;
        ctx.drawImage(img,x,0,half,h,x,-lift-2.5*blush,half,h);
      }
      ctx.globalAlpha=1;
    };
  }

  async function create(gl,layers,reference) {
    const parts={}, textures=new Map(), paints=[], landmarks={};
    await Promise.all(Object.entries(reference.eyes).map(async ([id,part]) => {
      parts[id]={x:part.x,y:part.y,image:await decode(part.image)};
    }));
    const specs={
      '眼R':ctx=>eyePainter(ctx,parts,0), '眼L':ctx=>eyePainter(ctx,parts,1),
      '眉R':(ctx,img)=>browPainter(ctx,img,-1), '眉L':(ctx,img)=>browPainter(ctx,img,1),
      '微笑':(ctx,img)=>mouthPainter(ctx,parts,img), '腮红':cheekPainter
    };
    let paintMouth;
    for(const [name,init] of Object.entries(specs)) {
      const layer=layers.find(l=>l.name===name);
      const image=await decode(layer.image);
      const ctx=surface(image.width,image.height), paint=init(ctx,image);
      const tex=gl.createTexture(), target=gl.TEXTURE_2D;
      gl.bindTexture(target,tex);
      gl.texParameteri(target,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);
      gl.texParameteri(target,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
      gl.texParameteri(target,gl.TEXTURE_MAG_FILTER,gl.LINEAR);
      gl.texParameteri(target,gl.TEXTURE_MIN_FILTER,gl.LINEAR);
      textures.set(name,tex);
      const redraw=p=>{
        landmarks[name]=paint(p);
        gl.bindTexture(target,tex);
        gl.texImage2D(target,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,ctx.canvas);
      };
      if(name==='微笑')paintMouth=redraw;
      else paints.push(redraw);
    }
    let last;
    return {
      landmarks,
      get: name=>textures.get(name),
      update(frame,mode='auto',x=0,y=0,attention=null,tuning=null,speech=null,live=null) {
        const same=!live && last && frame===last.frame && mode===last.mode && x===last.x
          && y===last.y && attention===last.attention && tuning===last.tuning;
        if(same&&!speech&&!last.spoke)return;
        const p=pose(reference,frame,mode,x,y,live);
        p.restLip=mode==='neutral'||mode==='live';
        p.speech=speech;
        function closure(v){
          if(attention)v=Math.max(v,attention.blink);
          return tuning?v+tuning.blink/100*(1-v):v;
        }
        p.close=closure(p.close);
        if(p.lids)p.lids=p.lids.map(closure);
        if(attention){
          p.dx+=attention.dx;p.dy+=attention.dy;
          p.hx+=.55*Math.sin(attention.phase*2.3);
          p.hy+=.75*Math.sin(attention.phase*2.7);
        }
        if(tuning){
          p.dx+=tuning.gazeX*.095;
          p.dy+=tuning.gazeY*.057;
          p.open=clamp(p.open+tuning.mouth/100);
          p.jelly=clamp(p.jelly*tuning.jelly/100);
        }
        // Between eye updates only the small mouth texture changes.
        if(!same)for(const paint of paints)paint(p);
        paintMouth(p);
        last={frame,mode,x,y,attention,tuning,spoke:!!speech};
      }
    };
  }
  return {create,modes};
})();
