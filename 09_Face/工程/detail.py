"""Connect continuous, signed offsets to the original eyelid, lip and brow painters."""
from shared import RUN,HERE
import rig

def build_detail():
    rig.RUNTIME=RUN
    rig.build()
    p=RUN/'expressions.js'
    s=p.read_text()
    def replace(a,b):
        nonlocal s
        if s.count(a)!=1: raise ValueError(a)
        s=s.replace(a,b)
    replace('if(lids)p.lids=lids;', '''if(L && live.shapeOn) p.geo=live;
    if(lids)p.lids=lids;''')
    # The lid's outer corners stay attached. The inner/outer halves each
    # have an independently measured upper edge and lower edge.
    # 笑眼的弧：跨度和原画睁眼时一样宽，中心落在虹膜下半。半眯和闭上都往这条弧上收
    replace('const topLine=new Float32Array(w),bottomLine=new Float32Array(w);','''const topLine=new Float32Array(w),bottomLine=new Float32Array(w);
    const face=side?1:-1,SV=-51,SE=41,SB=columns[Math.round(66-8*face)].shut+3;
    const smileAt=o=>{const u=clamp((o-SV)/(SE-SV));return SB+12.5-27*Math.pow(Math.sin(Math.PI*(.045+.91*Math.pow(u,1.06))),.90)-3.6*(1-u)+2.2*u};
    const bow=Float32Array.from({length:w},(_,x)=>smileAt((x-66)*face));''')
    replace('const show=1-lift(.81,.983,c), ir=jellyIris(p,show);','''const D=p.geo, id=side?'R':'L';
      const show=1-lift(.81,.983,c), ir=jellyIris(p,show);''')
    replace('const raise=arc*(5.7*p.wide+1.6*p.jelly-5.3*tight)*(1-c);','''const uTrack=clamp((x-37)/58);
        const upperY=D?mix(D['lidUpA'+id],D['lidUpB'+id],uTrack)*(upM>0?1-.60*B:1):0;
        const lowerY=D?mix(D['lidLowA'+id],D['lidLowB'+id],uTrack):0;
        const raise=arc*(5.7*p.wide+1.6*p.jelly-5.3*tight-upperY)*(1-c);''')
    replace('arc*(5.2*tight+8.2*cheek)*(1-c)*(1-c);','arc*(5.2*tight+8.2*cheek-lowerY)*(1-c)*(1-c);')
    replace('const pupil=1+.083*p.pout','const pupil=1+(p.geo?.irisRadius||0)+.083*p.pout')
    # 眼球：左右分开转、缩瞳、蚊香眼；用力挤眼时换成「> <」
    replace('const tx=cx+dx,ty=cy+dy+.58*bob;',"const E=p.geo?.fx,I=side?'R':'L',tx=cx+dx+(E?E['ex'+I]:0),ty=cy+dy+.58*bob+(E?E['ey'+I]:0);")
    replace("const sx=1+expand-.028*bob,sy=1+expand+.055*bob+.043*wide;","const zs=E?E['is'+I]:1,sx=zs*(1+expand-.028*bob),sy=zs*(1+expand+.055*bob+.043*wide);")
    replace('''      iris.restore();
      return iris.getImageData(0,0,w,h).data;''','''      iris.restore();
      if(E&&E.spiral>.02){
        const k=lift(.06,.42,E.spiral),I2=iris,Y=cy+3;I2.save();I2.globalAlpha=k;
        I2.fillStyle='#f7fafd';I2.fillRect(0,0,w,h);
        const shade=I2.createLinearGradient(0,Y-30,0,Y+4);shade.addColorStop(0,'rgba(150,164,205,.75)');shade.addColorStop(1,'rgba(200,214,238,0)');I2.fillStyle=shade;I2.fillRect(0,0,w,h);
        const spin=(side?-1:1)*(p.geo.clock||0)*8.5,ink=I2.createLinearGradient(0,Y-24,0,Y+24);ink.addColorStop(0,'#2c2a72');ink.addColorStop(.5,'#3565c4');ink.addColorStop(1,'#58b4ea');
        const L=[],R=[];for(let i=0;i<=140;i++){const u=i/140,a=(u*15.4+spin)*(side?-1:1),r=.6+22*u,t=(1.2+1.9*Math.sin(Math.PI*Math.min(1,u*1.10))),x=Math.cos(a),y=Math.sin(a);L.push([cx+x*(r+t),Y+y*(r+t)]);R.push([cx+x*(r-t),Y+y*(r-t)])}
        I2.fillStyle=ink;I2.beginPath();L.forEach((v,i)=>i?I2.lineTo(...v):I2.moveTo(...v));for(let i=140;i>=0;i--)I2.lineTo(...R[i]);I2.closePath();I2.fill();
        I2.globalAlpha=.95*k;I2.fillStyle='#fff';I2.beginPath();I2.ellipse(cx-11,Y-14,4.6,3,-.5,0,7);I2.fill();I2.restore();
      }
      return iris.getImageData(0,0,w,h).data;''')
    replace('''      const show=1-lift(.81,.983,c), ir=jellyIris(p,show);
      const d=frame.data;''','''      const show=1-lift(.81,.983,c), ir=jellyIris(p,show);
      const upM=D?(D['lidUpA'+id]+D['lidUpB'+id])/2:0,loM=D?(D['lidLowA'+id]+D['lidLowB'+id])/2:0,B=(D?.fx?.beam||0)*(1-.7*lift(.8,3.5,loM)*(1-lift(.05,.40,c))),met=lift(mix(.74,.52,B),mix(.93,.78,B),c),cs=clamp(c/.66),cu=mix(c,Math.pow(cs,1.4),B),G=met*lift(.14,.95,D?.fx?.['gt'+id]||0),J=D?.fx?0:happy,J2=met*Math.max(lift(.14,.95,D?.fx?.['joy'+id]||0),lift(.25,.8,B)*(1-G)),out=side?1:-1;
      const d=frame.data;''')
    replace('const joy=happy*c*arc*19.6;','const joy=J*c*arc*19.6*(1-G);')
    # 睫毛压扁时一格里要多取几个点，不然边上是锯齿
    replace('if(swap<1) over(rgba,upper,w,x,top+(y-line)/pinch,topOpacity);','''if(swap<1){
            if(pinch>.8)over(rgba,upper,w,x,top+(y-line)/pinch,topOpacity);
            else{
              const r0=rgba[0],r1=rgba[1],r2=rgba[2],r3=rgba[3];let s0=0,s1=0,s2=0,s3=0;
              for(const q of [-.4,-.2,0,.2,.4]){rgba[0]=r0;rgba[1]=r1;rgba[2]=r2;rgba[3]=r3;over(rgba,upper,w,x,top+(y+q-line)/pinch,topOpacity);s0+=rgba[0];s1+=rgba[1];s2+=rgba[2];s3+=rgba[3]}
              rgba[0]=s0/5;rgba[1]=s1/5;rgba[2]=s2/5;rgba[3]=s3/5;
            }
          }''')
    # 笑着眯眼：上眼皮只落一点、保持弧度，主要是下眼皮被脸颊顶起来，拱成弯的
    replace('const line=mix(top,shut,c)-raise-joy;',"const line=mix(top,mix(shut,bow[x],B),cu)-raise-joy;")
    replace('const pinch=Math.max(.17,mix(1,squeeze,c)-.43*edge*lift(.27,.78,c));','const pinch=Math.max(.17,mix(1,squeeze,cu)-.43*edge*lift(.27,.78,cu))*(1-.62*B*lift(.40,.62,c));')
    replace('const swap=lift(.53,.85-.12*edge,c);','const swap=lift(.53,.85-.12*edge,c)*(1-lift(.3,.7,B));')
    replace('const lowAlpha=1-lift(.49,.92,c);','const seal=D?lift(.52,mix(.86,.78,B),c):0,push=Math.max(0,low-bow[x]-2)*Math.min(1,(.10+.034*Math.max(0,upM))*(1-cs)+Math.pow(cs,.85))+arc*Math.max(0,-lowerY)*.6*(1-c)*(1-c),rim1=mix(rim0,push,B),rim=mix(rim1,Math.max(rim1,low-line-1),seal);const lowAlpha=1-lift(.49,.92,mix(c,cs,B));')
    replace('const rim=c*Math.min(','const rim0=c*Math.min(')
    replace('const sy=y+rim+raise*(1-lift(top,low,y));','const sy=y+(rim<0?rim*lift(top,low,y):rim)+raise*(1-lift(top,low,y));')
    replace('''      ctx.putImageData(frame,0,0);
      return landmark;''','''      ctx.putImageData(frame,0,0);
      painter.canvas=null;
      const F=Math.max(G,J2);
      if(F>.01){
        // 闭着的眼睛由一两笔睫毛线组成：笑眼是一道弧，用力挤是从内眼角张开的两笔。
        // 都从原来的闭眼线变过去。4 倍精度画，笔压和颜色照原画睫毛
        const HI=4;if(!painter.hi){painter.hi=surface(w*HI,h*HI);painter.old=surface(w,h)}
        const k=painter.hi,g=lift(.16,1,G),jy=lift(.10,1,J2)*(1-g),ink=lift(.02,mix(.24,.12,B),F),old=painter.old;
        old.clearRect(0,0,w,h);old.drawImage(ctx.canvas,0,0);
        k.setTransform(1,0,0,1,0,0);k.clearRect(0,0,w*HI,h*HI);k.setTransform(HI,0,0,HI,0,0);k.globalAlpha=1-lift(mix(.16,.12,B),mix(.40,.26,B),F);k.drawImage(old.canvas,0,0);k.globalAlpha=ink;
        const X=o=>66+out*o,flat=o=>{const x=Math.max(8,Math.min(123,X(o))),i=x|0;return mix(topLine[i],topLine[i+1],x-i)+1.5},base=flat(-8)+1,wide=1-g,VX=mix(-38,SV,wide),EX=41,M=56;
        const arm=dir=>{const P=[];for(let i=0;i<=M;i++){const u=i/M,o=mix(VX,dir<0?EX+1:EX-4,u);
          const squeeze=dir<0?base+3-25*u-5.5*Math.sin(Math.PI*u*.92):base+3+16.5*u+4.2*Math.sin(Math.PI*u*.9);
          const smile=smileAt(o);
          P.push([X(o),mix(mix(flat(o),smile,jy),squeeze,g)])}return P};
        const pen=(P,W,style)=>{const L=[],R=[];P.forEach((p,i)=>{const a=P[Math.max(0,i-1)],b=P[Math.min(M,i+1)],dx=b[0]-a[0],dy=b[1]-a[1],l=Math.hypot(dx,dy)||1,t=Math.max(.05,W(i/M)/2);L.push([p[0]-dy/l*t,p[1]+dx/l*t]);R.push([p[0]+dy/l*t,p[1]-dx/l*t])});
          k.fillStyle=style;k.beginPath();L.forEach((q,i)=>i?k.lineTo(...q):k.moveTo(...q));for(let i=M;i>=0;i--)k.lineTo(...R[i]);k.closePath();k.fill();
          for(const i of [0,M]){k.beginPath();k.arc(P[i][0],P[i][1],Math.max(.05,W(i/M)/2),0,7);k.fill()}};
        const grad=(c0,c1,c2)=>{const q=k.createLinearGradient(X(VX),0,X(EX+4),0);q.addColorStop(0,c0);q.addColorStop(.5,c1);q.addColorStop(1,c2);return q};
        const up=arm(-1);
        if(g>.01){
          const dn=arm(1);
          // 眼窝里压出来的一层淡红，让两笔坐在皮肤上
          k.save();k.globalAlpha=.30*g*ink;const hollow=k.createLinearGradient(X(VX),0,X(EX),0);hollow.addColorStop(0,'rgba(226,132,122,1)');hollow.addColorStop(.8,'rgba(240,170,158,0)');k.fillStyle=hollow;k.beginPath();up.forEach((q,i)=>i?k.lineTo(...q):k.moveTo(...q));for(let i=M;i>=0;i--)k.lineTo(...dn[i]);k.closePath();k.fill();k.restore();
          pen(dn,u=>(4.6+1.5*Math.sin(Math.PI*Math.min(1,u*1.25)))*(1-.86*lift(.42,1,u))*g,grad('#2b1114','#4a1c20','#8a4540'));
        }
        // 平时两头尖、中间粗；挤紧时内眼角那头变粗收成一个角
        const calm=u=>1.2+mix(6.6,7.8,jy)*Math.pow(Math.sin(Math.PI*Math.pow(clamp(u*.97+.015),.88)),.72),hard=u=>(5.2+3.4*Math.sin(Math.PI*Math.min(1,u*1.12+.06)))*(1-.80*lift(.56,1,u));
        pen(up,u=>mix(calm(u),hard(u),g),grad(g>.5?'#2b1114':'#5b2325','#2c1418','#6b2a2a'));
        // 外眼角的小睫毛
        k.fillStyle='#4a1c20';for(const [u,len,ang] of [[.76,8.5,-1.0],[.91,7.5,-.72]]){const p=up[Math.round(u*M)],q=mix(ang+.62,ang,Math.max(g,1-jy)),e=[p[0]+out*len*Math.cos(q),p[1]+len*Math.sin(q)];k.beginPath();k.moveTo(p[0]-out*3.2,p[1]+1.);k.quadraticCurveTo(p[0]+out*1.4,p[1]-2.4,e[0],e[1]);k.quadraticCurveTo(p[0]+out*3.4,p[1]+.2,p[0]+out*2.6,p[1]+1.6);k.closePath();k.fill()}
        // 笔画里的蓝灰反光，原画睫毛也有
        k.save();k.globalAlpha=.55*ink;k.strokeStyle='#6f6a86';k.lineWidth=1.25;k.lineCap='round';k.beginPath();const i0=Math.round(M*.26),i1=Math.round(M*.54);for(let i=i0;i<=i1;i++){const p=up[i];i===i0?k.moveTo(p[0],p[1]-1.1):k.lineTo(p[0],p[1]-1.1)}k.stroke();k.restore();
        // 双眼皮褶，跟皮肤线条同色
        k.save();k.globalAlpha=mix(.8,.62,jy)*ink;k.strokeStyle='#d59a8d';k.lineCap='round';k.lineWidth=1.5;k.beginPath();const j0=Math.round(M*.16),j1=Math.round(M*.66);for(let i=j0;i<=j1;i++){const p=up[i],y=p[1]-mix(mix(9.5,8.8,jy),10.5,g)+2*(i/M);i===j0?k.moveTo(p[0],y):k.lineTo(p[0],y)}k.stroke();
        if(g>.05){k.globalAlpha=.75*g*ink;k.lineWidth=1.4;k.beginPath();const v=up[0];k.moveTo(v[0]-out*6,v[1]-5.2);k.quadraticCurveTo(v[0]-out*7.6,v[1]-2.8,v[0]-out*7.4,v[1]-.2);k.moveTo(v[0]-out*5.4,v[1]+6.4);k.quadraticCurveTo(v[0]-out*7,v[1]+4.8,v[0]-out*7.2,v[1]+2.8);k.stroke()}k.restore();
        k.globalAlpha=1;painter.canvas=k.canvas;
      }
      return landmark;''')
    i=s.index('function eyePainter(');j=s.index('function mouthChannels(',i);e=s[i:j]
    assert e.count('    return p => {')==1 and e.count('      return landmark;\n    };\n  }')==1
    s=s[:i]+e.replace('    return p => {','    const painter = p => {').replace('      return landmark;\n    };\n  }','      return landmark;\n    };\n    return painter;\n  }')+s[j:]
    i=s.index('const painter = p => {');k=s.index('const show=1-lift(.81,.983,c)',i);s=s[:k]+'const beam=D?.fx?.beam||0,show=1-(D?lift(mix(.68,.58,beam),mix(.88,.68,beam),c):lift(.81,.983,c))'+s[k+len('const show=1-lift(.81,.983,c)'):]
    # Recurve the entire original brow strip, feathering in local y.
    replace('const i=side<0?0:1;', '''const i=side<0?0:1, key=i?'R':'L';
    const bent=surface(w,h), frame=ctx.createImageData(w,h);
    bent.drawImage(img,0,0);
    const paint=pixels(bent),rgba=new Float32Array(4);''')
    replace('const up=3.25*inner','''const geo=p.geo;
      const arch=geo?geo['arch'+key]:0;
      const slope=geo?geo['browSlope'+key]:0;
      const bx=geo?geo['browX'+key]:0;
      const by=geo?geo['browY'+key]:0;
      const up=3.25*inner''')
    replace('ctx.translate(w*.5-side*(p.worry','ctx.translate(w*.5-side*(p.worry')
    replace('ctx.rotate(side*(.127*inner','ctx.rotate(slope+side*(.127*inner')
    replace('ctx.drawImage(img,-w*.5,-h*.5); ctx.restore();','''// At rest, tiny canvas rotations can jump between sampling phases.
      // Keep the full transform for landmarks. For subpixel travel at the
      // tips, apply the vertical part of the tilt in the arch sampler.
      const tilt=slope*(1-lift(.25,.75,Math.abs(slope)*w*.5));
      if(tilt){
        ctx.rotate(-tilt);
        // Avoid a visible step as the canvas takes over the remaining angle.
        ctx.imageSmoothingQuality='medium';
      }
      if(arch||tilt){
        for(let x=0;x<w;x++){
          const t=(x-w*.5)/(w*.44),disp=arch*Math.max(0,1-t*t)+tilt*(x+.5-w*.5);
          for(let y=0;y<h;y++){
            rgba.fill(0);over(rgba,paint,w,x,y-disp,1);
            write(frame.data,(y*w+x)*4,rgba);
          }
        }
        bent.putImageData(frame,0,0);
      }
      const K=geo?.fx?.brow||0,src=arch||tilt?bent.canvas:img;
      if(K>.02){ctx.globalAlpha=.9*K;ctx.drawImage(src,-w*.5,-h*.5-1.);ctx.drawImage(src,-w*.5,-h*.5+1.);ctx.globalAlpha=1}
      ctx.drawImage(src,-w*.5,-h*.5);
      if(K>.02){ctx.globalCompositeOperation='source-atop';ctx.fillStyle=`rgba(70,40,36,${.66*K})`;ctx.fillRect(-w,-h,2*w,2*h);ctx.globalCompositeOperation='source-over'}
      ctx.restore();''')
    start=s.index('    return p => {',s.index('function mouthPainter('))
    end=s.index('  function browPainter',start)
    body=s[start:end].strip().replace('return p => {','const legacy=p => {',1)
    assert body.endswith('};\n  }')
    dense=(HERE/'mouth.js').read_text().rstrip()
    tail=dense.rindex('return p=>{')
    dense=dense[:tail]+(HERE/'live2d_mouth.js').read_text()+'''
    const dense='''+dense[tail+len('return '):]+'''
    const painter=p=>{
      const q=p.geo?.l2d;
      painter.canvas=q&&!p.speech?hc:null;
      if(!painter.canvas){painter.tongue=null;return dense(p)}
      const r=live2d(q);painter.tongue=out.tongue;return r;
    };
    return painter;'''
    s=s[:start]+'    '+body[:-3]+dense+'\n  }\n\n'+s[end:]
    # 高清嘴部画布比原贴图大 4 倍，缩小显示时要用 mipmap，否则细线会闪。
    replace('gl.texImage2D(target,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,ctx.canvas);','''gl.texImage2D(target,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,paint.canvas||ctx.canvas);
        gl.texParameteri(target,gl.TEXTURE_MIN_FILTER,paint.canvas?gl.LINEAR_MIPMAP_LINEAR:gl.LINEAR);
        if(paint.canvas)gl.generateMipmap(target);
        if(name==='微笑'){
          const T=paint.tongue;textures.set('舌位',T?T.sy:null);
          if(T){
            if(!textures.has('舌'))textures.set('舌',gl.createTexture());
            gl.bindTexture(target,textures.get('舌'));for(const k of [gl.TEXTURE_WRAP_S,gl.TEXTURE_WRAP_T])gl.texParameteri(target,k,gl.CLAMP_TO_EDGE);
            gl.texImage2D(target,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,T.canvas);gl.texParameteri(target,gl.TEXTURE_MAG_FILTER,gl.LINEAR);gl.texParameteri(target,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR);gl.generateMipmap(target);
          }
        }''')
    p.write_text(s)
    return p
if __name__=='__main__':build_detail()
