from shared import RUN
from assemble import OUT
from playwright.sync_api import sync_playwright
from contextlib import contextmanager
from PIL import Image
import sys,base64,io
from pathlib import Path

@contextmanager
def viewer(path=OUT,gpu=False):
    with sync_playwright() as pw:
        br=pw.chromium.launch(args=[*(['--use-angle=metal'] if gpu else ['--enable-unsafe-swiftshader','--use-angle=swiftshader']),'--disable-background-networking','--disable-gpu-shader-disk-cache',f'--disk-cache-dir={RUN}/cache/test'])
        p=br.new_page(offline=True,viewport={'width':1230,'height':907})
        errors=[]
        p.on('pageerror',lambda e:errors.append(str(e)[:180]))
        p.on('console',lambda m:errors.append(m.text[:140]) if m.type=='error' else None)
        try:
            p.goto(path.as_uri(),wait_until='domcontentloaded')
            try:p.wait_for_function("()=>!!window.trial||document.getElementById('load').textContent.includes('失败')",timeout=18000);assert p.evaluate('!!window.trial')
            except Exception:
                print(errors[:4],p.locator('#load').text_content(timeout=6000))
                raise
            yield p
            assert not errors,errors[:4]
        finally:br.close()


if __name__=='__main__':
    with viewer(Path(sys.argv[1]).resolve() if len(sys.argv)>1 else OUT) as p:
        p.evaluate('trial.seek(+%s)'%(sys.argv[2] if len(sys.argv)>2 else '65'))
        print('nose',p.evaluate('window.noseAt()'));p.screenshot(path=RUN/'screen.png',full_page=True)
