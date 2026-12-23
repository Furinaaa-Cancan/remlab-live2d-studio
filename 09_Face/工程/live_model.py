"""把实时版要用的东西从 GNM 里提出来，打包成网页能直接算的小模型。
三维头的每个基础动作（眉压、嘴角扬、吐舌……）是一组 GNM 系数，它带来的关键点、唇线、腮肉、下牙的位移都是线性的，
所以网页里只要知道「每个动作做了几成」，就能得到和离线版同一套毫米读数。
python3 -B 工程/live_model.py      写 _运行/live_model.json，约 20 秒"""
import shared,json,base64
import numpy as np
import gnm_pose as GP,oral,puff,flesh,head3d,predict
from geometry import W
from lips import grid
OUT=shared.RUN/'live_model.json'
AUS=('lip_corner_puller','lip_pucker','lip_funneler','lip_corner_depressor','cheek_puff_l','cheek_puff_r')
def pack(a):
    a=np.asarray(a,float);s=max(float(np.abs(a).max())/32000,1e-9);return dict(shape=list(a.shape),s=s,b=base64.b64encode(np.round(a/s).astype('<i2').tobytes()).decode())
def units(base,A,names):
    """OpenXR 的几个肌肉读数随动作怎么变。原来由一个小网络算，这里在动作库附近拟合成二次式。"""
    r=np.random.default_rng(3);n=5000;w=np.zeros((n,len(A)));face=sum(k[0]!='微' for k in names)
    for i in range(n):
        for j in r.choice(face,r.integers(0,6),replace=False):
            v=r.uniform(0,1.15);w[i,j]=v*(r.choice([-1,1]) if names[j] in('歪嘴','舌偏','颌歪') else 1)
            if names[j][-1] in 'LR' and r.random()<.6:w[i,names.index(names[j][:-1]+('R' if names[j][-1]=='L' else 'L'))]=v
    predict.W=shared.ORIGINAL/'weights';M=predict.Interpreter(model_path=predict.check('mapper'),num_threads=4);d=M.get_input_details()[0]['index'];M.resize_tensor_input(d,[1,383]);M.allocate_tensors();o=M.get_output_details()[0]['index']
    keys=json.loads((predict.W/'mapper.json').read_text())['output_expression_names'];X=[];ix=[[i for i,k in enumerate(keys) if k.startswith(a)] for a in AUS]
    for c in base+w@A:M.set_tensor(d,c[None].astype(np.float32));M.invoke();v=M.get_tensor(o)[0];X.append([v[i].mean() for i in ix])
    X=np.array(X);w=w[:,:face];mouth=[j for j,k in enumerate(names) if k[0] not in '眉瞪下闭舌微'];q=w[:,mouth]
    F=lambda q:np.concatenate([np.ones((len(q),1)),q,q*q,np.maximum(0,q-.5)]+[q[:,[i]]*q[:,i+1:] for i in range(len(mouth)-1)],1)
    Z=F(q);tr=np.arange(n)<4000;C=np.linalg.solve(Z[tr].T@Z[tr]+2*np.eye(Z.shape[1]),Z[tr].T@X[tr]);E=np.clip(Z@C,0,1)
    for a,k in enumerate(AUS):print('  ',k,'留出集吻合度',round(float(np.corrcoef(E[~tr,a],X[~tr,a])[0,1]),3),'平均误差',round(float(abs(E-X)[~tr,a].mean()),3),'范围',X[:,a].min().round(2),X[:,a].max().round(2))
    return dict(mouth=mouth,coef=pack(C))
