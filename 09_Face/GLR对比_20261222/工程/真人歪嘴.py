"""学出来的左右差在两段真人片段上：和苹果的嘴角差比，看平时乱报多少（说话时嘴基本对称）"""
from 学左右差 import *
from scipy.stats import spearmanr
def main(w,label):
    for k,v in(('r1','t1'),('r2','t2')):
        X,K,keep,lift=feat(json.load(open(F/f'{k}.json')));p=X@w;V_=json.load(open(T/f'vis_{v}.json'));R=json.load(open(T/f'tongue/{k}.json'));n=min(len(p),len(V_));t=np.full(n,np.nan)
        for i in range(n):
            if V_[i] and R[i]:
                m=np.array(R[i]['pts']).reshape(-1,3)[:,:2]*[R[i]['w'],R[i]['h']];e=m[263]-m[33];l=np.linalg.norm(e);e/=l;y=np.array([-e[1],e[0]]);q=np.array(V_[i]['outer']);x=q@e;t[i]=(q[x.argmax()]-q[x.argmin()])@y/l*89.4
        u=np.isfinite(t)&keep[:n];u[:20]=0;t=t-np.nanmedian(t[u]);print(label,k,'和苹果的相关',round(spearmanr(p[:n][u],t[u])[0],2),'估计值 平均 %.2f 95%% %.2f 99%% %.2f'%(abs(p[:n][u]).mean(),*np.percentile(abs(p[:n][u]),[95,99])),'苹果 平均 %.2f'%abs(t[u]).mean(),'逐帧跳 %.3f'%np.nanmean(abs(np.diff(p[:n]))))
if __name__=='__main__':
    names=[k for k in('p0 p1 p2 d0 d1 d2 t0 t1 t2 g0 g1 g2 c0 c1 s0 s1 s2 u0 u1 u2 v0 v1 v2 w0 w1 w2').split() if (F/f'{k}.json').exists()];S=[load(k) for k in names];K=S[0][3];c=np.zeros(len(K));c[K.index('y48')]=1;main(c,'只看嘴角')
    for lam in(.003,.03,.3):main(fit(S,lam),f'学的 {lam}')
