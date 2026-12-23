"""把精修平涂接进播放器。window.fine 为空时每一处都走原来的画法，所以能同帧对比。"""
from pathlib import Path
HERE=Path(__file__).resolve().parent
def loader():
    import base64,json,os
    A=Path(os.environ.get('FACE_ART') or HERE/'NB3分件')
    art={p.stem:'data:image/png;base64,'+base64.b64encode(p.read_bytes()).decode() for p in sorted(A.glob('*.png')) if p.name[0]!='.'}
    if len(art)!=14:raise SystemExit(f'缺手绘分件：{A} 里要有 14 张 PNG，现在 {len(art)} 张。仓库不带素材，见 09_Face/README.md')
    return '<script>window.nbArt={};window.nbReady=Promise.all(Object.entries('+json.dumps(art,ensure_ascii=False)+').map(async([k,u])=>{const im=new Image();window.nbArt[k]=im;im.src=u;await im.decode()}));</script>'
def patch(s):
    def rep(a,b):
        nonlocal s
        assert s.count(a)==1,(s.count(a),a);s=s.replace(a,b)
    # 手绘分件：全部内嵌，解码好了才开始画
    rep('<body>','<body>'+loader());rep('await window.Sand.ready;','await window.Sand.ready;await window.nbReady;')
    # 眼泪的落点绑在她自己的画上：整条下眼睑（跟着眼皮动）、脸颊到下颌的走向。右眼按脸的中线对称
    num=lambda v:f'{v:g}'
    def tear(q,flip):
        X=lambda x:num(966-x if flip else x)
        lid=[f"['{q}{n}{i}',{X(526+7.2*i)},{y},'{r}']" for n,y,r in(('下',438,'lower'),('上',395,'upper')) for i in range(11)]
        return lid,[f"['{q}淌{i}',{X(x)},{y}]" for i,(x,y) in enumerate(((563,464),(563,492),(560,519)))]+[f"['{q}滚{i}',{X(x)},{y}]" for i,(x,y) in enumerate(((574,462),(571,486),(563,510)))]
    (l,lp),(r,rp)=tear('L',0),tear('R',1)
    a="'眼L':[[33,602,416],";rep(a,a+','.join(l)+',')
    a="'眼R':[[263,364,422],";rep(a,a+','.join(r)+',')
    a="'脸部轮廓':[\n";rep(a,a+'      '+','.join(lp+rp)+',\n')
    # 表情：眉、瞳孔、嘴在进画法之前调一遍
    rep('if(L && live.shapeOn) p.geo=live;','if(L && live.shapeOn) p.geo=window.fine?window.fine.face(live):live;')
    # 蚊香眼：原来在小画布上画，改到 4 倍画布，按眼皮轮廓裁
    a='const spin=(side?-1:1)*(p.geo.clock||0)*8.5,ink='
    rep(a,'if(window.fine){I2.restore();return iris.getImageData(0,0,w,h).data}\n        '+a)
    a='painter.canvas=null;\n      const F=Math.max(G,J2);'
    rep(a,a+'''
      if(window.fine&&D?.fx?.spiral>.02&&show>.01&&F<=.01){
        const z=4,q=painter.whirl??=surface(w*z,h*z);q.setTransform(1,0,0,1,0,0);q.globalAlpha=1;q.globalCompositeOperation='source-over';q.clearRect(0,0,w*z,h*z);q.save();q.scale(z,z);q.drawImage(ctx.canvas,0,0);
        q.beginPath();for(let x=9;x<=122;x++)q.lineTo(x+.5,topLine[x]+1);for(let x=122;x>=9;x--)q.lineTo(x+.5,Math.max(topLine[x]+1,bottomLine[x]-1));q.closePath();q.clip();q.globalCompositeOperation='source-atop';
        window.fine.spiral(q,cx,cy+3,show*lift(.06,.42,D.fx.spiral),D.clock||0,side?-1:1);q.restore();painter.canvas=q.canvas;
      }''')
    # 哭着闭眼：向下弯的一道弧，外眼角低一点
    if 'const F=Math.max(G,J2);' in s:rep('const F=Math.max(G,J2);',"const WP=window.fine?met*(D?.fx?.weep||0)*(1-G)*(1-J2):0,F=Math.max(G,J2,WP);")
    # 闭眼两种。新底版自己带着笑眼的弧线（smileAt）和笑的程度 B；眼睛试装.html 是旧底版，没有
    new='const smileAt=' in s;pick=lambda a,b:a if new else b
    a='if(F>.01){\n        // 闭着的眼睛由一两笔'
    rep(a,'''if(F>.01&&window.fine){
        const HI=4;if(!painter.hi){painter.hi=surface(w*HI,h*HI);painter.old=surface(w,h)}
        const k=painter.hi,g=lift(.16,1,G),jy=lift(.10,1,Math.max(J2,WP))*(1-g),WQ=WP/(WP+J2+1e-6),X=o=>66+out*o,flat=o=>{const x=Math.max(8,Math.min(123,X(o))),i=x|0;return mix(topLine[i],topLine[i+1],x-i)+1.5},WB=flat(-8);
        painter.old.clearRect(0,0,w,h);painter.old.drawImage(ctx.canvas,0,0);k.setTransform(1,0,0,1,0,0);k.globalAlpha=1;k.clearRect(0,0,w*HI,h*HI);k.setTransform(HI,0,0,HI,0,0);k.globalAlpha=1-'''+pick('lift(mix(.16,.12,B),mix(.40,.26,B),F)','lift(.16,.40,F)')+''';k.drawImage(painter.old.canvas,0,0);k.globalAlpha=1;
        window.fine.eye({k,X,out,flat,base:flat(-8)+1,'''+pick('arc:o=>{const u=clamp((o+46)/84);return mix(smileAt(o),WB-2+8.5*Math.pow(Math.sin(Math.PI*mix(.06,.94,u)),.9)+4.5*u,WQ)},weep:WQ,VX:mix(-37,SV,1-g),EX:mix(33,37,1-g),g,jy,ink:lift(.02,mix(.24,.12,B),F)','VX:-37,EX:33,g,jy,ink:lift(.02,.24,F)')+''',happy:'''+pick("Math.min(J2,lift(.14,.95,D?.fx?.['joy'+id]||0))",'J2')+''',clock:D?.clock||0});painter.canvas=k.canvas;
        // 闭着的眼睛是重新画的，下沿以画出来的为准
        {const dn=window.fine.low,v=lift(.02,.24,F);if(dn)for(let x=7;x<125;x++){const y=dn(x);topLine[x]=mix(topLine[x],y,v);bottomLine[x]=mix(bottomLine[x],y,v)}}
      }else '''+a)
    # 嘴：大喊和大哭时上唇拱起、嘴角压低、下唇放平，怒吼露小虎牙；闭嘴线两头收尖
    rep('const lifted=(q.tg||0)*-3.4;','const howl=window.fine?clamp((q.rage||0)+(q.wail||0)):0,lifted=(q.tg||0)*-3.4+.33*howl*q.h;')
    rep(', al=au+q.h;',', al=mix(au,-.80*q.h,howl)+q.h;')
    rep('const pt=mix(1.8,2,O)+.9*box, pb=mix(1.8,2.35,O)+1.9*box,','const pt=mix(1.8,2,O)+.9*box+.35*howl, pb=mix(1.8,2.35,O)+1.9*box+1.2*howl,')
    rep('const top=cy-lean+shake+au*','const top=cy-lean+shake+mix(au,-.80*q.h,howl)*')
    rep('// 下牙：只有嘴角往下扯','''if(window.fine&&q.rage>.05&&q.t>.15){
          c.fillStyle=rgb(paint.teeth);for(const e of [-1,1]){const i=Math.round(N/2+e*N*.21),a=Math.abs(U[i]),y=T[i]+q.t*Math.pow(1-(a/ut)**2,.8)-1.2,z=Math.min(6.2,.26*q.h)*q.rage,x=X[i];c.beginPath();c.moveTo(x-2.7,y);c.quadraticCurveTo(x-.6*e-.9,y+z*.55,x+.5*e,y+z);c.quadraticCurveTo(x+.9,y+z*.5,x+2.7,y);c.closePath();c.fill()}
        }
        // 下牙：只有嘴角往下扯''')
    rep('p*.92));\n      const upPen','p*.92)*(window.fine?1-.62*sm(.86,1,Math.abs(u))*(1-p):1));\n      const upPen')
    # 符号和眼泪
    rep('const drawFx=(()=>{',(HERE/'平涂.js').read_text().replace('/*泪带中线*/{}',(HERE/'NB3分件'/'泪带中线.json').read_text())+'\nconst drawFx=(()=>{')
    if 'under,water;' not in s:
        rep('uniform sampler2D face,under;','uniform sampler2D face,under,water;uniform vec3 wet;');rep("'res','under','hide','face'","'res','under','hide','face','water','wet'")
        rep('g.uniform1i(U.under,1);','g.uniform1i(U.under,1);g.uniform1i(U.water,2);')
        rep('vec2 p=vec2(gl_FragCoord.x,res.y-gl_FragCoord.y);vec2 f=field(p);','''vec2 p=vec2(gl_FragCoord.x,res.y-gl_FragCoord.y);
        if(mat==3){
          vec2 uv=p/res;vec4 ink=texture(water,uv);vec3 base=texture(under,uv).rgb,dv=abs(texture(face,uv).rgb-base);
          float mask=1.-smoothstep(.035,.11,max(dv.r,max(dv.g,dv.b))),eyelash=mix(smoothstep(.25,.54,dot(base,vec3(.30,.59,.11))),1.,p.x<wet.x?wet.y:wet.z);   // 闭眼时睫毛压在水上面；睁眼时水浮在眼珠前面
          o=vec4(ink.rgb,1.)*(ink.a*alpha*mask*eyelash);return;
        }
        vec2 f=field(p);''')
    a='function tears(at,k,t,roll,k0){'
    rep(a,'''let fineTex;function fineTear(at,k,t){
    const im=window.fine.paintWater(at,k,t);g.activeTexture(g.TEXTURE2);
    if(!fineTex){fineTex=g.createTexture();g.bindTexture(g.TEXTURE_2D,fineTex);for(const m of [g.TEXTURE_MIN_FILTER,g.TEXTURE_MAG_FILTER])g.texParameteri(g.TEXTURE_2D,m,g.LINEAR);for(const m of [g.TEXTURE_WRAP_S,g.TEXTURE_WRAP_T])g.texParameteri(g.TEXTURE_2D,m,g.CLAMP_TO_EDGE)}
    g.bindTexture(g.TEXTURE_2D,fineTex);g.texImage2D(g.TEXTURE_2D,0,g.RGBA,g.RGBA,g.UNSIGNED_BYTE,im);g.uniform1i(U.water,2);g.uniform3f(U.wet,...im.wet);
    g.uniform1i(U.mat,3);g.uniform2f(U.res,960,960);g.uniform1f(U.alpha,.94*sm(.02,.18,k));g.drawArrays(g.TRIANGLES,0,3);
  }
  '''+a)
    a='const at=window.faceAt;if(!at?.(1)||'
    rep(a,'const at=window.faceAt;if(window.fine&&at?.(1)&&f.tear<=.02){if(window.fine.live(f))window.fine.marks(ctx,f,roll,t,at);return}\n    '+'if(!at?.(1)||!window.fine&&')
    a='if(f.steam>.03){';rep(a,'if(window.fine){fineTear(at,c01(f.tear),t);ctx.drawImage(canvas,0,0,ctx.canvas.width,ctx.canvas.height);window.fine.marks(ctx,f,roll,t,at);return}\n    '+a)
    return s
