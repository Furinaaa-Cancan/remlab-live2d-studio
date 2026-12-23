"""学「真人毫米读数」并写成网页用的 real_net.json。
python3 -B 学读数.py 看 [整脸特征来源]        留一个人出来考，打印成绩
python3 -B 学读数.py 轮 | 写                 每个人留一份的权重 / 全体学一次的正式权重"""
import sys,json,glob,os,base64,numpy as np;from pathlib import Path
import 打分 as D,动作表 as T;S=D.S;Q=S.replace('/mf/','/sota/');NEW=D.NEW;V=D.V
MIR=json.loads((Path(__file__).parent/'左右点.json').read_text()) if (Path(__file__).parent/'左右点.json').exists() else None
SW=[NEW.index(n.replace('右','@').replace('左','右').replace('@','左')) for n in NEW];SG=np.array([-1. if n in('嘴歪','下巴歪') else 1. for n in NEW])
def load(src='emb'):
    X=[d for d in D.data() if d['z']];A={};BS=None
    for q in {d['q'] for d in X}:
        m=json.load(open(Q+f'f_{q}.json'));BS=m['bs'];b=np.fromfile(Q+f'f_{q}.bin',np.float32).reshape(len(m['k']),-1)
        for k,v in zip(m['k'],b):A[k]=v
    X=[d for d in X if d['k'] in A and d['e'] is not None and all(o['e'] is not None for o in d['z'])];f=np.array([A[d['k']] for d in X]);return X,BS,f[:,:1404],f[:,1404:-1],f[:,-1]
def swap_bs(BS):return [BS.index(n.replace('Left','@').replace('Right','Left').replace('@','Right')) for n in BS]
def flipP(P):                                           # 照镜子：左右对应的点互换，x 取反
    p=P.reshape(-1,468,3)[:,MIR].copy();p[...,0]*=-1;return p.reshape(len(P),-1)
def wt(q,x):
    k=[a+b for a,b in zip(q,x)];_,i,n=np.unique(k,return_inverse=True,return_counts=True);return 1/n[i]
def solve(F,Y,w,lam):
    r=np.sqrt(w/w.sum())[:,None];A=F*r;K=A@A.T;return A.T@np.linalg.solve(K+lam*np.trace(K)*np.eye(len(K)),Y*r)
def pack(W):
    W=np.asarray(W).T;q=np.abs(W).max(1)/32000+1e-12;return dict(s=[float('%.6g'%v) for v in q],b=base64.b64encode(np.round(W/q[:,None]).astype('<i2').tobytes()).decode())

def scales(P,B,E,w):
    e=lambda F:np.sqrt((F**2).sum(1)@w/w.sum());return 1/e(P),.5/e(B),1/e(E)
