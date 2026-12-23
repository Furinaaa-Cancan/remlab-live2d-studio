"""构建试验表情模块。原文件不写入，A 路不提供额外驱动值。"""
from render_face import REPO,RUNTIME
def build():
    src=(REPO/'02_Source/expressions.js').read_text()
    def replace(a,b):
        nonlocal src
        if src.count(a)!=1:raise ValueError('原模块已变化 '+a)
        src=src.replace(a,b)
    replace('if(lids)p.lids=lids;', '''if(L&&live.xr){
      // eyelid compression and cheek raise are independent of a full blink
      p.xr={tight:[live.tightL,live.tightR],raise:[live.liftL,live.liftR],
            browIn:[live.innerL,live.innerR],knit:[live.knitL,live.knitR],
            down:[live.downL,live.downR],press:live.press,wide:live.stretch};
    }
    if(lids)p.lids=lids;''')
    replace('const raise=arc*(5.7*p.wide+1.6*p.jelly)*(1-c);','''const tight=p.xr?.tight[side]||0, cheek=p.xr?.raise[side]||0;
        const raise=arc*(5.7*p.wide+1.6*p.jelly-5.3*tight)*(1-c);''')
    replace('const rim=c*Math.min(10,Math.max(0,low-shut-3))+joy*.94;', '''const rim=c*Math.min(10,Math.max(0,low-shut-3))+joy*.94+
          arc*(5.2*tight+8.2*cheek)*(1-c)*(1-c);''')
    replace('const up=5.8*p.wow+', '''const inner=p.xr?.browIn[i]||0,knit=p.xr?.knit[i]||0;
      const up=3.25*inner-4.2*knit+5.8*p.wow+''')
    replace('side*(.115*p.worry+.04*p.laugh', 'side*(.127*inner-.167*knit+.115*p.worry+.04*p.laugh')
    replace('side*(p.worry*2.5+(p.sulk||0)*2)', 'side*(p.worry*2.5+(p.sulk||0)*2+knit*2.5)')
    replace('const sx=mix(.74+.26*smile,','''const press=(p.xr?.press||0)*(1-weight)*(1-k);
      const sx=mix(.74+.26*smile+.095*(p.xr?.wide||0)*(1-weight)-.07*press,''')
    replace('const scaleY=.48+.52*smile;', 'const scaleY=(.48+.52*smile)*(1-.2*press);')
    replace('return relax*(seam[mid].mid-seam[edge].mid)*u*u;', '''const drop=p.xr?.down[x<mid?0:1]||0;
          return (relax*(seam[mid].mid-seam[edge].mid)+drop*4.5/scaleY*(1-weight))*u*u;''')
    replace('if(relax){','''const warpLip=relax||p.xr?.down.some(v=>v>0);
        if(warpLip){''')
    replace('ctx.drawImage(relax?art.canvas:closed,','ctx.drawImage(warpLip?art.canvas:closed,')
    replace('const center=mix(25+bend+1.45*e+(mid-31)*sy,26,oval);','''const fall=(p.xr?.down[x<39?0:1]||0)*(1-weight);
          const center=mix(25+bend+1.45*e+(mid-31)*sy+4.4*fall*u*u,26,oval);''')
    replace('if(p.touch)for(let side=0;side<2;side++){','''if(p.xr)for(let side=0;side<2;side++){
        const half=w/2,x=side*half,glow=p.xr.raise[side];
        if(!glow)continue;
        ctx.globalAlpha=.65*glow;
        ctx.drawImage(img,x,0,half,h,x,-lift-3.4*glow,half,h);
      }
      if(p.touch)for(let side=0;side<2;side++){''')
    (RUNTIME/'expressions.js').write_text(src)
if __name__=='__main__':
    build()
