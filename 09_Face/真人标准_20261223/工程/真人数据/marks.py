"""照片过一遍网页里的识别引擎，存 478 点、读数、摊平的嘴。每张连着认 5 次，取最后一次。python3 -B marks.py 人编号,… 输出名"""
import sys;V='./';import os;os.chdir(V);sys.path.insert(0,'工程')
import shared,sample,re,json,base64,glob,cv2,numpy as np
from pathlib import Path
S='_tmp/mf/';who=sys.argv[1].split(',');SC=''.join(re.findall(r'<script id="mp-(?:bundle|loader|wasm|face)"[^>]*>.*?</script>',sample.PLAYER.read_text(),re.S))
def tone(im,seed=0):                                 # 原片很暗、偏绿：校白、提亮到普通摄像头的样子
    x=(im.astype(np.float32)/255)**2.2;h,w=im.shape[:2];c=x[int(.3*h):int(.7*h),int(.3*w):int(.7*w)].reshape(-1,3);c=c[c.mean(1)>np.percentile(c.mean(1),50)].mean(0);want=np.array([.17,.24,.42]);return (np.clip(x*(want/c),0,1)**(1/2.2)*255).astype(np.uint8)
with sample.sync_playwright() as pw:
    b=pw.chromium.launch(args=['--use-angle=metal','--disable-gpu-shader-disk-cache'])
    for q in who:
        F=sorted(f for f in glob.glob(S+f'img/{q}_*.png') if '/._' not in f);F.sort(key=lambda f:(f.split('_')[-2],f.split('/')[-1]));old=S+f'pts_{q}.json';out=json.loads(Path(old).read_text()) if os.path.exists(old) else {};F=[f for f in F if os.path.basename(f)[:-4] not in out]
        if not F:continue
        p=b.new_page(offline=True);p.set_content(SC);p.add_script_tag(content=Path('工程/live_engine.js').read_text()+'\nwindow.E=LiveEngine.create({bytes:async id=>Uint8Array.from(atob(document.getElementById(id).textContent.trim()),c=>c.charCodeAt(0)).buffer});');p.evaluate('()=>E.load()');t=3000
        for f in F:
            im=cv2.imread(f)
            if im is None:continue
            im=cv2.resize(tone(im),None,fx=.72,fy=.72,interpolation=cv2.INTER_AREA);h,w=im.shape[:2];W=int(h*4/3);pad=(W-w)//2;im=cv2.copyMakeBorder(im,0,0,pad,W-w-pad,cv2.BORDER_CONSTANT,value=(70,66,60))
            s=base64.b64encode(cv2.imencode('.jpg',im,[1,93])[1]).decode()
            r=p.evaluate("""async([s,t])=>{const bmp=await createImageBitmap(await(await fetch('data:image/jpeg;base64,'+s)).blob());let r;for(let i=0;i<5;i++)r=await E.detect(await createImageBitmap(bmp),t+33*i);if(!r)return null;const f=a=>a&&Array.from(a,v=>+v.toFixed(5)),m=r.mouth;let c='';if(m)for(let k=0;k<m.rgba.length;k+=4)c+=String.fromCharCode(m.rgba[k],m.rgba[k+1],m.rgba[k+2]);return {pts:f(r.pts),mat:f(r.mat),px:f(r.px),w:r.w,h:r.h,bs:r.bs,mouth:m&&{w:m.w,h:m.h,mm:m.mm,P:m.P,b:btoa(c)}}}""",[s,t]);t+=400;out[os.path.basename(f)[:-4]]=r
        p.close();Path(S+f'pts_{q}.json').write_text(json.dumps(out));print(q,len(out),'无脸',sum(v is None for v in out.values()),flush=True)
    b.close()
