"""谷歌三个模型读同一批真人照片：GLR 小、GLR 大（各 729 点）、GMR（383 个表情系数）。先要有 marks.py 出的点。python3 -B 跑对手.py [人,…]   可重复跑，只补没跑过的"""
import sys,json,glob,os,time;from pathlib import Path
V=Path(__file__).resolve().parents[2];sys.path.insert(0,str(V/'工程'));import shared,numpy as np,cv2
from ai_edge_litert.interpreter import Interpreter
S='_tmp/mf/';src=open(S+'marks.py').read();exec(src[src.index('def tone'):src.index('with sample')])
def load(k):
    im=cv2.imread(S+f'img/{k}.png');im=cv2.resize(tone(im),None,fx=.72,fy=.72,interpolation=cv2.INTER_AREA);h,w=im.shape[:2];W=int(h*4/3);pad=(W-w)//2;return cv2.cvtColor(cv2.copyMakeBorder(im,0,0,pad,W-w-pad,cv2.BORDER_CONSTANT,value=(70,66,60)),cv2.COLOR_BGR2RGB)
def crop(rgb,b,n,mode):
    x,y,r,d=b;s=n/(max(r-x,d-y)*1.2);M=np.array([[s,0,n/2-s*(x+r)/2],[0,s,n/2-s*(y+d)/2]],np.float32);return cv2.warpAffine(rgb,M,(n,n),flags=cv2.INTER_AREA if s<1 else cv2.INTER_LINEAR,borderMode=mode)[None],M
if __name__=='__main__':
    T=int(os.environ.get('T','4'));run=lambda p,k:Interpreter(model_path=str(p),num_threads=T).get_signature_runner(k)
    small=run(V/'GLR对比_20261222/权重/model.tflite','serving_default');large=run(V/'真人标准_20261223/权重/glr_large.tflite','serving_default');gmr=run(shared.ORIGINAL/'weights/gmr.tflite','inference')
    box=lambda p:[*p.min(0),*p.max(0)]
    def glr(f,rgb,b):
        x,M=crop(rgb,b,448,cv2.BORDER_CONSTANT);o=f(image=x);return (o['landmarks_pixel'][0]-M[:,2])/M[0,0],np.sqrt(o['landmarks_variances'][0,:,0])/M[0,0]
    who=sys.argv[1].split(',') if len(sys.argv)>1 else [os.path.basename(f)[4:-5] for f in sorted(glob.glob(S+'pts_[0-9]*.json'))]
    for q in who:
        R=json.load(open(S+f'pts_{q}.json'));o=S+f'riv_{q}.npz';old=dict(np.load(o)) if os.path.exists(o) else {};had=set(map(str,old.get('k',[])));K=[k for k in R if R[k] and k not in had and os.path.exists(S+f'img/{k}.png')];A={a:[] for a in('sp','ss','lp','ls','e','i','r')};t=time.time()
        if not K:continue
        for k in K:
            rgb=load(k);b=box(np.array(R[k]['pts']).reshape(-1,3)[:468,:2]*[R[k]['w'],R[k]['h']]);p,_=glr(small,rgb,b);p,s=glr(small,rgb,box(p[:663]));lp,ls=glr(large,rgb,box(p[:663]));g=gmr(color_image=crop(rgb,b,252,cv2.BORDER_REPLICATE)[0])
            for a,v in zip(A,(p,s,lp,ls,g['expression.coefficients'][0],g['identity.coefficients'][0],g['rotations.rotmats'][0])):A[a].append(np.asarray(v,np.float32))
        n={a:np.stack(v) for a,v in A.items()};n['k']=np.array(K)
        np.savez(o,**({a:np.concatenate([old[a],n[a]]) for a in n} if old else n));print(q,len(K),'张',round(time.time()-t),'秒',flush=True)
