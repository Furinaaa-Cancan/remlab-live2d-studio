"""把 GLR 的 729 个点反解成和 live.js 同一套 26 个动作。第一步用平静的脸认脸型，之后每帧求头的朝向和动作。
python3 -B 求动作.py p0 p1 ...   读 数据/<名>.npz 写 数据/<名>_动作.npz"""
import sys,json,time;from pathlib import Path
H=Path(__file__).resolve().parent;V=H.parents[1];sys.path.insert(0,str(V/'工程'));import shared
import numpy as np,gnm_pose as GP
from scipy.optimize import nnls
m=GP.m;IX=np.array(json.loads((H.parent/'权重/metadata.json').read_text())['signatures'][0]['tasks'][0]['landmarks']['landmark_indices']);NAME=[str(x) for x in m['vertex_group_names']];IN=lambda k:m['vertex_groups'][NAME.index(k)][IX]>.5
base,lib=GP.library();
for k in('大张口','收圆','噘嘴'):lib[k][:200]=0
K=list(lib);A=np.stack([*lib.values()]);J=len(K)
T=GP.T[IX]+np.einsum('e,ejk->jk',base,GP.B[:,IX]);D=np.einsum('ae,ejk->ajk',A,GP.B[:,IX]);S=m['vertex_identity_basis'][:120,IX].astype(float)*1000
TONGUE=IN('tongue');EYES=IN('eyes');HEAD=m['skinning_weights'][:,IX] if m['skinning_weights'].shape[0]<10 else m['skinning_weights'][IX].T;HEAD=HEAD[1:].sum(0)>.97
C=T[HEAD].mean(0);T=T-C;USE=HEAD&~EYES
SIGNED=[K.index('歪嘴'),K.index('舌偏')];RIDGE=np.full(J,1.2)
def rot(v):
    a=np.linalg.norm(v)+1e-12;k=v/a;X=np.array([[0,-k[2],k[1]],[k[2],0,-k[0]],[-k[1],k[0],0]]);return np.eye(3)+np.sin(a)*X+(1-np.cos(a))*X@X
F=np.array([1.,-1.])
def project(P,q,far):                                            # q：转动 3、平移 2、每毫米多少像素；far：离镜头多少毫米
    R=q['R'];Y=P@R.T;w=1/(1-Y[...,2]/far);return q['s']*Y[...,:2]*F*w[...,None]+q['t'],Y,w
def jac(P,q,far):
    uv,Y,w=project(P,q,far);n=len(P);J6=np.zeros((n,2,6))
    for a in range(3):
        e=np.zeros(3);e[a]=1;dY=np.cross(e,Y);J6[:,:,a]=q['s']*F*(dY[:,:2]*w[:,None]+Y[:,:2]*(w**2*dY[:,2]/far)[:,None])
    J6[:,0,3]=J6[:,1,4]=1;J6[:,:,5]=uv-q['t'];return uv,J6,Y,w
def move(q,d):return dict(R=rot(d[:3])@q['R'],t=q['t']+d[3:5],s=q['s']*np.exp(np.clip(d[5],-.3,.3)))
def lin(dP,q,Y,w,far):                                            # 顶点位移 → 像素位移
    d=dP@q['R'].T;return q['s']*F*(d[...,:2]*w[None,:,None]+Y[None,:,:2]*(w**2*d[...,2]/far)[...,None])
def start(p):
    a=T[USE][:,:2]*F;b=p[USE];a0,b0=a.mean(0),b.mean(0);s=np.sqrt(((b-b0)**2).sum()/((a-a0)**2).sum());return dict(R=np.eye(3),t=b0-s*a0,s=s)
