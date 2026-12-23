"""她的前后对照图：同一张真人照片的读数，喂给改前的网页、现在的网页；第三排把真人三维脸量出来的毫米数直接交给她，当标准样子。
每种表情取误差居中的那一张（不挑最好的），权重都没见过这个人。图里只有她，没有真人照片。python3 -B 对照图.py"""
import sys,json,glob,io;from pathlib import Path;import numpy as np;sys.path.insert(0,str(Path(__file__).parent));import 打分 as D,truth3d,动作表
from PIL import Image,ImageDraw,ImageFont;from playwright.sync_api import sync_playwright
V=Path(__file__).resolve().parents[2];S=D.S;Q=S.replace('/mf/','/sota/');t=truth3d.table();names,g=动作表.table();G={k:np.array([g[n][i] for n in D.NEW]) for i,k in enumerate(names)}
PICK=sys.argv[1].split(',') if len(sys.argv)>1 else ['E008','E041','E024','E058','E019','E011','E021','E016'];OUTF=sys.argv[2] if len(sys.argv)>2 else str(V/'真人标准_20261223/前后对照.jpg');LAB=json.loads(sys.argv[3]) if len(sys.argv)>3 else {}
C={e:[] for e in PICK}
for f in sorted(glob.glob(Q+'out_新_[0-9]*.json')):
    p=f.split('_')[-1][:-5];r=json.load(open(f));K=r.pop('_')
    for k,v in r.items():
        _,e,c,fr=k.split('_')
        if e in C and c=='400016' and fr in t[p]:
            u=t[p][fr];y=np.array([{**u,'嘴宽':u['嘴角外 右']+u['嘴角外 左']}[n] for n in D.NEW]);x=sum(a*G[n] for a,n in zip(v['a'],K) if n in G);C[e].append((float(np.abs(x-y).mean()),k,y.tolist()))
JOB=[]
for e in PICK:s=sorted(C[e],key=lambda v:v[0]);JOB.append((e,*s[len(s)//2]))
RUN="""({z,k,ez,ek,truth,nets,emo})=>{const L=live.L;if(nets){L.puff=makePuffRead(nets.puff);L.whole=makeFaceRead(nets.face);if(typeof makeRealRead==='function')L.real=makeRealRead(nets.real)}
 if(truth){const T={mm:truth.mm,ok:1,full:true,slow:true,air:[0,0]};L.real.feed=()=>T;L.real.read=()=>T;L.real.puffed=()=>truth.puff}
 live.bench();const mix=(a,b,u)=>a.map((v,i)=>v+(b[i]-v)*u);let t=100,n=0;const go=u=>{t+=1/30;const bs={};for(const m in z.bs)bs[m]=z.bs[m]+(k.bs[m]-z.bs[m])*u;const e=u>.5?ek:ez,more=n++%3===0?{emo:u>.5?emo[1]:emo[0],emb:Float32Array.from(e.slice(0,1280)),glr:Float32Array.from(e.slice(1280)),embAt:t}:{};live.step({pts:mix(z.pts,k.pts,u),mat:mix(z.mat,k.mat,u),px:z.px&&k.px?mix(z.px,k.px,u):null,bs,w:z.w,h:z.h,mouth:null},t,more)};
 for(let i=0;i<150;i++)go(0);for(let i=1;i<=6;i++)go(i/6);for(let i=0;i<40;i++)go(1);
 const c=[...document.querySelectorAll('canvas')].find(c=>c.width===960&&c.height===960);return c.toDataURL('image/png')}"""
import base64
EH=json.load(open(Q+'emo_head.json'));EW,EB=np.array(EH['w']),np.array(EH['b'])
def emo(f):y=EW@f[:1280]+EB;p=np.exp(y[:8]-y[:8].max());return dict(p=(p/p.sum()).tolist(),va=y[8:].tolist())
def shots(page,mode):
    O=[]
    with sync_playwright() as p:
        b=p.chromium.launch(channel='chromium',args=['--use-angle=metal']);q=b.new_page(viewport=dict(width=1440,height=900));q.goto('file://'+str(page),wait_until='load');q.wait_for_function('!!(window.live&&window.exportFace)',timeout=60000)
        for e,err,k,y in JOB:
            w=k.split('_')[0];R=json.load(open(S+f'pts_{w}.json'));K=json.load(open(Q+f'js_{w}.json'));F=np.fromfile(Q+f'js_{w}.bin',np.float32).reshape(len(K),-1);z=next(n for n in K if '_E001_400016_' in n and R.get(n));sl=lambda n:{a:R[n][a] for a in('pts','mat','px','bs','w','h') if a in R[n]}
            nets=dict(puff=json.load(open(S+f'net_puff_{w}.json')),face=json.load(open(S+f'net_face_{w}.json')),real=json.load(open(Q+f'net_real_{w}.json')))
            tr=dict(mm=y,puff=1. if e in('E057','E058','E059','E061') else 0.) if mode=='真' else None
            u=q.evaluate(RUN,dict(z=sl(z),k=sl(k),ez=F[K.index(z)].tolist(),ek=F[K.index(k)].tolist(),truth=tr,nets=nets,emo=[emo(F[K.index(z)]),emo(F[K.index(k)])]));O.append(Image.open(io.BytesIO(base64.b64decode(u.split(',')[1]))).convert('RGBA'))
        b.close()
    return O
A=[shots(V/'改前备份_20261223_真人毫米/桑多涅_v03_实时识别.html','旧'),shots(V/'桑多涅_v03_实时识别.html','新'),shots(V/'桑多涅_v03_实时识别.html','真')]
n=len(JOB);w=300;ft=lambda s:ImageFont.truetype('/System/Library/Fonts/Hiragino Sans GB.ttc',s);I=Image.new('RGB',(150+n*w,60+3*w+20),'#f7f3ee');d=ImageDraw.Draw(I);box=(170,215,790,835)
for j,(e,err,k,y) in enumerate(JOB):d.text((150+j*w+w/2,30),LAB.get(e,e),font=ft(24),fill='#3b2c30',anchor='mm')
for i,(row,lab) in enumerate(zip(A,('原来','现在','标准样子'))):
    d.text((75,60+i*w+w/2),lab,font=ft(26),fill='#8c1f34' if i==1 else '#3b2c30',anchor='mm')
    for j,im in enumerate(row):
        c=im.crop(box).resize((w-8,w-8),Image.LANCZOS);bg=Image.new('RGB',c.size,'white');bg.paste(c,(0,0),c);I.paste(bg,(150+j*w+4,60+i*w+4))
I.save(OUTF,quality=93);print([(e,round(err,2),k) for e,err,k,y in JOB])
