"""从整个下半张脸的左右差里，判断两边嘴角到底差多少毫米。全是左右反对称的量，所以没有偏向，对称的脸必然接近 0。
训练只用三维脸；每张脸轮流当考生。python3 -B 学左右差.py [写]"""
import sys,json;from pathlib import Path
H=Path(__file__).resolve().parent;V=H.parents[1];sys.path[:0]=[str(V/'工程'),'工程/舌头识别'];import shared
import numpy as np,gnm_pose as GP
T=Path('_tmp');F=T/'feat'
PAIRS=[(48,54),(49,53),(50,52),(59,55),(58,56),(60,64),(61,63),(67,65),(4,12),(5,11),(6,10),(7,9),(31,35),(32,34),(36,45),(39,42)];MID=[51,57,62,66,8,30,33];BS=['mouthSmile','mouthFrown','mouthDimple','mouthStretch','mouthPress','mouthUpperUp','mouthLowerDown','cheekSquint','noseSneer','mouthRoll']
def feat(j):
    N=j['names'];n=len(j['rows']);keep=np.array([r is not None for r in j['rows']]);first=next(r for r in j['rows'] if r);R=[r or first for r in j['rows']];D=np.array([r['D'] for r in R]).reshape(n,68,3);h=np.array([r['h'] for r in R]);b=np.array([r['b'] for r in R]);X=[];K=[]
    for a,c in PAIRS:
        X+=[D[:,c,1]-D[:,a,1],D[:,c,0]+D[:,a,0]];K+=[f'y{a}',f'x{a}']
    for m in MID:X.append(D[:,m,0]);K.append(f'x{m}')
    g=lambda k:b[:,N.index(k)] if k in N else np.zeros(n)
    for k in BS:
        if k+'Left' in N:X.append((g(k+'Left')-g(k+'Right'))*5);K.append('b'+k)
    X.append((g('mouthLeft')-g('mouthRight'))*5);K.append('bmouth')
    lift=-(D[:,54,1]+D[:,48,1])/2;wide=(D[:,54,0]-D[:,48,0])/2;op=D[:,66,1]-D[:,62,1]
    for i,nm in((0,'yaw'),(2,'roll')):
        u=h[:,i]/10;X+=[u,u*lift,u*wide,u*op/3,u*h[:,1]/10];K+=[nm,nm+'·扬',nm+'·宽',nm+'·开',nm+'·俯']
    return np.array(X).T,K,keep,lift
def truth(k):
    if k=='emo':P=np.einsum('ne,ek->nk',np.load(V/'_运行/情绪表演/expression.npz')['pca'].astype(float),GP.LB[:,54]-GP.LB[:,48])[:,1];return P-np.median(P[:12])
    import scene;A=truth.A=getattr(truth,'A',None) if getattr(truth,'A',None) is not None else scene.library()[3];z=np.load(T/f'weak/truth_{k}.npz')['rendered'].astype(float);z=z-np.median(z[5:45],0);return np.einsum('na,ak->nk',z,np.einsum('ae,ek->ak',A,GP.LB[:,54]-GP.LB[:,48]))[:,1]
def load(k):
    X,K,keep,lift=feat(json.load(open(F/f'{k}.json')));t=truth(k);n=min(len(t),len(X));keep=keep[:n];keep[:50]=k=='emo';return X[:n],t[:n],keep,K,lift[:n]
def fit(sets,lam,drop=()):
    A=np.concatenate([X[k] for X,t,k,*_ in sets]);y=np.concatenate([t[k] for X,t,k,*_ in sets]);w=np.concatenate([np.full(k.sum(),1/k.sum()**.5) for X,t,k,*_ in sets]);w=w/w.mean();s=np.sqrt((A*A).mean(0))+1e-6;Z=A/s*w[:,None];Z[:,list(drop)]=0;return np.linalg.solve(Z.T@Z+lam*len(y)*np.eye(Z.shape[1]),Z.T@(y*w))/s
def report(name,p,t,extra=''):
    z=abs(t)<.4;b=abs(t)>1.5;print(name.ljust(6,'　'),f'相关 {np.corrcoef(p,t)[0,1]:.2f} 跟随 {(p@t)/(t@t):.2f} 误差 {abs(p-t).mean():.2f}｜本该对称时 平均 {abs(p[z]).mean():.2f} 99%分位 {np.percentile(abs(p[z]),99):.2f}'+(f'｜明显歪时方向对 {(np.sign(p[b])==np.sign(t[b])).mean():.0%} 幅度过半 {((p[b]/t[b])>.5).mean():.0%}' if b.sum()>20 else ''),extra)
if __name__=='__main__':
    names=[k for k in('p0 p1 p2 d0 d1 d2 t0 t1 t2 g0 g1 g2 c0 c1 s0 s1 s2 u0 u1 u2 emo').split() if (F/f'{k}.json').exists()];S={k:load(k) for k in names};K=S[names[0]][3];corner=K.index('y48')
    grp={'普通':'p','单边':'d','转头':'t','吐舌':'g','鼓腮':'c','对称':'su','灰模表演':'emo'};of=lambda k:next(g for g,v in grp.items() if (k==v if g=='灰模表演' else k!='emo' and k[0] in v))
    def test(pred,label):
        print('\n',label)
        for g in grp:
            q=[k for k in names if of(k)==g]
            if q:report(g,np.concatenate([pred(k)[S[k][2]] for k in q]),np.concatenate([S[k][1][S[k][2]] for k in q]))
    test(lambda k:S[k][0][:,corner],'只看两个嘴角点（刚才那版的依据）')
    for lam in(.003,.03,.3):
        W={k:fit([S[j] for j in names if j!=k and j!='emo'],lam) for k in names};test(lambda k:S[k][0]@W[k],f'学出来的，约束 {lam}（每张脸都没见过）')
