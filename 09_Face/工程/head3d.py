"""页面左侧的 GNM 三维头。只留正面能看到的部分，表情压缩成 32 个主方向，浏览器里实时变形和打光。"""
import shared,base64
import numpy as np
from scipy.ndimage import gaussian_filter1d
from geometry import W
import oral
R=32

def smooth(src,first,end):
    return gaussian_filter1d(np.load(src/'expression.npz')['pca'].astype(float),.9,axis=0,mode='nearest')[first:end]

def payload(coefs):
    """coefs：每个片段一个 帧数x383。返回共用网格和每个片段的读数。"""
    m=np.load(W/'gnm_head.npz')
    T=m['template_vertex_positions'].astype(float)*1000;B=m['expression_basis'].astype(float)*1000;F=np.asarray(m['triangles'])
    F=F[(T[F][:,:,2].min(1)>-60)&(T[F][:,:,1].min(1)>105)]
    clear=m['vertex_groups'][[str(x) for x in m['vertex_group_names']].index('eye_exteriors')]>.5;F=F[~clear[F].any(1)]      # 透明角膜，画出来会盖住虹膜
    ids,inv=np.unique(F,return_inverse=True);F=inv.reshape(-1,3);T=T[ids];B=B[:,ids]
    # 牙和舌头不走表情主方向：下牙跟下颌刚性转，舌头跟口腔里的中线
    mouth=oral.mesh(ids);B[:,mouth['low']+mouth['tongue']]=0;B=B.reshape(383,-1);inside=[oral.rig(c) for c in coefs]
    E=np.concatenate(coefs);mean=E.mean(0);D=(E-mean)@B
    # 顶点位移的主方向。小矩阵上求，避免对几万列直接做分解
    val,vec=np.linalg.eigh(D@D.T);o=np.argsort(-val)[:min(R,len(E)-1)];basis=(vec[:,o]/np.sqrt(np.maximum(val[o],1e-9))).T@D
    read=D@basis.T;left=D-read@basis;print('三维头',len(ids),'顶点',len(F),'三角形，压缩误差最大',round(float(np.abs(left).max()),3),'毫米')
    rest=(T.ravel()+mean@B).reshape(-1,3)-[0,262,40]
    unit=np.abs(basis).max(1);basis=basis/unit[:,None]*1.;read=read*unit
    pack=lambda a:(lambda s:[s,base64.b64encode(np.round(a/s).astype('<i2').tobytes()).decode()])(float(np.abs(a).max())/32000)
    flip=lambda a:a.reshape(-1,3)*[-1,1,1]            # 镜像，和桑多涅左右一致
    names=[str(x) for x in m['vertex_group_names']];grp=lambda k:m['vertex_groups'][names.index(k)][ids]>.5
    col=np.zeros(len(ids),np.uint8)
    for k,c in (('scleras',1),('eye_interiors',1),('irises',2),('pupils',3),('teeth',4),('gums',5),('tongue',6),('mouth_sock',7)):col[grp(k)]=c
    eyes=[np.flatnonzero(grp(k)).tolist() for k in('left_eye','right_eye')]          # 镜像后左眼在画面左
    J=m['template_joint_positions']*1000;local=np.zeros((len(ids),3),np.float32)
    for list_,i in zip(eyes,(2,3)):local[list_]=(m['template_vertex_positions'][ids[list_]]*1000-J[i])*[-1,1,1]
    center=[((J[i]-[0,262,40])*[-1,1,1]).round(3).tolist() for i in(2,3)]
    mesh=dict(oral=mouth,local=[[round(float(x),2) for x in local[v]] for l in eyes for v in l],col=base64.b64encode(col.tobytes()).decode(),eyes=eyes,center=center,n=len(ids),rest=pack(flip(rest).ravel()),basis=[pack(flip(b).ravel()) for b in basis],
              tri=base64.b64encode(F[:,[0,2,1]].astype('<u4').tobytes()).decode())
    cut=np.split(np.round(read,3),np.cumsum([len(c) for c in coefs])[:-1])
    flat=lambda o:np.round(np.concatenate([o['jaw'],o['line'].reshape(len(o['line']),-1),o['wide'],o['thick']],1),3).tolist()
    return mesh,[c.tolist() for c in cut],[flat(o) for o in inside]
