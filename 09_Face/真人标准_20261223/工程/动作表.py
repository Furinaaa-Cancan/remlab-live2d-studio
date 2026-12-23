"""她的 26 个动作各做满时，三维头上那 22 个读数走几毫米（和 打分.py 的 NEW 同名同向）。"""
import sys;from pathlib import Path
V=Path(__file__).resolve().parents[2];sys.path[:0]=[str(V/'工程')]
import numpy as np
def table():
    import gnm_pose as GP,puff,live_model
    lib=GP.library()[1]
    for k in('大张口','收圆','噘嘴'):lib[k][:200]=0
    lib.update(live_model.more());lib.update(live_model.fine());names=list(lib);A=np.stack(list(lib.values()));return names,live_model.measure(A)
def fit(R,M,x0=None,sig=None,tau=.8,lo=0.,hi=1.25,signed=(22,25,29)):
    """毫米数 → 动作：在量得准的地方听读数，读数说不清的地方留着原来的判断。带上下限的最小二乘"""
    from scipy.optimize import lsq_linear
    sig=np.ones(len(M)) if sig is None else sig;n=M.shape[1];x0=np.zeros((len(R),n)) if x0 is None else x0;T=np.broadcast_to(tau,(n,));L=np.full(n,lo);L[list(signed)]=-1.2;A=np.r_[M/sig[:,None],np.diag(1/T)];return np.array([lsq_linear(A,np.r_[r/sig,a/T],bounds=(L-1e-6,np.full(n,hi))).x for r,a in zip(R,x0)])
if __name__=='__main__':
    import 打分 as D;names,G=table();M=np.array([G[n] for n in D.NEW]);print(len(names),M.shape)
    X=[d for d in D.data() if d['z'] and d['a']];Y=np.array([d['y'] for d in X]);q=np.array([d['q'] for d in X]);x=np.array([d['x'] for d in X]);O=np.array([M@np.array(d['a']) for d in X]);k=[a+b for a,b in zip(q,x)];_,i,c=np.unique(k,return_inverse=True,return_counts=True);w=1/c[i];e,z,r=D.score(O,Y,q,x,w);print('现在的算法直接输出：平均误差',e.mean().round(2),'毫米　没读到',(e/z).mean().round(3),'相关',r.mean().round(3))
    for j,n in enumerate(D.NEW):print(n.ljust(5,'　'),'动',z[j].round(1),'误差',e[j].round(2),'相关',r[j].round(2),'倍数',round(float((O[:,j]*Y[:,j]*w).sum()/((Y[:,j]**2*w).sum())),2))
    B=fit(Y,M,tau=1.5);O=B@M.T;e,z,r=D.score(O,Y,q,x,w);print('标准答案直接换成动作（上限）：平均误差',e.mean().round(2),'没读到',(e/z).mean().round(3));print(' '.join(f'{n}{v:.2f}' for n,v in zip(D.NEW,e/z)))
