"""借用 V/工程 里现成的算法，但自己产生的中间文件都放到自己的临时目录，不碰别人的。"""
from pathlib import Path
import os,sys
HERE=Path(__file__).resolve().parent
OUT=HERE.parent                                   # 延伸_剧情演出
BASE=OUT.parent                                   # GNM自适应面部_v03
TMP=Path(os.environ.get('JUQING_TMP','_tmp/agents/剧情'))
for d in ('','tmp','chrome','片段'):(TMP/d).mkdir(parents=True,exist_ok=True)
sys.dont_write_bytecode=True
sys.path.insert(0,str(BASE/'工程'))
import shared
RUN=shared.RUN                                    # 只读：权重、真人片段；只往 RUN/剧情演示 写
os.environ.update(TMPDIR=str(TMP/'tmp'),TMP=str(TMP/'tmp'),TEMP=str(TMP/'tmp'))
NAME='剧情演示'

def page(clips,path):
    """和 工程/assemble.py 的 build 相同，只是中间的 expressions.js 写在自己的临时目录。"""
    import detail,render_face,assemble
    detail.RUN=TMP;render_face.RUNTIME=TMP
    assemble.build(clips,path);return path

from contextlib import contextmanager
@contextmanager
def viewer(path):
    """参数照抄 工程/view.py，缓存目录换成自己的。"""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        br=pw.chromium.launch(args=['--use-angle=metal','--disable-background-networking','--disable-gpu-shader-disk-cache',f'--disk-cache-dir={TMP}/chrome'])
        p=br.new_page(offline=True,viewport={'width':1230,'height':907});errors=[]
        p.on('pageerror',lambda e:errors.append(str(e)[:180]));p.on('console',lambda m:errors.append(m.text[:140]) if m.type=='error' else None)
        try:
            p.goto(Path(path).as_uri(),wait_until='domcontentloaded')
            p.wait_for_function("()=>!!window.trial||document.getElementById('load').textContent.includes('失败')",timeout=60000)
            assert p.evaluate('!!window.trial'),errors[:4]
            yield p
            assert not errors,errors[:4]
        finally:br.close()
