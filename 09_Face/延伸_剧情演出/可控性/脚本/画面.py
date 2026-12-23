"""用现成的离线网页把绑定参数画出来（只读网页，改过的副本放临时目录），顺便取出眼皮曲线。"""
import sys,json,base64,io,os
from contextlib import contextmanager
from 管线 import V,TMP
import numpy as np
from PIL import Image
PAGE=TMP/'page.html'
def make():
    s=(V/'桑多涅_v03_Live2D嘴形.html').read_text()
    i=s.index('clips=[{"frames"')+6;_,j=json.JSONDecoder().raw_decode(s[i:]);s=s[:i]+'window.__clips'+s[i+j:]
    k=s.index('<script>\n(async()=>{\nconst $=');s=s[:k]+'<script>window.__clips=[{frames:[],marks:[["x",0]]}];window.__blank=1</script>\n'+s[k:]
    def rep(a,b,n=1):
        nonlocal s
        assert s.count(a)==n,(a,s.count(a));s=s.replace(a,b)
    rep('if(geometry||!data.v02){','if(true){}else if(geometry||!data.v02){')
    rep('loadClip(clips.length>4?4:0);view(true);',"")
    rep("      ctx.putImageData(frame,0,0);\n      painter.canvas=null;","      ctx.putImageData(frame,0,0);(window.__eye??={})[side]=[Array.from(topLine),Array.from(bottomLine),columns.map(c=>[c.top,c.shut,c.squeeze,c.arc,c.edge,c.low])];\n      painter.canvas=null;")
    PAGE.write_text(s);return PAGE
@contextmanager
def viewer():
    from playwright.sync_api import sync_playwright
    if not PAGE.exists():make()
    with sync_playwright() as pw:
        br=pw.chromium.launch(executable_path=None,args=['--use-angle=metal','--disable-background-networking','--disable-gpu-shader-disk-cache',f'--disk-cache-dir={TMP}/cache'])
        p=br.new_page(offline=True,viewport={'width':1230,'height':907});err=[]
        p.on('pageerror',lambda e:err.append(str(e)[:300]));p.on('console',lambda m:err.append(m.text[:300]) if m.type=='error' else None)
        try:
            p.goto(PAGE.as_uri(),wait_until='domcontentloaded')
            p.wait_for_function("()=>!!window.trial||document.getElementById('load').textContent.includes('失败')",timeout=30000)
            assert p.evaluate('!!window.trial'),(err,p.locator('#load').text_content())
            yield p
            assert not err,err[:4]
        finally:br.close()
SHOT="""([a,b,g])=>{const F=window.__set;trial.draw(a,g,0);const u=document.getElementById('b').toDataURL('image/png').split(',')[1];return [u,window.__eye[0].slice(0,2),window.__eye[1].slice(0,2)]}"""
def load(p,frames,extra=None):
    """frames：adapt.transfer 的 frames 列表。"""
    p.evaluate("([f,zone,limit])=>{window.__clips[0]={frames:f,zone,limit,marks:[['x',0]]};trial.loadClip(0)}",[frames,extra['zone'],extra['limit']])
def shot(p,i,g=1.):
    u,e0,e1=p.evaluate(SHOT,[i,None,g]);return Image.open(io.BytesIO(base64.b64decode(u))).convert('RGBA'),np.array(e0),np.array(e1)
