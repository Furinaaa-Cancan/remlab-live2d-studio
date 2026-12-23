"""桑多涅脸上的三维肉。把 GNM 头模的脸面按五官和轮廓对位到桑多涅正面原画，得到
  z0        她这张脸的高低起伏（按二次元比例压平）
  puff      一侧腮帮鼓起来时每一点往外、往上下、往前的位移（另一侧镜像）
  comp      说话和笑时脸颊、下颌的前后起伏，取最主要的几个方向
页面里用它们算法线和明暗，再按三渲二着色；转头时位移跟着转，鼓出来的肉会真的往侧面凸。"""
import shared,json,base64
import numpy as np
from scipy.interpolate import RBFInterpolator,LinearNDInterpolator
from scipy.ndimage import gaussian_filter
from geometry import W

X0,Y0,STEP,NX,NY=298,152,8,47,54             # 正面原画像素上的均匀网格
CX=483.                                       # 脸的中轴
K=5;PX=1.95                                   # 每毫米约合多少原画像素
FILE=shared.RUN/'flesh.npz'
CLIPS=('表情变化','连续说话','大声说话')
# 桑多涅（离中轴多少像素，y）<-> GNM（离中轴毫米，高度毫米）
PAIRS=[((90,414),(31.5,299.5)),((150,402),(47,300)),((30,414),(12,299)),((0,462),(0,262)),((0,502),(0,231.5)),((25,502),(25.3,231)),
       ((0,562),(0,191)),((58,540),(26,193)),((88,520),(44,202)),((106,500),(55,216)),((123,470),(61,234)),((139,430),(65,254)),((150,400),(67.5,270)),
       ((78,470),(46,250)),((0,300),(0,342)),((150,320),(62,335)),((0,180),(0,392)),((140,200),(56,385))]

def head():
    m=np.load(W/'gnm_head.npz')
    T=m['template_vertex_positions'].astype(float)*1000;B=m['expression_basis'].astype(float)*1000
    names=[str(n) for n in m['vertex_group_names']];G=m['vertex_groups'];ext=G[names.index('skin_exterior')]>.5
    return T,B,ext,lambda n:np.flatnonzero(G[names.index(n)]>.5)

def side_puff(T,B,ext,grp):
    """GNM 表情空间里最像「憋一口气」的系数：腮肉往外往前成球，嘴唇、鼻子、下巴尖不动。先左后右。"""
    out=[]
    for s in (1,-1):
        d=((s*T[:,0]-47)/19)**2+((T[:,1]-234)/20)**2
        ix=np.flatnonzero(ext&(d<5)&(s*T[:,0]>0)&(T[:,2]>45));w=np.exp(-.5*d[ix]*1.35)
        other=np.flatnonzero(ext&(s*T[:,0]<-20)&(T[:,2]>45));fix=np.r_[grp('nose_region'),grp('chin_region'),grp('upper_lip'),grp('lower_lip'),other]
        goal=np.stack([s*8*w,0*w,9*w],1)
        A=np.vstack([B[:,ix].reshape(383,-1).T,.5*B[:,fix].reshape(383,-1).T])
        out.append(np.linalg.solve(A.T@A+3*np.eye(383),A.T@np.r_[goal.ravel(),np.zeros(3*len(fix))]))
    return np.array(out)

def nodes():
    gx,gy=np.meshgrid(X0+STEP*np.arange(NX),Y0+STEP*np.arange(NY));return gx.astype(float),gy.astype(float)

def ball(side):
    """一侧腮帮鼓满时的形状，单位是原画像素。真人的鼓气搬到又短又宽的二次元脸上会拉成一条，
    所以鼓多少由 GNM 量，肉的形状按她的脸型塑：以嘴角外侧为心的一颗圆球，轮廓沿半径撑圆，
    下巴尖不动，靠嘴一侧收得快，才有挤出来的肉缝。"""
    gx,gy=nodes();u=(gx-CX)*side-80;v=gy-477
    rho=np.hypot(u,v)+1e-6;st=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1))
    push=rho/42*np.exp(.5*(1-(rho/42)**2))*(1-st(46,82,rho))*(.35+.65*st(-34,8,u))*st(-79,-46,u)
    d=np.hypot(u/np.where(u<0,52,66),v/np.where(v<0,62,60))
    dome=np.maximum(0,1-d*d)**1.6
    f=lambda a:gaussian_filter(a,.7,mode='nearest')
    return np.stack([f(side*13*push*u/rho),f(5.5*push*v/rho*np.where(v<0,.35,1)),f(22*dome)])

