"""同上，但看 MediaPipe 下半张脸全部的点。左右成对取反对称的量。"""
from 学左右差 import *
from concurrent.futures import ThreadPoolExecutor
RIG=[10,67,297,109,338,151,9,8,168,6,197,195,33,133,362,263,127,356,234,454,103,332,54,284]
SRC=lambda k:T/('live/emo.json' if k=='emo' else f'weak/{k}.json' if k[0]=='p' else f'tongue/{k}.json');CAL=dict(emo=(3,12),r1=(1,10),r2=(20,40))
def cache(k):
    f=F/f'{k}_mp.npz'
    if f.exists() and f.stat().st_mtime>SRC(k).stat().st_mtime:return
    d=json.load(open(SRC(k)));ok=np.array([r is not None for r in d]);z=next(r for r in d if r);A=[];ang=[];B=[];N=list(z['bs'])
    for r in d:
        r=r or z;p=np.array(r['pts']).reshape(-1,3)*[r['w'],-r['h'],-r['w']];M=np.array(r['mat']).reshape(4,4).T[:3,:3];M=M/np.cbrt(np.linalg.det(M));q=(p-p[168])@M;A.append(q*89.4/np.linalg.norm(q[33]-q[263]));ang.append([np.degrees(np.arctan2(M[0,2],M[2,2])),np.degrees(np.arcsin(np.clip(M[1,2],-1,1))),np.degrees(np.arctan2(M[1,0],M[1,1]))]);B.append([r['bs'][n] for n in N])
    np.savez_compressed(f,Q=np.array(A,np.float32),ang=np.array(ang,np.float32),bs=np.array(B,np.float32),ok=ok,names=np.array(N))
def align(Q,N0):
    c=N0[RIG].mean(0);Y=N0[RIG]-c;a=Q[:,RIG].mean(1,keepdims=True);X=Q[:,RIG]-a;H=np.einsum('nki,kj->nij',X,Y);U,s,Vt=np.linalg.svd(H);d=np.sign(np.linalg.det(U@Vt));s[:,2]*=d;U[:,:,2]*=d[:,None];R=U@Vt;k=s.sum(1)/(X**2).sum((1,2));return np.einsum('nki,nij->nkj',Q-a,R)*k[:,None,None]+c
_p=None
def pairs(N0):
    global _p
    if _p is None:
        m=N0*[-1,1,1];m[:,0]+=2*N0[[168,2,152],0].mean();D2=((N0[:,None]-m[None])**2).sum(-1);j=D2.argmin(1);low=np.arange(468);y=N0[:,1];keep=[i for i in low if y[i]<y[197] and N0[i,0]<N0[2,0]-1.5 and j[j[i]]==i and D2[i,j[i]]<16];mid=[i for i in low if y[i]<y[197] and j[i]==i];_p=(np.array(keep),j[keep],np.array(mid))
    return _p
def feat2(k):
    z=np.load(F/f'{k}_mp.npz');Q=z['Q'].astype(float);a,b=CAL.get(k,(5,45));N0=np.median(Q[a:b],0);D=align(Q,N0)-N0;L,Rr,M=pairs.ref if hasattr(pairs,'ref') else pairs(N0);h=z['ang']-np.median(z['ang'][a:b],0);bs=z['bs'].astype(float);bs=bs-np.median(bs[a:b],0);n=[str(x) for x in z['names']];g=lambda x:bs[:,n.index(x)]
    X=[D[:,Rr,1]-D[:,L,1],D[:,Rr,0]+D[:,L,0],D[:,Rr,2]-D[:,L,2],D[:,M,0]];S=[(g(q+'Left')-g(q+'Right'))[:,None]*5 for q in BS if q+'Left' in n]+[((g('mouthLeft')-g('mouthRight'))*5)[:,None]];lift=(D[:,61,1]+D[:,291,1])/2;wide=(D[:,291,0]-D[:,61,0])/2;op=D[:,13,1]-D[:,14,1];H=[(h[:,i]/10*v)[:,None] for i in(0,2) for v in(np.ones(len(h)),lift,wide,op/3,h[:,1]/10)]
    return np.concatenate([*X,*S,*H],1),lift,z['ang'],z['ok']
def load2(k):
    X,lift,ang,ok=feat2(k);t=truth(k);n=min(len(t),len(X));ok=ok[:n].copy();ok[:50]=k=='emo';return X[:n],t[:n],ok,None,lift[:n]
if __name__=='__main__':
    names=[k for k in('p0 p1 p2 d0 d1 d2 t0 t1 t2 g0 g1 g2 c0 c1 s0 s1 s2 u0 u1 u2 v0 v1 v2 w0 w1 w2 emo r1 r2').split() if SRC(k).exists()]
    with ThreadPoolExecutor(3) as x:list(x.map(cache,names))
    names=[k for k in names if k[0]!='r'];S={k:load2(k) for k in names};print(len(names),'段',S['p0'][0].shape[1],'个量，成对点',len(pairs(None)[0]))
    grp={'普通':'p','单边':'dvw','转头':'t','吐舌':'g','鼓腮':'c','对称':'su'};of=lambda k:'灰模' if k=='emo' else next(g for g,v in grp.items() if k[0] in v)
    for lam in(.1,.5,2.):
        W={k:fit([S[j] for j in names if j!=k and j!='emo'],lam) for k in names};print('约束',lam)
        for g in[*grp,'灰模']:
            q=[k for k in names if of(k)==g];report(g,np.concatenate([(S[k][0]@W[k])[S[k][2]] for k in q]),np.concatenate([S[k][1][S[k][2]] for k in q]))