def more():
    """真人会做、原来 26 个动作里没有的 6 个：上下唇分开动、嘴唇往前送、下颌左右、抿嘴、下巴往上顶。只给实时版用"""
    up=[50,51,52,61,62,63];lo=[56,57,58,65,66,67];S=GP.solve
    d={'唇上抬':S({**{a:(0,-5,.5) for a in up},49:(0,-2.5,0),53:(0,-2.5,0),31:(0,-1.,0),35:(0,-1.,0)},ridge=.1),
     '唇下压':S({**{a:(0,5,.5) for a in lo},55:(0,3,0),59:(0,3,0)},ridge=.1),
     '唇前送':S({**{a:(0,0,6) for a in up+lo},48:(1,0,3),54:(-1,0,3),60:(1,0,3),64:(-1,0,3)},ridge=.1),
     '颌歪':S({**{a:(6,0,0) for a in(7,8,9)},6:(5,0,0),10:(5,0,0),57:(4.5,0,0),66:(4,0,0),51:(1,0,0)},ridge=.1),
     '抿嘴':S({51:(0,1.6,-1.5),50:(0,1.3,-1),52:(0,1.3,-1),57:(0,-1.8,-1.5),56:(0,-1.5,-1),58:(0,-1.5,-1),62:(0,.5,-1),66:(0,-.5,-1),48:(1.2,.3,0),54:(-1.2,.3,0)},ridge=.2),
     '翘下巴':S({57:(0,-3.,1.5),56:(0,-2.6,1.2),58:(0,-2.6,1.2),66:(0,-1.8,.5),65:(0,-1.6,.5),67:(0,-1.6,.5),51:(0,-1.3,.8),50:(0,-1.1,.5),52:(0,-1.1,.5),62:(0,-1.6,.5),61:(0,-1.4,.5),63:(0,-1.4,.5),8:(0,-1.8,1.),7:(0,-1.2,.5),9:(0,-1.2,.5)},ridge=.2)}
    for v in d.values():v[:200]=0                                # 嘴的动作不带眼睛
    return d
FINE=['嘴角高 右','嘴角高 左','嘴宽','唇前后','嘴歪','上唇','下唇','下睑 右','下睑 左','鼻翼 右','鼻翼 左']
def measure(A):
    """三维头上 22 个读数各走几毫米（和真人那套标准答案同名同向）。A：动作 × 表情系数"""
    L=np.einsum('ae,ejk->ajk',A,GP.LB);Y=lambda i:L[:,i,1].mean(1);X=lambda i:L[:,i,0].mean(1);Z=lambda i:L[:,i,2].mean(1);pf=A@puff.patch()
    return {'眉头 右':-Y([20,21]),'眉头 左':-Y([22,23]),'眉尾 右':-Y([17,18]),'眉尾 左':-Y([25,26]),'睁眼 右':Y([40,41])-Y([37,38]),'睁眼 左':Y([46,47])-Y([43,44]),'嘴角高 右':-Y([48]),'嘴角高 左':-Y([54]),'嘴宽':X([48])-X([54]),'张嘴':Y([65,66,67])-Y([61,62,63]),'唇前后':Z([50,51,52,56,57,58]),'嘴歪':-X([48,54]),'腮鼓 右':pf[:,1],'腮鼓 左':pf[:,0],'下睑 右':-Y([40,41]),'下睑 左':-Y([46,47]),'上唇':-Y([61,62,63]),'下唇':-Y([65,66,67]),'鼻翼 右':-Y([31]),'鼻翼 左':-Y([35]),'下巴歪':-X([8]),'下巴落':Y([8])}
def fine(size=3.):
    """微调：每个只让一处走 3 毫米，其余 21 处尽量不动，用最小的力气做到。大动作凑不准的那一点零头交给它们，可正可负"""
    n=GP.LB.shape[0];R=measure(np.eye(n));names=list(R);M=np.array([R[k] for k in names]);d={}
    for k in FINE:
        eye=k[:2]=='下睑';u=np.arange(n)<200 if eye else np.arange(n)>=200;Q=M*u;y=np.array([float(a==k) for a in names]);y[names.index('张嘴')]=dict(上唇=1,下唇=-1).get(k,0);c=Q.T@np.linalg.solve(Q@Q.T+.004*np.trace(Q@Q.T)/len(names)*np.eye(len(names)),size*y);d['微'+k]=c
    return d