def fitone(P,B,E,Y,q,x,lf=.0006,la=.001):
    """一次学两份：快（点+读数）、全（点+读数+整张脸）。照镜子的一份一起学，左右就不会偏心"""
    w=wt(q,x);sp,sb,se=scales(P,B,E,w);SB=swap_bs(BSN);n=len(Y);E1=E[:,:E.shape[1]//2] if TWO else E;E2=E[:,E.shape[1]//2:] if TWO else None
    P2=np.r_[P,flipP(P)];B2=np.r_[B,B[:,SB]];Y2=np.r_[Y,Y[:,SW]*SG];w2=np.r_[w,w];F=np.c_[P2*sp,B2*sb];Wf=solve(F,Y2,w2,lf);Wf[:1404]*=sp;Wf[1404:]*=sb
    if TWO:G=np.c_[F,np.r_[E1,E2]*se];
    else:G=np.c_[F,np.r_[E1,E1]*se]
    Wa=solve(G,Y2,w2,la);Wa[:1404]*=sp;Wa[1404:1404+B.shape[1]]*=sb;Wa[1404+B.shape[1]:]*=se;return Wf,Wa
TWO=True;BSN=None
def stack(X):
    """整脸特征：正着一份、照镜子一份，都减去本人平静时的"""
    n=X[0]['e'].shape[0];return n
def data(src='emb'):
    global BSN
    X,BSN,P,B,turn=load();Y=np.array([d['y'] for d in X]);q=np.array([d['q'] for d in X]);x=np.array([d['x'] for d in X]);M={}
    for p in set(q):
        z=np.load(S+f'emb_{p}.npz');N=z['e'].shape[1]//2
        for k,e in zip(z['k'],z['e']):M[str(k)]=(e[0],e[N])
    E=np.array([np.r_[M[d['k']][0]-np.mean([M[o['k']][0] for o in d['z']],0),M[d['k']][1]-np.mean([M[o['k']][1] for o in d['z']],0)] for d in X]);return X,P,B,E,Y,q,x
def lopo(P,B,E,Y,q,x,**k):
    H=E.shape[1]//2;O1=np.zeros_like(Y);O2=np.zeros_like(Y);W={}
    for p in np.unique(q):
        t=q!=p;Wf,Wa=fitone(P[t],B[t],E[t],Y[t],q[t],x[t],**k);W[p]=(Wf,Wa);F=np.c_[P[~t],B[~t]];O1[~t]=F@Wf;O2[~t]=np.c_[F,E[~t][:,:H]]@Wa
    return O1,O2,W
def rep(n,O,Y,q,x,show=False):
    w=wt(q,x);e,z,r=D.score(O,Y,q,x,w);print(n.ljust(16,'　'),'误差',e.mean().round(3),'没读到',(e/z).mean().round(3),'相关',r.mean().round(3),flush=True)
    if show:print('   ',' '.join(f'{a}{v:.2f}' for a,v in zip(NEW,e/z)))
    return (e/z).mean()
ACT=[k for k in T.table()[0] if not k.startswith(('闭眼','腮鼓','吐舌','舌偏'))]
FINE_TAU=3.
def fitcfg(sig,tau):
    names,G=T.table();ix=[names.index(k) for k in ACT];M=np.array([G[n] for n in NEW]);return dict(acts=ACT,G=M[:,ix].round(3).tolist(),fixed={k:M[:,names.index(k)].round(3).tolist() for k in names if k.startswith(('闭眼','腮鼓'))},sig=[round(float(v),3) for v in sig],tau=[(FINE_TAU if k[0]=='微' else tau) for k in ACT],lo=[-2. if k[0]=='微' else -1.2 if k in('歪嘴','颌歪') else 0. for k in ACT],hi=[2. if k[0]=='微' else 1.25 for k in ACT])
def toacts(R,X0,cfg):
    """和 real_read.js 的 fit 同一个解法"""
    names=T.table()[0];ix=[names.index(k) for k in ACT];G=np.array(cfg['G']);s=np.array(cfg['sig'])[:,None];t=np.array(cfg['tau']);H=(G/s).T@(G/s)+np.diag(1/t**2);R=R-sum(np.outer(X0[:,names.index(k)],v) for k,v in cfg['fixed'].items());b=(R/s.T)@(G/s)+X0[:,ix]/t**2;y=X0[:,ix].copy();lo,hi=np.array(cfg['lo']),np.array(cfg['hi'])
    for _ in range(40):
        for a in range(len(ix)):y[:,a]=np.clip((b[:,a]-y@H[a]+y[:,a]*H[a,a])/H[a,a],lo[a],hi[a])
    O=X0.copy();O[:,ix]=y;return O
def net(Wf,Wa,cfg,nb,tag):
    return dict(id=tag,names=NEW,bs=BSN,bsk=1,dim=Wa.shape[0]-1404-nb,fast=pack(Wf),full=pack(Wa[:1404+nb]),emb=pack(Wa[1404+nb:]),tau=.12,turn=[16,34],fit=cfg)
if __name__=='__main__':
    X,P,B,E,Y,q,x=data();print(len(X),'张',len(set(q)),'人',len(set(x)),'种');nb=B.shape[1]
    if sys.argv[1]=='看':
        for lf in(.0002,.0006,.002):
            for la in(.0003,.001,.003):
                O1,O2,_=lopo(P,B,E,Y,q,x,lf=lf,la=la);print(lf,la);rep('快',O1,Y,q,x);rep('全',O2,Y,q,x)
    else:
        O1,O2,W=lopo(P,B,E,Y,q,x);rep('快',O1,Y,q,x,True);rep('全',O2,Y,q,x,True);w=wt(q,x);sig=np.sqrt((((O2-Y)**2)*w[:,None]).sum(0)/w.sum());names,G=T.table();M=np.array([G[n] for n in NEW]);X0=np.array([d['a'] for d in X]);rep('原来的动作',X0@M.T,Y,q,x,True)
        best=min((rep(f'校准后 τ{t}',toacts(O2,X0,fitcfg(sig,t))@M.T,Y,q,x),t) for t in(.1,.2,.35,.6,1.));cfg=fitcfg(sig,best[1]);rep('　　选用',toacts(O2,X0,cfg)@M.T,Y,q,x,True);rep('　　快的那路',toacts(O1,X0,cfg)@M.T,Y,q,x);rep('　　标准答案进',toacts(Y,X0,cfg)@M.T,Y,q,x)
        if sys.argv[1]=='轮':
            for p,(a,b) in W.items():json.dump(net(a,b,cfg,nb,'real-'+p),open(Q+f'net_real_{p}.json','w'),separators=(',',':'))
        if sys.argv[1]=='写':
            a,b=fitone(P,B,E,Y,q,x);json.dump(net(a,b,cfg,nb,'real-1223'),open(V/'工程/real_net.json','w'),separators=(',',':'));print('写好',os.path.getsize(V/'工程/real_net.json')//1024,'KB')
