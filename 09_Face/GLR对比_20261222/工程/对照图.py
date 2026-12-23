"""同一道题，三种识别各自还原成三维脸。题目是我们自己渲的三维脸，没有真人画面。"""
import sys;sys.path.insert(0,'工程');sys.path.insert(0,'工程/舌头识别')
import render as R,scene,sample,json,base64,numpy as np,cv2;from pathlib import Path;from PIL import Image,ImageDraw,ImageFont
H=Path('GLR对比_20261222');W=Path(scene.D);person=dict(id=0,seed=11,amp=0.,rest={});base,names,ext,A=scene.library();mesh,a,d=R.mesh_for(person,A,base);mesh['tint']=[1.,1.,1.]
Q=[('d1','左笑',1.,'只有左边嘴角笑'),('d1','张嘴歪笑',1.,'张嘴歪着笑'),('c1','鼓左边',1.,'只鼓左边腮'),('d1','左挑眉',1.,'只挑左边眉毛'),('g0','吐舌·嘴大',1.,'吐舌头')]
rows=[];imgs=[];
def pick(k,e,l):
    L=[x for x in json.load(open(W/f'labels_{k}.json')) if x['emotion']==e];return max(L,key=lambda x:x['intensity'])
for k,e,l,t in Q:
    x=pick(k,e,l);i=(sum(x['apex'])//2) if x.get('apex') else (x['start']+x['end'])//2;v=cv2.VideoCapture(str(W/f'{k}.mp4'));f=[v.read()[1] for _ in range(i+1)][-1];imgs.append(cv2.flip(f,1)[40:440,120:520]);z=np.load(H/f'数据/{k}_动作.npz')['act'];s=slice(i-4,i+5);p=lambda m:np.pad(np.median(m,0),(0,6))
    cur=np.array([r['a'] for r in json.load(open(H/f'数据/{k}_现在.json'))['rows']]);new=np.array([r['a'] for r in json.load(open(H/f'数据/正式/{k}_现在.json'))['rows']]);rows+=[p(cur[s]),p(new[s]),p((z-np.median(z[5:45],0))[s])]
X=np.array(rows);C=a+X@d;html='<canvas id=c width=800 height=800></canvas><script>'+(Path('工程/live.js').read_text()).replace("if(typeof module!=='undefined')module.exports={makeLiveFace};",'')+'\n'+R.head_js(False)+'</script>';out=[]
with sample.sync_playwright() as pw:
    b=pw.chromium.launch(args=['--use-angle=metal','--disable-gpu-shader-disk-cache']);g=b.new_page(offline=True);g.on('pageerror',lambda e:print('错',str(e)[:200]));g.set_content(html);g.evaluate("([m,q])=>{window.L=makeLiveFace(m);window.G=gnmHead(q)}",[json.loads(Path('_运行/live_model.json').read_text())['model'],mesh])
    for c,x in zip(C,X):
        s=g.evaluate("""([c,w])=>{const k=document.getElementById('c'),x=k.getContext('2d');x.fillStyle='#a9a39b';x.fillRect(0,0,800,800);x.drawImage(G(c,[0,0,0],[0,0,0,0],L.oral(w).pack),0,0,800,800);return k.toDataURL('image/png').split(',')[1]}""",[np.round(c,3).tolist(),np.round(x[:30],4).tolist()]);out.append(cv2.imdecode(np.frombuffer(base64.b64decode(s),np.uint8),1))
    b.close()
S=300;LW=190;TH=64;I=Image.new('RGB',(LW+S*len(Q)+10*len(Q),TH+4*(S+10)+6),'#f6f3ee');D=ImageDraw.Draw(I);F=lambda n:ImageFont.truetype('/System/Library/Fonts/Hiragino Sans GB.ttc',n);ZOOM=[(.27,.40,.46),(.27,.40,.46),(.06,.08,.88),(.2,.1,.6),(.22,.42,.56)]
def crop(m,j):
    x,y,w=ZOOM[j];n=m.shape[0];return Image.fromarray(cv2.resize(m[int(y*n):int((y+w)*n),int(x*n):int((x+w)*n)],(S,S),interpolation=cv2.INTER_CUBIC if w*n<S else cv2.INTER_AREA)[...,::-1])
for j,(_,_,_,t) in enumerate(Q):D.text((LW+j*(S+10)+S/2,TH/2),t,fill='#2b2b2b',font=F(26),anchor='mm')
for r,t in enumerate((('题目','给两边看的脸'),('改之前','MediaPipe'),('现在网页里的','还是 MediaPipe'),('谷歌新模型','GLR-Small'))):
    y=TH+r*(S+10);D.text((18,y+S/2-18),t[0],fill='#2b2b2b',font=F(28),anchor='lm');D.text((18,y+S/2+20),t[1],fill='#77716a',font=F(18),anchor='lm')
    for j in range(len(Q)):I.paste(crop(imgs[j] if r==0 else out[3*j+r-1],j),(LW+j*(S+10),y))
I.save(H/'对照_同一道题三种识别.jpg',quality=93);print(I.size)