def build():
    T,B,ext,grp=head();gx,gy=nodes()
    a=np.array([p for p,_ in PAIRS],float);b=np.array([q for _,q in PAIRS],float)
    a2=np.r_[a,a[a[:,0]>0]*[-1,1]];b2=np.r_[b,b[a[:,0]>0]*[-1,1]]
    M=RBFInterpolator(a2,b2,kernel='thin_plate_spline',smoothing=2.)
    q=M(np.c_[gx.ravel()-CX,gy.ravel()]);# 画面左为负
    front=np.flatnonzero(ext&(T[:,2]>35))
    # GNM 的 +x 是人的左脸，镜像后在画面左
    P=np.c_[-T[front,0],T[front,1]]
    # 同一位置前后有几层时只留最前面的一层
    cell={};
    for i,(x,y) in enumerate(np.round(P/2.5).astype(int)):
        k=(x,y)
        if k not in cell or T[front[i],2]>T[front[cell[k]],2]:cell[k]=i
    keep=np.array(sorted(cell.values()));P=P[keep];V=front[keep]
    near=RBFInterpolator(P,T[V,2],neighbors=24,smoothing=30.,kernel='thin_plate_spline')
    def field(v,s):
        f=LinearNDInterpolator(P,v)(q);bad=np.isnan(f)
        if bad.any():f[bad]=RBFInterpolator(P,v,neighbors=6,kernel='linear')(q[bad])
        return gaussian_filter(f.reshape(NY,NX),s,mode='nearest')
    z=field(T[V,2],1.6)
    # 二次元的脸比真人平：前后起伏压到四成多，鼻梁和眼窝基本抹平
    z0=.20*PX*gaussian_filter(z-z.max(),2.4,mode='nearest')
    z0=(z0+z0[:,::-1])/2
    c=side_puff(T,B,ext,grp);puff=[ball(-1),ball(1)]
    # 说话、笑的起伏：左右平均，避开嘴唇和眼睛（那里由贴图画）
    away=lambda x,y,rx,ry:1-np.exp(-(((gx-x)/rx)**2+((gy-y)/ry)**2)**1.6)
    mask=away(486,500,44,30)*(1-.8*np.exp(-((gx-486)/52)**4-((gy-534)/26)**2))*away(393,412,64,44)*away(573,412,64,44)*(1/(1+np.exp(-(gy-425)/9)))
    BZ=np.stack([field(B[e][V][:,2],1.4) for e in range(383)])
    BZ=(BZ+BZ[:,:,::-1])/2*mask
    E=np.concatenate([np.load(shared.RUN/n/'expression.npz')['pca'].astype(float) for n in CLIPS])
    Z=E@BZ.reshape(383,-1)
    U,sv,Vt=np.linalg.svd(Z,full_matrices=False);print('前几个方向占比',(sv[:8]**2/np.sum(sv**2)).round(3))
    comp=Vt[:K].reshape(K,NY,NX);unit=np.abs(comp).reshape(K,-1).max(1);comp=comp/unit[:,None,None]
    read=BZ.reshape(383,-1)@(Vt[:K].T*unit)          # 383 系数 -> K 个读数，毫米
    np.savez_compressed(FILE,z0=z0,puffL=puff[0],puffR=puff[1],comp=comp*PX,read=read,puff_coef=c)
    return FILE

def payload():
    """打包给页面：int16 网格和各自的比例。"""
    d=np.load(FILE);rows=[d['z0'],*d['puffL'],*d['puffR'],*d['comp']];out=[]
    for r in rows:
        s=float(np.abs(r).max())/32000;out.append([s,base64.b64encode(np.round(r/s).astype('<i2').tobytes()).decode()])
    return dict(x=X0,y=Y0,step=STEP,nx=NX,ny=NY,k=K,cx=CX,fields=out)

def comps(src):
    """每帧 K 个起伏读数（毫米）。"""
    return np.load(src/'expression.npz')['pca'].astype(float)@np.load(FILE)['read']

if __name__=='__main__':
    build();d=np.load(FILE)
    for name in CLIPS:print(name,np.percentile(comps(shared.RUN/name),[1,50,99],axis=0).round(1).tolist())
