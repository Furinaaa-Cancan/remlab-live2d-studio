"""不经过反解：三维脸每个点真正在画面哪里 → GLR 点到了哪里。按部位给误差（毫米）和「动了 1 毫米它跟几毫米」。"""
import sys,json;from pathlib import Path
import 求动作 as S,numpy as np
sys.path.insert(0,'工程/舌头识别');import scene
W=Path('工程/舌头识别');_,_,_,A32=scene.library();GP=S.GP;IX=S.IX;m=GP.m
SEED=dict(p0=(11,0.),p1=(21,1.),p2=(34,1.),g0=(211,1.),g1=(222,1.),g2=(233,1.),d0=(311,1.),d1=(322,1.),d2=(333,1.),t0=(411,1.),t1=(422,1.),t2=(433,1.));B=GP.B[:,IX];DD=np.einsum('ae,ejk->ajk',A32,B)
def geometry(k):
    s,amp=SEED[k];c=np.zeros(253)
    if amp:c[:60]=np.random.default_rng(s).normal(0,amp,60)*.9;c[:2]*=.5
    X=np.load(W/f'truth_{k}.npz')['rendered'];rest=S.T+np.einsum('i,ijk->jk',c,m['vertex_identity_basis'][:,IX].astype(float))*1000
    return rest,X
def align(p,P,q,far,w_):
    for _ in range(5):uv,J6,_,_=S.jac(P,q,far);Jp=(J6*w_[:,None,None]).reshape(-1,6);q=S.move(q,np.linalg.solve(Jp.T@Jp+1e-6*np.eye(6),Jp.T@((p-uv)*w_[:,None]).ravel()))
    return q,(p-S.project(P,q,far)[0])/q['s']
if __name__=='__main__':
    I=S.IN;lip=I('upper_lip')|I('lower_lip');x=S.T[:,0];z=S.T[:,2];corner=lip&(abs(x)>18)
    reg={'眉':I('left_brow_region')|I('right_brow_region'),'眼皮':I('left_orbital_region')|I('right_orbital_region'),'鼻':I('nose_region'),'上唇':I('upper_lip')&~corner,'下唇':I('lower_lip')&~corner,'嘴角左':corner&(x>0),'嘴角右':corner&(x<0),'脸颊':I('left_cheek_region')|I('right_cheek_region'),'下巴':I('chin_region'),'舌':I('tongue')}
    stiff=(S.HEAD&(I('forehead_region')|I('nose_region')|I('ears')|I('left_temple_region')|I('right_temple_region'))).astype(float);E={k:[] for k in reg};U={k:[] for k in reg};V={k:[] for k in reg}
    for k in sys.argv[1:]:
        rest,X=geometry(k);z_=np.load(S.H.parent/f'数据/{k}.npz');P=z_['pts'].astype(float);q=S.start(P[0]);n=min(len(P),len(X));obs=np.zeros((n,729,2));tru=np.zeros((n,729,2));far=900
        for i in range(n):
            G=rest+np.einsum('a,ajk->jk',X[i],DD);q,e=align(P[i],G,q,far,stiff);obs[i]=e;R=q['R']
            tru[i]=(np.einsum('a,ajk->jk',X[i]-X[20],DD)@R.T)[:,:2]*S.F
        bias=np.median(obs[5:45],0);err=obs-bias
        for r,M in reg.items():E[r].append(np.linalg.norm(err[:,M],axis=2).mean());U[r].append(tru[:,M].reshape(-1));V[r].append((tru+err)[:,M].reshape(-1))
        if k in('p0','p1','p2'):
            for l in json.load(open(W/f'labels_{k}.json')):
                if l['emotion'] in('smug',):
                    a=slice(*l['apex']);L,Rr=reg['嘴角左'],reg['嘴角右'];h=lambda a_:a_[a][:,:,1];f=lambda Q:(-h(Q)[:,L].mean(),-h(Q)[:,Rr].mean());print(k,l['emotion'],l['intensity'],'嘴角升高毫米 真左/右 %.1f/%.1f'%f(tru),'GLR %.1f/%.1f'%f(tru+err))
    print('部位  相对平静脸的误差毫米  跟随程度');[print(r.ljust(4,'　'),f'{np.mean(E[r]):.2f}   {(np.concatenate(U[r])@np.concatenate(V[r]))/(np.concatenate(U[r])@np.concatenate(U[r])):.2f}  相关 {np.corrcoef(np.concatenate(U[r]),np.concatenate(V[r]))[0,1]:.2f}') for r in reg]
