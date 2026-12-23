"""老本事有没有变差：一边嘴角、鼓腮、吐舌、单眨眼、不该动时乱动。python3 -B 回归.py [权重.json]"""
import sys,json,subprocess;from pathlib import Path
H=Path(__file__).resolve().parent;G=H.parents[1]/'GLR对比_20261222/工程';sys.path.insert(0,str(G));from 学左右差2 import truth,T;import numpy as np;from concurrent.futures import ThreadPoolExecutor
N='d0 v0 w0 s0 u0 t0 p0 g0 c0 k0 y0'.split();net=sys.argv[1:2]
def go(a):return a,np.array(json.loads(subprocess.run(['node',str(H/'回归.js'),*a,*net],capture_output=True,text=True,check=True).stdout))
with ThreadPoolExecutor(3) as x:K=dict(x.map(go,[(v,n) for v in('旧','新') for n in N]))
for v in('旧','新'):
    hit={};fa={'歪':0,'鼓':0,'舌':0,'符号':0};mi=0;add=lambda k,b:hit.setdefault(k,[]).append(bool(b))
    for n in N:
        y=K[v,n];L=json.load(open(T/f'weak/labels_{n}.json'));t=truth(n);mi+=len(y)/1800;m=min(len(y),len(t));puff=np.zeros(len(y),bool);tong=puff.copy();ok=puff.copy();sy=puff.copy()
        for l in L:
            e=l['emotion'];s=slice(l['start'],l['end']+12);a=slice(l['apex'][0]+3,l['apex'][1]+8) if 'apex' in l else s
            if e.startswith('鼓'):puff[s]=1;w=np.array([0,1] if '右边' in e else [1,0] if '左边' in e else [1,1],bool);f=np.median(y[a,1:3],0);add('鼓腮',f.max()>.5 and ((f>.5)==w).all())
            sy[s]|=e[0] in '怒哭' or '撇' in e or '皱' in e
            if e.startswith('吐舌'):tong[s]=1;add('吐舌',np.median(y[a,3])>.4)
            if e[0] in '怒哭' and '·' in e:add('怒哭符号',y[a,10].max()>.4)
            if '大笑·' in e or '微笑·' in e or '咧嘴·' in e:add('笑的嘴角',np.median(y[a,11])>1.5)
            if e in('左挤眼','右挤眼'):f=np.median(y[a,4:6],0);i=0 if e[0]=='左' else 1;add('单眨眼',f[i]>.5 and f[1-i]<.5)
            if e in('左笑','右笑','左撇','右撇','坏笑','张嘴歪笑'):q=np.sign(np.median(t[slice(*l['apex'])]));u=y[l['start']:l['end']+4,0];add('一边嘴角',((np.sign(u)==q)&(abs(u)>.8)).sum()>=8)
        ev=lambda b:int((b[1:]&~b[:-1]).sum());z=y[:m,0];b=(abs(z)>.8)&((abs(t[:m])<.6)|(np.sign(z)!=np.sign(t[:m])));b[:50]=0;fa['歪']+=ev(b);b=(y[:,1:3].max(1)>.35)&~puff;b[:55]=0;fa['鼓']+=ev(b);b=(y[:,3]>.3)&~tong;b[:55]=0;fa['舌']+=ev(b);b=(y[:,10]>.4)&~sy;b[:55]=0;fa['符号']+=ev(b)
    print(v,'做对',{k:f'{sum(a)}/{len(a)}' for k,a in hit.items()},'　乱动次数',{k:fa[k] for k in('歪','鼓','舌','符号')},f'／{mi:.1f} 分钟',flush=True)