def identity(pts,sd,far):
    """几帧平静的脸 → 脸型系数。每帧自己的朝向，脸型共用"""
    c=np.zeros(len(S));Q=[start(p) for p in pts];u=USE&~TONGUE;W=[1/np.clip(s[u],.6,9)for s in sd]
    for it in range(12):
        P=T+np.einsum('i,ijk->jk',c,S);HH=np.eye(len(S))*(1.*len(pts));g=-c*len(pts);err=0
        for f,(p,w_) in enumerate(zip(pts,W)):
            uv,J6,Y,w=jac(P[u],Q[f],far);r=((p[u]-uv)*w_[:,None]).ravel();Jp=(J6*w_[:,None,None]).reshape(-1,6);Ji=(lin(S[:,u],Q[f],Y,w,far)*w_[None,:,None]).reshape(len(S),-1).T
            G=np.linalg.inv(Jp.T@Jp+1e-6*np.eye(6));Z=Ji-Jp@(G@(Jp.T@Ji));HH+=Z.T@Z;g+=Z.T@r;err+=np.mean(r**2)
        d=np.linalg.solve(HH,g);c=c+d;P=T+np.einsum('i,ijk->jk',c,S)
        for f,(p,w_) in enumerate(zip(pts,W)):
            uv,J6,_,_=jac(P[u],Q[f],far);Jp=(J6*w_[:,None,None]).reshape(-1,6);Q[f]=move(Q[f],np.linalg.solve(Jp.T@Jp+1e-6*np.eye(6),Jp.T@((p[u]-uv)*w_[:,None]).ravel()))
    return c,Q,err/len(pts)
def solve(pts,sd,fps=30,cal=(6,45),far=None):
    pick=np.linspace(cal[0],cal[1]-1,8).astype(int);out={}
    # 离镜头多远不知道：试几个，取平静的脸对得最准的
    best=min(((identity(pts[pick],sd[pick],f)+(f,)) for f in ([far] if far else (450,700,1100,2000))),key=lambda r:r[2]);c,Q,err,far=best;P0=T+np.einsum('i,ijk->jk',c,S)
    # 平静时剩下的对不准，记成这个人的固定偏差（按头的大小算）
    q=Q[0];off=[];u=USE
    for i in range(*cal):
        for _ in range(4):
            uv,J6,_,_=jac(P0,q,far);w_=(1/np.clip(sd[i],.6,9))*(u&~TONGUE);Jp=(J6*w_[:,None,None]).reshape(-1,6);q=move(q,np.linalg.solve(Jp.T@Jp+1e-6*np.eye(6),Jp.T@((pts[i]-uv)*w_[:,None]).ravel()))
        off.append((pts[i]-project(P0,q,far)[0])/q['s'])
    off=np.median(off,0);x=np.zeros(J);X=[];R=[];res=[];ms=[]
    for p,s in zip(pts,sd):
        t0=time.perf_counter();w_=(1/np.clip(s,.6,9))*u
        for it in range(3):
            P=P0+np.einsum('a,ajk->jk',x,D);uv,J6,Y,w=jac(P,q,far);Ja=lin(D,q,Y,w,far);r=((p-uv-off*q['s'])*w_[:,None]).ravel();Jp=(J6*w_[:,None,None]).reshape(-1,6);Jx=(Ja*w_[None,:,None]).reshape(J,-1).T
            r=r+Jx@x;G=np.linalg.inv(Jp.T@Jp+1e-6*np.eye(6));Z=Jx-Jp@(G@(Jp.T@Jx));z=r-Jp@(G@(Jp.T@r))
            M=Z.T@Z+np.diag(RIDGE);b=Z.T@z;L=np.linalg.cholesky(M).T;y=np.linalg.solve(L.T,b);E=np.concatenate([L,-L[:,SIGNED]],1);v,_=nnls(E,y);n=v[:J].copy();n[SIGNED]-=v[J:];n=np.minimum(n,1.4)
            x=n;q=move(q,G@(Jp.T@(r-Jx@x)))
        ms.append((time.perf_counter()-t0)*1e3);X.append(x);R.append(q['R']);uv=project(P0+np.einsum('a,ajk->jk',x,D),q,far)[0];res.append(np.sqrt((((p-uv)/q['s']-off)[u]**2).sum(1)).mean())
    return dict(act=np.array(X),R=np.array(R),far=far,err=err,res=np.array(res),ms=np.array(ms),id=c)
if __name__=='__main__':
    for k in sys.argv[1:]:
        z=np.load(H.parent/f'数据/{k}.npz');o=solve(z['pts'].astype(float),z['sd'].astype(float));np.savez_compressed(H.parent/f'数据/{k}_动作.npz',names=np.array(K),**o);print(k,'远近',o['far'],'平静脸误差',round(o['err'],2),'逐帧剩余毫米',round(o['res'].mean(),2),'求解毫秒',round(np.median(o['ms']),2))
