"""用「整张下半脸」的判断式定门槛。每张脸都用没见过它的那份。"""
import 学左右差2 as Z,定门槛 as Q
from 学左右差2 import *
from concurrent.futures import ThreadPoolExecutor
def gate(ang,cal):
    y0=np.median(ang[cal[0]:cal[1],1]);return Q.FACE(ang[:,0],ang[:,1]-y0)
def prep():
    names=[k for k in('p0 p1 p2 d0 d1 d2 t0 t1 t2 g0 g1 g2 c0 c1 s0 s1 s2 u0 u1 u2 v0 v1 v2 w0 w1 w2 emo r1 r2').split() if SRC(k).exists() and SRC(k).stat().st_size>1e5]
    with ThreadPoolExecutor(3) as x:list(x.map(cache,names))
    syn=[k for k in names if k[0]!='r'];S={k:load2(k) for k in syn};G={k:gate(np.load(F/f'{k}_mp.npz')['ang'],CAL.get(k,(5,45))) for k in names};R={k:feat2(k) for k in('r1','r2')};return syn,S,G,R
if __name__=='__main__':
    syn,S,G,R=prep();print(len(syn),'段');print('  约束 底 比例 起 ｜ 一边嘴角 认出 轻 中 重 ｜ 误报 每分钟几次 '+' '.join(['普通','单边','对称','转头','吐舌','鼓腮','灰模'])+' ｜真人 r1 r2')
    tr=[k for k in syn if k!='emo'];jobs=[]
    for lam in(.1,.3,1.):
        with ThreadPoolExecutor(3) as x:W=dict(zip(syn,x.map(lambda k:fit([S[j] for j in tr if j!=k],lam),syn)))
        full=fit([S[j] for j in tr],lam);D={k:S[k][0]@W[k] for k in syn};real={k:(None,None,R[k][3],R[k][1],R[k][0]@full,G[k]) for k in('r1','r2')}
        for a in(.35,.45,.55,.7):
            for b in(0,.2):print(f'  {lam} {a:.2f} {b:.1f} 3 ｜',Q.score(syn,S,D,G,a,b,3.,real))
