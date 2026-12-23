
    // ── v03：Live2D 画法 ─────────────────────────────────────────────
    // 嘴只由一组连续参数决定，和 Cubism 的 ParamMouthForm / OpenY 同一思路。
    // 笔触粗细、颜色全部从桑多涅原画的六个嘴部分件里量出来。
    //   w 嘴宽  sag 嘴角上扬(+)/下压(−)  h 开口  r 收圆  k 左右嘴角高差
    //   t 上牙露出  c 咬牙露齿  g 舌面  p 噘嘴          单位为原画像素
    const TW=[.86,.96,1,1,1,1,.97],TH=[.42,.44,.46,.46,.44,.41,.36];let rend;const out={},tc=document.createElement('canvas');tc.width=w*6;tc.height=h*6;const tcx=tc.getContext('2d');
    const HI=4, hi=surface(w*HI,h*HI), hc=hi.canvas;
    const sm=(a,b,v)=>lift(a,b,v);
    const median=(src,keep=()=>true)=>{
      const c=[[],[],[]];
      for(let i=0;i<src.length;i+=4){
        const a=src[i+3];if(a<235||!keep(src[i]/a*255,src[i+1]/a*255,(i/4)%w,(i/4/w)|0))continue;
        for(let j=0;j<3;j++)c[j].push(255*src[i+j]/a);
      }
      return c.map(v=>{v.sort((a,b)=>a-b);return Math.round(v[v.length>>1])});
    };
    const rgb=(c,a=1)=>`rgba(${c[0]},${c[1]},${c[2]},${a})`;
    const [aTop,aLow,aTeeth,aTongue,aCave]=[58,59,60,61,62].map(id=>{art.clearRect(0,0,w,h);put(id);return pixels(art)});
    const paint={
      line:median(closedInk), cave:median(aCave,(r,g,x)=>Math.abs(x-39)<14),
      dark:median(source,(r,g,x)=>Math.abs(x-39)>23&&r<150), teeth:median(aTeeth,(r,g)=>g>235),
      tongue:median(aTongue), rim:median(aLow,(r,g,x,y)=>y<44&&Math.abs(x-39)>12)
    };
    // 闭嘴原画每一列的墨量，左右平均后按 |u| 存成笔压曲线。两端粗，中间细到断开。
    const press=Array.from({length:33},(_,i)=>{
      const u=i/32,mid=(left+right)/2,half=(right-left)/2-1;
      const at=x=>{let s=0;const a=Math.floor(x),f=x-a;for(let y=0;y<h;y++)s+=mix(closedInk[(y*w+a)*4+3],closedInk[(y*w+a+1)*4+3],f);return s/255};
      return (at(mid-half*u)+at(mid+half*u))/2;
    });
    const pressure=u=>{const f=clamp(Math.abs(u))*32,i=Math.min(31,f|0);return mix(press[i],press[i+1],f-i)};
    const N=56, U=Float64Array.from({length:N+1},(_,i)=>-Math.cos(Math.PI*i/N));

    // 龇牙笑（c）：嘴收圆、撑高、两边更齐，牙才有地方排；单看原来的开口只是一条细月牙
    function grinned(q){
      const c=q.c*(1-q.r)*sm(1.2,5,q.h);if(c<.01)return q;
      return {...q,grin:c,h:mix(q.h,Math.max(q.h,8.2+.40*q.h),c),w:mix(q.w,Math.min(q.w,45+.42*Math.max(0,q.w-45)),c),k:q.k*(1-.5*c)};
    }
    function shape(q){
      const o=clamp(q.h/27), O=sm(0,.85,o)*(1-.62*q.c), r=q.r*sm(.03,.26,o), closed=1-sm(0,.1,o);
      const p=q.p*closed, sag=q.sag*(1-.55*p);
      const lifted=(q.tg||0)*-3.4;const cy=lifted+mix(27.3-.68*sag-4.0*O, 26.4-.5*O, r)-1.2*p+(q.y||0);
      const gr=q.grin||0,box=clamp(-q.sag/3.4)*O*(1-r), au=mix(mix(sag*(1-.74*O)-3.4*O-6.2*O*clamp((2.6-Math.max(0,q.sag))/2.6), -.5*q.h, r),clamp(1.05*sag,5.6,8.2),gr), al=au+q.h;
      const pt=mix(1.8,2,O)+.9*box, pb=mix(1.8,2.35,O)+1.9*box, qt=mix(1,.5,r), qb=mix(mix(mix(1,.84,O),.5,r),.60,gr);
      const cx=w*.5+(q.x||0), half=q.w/2*(1-.25*p);
      const X=[],T=[],B=[];
      for(const u of U){
        const a=Math.abs(u), lean=.5*q.k*Math.sign(u)*Math.pow(a,1.35)*(1-.6*r);
        const wave=p*(3.3*a*a-1.2);
        const shake=(q.wv||0)*mix(1.15,.42,O)*Math.sin(u*mix(8.5,5.2,O)+(q.clock||0)*mix(21,15,O))*(1-a*a);   // 张着嘴哭时只轻轻发抖，不把上唇抖成锯齿
        const top=cy-lean+shake+au*Math.pow(1-Math.pow(a,mix(pt,2.3,gr)),qt)+wave;
        const bot=cy-lean+shake+al*Math.pow(1-Math.pow(a,pb),qb)+wave;
        X.push(cx+half*u);T.push(top);B.push(Math.max(top,bot));
      }
      return {X,T,B,o,O,r,p,closed,cx,half,cy,box};
    }
    // 变粗细的笔触：沿法线两侧展开成一个多边形，两端收圆。
    function ribbon(c,X,Y,thick,style){
      const n=X.length,L=[],R=[];
      for(let i=0;i<n;i++){
        const a=Math.max(0,i-1),b=Math.min(n-1,i+1);
        let dx=X[b]-X[a],dy=Y[b]-Y[a];const d=Math.hypot(dx,dy)||1;dx/=d;dy/=d;
        const t=Math.max(.02,thick(U[i],Math.abs(dx))/2);
        L.push([X[i]-dy*t,Y[i]+dx*t]);R.push([X[i]+dy*t,Y[i]-dx*t]);
      }
      c.fillStyle=style;c.beginPath();
      L.forEach((v,i)=>i?c.lineTo(...v):c.moveTo(...v));
      for(let i=n-1;i>=0;i--)c.lineTo(...R[i]);
      c.closePath();c.fill();
      for(const i of [0,n-1]){
        const t=Math.hypot(L[i][0]-R[i][0],L[i][1]-R[i][1])/2;
        c.beginPath();c.arc(X[i],Y[i],t,0,7);c.fill();
      }
    }
    function inkStyle(c,s,alphaMid,color=paint.line,edge=paint.dark,k=1){
      const g=c.createLinearGradient(s.cx-s.half,0,s.cx+s.half,0);
      const e=color.map((v,i)=>Math.round(mix(v,edge[i],k)));
      g.addColorStop(0,rgb(e));g.addColorStop(.14,rgb(e.map((v,i)=>Math.round(mix(v,color[i],.45)))));g.addColorStop(.32,rgb(color,mix(1,alphaMid,.35)));g.addColorStop(.5,rgb(color,alphaMid));
      g.addColorStop(.68,rgb(color,mix(1,alphaMid,.35)));g.addColorStop(.86,rgb(e.map((v,i)=>Math.round(mix(v,color[i],.45)))));g.addColorStop(1,rgb(e));
      return g;
    }
    function live2d(q){
      q=grinned(q);const c=hi,s=shape(q),{X,T,B,o,O,r,p}=s,grin=q.grin||0,wail=q.wail||0;
      c.setTransform(1,0,0,1,0,0);c.clearRect(0,0,hc.width,hc.height);c.setTransform(HI,0,0,HI,0,0);
      c.lineJoin=c.lineCap='round';
      const n=X.length,m=N/2,show=sm(.25,2.1,q.h);
      if(q.h>.25){
        // 下唇：原画在开口下缘外侧有一层很淡的粉
        c.globalAlpha=.75*sm(.1,.5,o);
        const lipY=B[m]+.9,lw=s.half*mix(.44,.5,r),grad=c.createLinearGradient(0,lipY-1,0,lipY+3.4);
        grad.addColorStop(0,'rgba(249,196,184,.95)');grad.addColorStop(1,'rgba(251,214,203,0)');
        c.fillStyle=grad;c.beginPath();c.moveTo(s.cx-lw,lipY-2.2);c.quadraticCurveTo(s.cx,lipY+7.4,s.cx+lw,lipY-2.2);c.closePath();c.fill();
        c.globalAlpha=show;
        c.save();c.beginPath();
        for(let i=0;i<n;i++)i?c.lineTo(X[i],T[i]):c.moveTo(X[i],T[i]);
        for(let i=n-1;i>=0;i--)c.lineTo(X[i],B[i]);
        c.closePath();c.clip();
        c.fillStyle=rgb(paint.cave);c.fillRect(0,0,w,h);
        // 舌：跟下颌走的一座小丘，咬牙时藏在牙后
        const g=q.g*(1-sm(0,.35,q.c))*(1-sm(.05,.3,q.tg||0)),ty=B[m]-q.h*.56*g,tw=s.half*mix(.8,.86,r);
        if(g>.02){
          c.fillStyle=rgb(paint.tongue);c.beginPath();c.moveTo(s.cx-tw,h);
          c.lineTo(s.cx-tw,ty+q.h*.24);c.bezierCurveTo(s.cx-tw*.55,ty-q.h*.055,s.cx+tw*.55,ty-q.h*.055,s.cx+tw,ty+q.h*.24);
          c.lineTo(s.cx+tw,h);c.closePath();c.fill();
          // 舌面分两块平色，左上一小块硬边高光
          c.save();c.clip();const v=sm(.25,.6,o)*show,y0=ty-q.h*.05;c.globalAlpha=v;c.fillStyle='rgb(222,120,112)';
          c.beginPath();c.moveTo(s.cx+tw*.30,y0-3);c.bezierCurveTo(s.cx+tw*.78,y0+q.h*.10,s.cx+tw*.72,y0+q.h*.34,s.cx+tw*.34,h);c.lineTo(s.cx+tw*1.2,h);c.lineTo(s.cx+tw*1.2,y0-3);c.closePath();c.fill();
          c.fillStyle='rgb(255,228,220)';c.beginPath();c.ellipse(s.cx-tw*.34,y0+q.h*.115,tw*.15,q.h*.026,-.2,0,7);c.fill();c.restore();c.globalAlpha=show;
        }
        // 牙：上牙固定在头骨上，只随上唇露出；咬牙时铺满开口
        const ut=mix(mix(mix(.72,.66,r),.58,wail),1.02,q.c),qt=q.t*(1-.45*wail);
        if(q.t>.15){
          c.fillStyle=rgb(paint.teeth);c.beginPath();let open=false;const low=[];
          for(let i=0;i<n;i++){
            const a=Math.abs(U[i]);if(a>ut)continue;
            open?c.lineTo(X[i],T[i]-1):c.moveTo(X[i],T[i]-1);open=true;
            const bite=T[i]+qt*Math.pow(1-(a/ut)**2,.8);
            low.push([X[i],mix(bite,B[i]+1,q.c)]);
          }
          for(let i=low.length-1;i>=0;i--)c.lineTo(...low[i]);
          c.closePath();c.fill();
          // 咬着的两排牙：上唇投一条平涂的影，中间一道淡淡的咬合线。牙是整齐的一片，不画虎牙，也不画一颗颗牙缝
          if(grin>.02){
            c.globalAlpha=grin*show;c.fillStyle='rgb(236,217,222)';c.beginPath();
            for(let i=0;i<n;i++)i?c.lineTo(X[i],T[i]-1):c.moveTo(X[i],T[i]-1);
            for(let i=n-1;i>=0;i--)c.lineTo(X[i],T[i]+Math.min(2.5,.2*q.h)*(1-.35*U[i]*U[i]));c.closePath();c.fill();
            const P=[],W=[];
            for(let j=0;j<=72;j++){
              const u=mix(-.93,.93,j/72),a=Math.abs(u),f=(u+1)/2,x=s.cx+s.half*u;let i=0;while(i<n-2&&U[i+1]<u)i++;const z=(u-U[i])/(U[i+1]-U[i]),top=mix(T[i],T[i+1],z),bot=mix(B[i],B[i+1],z);
              P.push([x,mix(top,bot,mix(.55,.48,a*a))]);W.push(mix(.62,.95,sm(.5,.95,a))*(1-.8*sm(.80,1,a/.93)));
            }
            c.globalAlpha=.42*grin*show;c.fillStyle=rgb(paint.line);c.beginPath();
            P.forEach((v,i)=>i?c.lineTo(v[0],v[1]-W[i]/2):c.moveTo(v[0],v[1]-W[i]/2));for(let i=P.length-1;i>=0;i--)c.lineTo(P[i][0],P[i][1]+W[i]/2);c.closePath();c.fill();c.globalAlpha=show;
          }
        }
        // 下牙：只有嘴角往下扯、嘴张得够大时露出来
        if(s.box*(1-wail)>.05){
          c.fillStyle=rgb(paint.teeth);c.beginPath();const lo=[];
          for(let i=0;i<n;i++){const a=Math.abs(U[i]);if(a>.7)continue;lo.push([X[i],B[i]+1,B[i]-q.h*.2*s.box*(1-wail)*Math.pow(1-(a/.7)**2,.6)])}
          lo.forEach(([x,b],i)=>i?c.lineTo(x,b):c.moveTo(x,b));for(let i=lo.length-1;i>=0;i--)c.lineTo(lo[i][0],lo[i][2]);c.closePath();c.fill();
        }
        // 嘴角内侧的深色三角，是原画张嘴时最有辨识度的一笔
        const wedge=(1-r)*mix(mix(.95,.8,q.c),.55,grin)*sm(.12,.5,o),wx=Math.min(8.5,s.half*.36)*(1-.55*grin);
        if(wedge>.02)for(const side of [-1,1]){
          const x0=s.cx+side*s.half,gr=c.createLinearGradient(x0,0,x0-side*wx,0);
          gr.addColorStop(0,rgb(paint.dark,wedge));gr.addColorStop(.42,rgb(paint.dark,.62*wedge));gr.addColorStop(1,rgb(paint.dark,0));
          c.fillStyle=gr;c.fillRect(Math.min(x0,x0-side*wx),0,wx,h);
        }
        // 上唇在牙上投一道浅影
        c.globalAlpha=.2*show*sm(.08,.3,o);c.strokeStyle=rgb(paint.cave);c.lineWidth=1.7;c.beginPath();
        for(let i=0;i<n;i++)i?c.lineTo(X[i],T[i]+.5):c.moveTo(X[i],T[i]+.5);c.stroke();
        c.restore();c.globalAlpha=1;
      }
      const bow=clamp(Math.abs(q.sag)/7.5+.55*p),soft=mix(.66,1,bow),fine=mix(.7,1,sm(3,13,q.h));
      const closedPen=(u,cos)=>Math.max(.12,mix(pressure(u)*(.35+.65*cos)*soft*(1-.42*(1-bow)*sm(.72,.95,Math.abs(u))), mix(1.95,.55,sm(.45,1,Math.abs(u))), p*.92));
      const upPen=(u,cos)=>{const a=Math.abs(u);return fine*mix(mix(1.0,2.35,sm(.5,.9,a))*(1-.62*sm(.93,1,a)),1.45,r)};
      const lowPen=(u,cos)=>{const a=Math.abs(u);return fine*mix(mix(.8,1.7,sm(.3,.9,a))*(1-.55*sm(.93,1,a)),1.35,r)};
      const ow=sm(.1,2.6,q.h);
      // 从一条闭唇线平滑分成上下两笔。上唇线重，下缘中段淡，是原画的轻重关系。
      if(ow>0)ribbon(c,X,B,(u,k)=>mix(closedPen(u,k),lowPen(u,k),ow),inkStyle(c,s,mix(1,mix(.55,.8,r),ow),paint.line,paint.dark,.75*ow*(1-r)));
      ribbon(c,X,T,(u,k)=>mix(closedPen(u,k),upPen(u,k),ow),inkStyle(c,s,mix(1,mix(.74,.95,r),ow),paint.line,paint.dark,ow*(1-r)));
      // 龇牙笑的嘴角：各压出一个小酒窝
      if(grin>.05)for(const [i,d] of [[0,-1],[n-1,1]]){
        const x=X[i]+d*1.5,y=T[i]-.4;c.globalAlpha=.7*grin;c.fillStyle=rgb(paint.line);c.beginPath();c.moveTo(x-d*.7,y-2.9);c.quadraticCurveTo(x+d*1.9,y-.2,x-d*.5,y+2.7);c.quadraticCurveTo(x+d*.75,y-.2,x-d*.7,y-2.9);c.closePath();c.fill();c.globalAlpha=1;
      }
      // 吐舌：三维舌头单独渲染，再按上唇和上牙的边界裁进口腔。窗口比嘴图层往下移，装得下整条舌头
      const tg=q.tg||0;out.tongue=null;
      if(tg>.03&&q.line){
        const y0=mix(T[m],B[m],.30)-3,sy=Math.round(y0-7),half=Math.min(s.half*.62,14.5),px=.92;
        const st=q.line.map(([x,y,z],i)=>{
          // 镜头略从上往下看；头转开时舌头露出侧面
          const f=.60,a=.8*(q.yaw||0)*Math.PI/180,X=x*Math.cos(a)+z*Math.sin(a),Z=z*Math.cos(a)-x*Math.sin(a);
          return [s.cx+px*X*1.05,B[m]+px*((y>0?1.42*y:.72*y)+.34*Math.max(Z,-26)+.12*Math.min(0,Z+26))-sy+1,px*(Z>-10?1.6*Z:-16+(Z+10)*.12),half*TW[i],half*TH[i]];
        });
        // 太长时整条等比收短，不越过下巴
        const low=st[6][1]+st[6][4]*.3,lim=h-2.2;if(low>lim){const b=B[m]-sy,k=(lim-b)/(low-b);st.forEach(p=>{if(p[1]>b)p[1]=b+(p[1]-b)*k})}
        rend||=window.makeTongue(w,h);const img=rend?.(st,B[m]-sy,q.clock||0,T[m]+q.t*.6-sy);
        if(img){
          const k=tcx;k.setTransform(1,0,0,1,0,0);k.clearRect(0,0,tc.width,tc.height);k.setTransform(HI*1.5,0,0,HI*1.5,0,0);k.save();
          k.beginPath();k.moveTo(-2,h+2);k.lineTo(-2,B[m]-sy);
          for(let i=0;i<n;i++){const a=Math.abs(U[i]),tooth=a<.66?q.t*Math.pow(1-(a/.72)**2,.8):0;k.lineTo(X[i],T[i]+tooth*.92+.5-sy)}
          k.lineTo(w+2,B[m]-sy);k.lineTo(w+2,h+2);k.closePath();k.clip();
          // 落在下唇和下巴上的影子
          k.globalAlpha=sm(.03,.18,tg);k.shadowColor='rgba(206,112,104,.46)';k.shadowBlur=2.6*HI*1.5;k.shadowOffsetX=.35*HI*1.5;k.shadowOffsetY=1.5*HI*1.5;k.drawImage(img,0,0,w,h);
          k.shadowColor='transparent';k.drawImage(img,0,0,w,h);k.restore();out.tongue={canvas:tc,sy};
        }
      }
      // 噘嘴：一道圆弧，下面托一小片平涂的下唇，边缘干净，左上角一点硬边高光
      if(p>.04){
        const y=T[m],rx=s.half*.72;
        c.globalCompositeOperation='destination-over';c.globalAlpha=sm(.1,.8,p);c.fillStyle='rgb(247,181,171)';c.beginPath();
        c.moveTo(s.cx-rx,y+.9);c.bezierCurveTo(s.cx-rx*.92,y+.9+6.7*p,s.cx+rx*.92,y+.9+6.7*p,s.cx+rx,y+.9);c.closePath();c.fill();
        c.globalCompositeOperation='source-over';c.globalAlpha=.95*sm(.45,1,p);c.fillStyle='rgb(255,248,244)';
        c.beginPath();c.ellipse(s.cx-rx*.32,y+2.8,1.45,.74,-.15,0,7);c.fill();c.globalAlpha=1;
      }
      const marks={left:[X[0],T[0]],right:[X[n-1],T[n-1]],outerTop:[s.cx,T[m]-1],innerTop:[s.cx,T[m]],
        innerBottom:[s.cx,B[m]],outerBottom:[s.cx,B[m]+1]};
      return role=>marks[role];
    }
