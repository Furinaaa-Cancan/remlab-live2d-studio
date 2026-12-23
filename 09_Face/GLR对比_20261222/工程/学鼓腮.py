"""从 MediaPipe 的点学「这一侧腮帮鼓了几成」。左右共用一套权重：看右边时把整张脸照镜子，所以左右天然一样准。"""
from 学左右差2 import *
import 学左右差2 as Z
FACE=Z.pairs
def layout():
    """全脸左右成对的点（含脸颊、下颌轮廓），不要眼睛、眉毛、额头。"""
    if not hasattr(layout,'v'):
        z=np.load(F/'c0_mp.npz');Q=z['Q'].astype(float);N0=np.median(Q[5:45],0);m=N0*[-1,1,1];m[:,0]+=2*N0[[168,2,152],0].mean();D2=((N0[:,None]-m[None])**2).sum(-1);j=D2.argmin(1);y=N0[:,1];low=y<y[195];low[468:]=False
        L=np.array([i for i in range(468) if low[i] and N0[i,0]<N0[2,0]-1.5 and j[j[i]]==i and D2[i,j[i]]<16]);M=np.array([i for i in range(468) if low[i] and j[i]==i]);layout.v=(L,j[L],M)
    return layout.v
PAIR=['mouthSmile','mouthFrown','mouthDimple','mouthStretch','mouthPress','cheekSquint','noseSneer'];ONE=['jawOpen','mouthPucker','mouthFunnel','mouthRollLower','mouthRollUpper','mouthShrugLower','mouthShrugUpper','mouthClose']
def raw(k):
    z=np.load(F/f'{k}_mp.npz');Q=z['Q'].astype(float);a,b=CAL.get(k,(5,45));N0=np.median(Q[a:b],0);D=align(Q,N0)-N0;h=z['ang']-np.median(z['ang'][a:b],0);h[:,0]=z['ang'][:,0];bs=z['bs'].astype(float);bs=bs-np.median(bs[a:b],0);n=[str(x) for x in z['names']];return D,h,bs,n,z['ok'],z['ang'],N0
def side(D,h,bs,n,s):
    """s=0：看编号小的那侧（画面左＝本人右）；s=1：照镜子看另一侧"""
    L,R,M=layout();g=lambda q:bs[:,n.index(q)][:,None];sg=[1,-1][s];own,oth=((L,R),(R,L))[s];x=lambda i,e:(-e*sg)*D[:,i,0]          # 往外为正
    A=[x(own,1),D[:,own,1],D[:,own,2],x(oth,-1),D[:,oth,1],D[:,oth,2],D[:,M,0]*sg,D[:,M,1],D[:,M,2]]
    nm=('Right','Left') if s==0 else('Left','Right');A+=[g(q+nm[0])*5 for q in PAIR]+[g(q+nm[1])*5 for q in PAIR]+[g(q)*5 for q in ONE]
    Y=h[:,0:1]/10*sg;P=h[:,1:2]/10;r=h[:,2:3]/10*sg;A+=[Y,P,r,Y*Y,P*P,r*r,Y*P,abs(Y)]
    return np.concatenate(A,1)
def label(k):
    import scene;names=scene.library()[1];z=np.load(T/f'weak/truth_{k}.npz')['rendered'];return z[:,names.index('腮鼓R')].clip(0,1.2),z[:,names.index('腮鼓L')].clip(0,1.2)       # 顺序同 side 的 s
def data(k,ramp=True):
    r=raw(k);ok=r[4].copy();ok[:50]=k=='emo';X=[side(*r[:4],s) for s in(0,1)]
    if k in('emo',) or k[0]=='r':t=(np.zeros(len(ok)),)*2
    else:t=label(k)
    n=min(len(ok),len(t[0]));return [x[:n] for x in X],[q[:n] for q in t],ok[:n],r[1][:n]
NAMES='c0 c1 c2 k0 k1 k2 l0 l1 l2 y0 y1 y2 p0 p1 p2 d0 d1 d2 t0 t1 t2 g0 g1 g2 s0 s1 s2 u0 u1 u2 v0 v1 v2 w0 w1 w2 emo'.split()
have=lambda k:SRC(k).exists() and SRC(k).stat().st_size>1e5
def gram(S,k):
    A=np.concatenate([x[S[k][2]] for x in S[k][0]]);y=np.concatenate([t[S[k][2]] for t in S[k][1]]);w=1+3*(y>.2);return (A*w[:,None]).T@A,(A*w[:,None]).T@y,w.sum()
def solve(G,ks,lam,s):
    H=sum(G[k][0]/G[k][2]**.5 for k in ks);b=sum(G[k][1]/G[k][2]**.5 for k in ks);n=sum(G[k][2]**.5 for k in ks);D=np.diag(1/s);return D@np.linalg.solve(D@H@D+lam*n*np.eye(len(s)),D@b)
if __name__=='__main__':
    ks=[k for k in NAMES if have(k)]
    with ThreadPoolExecutor(3) as x:list(x.map(cache,ks+['r1','r2']))
    S={k:data(k) for k in ks};print(len(ks),'段',S['c0'][0][0].shape[1],'个量');G={k:gram(S,k) for k in ks};s=np.sqrt(np.diag(sum(G[k][0]/G[k][2] for k in ks))/len(ks))+1e-6
    R={k:data(k) for k in('r1','r2')};puff=[k for k in ks if k[0] in 'ckly'];tr=[k for k in ks if k!='emo']
    for lam in(.003,.03,.3):
        W={k:solve(G,[j for j in tr if j!=k],lam,s) for k in ks};full=solve(G,tr,lam,s);P={k:[x@W[k] for x in S[k][0]] for k in ks}
        p=np.concatenate([np.concatenate([a[S[k][2]] for a in P[k]]) for k in puff]);t=np.concatenate([np.concatenate([a[S[k][2]] for a in S[k][1]]) for k in puff])
        q=lambda k:np.concatenate([a[S[k][2]] for a in P[k]]);z=lambda g:np.concatenate([q(k)[np.concatenate([a[S[k][2]] for a in S[k][1]])<.02] for k in ks if k[0] in g])
        print(f'约束 {lam} 没见过的脸：相关 {np.corrcoef(p,t)[0,1]:.2f} 跟随 {(p@t)/(t@t):.2f}｜没鼓时 99%分位 '+' '.join(f'{n}{np.percentile(z(g),99):.2f}' for n,g in dict(鼓腮卷='ckly',普通='p',单边='dvw',转头='t',吐舌='g',对称='su',灰模='e').items() if any(k[0] in g for k in ks))+' ｜真人 '+' '.join(f"{k} {np.percentile(np.maximum(*[x@full for x in R[k][0]])[R[k][2]],99):.2f}" for k in R))
        if lam==.03:
            for k in puff:
                for l in json.load(open(T/f'weak/labels_{k}.json')):
                    if l['start']>0 and l.get('apex'):a=slice(*l['apex']);print('  ',k,l['emotion'].ljust(6,'　'),l['intensity'],'本人左/右 真 %.2f %.2f 认 %.2f %.2f'%(np.median(S[k][1][1][a]),np.median(S[k][1][0][a]),np.median(P[k][1][a]),np.median(P[k][0][a])))
