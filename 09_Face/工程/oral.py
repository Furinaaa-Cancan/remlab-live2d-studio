"""三维头的口腔：下颌刚性转动，舌头是一条有中线的软体。

GNM 只告诉我们舌头想伸多长、往哪偏；怎么走由口腔决定：
从舌根沿口底向前，抬过下切牙，越过下唇，再贴着下巴垂下去。这样不会穿牙，也不会和嘴断开。
坐标：毫米，x 向人的左侧，y 向上，z 向外（GNM 原始坐标）。"""
import shared
import numpy as np
import gnm_pose as GP
T,B,G=GP.T,GP.B,GP.G
TONGUE=G['tongue'];LOW=G['lower_teeth_and_gums'];Z0,Z1=48.2,117.9
NS=11;SS=np.linspace(0,1,NS)                                  # 中线取 11 个点
CUTS=((np.linspace(52,118,8)[:-1]+np.linspace(52,118,8)[1:])/2-Z0)/(Z1-Z0)      # 右边桑多涅用的 7 段
_v=T[TONGUE];_s=(_v[:,2]-Z0)/(Z1-Z0)
def _sect(f):return np.array([f(_v[abs(_s-s)<(.06 if .05<s<.95 else .08)]) for s in SS])
MID=_sect(lambda v:(v[:,1].max()+v[:,1].min())/2);HALF=_sect(lambda v:np.ptp(v[:,1])/2);WIDE=_sect(lambda v:np.ptp(v[:,0])/2)
_lip=np.array([i for i in G['lower_lip'] if abs(T[i,0])<4])
def sm(a,b,v):t=np.clip((np.asarray(v,float)-a)/(b-a),0,1);return t*t*(3-2*t)

def rigid(P,Q):
    a,b=P.mean(0),Q.mean(0);u,_,v=np.linalg.svd((P-a).T@(Q-b));d=np.sign(np.linalg.det(v.T@u.T));R=v.T@np.diag([1,1,d])@u.T;return R,b-R@a
def curve(K,n=160):
    """过控制点的平滑曲线，再按弧长等分。"""
    K=np.array(K);K=np.concatenate([[2*K[0]-K[1]],K,[2*K[-1]-K[-2]]]);o=[]
    for i in range(1,len(K)-2):
        t=np.linspace(0,1,24,endpoint=False)[:,None];a,b,c,d=K[i-1:i+3];o.append(.5*(2*b+(c-a)*t+(2*a-5*b+4*c-d)*t**2+(3*b-a-3*c+d)*t**3))
    P=np.concatenate(o+[K[-2:-1]])
    for _ in range(3):P[1:-1]=(P[:-2]+2*P[1:-1]+P[2:])/4
    l=np.r_[0,np.cumsum(np.linalg.norm(np.diff(P,axis=0),axis=1))];return l,P
def along(l,P,a):
    """弧长 a 处的点；超出末端沿切线延长。"""
    a=np.asarray(a,float);e=P[-1]-P[-4];e/=np.linalg.norm(e);q=np.stack([np.interp(a,l,P[:,k]) for k in range(3)],-1);return q+np.maximum(0,a-l[-1])[...,None]*e

def rig(E):
    """系数 -> 每帧的下颌转动、舌头中线、宽度和厚度倍率。"""
    E=np.asarray(E,float);n=len(E);J=np.zeros((n,12));C=np.zeros((n,NS,3));W=np.zeros((n,NS));H=np.zeros((n,NS))
    low=np.einsum('te,ejk->tjk',E,B[:,LOW])+T[LOW];lip=np.einsum('te,ejk->tjk',E,B[:,_lip])+T[_lip]
    tip=np.einsum('te,ejk->tjk',E,B[:,GP.tip]).mean(1);tz=T[GP.tip,2].mean()+tip[:,2]
    out=np.clip((tz-lip[:,:,2].max(1)+3)/27,0,1.25);side=np.clip(tip[:,0]/15,-1.15,1.15)
    rest=np.stack([0*SS,MID,Z0+SS*(Z1-Z0)],1)
    for i in range(n):
        R,t=rigid(T[LOW],low[i]);J[i]=np.r_[R.ravel(),t];p=out[i]
        tooth=R@[0,232.3,123.8]+t;gap=230.3-tooth[1];op=sm(2,14,gap)
        # 张嘴时舌面放平、往口底沉，露出后面的喉咙
        flat=rest.copy();flat[:,1]-=op*(5.5*(1-SS)+3.*np.sin(np.pi*SS));flat=flat@R.T+t
        top=lip[i][lip[i][:,1].argmax()];front=lip[i][:,2].max();h=min(3.1,max(1.9,.5*gap-.5))
        # 越过下牙和下唇的路线
        way=[flat[0],flat[4]+[0,1.5,0],flat[7]+[0,2.5,0],[0,max(tooth[1]+h+.5,flat[7][1]),tooth[2]-6],[0,max(tooth[1],top[1])+h+.7,tooth[2]+2],[0,top[1]+h+.2,front-1.],
             [0,top[1]-2.8,front+h+1.2],[0,top[1]-11,front+h+2.6],[0,top[1]-22,front+h+1.2],[0,top[1]-34,front+h-2.]]
        l,P=curve(way);edge=l[np.linalg.norm(P-way[5],axis=1).argmin()];lr,Pr=curve(flat)
        go=sm(.02,.42,p);tipa=(1-go)*lr[-1]+go*(edge+4+27*max(0,p-.12))
        a=SS*lr[-1]+(tipa-lr[-1])*sm(.0,1.,SS)**.8*np.where(tipa>lr[-1],1,SS)
        up=sm(.0,.30,p);c=(1-up)*along(lr,Pr,np.minimum(a,lr[-1]))+up*along(l,P,a)
        # 偏向一边：只有越过下牙的部分往旁边弯
        b=np.clip((a-(edge-9))/max(6,tipa-edge+9),0,1);c[:,0]+=side[i]*14*b**1.7*sm(.2,.7,p)
        C[i]=c;W[i]=1-.22*up*sm(.2,.6,SS)*(1-sm(.62,.95,SS))+.16*up*sm(.72,.95,SS)-.10*op*(1-up)
        thin=np.where(HALF>1,np.minimum(1,(h+.6*sm(edge+1,edge+9,a))/np.maximum(HALF,1)),1)
        H[i]=(1-up*sm(.3,.62,SS))*(1-.42*op)+up*sm(.3,.62,SS)*thin
    return dict(jaw=J,line=C,wide=W,thick=H,out=out)
def mesh(ids):
    """给浏览器：哪些点属于下牙、舌头，以及舌头每个点在中线坐标里的位置。"""
    at=lambda g:np.flatnonzero(np.isin(ids,g))
    k=at(TONGUE);v=T[ids[k]];s=np.clip((v[:,2]-Z0)/(Z1-Z0),0,1);b=v[:,1]-np.interp(s,SS,MID)
    # 舌底比舌面窄，伸出来时才不会多出一圈台阶
    a=v[:,0]*(1-.42*sm(-.1,.9,-b/np.interp(s,SS,HALF))*sm(.3,.55,s))
    return dict(low=at(LOW).tolist(),tongue=k.tolist(),s=np.round(s,4).tolist(),a=np.round(a,2).tolist(),b=np.round(b,2).tolist())
if __name__=='__main__':
    print('中线高',MID.round(1),'半厚',HALF.round(1),'半宽',WIDE.round(1))
