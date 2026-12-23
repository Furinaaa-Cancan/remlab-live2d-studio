"""同一批真人照片、同一份三维标准答案，各家读数差多少毫米。python3 -B 打分.py
两种比法：直接用（各家自己给的毫米数）；校准后（同样用别人的脸学一次线性换算，考没见过的人）——后一种比的是「读到了多少东西」"""
import sys,json,glob,os;from pathlib import Path
V=Path(__file__).resolve().parents[2];S='_tmp/mf/';sys.path[:0]=[str(V/'工程'),str(V/'GLR对比_20261222/工程'),str(Path(__file__).resolve().parent/'真人数据'),S]
import numpy as np
NEW=['眉头 右','眉头 左','眉尾 右','眉尾 左','睁眼 右','睁眼 左','嘴角高 右','嘴角高 左','嘴宽','张嘴','唇前后','嘴歪','腮鼓 右','腮鼓 左','下睑 右','下睑 左','上唇','下唇','鼻翼 右','鼻翼 左','下巴歪','下巴落']
def data():
    import truth3d as T;t=T.table();X=[]
    for q in sorted(t):
        P=json.load(open(S+f'pts_{q}.json'));A=json.load(open(S+f'act_{q}.json')) if os.path.exists(S+f'act_{q}.json') else {};rv=S+f'riv_{q}.npz';r=dict(np.load(rv)) if os.path.exists(rv) else {};ri={str(k):i for i,k in enumerate(r.get('k',[]))};ev=S+f'emb_{q}.npz';e=dict(np.load(ev)) if os.path.exists(ev) else {};ei={str(k):i for i,k in enumerate(e.get('k',[]))}
        rows=[(k,*k.split('_')) for k in P if P[k] and k.split('_')[3] in t[q]]
        for c in('400016','400023'):
            K=[r_ for r_ in rows if r_[3]==c];rest=[k[0] for k in K if k[2]=='E001']
            if not rest:continue
            for k,_,x,_,i in K:
                u=t[q][i];u={**u,'嘴宽':u['嘴角外 右']+u['嘴角外 左']};X.append(dict(k=k,q=q,x=x,c=c,rest=rest,y=np.array([u[n] for n in NEW]),p=P[k],a=A.get(k),r={a:r[a][ri[k]] for a in('sp','lp','e','i','ss','ls')} if k in ri else None,e=e['e'][ei[k]][0] if k in ei else None))
    by={d['k']:d for d in X}
    for d in X:d['z']=[by[k] for k in d['rest'] if k in by]
    return X
BS=None
def flat(p,ref):                                       # 二维点：和本人放松时对齐（平移、转、大小），只留下脸自己动的
    a,b=p-p.mean(0),ref-ref.mean(0);H=a.T@b;U,s,Vt=np.linalg.svd(H);R=Vt.T@np.diag([1,np.sign(np.linalg.det(Vt.T@U.T))])@U.T;k=np.trace(R@H)/(a**2).sum();return a@R.T*k-b
def feats(X):
    global BS;BS=BS or [n for n in X[0]['p']['bs'] if n!='_neutral'];F={}
    def add(n,f):F[n]=np.array([f(d) for d in X],np.float32)
    P=lambda d:np.array(d['p']['pts']).reshape(-1,3)[:468,:2]*[d['p']['w'],d['p']['h']]
    def pts(get,far):
        def f(d):
            z=np.mean([get(o) for o in d['z']],0);m=far(z);return (flat(get(d),z)/m*90).ravel()
        return f
    add('MediaPipe 52 读数',lambda d:np.array([d['p']['bs'][n] for n in BS])-np.mean([[o['p']['bs'][n] for n in BS] for o in d['z']],0))
    add('MediaPipe 点',pts(P,lambda z:np.linalg.norm(z[33]-z[263])))
    if all(d['a'] for d in X):add('现在的算法',lambda d:np.array(d['a']))
    if all(d['r'] for d in X):
        w=lambda z:np.ptp(z[:663,0])/1.6;add('GLR 小',pts(lambda d:d['r']['sp'],w));add('GLR 大',pts(lambda d:d['r']['lp'],w));add('GMR',lambda d:d['r']['e']-np.mean([o['r']['e'] for o in d['z']],0))
    if all(d['e'] is not None for d in X):add('情绪模型特征',lambda d:d['e']-np.mean([o['e'] for o in d['z']],0))
    return F
def lopo(F,Y,q,x,lam):
    """留一个人出来考。样本权重：同一个人的同一种表情合起来算一份"""
    k=[a+b for a,b in zip(q,x)];_,i,n=np.unique(k,return_inverse=True,return_counts=True);w=1/n[i];O=np.zeros_like(Y)
    for p in np.unique(q):
        t=q!=p;s=F[t].std(0)+1e-3*F[t].std()+1e-9;A=F[t]/s*np.sqrt(w[t])[:,None];B=Y[t]*np.sqrt(w[t])[:,None]
        if A.shape[1]<len(A):W=np.linalg.solve(A.T@A+lam*np.trace(A.T@A)/A.shape[1]*np.eye(A.shape[1]),A.T@B)
        else:K=A@A.T;W=A.T@np.linalg.solve(K+lam*np.trace(K)/len(K)*np.eye(len(K)),B)
        O[~t]=F[~t]/s@W
    return O,w
def score(O,Y,q,x,w):
    m=~np.isin(x,['E001']);W=w[m][:,None]/w[m].sum();e=(np.abs(O-Y)[m]*W).sum(0);z=(np.abs(Y)[m]*W).sum(0);a,b=O[m]-(O[m]*W).sum(0),Y[m]-(Y[m]*W).sum(0);r=(a*b*W).sum(0)/np.sqrt((a*a*W).sum(0)*(b*b*W).sum(0)+1e-12);return e,z,r
if __name__=='__main__':
    X=[d for d in data() if d['z']];X=[d for d in X if d['a'] is not None];ok=[d for d in X if d['r'] is not None and all(o['r'] is not None for o in d['z'])];X=ok if len(ok)>200 else X
    Y=np.array([d['y'] for d in X]);q=np.array([d['q'] for d in X]);x=np.array([d['x'] for d in X]);print(len(X),'张',len(set(q)),'人',len(set(x)),'种');F=feats(X);R={}
    for n,f in F.items():
        b=min(((score(*(lambda O,w:(O,Y,q,x,w))(*lopo(f,Y,q,x,l))),l) for l in(.003,.01,.03,.1,.3,1,3)),key=lambda s:(s[0][0]/s[0][1]).mean());R[n]=b[0];print(n.ljust(14,'　'),'平均误差',b[0][0].mean().round(2),'毫米　剩下几成没读到',(b[0][0]/b[0][1]).mean().round(3),'　相关',b[0][2].mean().round(3),'　λ',b[1])
    print('\n每项误差（毫米）　本来动了多少 ｜',' ｜ '.join(R));z=next(iter(R.values()))[1]
    for j,n in enumerate(NEW):print(n.ljust(5,'　'),f'{z[j]:5.2f} ｜',' ｜ '.join(f'{r[0][j]:5.2f} {r[2][j]:5.2f}' for r in R.values()))