def main():
    base,lib=GP.library();lib.update(more());lib.update(fine());names=list(lib)
    # 张口、收圆、噘嘴取自真人片段，顺带有眼睛的动作。实时版眼睛单独认，这里把管眼睛的 200 个系数去掉
    for k in('大张口','收圆','噘嘴'):lib[k][:200]=0
    A=np.stack([*lib.values(),*GP.SEAL,GP.GUM]);J=len(A)          # 26 个动作 + 闭唇 3 + 盖牙龈 1
    T,B=GP.T,GP.B;rest=GP.load_basis()[0];at=lambda ix:(T[ix]+np.einsum('e,ejk->jk',base,B[:,ix]),np.einsum('ae,ejk->ajk',A,B[:,ix]))
    m=dict(names=names,n=J)
    # ── 70 个关键点，镜像坐标，毫米
    m['rest']=pack(rest);m['P0']=pack(rest+np.einsum('e,ejk->jk',base,GP.LB));m['P']=pack(np.einsum('ae,ejk->ajk',A,GP.LB))
    # ── 唇：每一帧要的只是内缘的中段和两角、宽度、前后
    with np.load(W/'gnm_head.npz') as z:
        lip=np.stack([grid(z,k) for k in('upper_lip','lower_lip')]);vg=z['vertex_groups'];gn=[str(x) for x in z['vertex_group_names']];TT=z['template_vertex_positions'].astype(float)
    F=np.array([-1.,-1.,1.]);v0,vj=at(lip.ravel());v0=(v0*F).reshape(2,5,29,3);vj=(vj*F).reshape(J,2,5,29,3);r0=(T[lip.ravel()]*F).reshape(2,5,29,3)
    sym=lambda V:(V+V[...,::-1,:]*[-1,1,1])/2
    cols=[0,12,13,14,15,16,28]
    def feat(V):V=sym(V);return dict(up=V[...,0,:2,:,1][...,cols],lo=V[...,1,:2,:,1][...,cols],x=V[...,:,1:4,:,0].mean((-3,-2))[...,[0,28]],depth=V[...,:,2,9:20,2].mean((-2,-1)))
    a,b,c=feat(v0),feat(vj),feat(r0);U=lambda q:q['up'].max(-2);L=lambda q:q['lo'].min(-2);cn=(U(c)+L(c))/2
    m['lip']={k:dict(a=pack(a[k]),d=pack(b[k])) for k in a}
    m['face']=list(json.loads((shared.RUN/'表情变化/poses.json').read_text())[0]['b'])
    teeth=vg[gn.index('teeth')]>.5;front=(np.abs(TT[:,0])<.008)&(TT[:,2]>.112);up=np.flatnonzero(teeth&(vg[gn.index('upper_teeth_and_gums')]>.5)&front);lo=np.flatnonzero(teeth&(vg[gn.index('lower_teeth_and_gums')]>.5)&front)
    # 下切牙只留最靠上的一圈
    lo=lo[np.argsort(-T[lo,1])[:24]];t0,tj=at(lo);edge=float((-T[up,1]).max());m['bite']=dict(a=pack(-t0[:,1]),d=pack(-tj[:,:,1]))
    m['ref']=dict(edge=edge,bite=float((-T[lo,1]).min()-edge),top=float(U(c)[1:6].mean()),low=float(L(c)[1:6].mean()),corner=float(cn[[0,6]].mean()),width=float(c['x'][1]-c['x'][0]))
    # ── 脸颊、下颌的起伏，两腮外鼓
    f=np.load(flesh.FILE)['read'];m['flesh']=pack(A@f);p=puff.patch();m['puff']=dict(a=(base@p).round(3).tolist(),d=(A@p).round(3).tolist())
    m['unit']=units(base,A,names)
    # ── 口腔：下牙刚性转动用的矩阵、下唇、舌尖
    LOW=oral.LOW;l0,lj=at(LOW);P=T[LOW]-T[LOW].mean(0);H=lambda q:P.T@(q-q.mean(-2,keepdims=True));q0,qj=at(oral._lip);tip0,tipj=at(GP.tip)
    m['oral']=dict(center=T[LOW].mean(0).tolist(),h0=H(l0).ravel().tolist(),h=np.stack([H(q).ravel() for q in lj]).tolist(),c0=l0.mean(0).tolist(),c=lj.mean(1).tolist(),lip0=pack(q0),lip=pack(qj),tip0=tip0.mean(0).tolist(),tip=tipj.mean(1).tolist(),
                   mid=oral.MID.tolist(),half=oral.HALF.tolist(),cuts=oral.CUTS.tolist(),z0=oral.Z0,z1=oral.Z1)
    # ── 闭唇和盖牙龈
    pair=((61,67),(62,66),(63,65));M=np.stack([[(np.einsum('e,ek->k',s,GP.LB[:,b])-np.einsum('e,ek->k',s,GP.LB[:,a]))[1] for a,b in pair] for s in GP.SEAL],1);m['seal']=np.linalg.inv(M).tolist();m['up0']=float(-np.einsum('e,ek->k',base,GP.LB[:,62])[1])
    # ── 左边的三维头：主方向正好就是这些动作
    mesh,read,_=head3d.payload([np.concatenate([base[None],base+A])]);r=np.array(read[0]);m['head']=dict(a=r[0].tolist(),d=(r[1:]-r[0]).round(3).tolist())
    json.dump(dict(model=m,mesh=mesh),OUT.open('w'),separators=(',',':'));print(OUT.name,round(OUT.stat().st_size/1e6,1),'MB，动作',J)
if __name__=='__main__':main()
