"""两边鼓气、舌头左右的前后对照图：同一张真人照片的读数，喂给改前的网页和现在的网页。图里只有她，没有真人照片；权重都没见过这个人。
python3 -B 两项对照图.py 输出.jpg [第几个人]"""
import sys,json,io,base64;from pathlib import Path;import numpy as np;sys.path.insert(0,str(Path(__file__).parent));import 打分 as D,truth3d;TR=truth3d.table()
from PIL import Image,ImageDraw,ImageFont;from playwright.sync_api import sync_playwright;from concurrent.futures import ThreadPoolExecutor
V=Path(__file__).resolve().parents[2];S=D.S;Q=S.replace('/mf/','/sota/');NO=set(json.load(open(Path(__file__).with_name('舌头没伸.json')))['没伸']);LIST=[('E057','两边鼓气'),('E057@','偏着头，两边鼓'),('E061','连嘴唇一起鼓'),('E058','只鼓右边'),('E059','只鼓左边'),('E049','吐舌头'),('E054','舌头往右'),('E055','舌头往左'),('E001','平常')]
RUN="""({z,k,ez,ek,nets,emo,old})=>{const L=live.L;L.puff=makePuffRead(nets.puff);L.whole=makeFaceRead(nets.face);L.real=makeRealRead(nets.real);if(!old)L.tongue=makeTongueRead(nets.tongue);
 const bin=m=>m&&{...m,rgba:Uint8Array.from(atob(m.b),c=>c.charCodeAt(0))};z.mouth=bin(z.mouth);k.mouth=bin(k.mouth);
 live.bench();const mix=(a,b,u)=>a.map((v,i)=>v+(b[i]-v)*u);let t=100,n=0;const go=u=>{t+=1/30;const bs={};for(const m in z.bs)bs[m]=z.bs[m]+(k.bs[m]-z.bs[m])*u;const e=u>.5?ek:ez,more=n++%3===0?{emo:u>.5?emo[1]:emo[0],emb:Float32Array.from(e.slice(0,1280)),glr:Float32Array.from(e.slice(1280,old?1760:undefined)),embAt:t}:{};live.step({pts:mix(z.pts,k.pts,u),mat:mix(z.mat,k.mat,u),px:z.px&&k.px?mix(z.px,k.px,u):null,bs,w:z.w,h:z.h,mouth:u>.5?k.mouth:z.mouth},t,more)};
 for(let i=0;i<150;i++)go(0);for(let i=1;i<=6;i++)go(i/6);for(let i=0;i<40;i++)go(1);const T=L.info.tongue,P=L.info.puff;
 const c=[...document.querySelectorAll('canvas')].find(c=>c.width===960&&c.height===960);return [c.toDataURL('image/png'),{p:+T.p.toFixed(2),out:+T.out.toFixed(2),side:+T.side.toFixed(2),R:+P.R.toFixed(2),L:+P.L.toFixed(2)}]}"""
EH=json.load(open(Q+'emo_head.json'));EW,EB=np.array(EH['w']),np.array(EH['b'])
def emo(f):y=EW@f[:1280]+EB;p=np.exp(y[:8]-y[:8].max());return dict(p=(p/p.sum()).tolist(),va=y[8:].tolist())
import glob;w=sorted(Path(f).stem[3:] for f in glob.glob(Q+'js_[0-9]*.json'))[int(sys.argv[2]) if len(sys.argv)>2 else 0];R=json.load(open(S+f'pts_{w}.json'));K=json.load(open(Q+f'js_{w}.json'));F=np.fromfile(Q+f'js_{w}.bin',np.float32).reshape(len(K),-1)
ok=lambda n,e:f'_{e}_400016_' in n and R.get(n) and R[n].get('mouth') and n not in NO;z=next(n for n in K if ok(n,'E001'));z2=next(n for n in K if '_E001_400023_' in n and R.get(n) and R[n].get('mouth'));puff=lambda n:min(TR[w][n.split('_')[3]][a] for a in('腮鼓 右','腮鼓 左')) if n.split('_')[1] in('E057','E061') else max(TR[w][n.split('_')[3]][a] for a in('腮鼓 右','腮鼓 左'));best=lambda e:(lambda c:max(c,key=puff) if e in('E057','E058','E059','E061') else c[len(c)//2])([n for n in K if ok(n,e) and n.split('_')[3] in TR[w]]);PICK=[(z2 if '@' in e else z,l,best(e[:4])) for e,l in LIST];sl=lambda n:{a:R[n][a] for a in('pts','mat','px','bs','w','h','mouth') if a in R[n]};fe=lambda n:F[K.index(n)]
nets=dict(puff=json.load(open(S+f'net_puff_{w}.json')),face=json.load(open(S+f'net_face_{w}.json')),real=json.load(open(Q+f'net_real_{w}.json')),tongue=json.load(open(Q+f'net_tongue_{w}.json')))
def shots(a):
    page,old=a;O=[]
    with sync_playwright() as p:
        b=p.chromium.launch(channel='chromium',args=['--use-angle=metal']);q=b.new_page(viewport=dict(width=1440,height=900));q.goto('file://'+str(page),wait_until='load');q.wait_for_function('!!(window.live&&window.exportFace)',timeout=60000)
        for z,l,k in PICK:u,i=q.evaluate(RUN,dict(z=sl(z),k=sl(k),ez=fe(z).tolist(),ek=fe(k).tolist(),nets=nets,old=old,emo=[emo(fe(z)),emo(fe(k))]));print('改前' if old else '现在',l,i,flush=True);O.append(Image.open(io.BytesIO(base64.b64decode(u.split(',')[1]))).convert('RGBA'))
        b.close()
    return O
with ThreadPoolExecutor(2) as X:A=list(X.map(shots,[(V/'改前备份_20261223_两边鼓气舌头/桑多涅_v03_实时识别.html',True),(V/'桑多涅_v03_实时识别.html',False)]))
n=len(PICK);c0=290;ft=lambda s:ImageFont.truetype('/System/Library/Fonts/Hiragino Sans GB.ttc',s);I=Image.new('RGB',(110+n*c0,60+2*c0+20),'#f7f3ee');d=ImageDraw.Draw(I);box=(170,215,790,835)
for j,(e,l,k) in enumerate(PICK):d.text((110+j*c0+c0/2,30),l,font=ft(24),fill='#3b2c30',anchor='mm')
for i,(row,lab) in enumerate(zip(A,('原来','现在'))):
    d.text((55,60+i*c0+c0/2),lab,font=ft(26),fill='#8c1f34' if i else '#3b2c30',anchor='mm')
    for j,im in enumerate(row):c=im.crop(box).resize((c0-8,c0-8),Image.LANCZOS);bg=Image.new('RGB',c.size,'white');bg.paste(c,(0,0),c);I.paste(bg,(110+j*c0+4,60+i*c0+4))
I.save(sys.argv[1],quality=93)
