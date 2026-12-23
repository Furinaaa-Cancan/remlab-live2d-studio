"""用角色真正吃的毫米数打分：把动作放回三维头，量眉、眼、唇走了几毫米，对标准答案。python3 -B 毫米.py p0 p1 .. """
import sys,json;from pathlib import Path
import 求动作 as S,numpy as np
sys.path.insert(0,'工程/舌头识别');import scene
H=S.H.parent;W=Path('工程/舌头识别');GP=S.GP;_,_,_,A32=scene.library();L32=np.einsum('ae,ejk->ajk',A32,GP.LB);L26=L32[:26]
Y=lambda P,i:P[:,i,1].mean(1);X=lambda P,i:P[:,i,0].mean(1)
def read(P):                                             # P：每帧 70 个点的位移，y 向下
    e=lambda s:Y(P,GP.EYE[s]['low'])-Y(P,GP.EYE[s]['up']);still={'L':Y(P,[42,45]),'R':Y(P,[36,39])}
    return {'眉头高 左':-(Y(P,[22,23])),'眉头高 右':-(Y(P,[21,20])),'眉尾高 左':-(Y(P,[25,26])),'眉尾高 右':-(Y(P,[17,18])),'眼睛开合 左':e('L'),'眼睛开合 右':e('R'),'嘴角高 左':-Y(P,[54]),'嘴角高 右':-Y(P,[48]),'嘴宽':X(P,[54])-X(P,[48]),'开口':Y(P,[65,66,67])-Y(P,[61,62,63]),'嘴前后':P[:,48:60,2].mean(1),'嘴左右':X(P,list(range(48,60)))}
PAIR={'眉头':('眉头高 左','眉头高 右'),'眉尾':('眉尾高 左','眉尾高 右'),'眼睛':('眼睛开合 左','眼睛开合 右'),'嘴角':('嘴角高 左','嘴角高 右')}
def load(k,var=''):
    t=np.load(W/f'truth_{k}.npz')['rendered'].astype(float);d=json.load(open(H/f'数据/{var}{k}_现在.json'));a=np.array([r['a'] for r in d['rows']]);g=np.load(H/f'数据/{k}_动作.npz')['act'];n=min(len(t),len(a),len(g));z=lambda x:x[:n]-np.median(x[5:45],0)
    return [read(np.einsum('na,ajk->njk',z(t),L32)),read(np.einsum('na,ajk->njk',a[:n],L26)),read(np.einsum('na,ajk->njk',z(g),L26))],json.load(open(W/f'labels_{k}.json')),n
def shift(x,l):return np.r_[x[l:],np.full(l,x[-1])] if l else x
def score(ks,show=True):
    D=[load(k)[0] for k in ks];sk=50;ser=lambda y,f:[f(d[y])[sk:] for d in D];out={}
    def cmp(name,f):
        T=ser(0,f);row=[]
        for y in(1,2):
            best=max(((np.corrcoef(np.concatenate(T),np.concatenate([shift(v,l) for v in ser(y,f)]))[0,1],l) for l in range(5)));G=np.concatenate([shift(v,best[1]) for v in ser(y,f)]);t=np.concatenate(T);row+=[best[0],np.abs(G-t).mean(),(G@t)/(t@t),best[1]]
        out[name]=row
        if show:print(name.ljust(8,'　'),'  '.join(f'{row[i]:5.2f} {row[i+1]:5.2f} {row[i+2]:5.2f} 迟{row[i+3]}' for i in(0,4)))
    if show:print('读数            现在：相关 误差毫米 跟随    GLR：相关 误差毫米 跟随')
    for k in D[0][0]:cmp(k,lambda d,k=k:d[k])
    for k,(l,r) in PAIR.items():cmp('左右差·'+k,lambda d,l=l,r=r:d[l]-d[r])
    if show:R=np.array([v for v in out.values()]);print('平均　　　　　　',*R.mean(0).round(2))
    return out
if __name__=='__main__':score(sys.argv[1:])
