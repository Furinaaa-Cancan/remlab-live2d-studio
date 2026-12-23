"""真人片段，没有标准答案，用苹果自带的人脸识别当裁判（两边都没用过它）。看相关、抖动。画面不保存。
三种来源都换算到同一把尺：两外眼角连线摆平，除以额头到下巴的长度，再乘 180 毫米。"""
import json,sys;from pathlib import Path
import 求动作 as S,numpy as np
from scipy.stats import spearmanr
from scipy.ndimage import median_filter
H=S.H.parent;T=Path('_tmp');X0=S.GP.T[S.IX]        # 原始毫米
I=S.IN;near=lambda mask,x,y,n=1:(lambda k:k[np.argsort(np.hypot(X0[k,0]-x,X0[k,1]-y))[:n]])(np.flatnonzero(mask))
def gl():                                                    # 在三维头上按位置挑出对应的点
    u,l=I('upper_lip'),I('lower_lip');mid=lambda m:np.flatnonzero(m&(abs(X0[:,0])<6));U=mid(u);L=mid(l)
    iu=U[X0[U,1]<=np.median(X0[U,1])];il=L[X0[L,1]>=np.median(X0[L,1])];cl=np.flatnonzero(u|l);R=cl[X0[cl,0].argmin()];Lc=cl[X0[cl,0].argmax()]
    return iu,il,R,Lc
MP=dict(eyeR=(33,133,159,145,158,153),eyeL=(263,362,386,374,385,380),browR=(70,63,105,66,107,46,53,52,65,55),browL=(300,293,334,296,336,276,283,282,295,285))
def axes(a,b):e=(b-a)/np.linalg.norm(b-a,axis=1)[:,None];return e,np.c_[-e[:,1],e[:,0]]
dot=lambda a,b:(a*b).sum(-1)
def main(k,cut):
    R=json.load(open(T/f'tongue/r{k}.json'));V=json.load(open(T/f'vis_t{k}.json'));z=np.load(H/f'数据/r{k}.npz');g=z['pts'].astype(float);n=min(len(R),len(V),len(g));ok=np.array([bool(R[i]) and bool(V[i]) for i in range(n)]);ok[:5]=0
    m=np.array([np.array(R[i]['pts']).reshape(-1,3)[:,:2]*[R[i]['w'],R[i]['h']] if R[i] else np.full((478,2),np.nan) for i in range(n)]);g=g[:n]
    ex,ey=axes(m[:,33],m[:,263]);face=np.linalg.norm(m[:,10]-m[:,152],axis=1);f=180/face                   # 三家共用同一套坐标轴和尺，差别只剩点本身
    v=lambda key,i:np.array(V[i][key]);out={}
    def vis(fn):
        o=np.full(n,np.nan)
        for i in np.flatnonzero(ok):o[i]=fn(i)
        return o
    def lipv(i):
        q=v('inner',i);y=q@ey[i];x=q@ex[i];o=np.sort(y[np.argsort(x)[1:-1]]);return (o[-2:].mean()-o[:2].mean())*f[i]
    iu,il,cR,cL=gl();G=lambda ix,e:dot(g[:,np.atleast_1d(ix)].mean(1),e)
    out['开口']=(vis(lipv),(dot(m[:,[87,14,317]].mean(1),ey)-dot(m[:,[82,13,312]].mean(1),ey))*f,(G(il,ey)-G(iu,ey))*f)
    out['嘴宽']=(vis(lambda i:np.ptp(v('outer',i)@ex[i])*f[i]),dot(m[:,291]-m[:,61],ex)*f,dot(g[:,cL]-g[:,cR],ex)*f)
    def tv(i):q=v('outer',i);x=q@ex[i];return ((q[x.argmax()]-q[x.argmin()])@ey[i])*f[i]
    out['嘴角左右差']=(vis(tv),dot(m[:,291]-m[:,61],ey)*f,dot(g[:,cL]-g[:,cR],ey)*f)
    # 眼：上下眼皮的距离
    def eye(side,key):
        a=I('left_orbital_region' if side=='L' else 'right_orbital_region');s=1 if side=='L' else -1;c=S.GP.T[S.GP.G['left_eye' if side=='L' else 'right_eye']].mean(0)
        near_=np.flatnonzero(a&(abs(X0[:,0]-c[0])<7)&(abs(X0[:,1]-c[1])<13));up=near_[X0[near_,1]>c[1]];lo=near_[X0[near_,1]<=c[1]];up=up[np.argsort(X0[up,1])[:3]];lo=lo[np.argsort(-X0[lo,1])[:3]]
        def fv(i):q=v(key,i);y=np.sort(q@ey[i]);return (y[-2:].mean()-y[:2].mean())*f[i]
        E=MP['eye'+side];return vis(fv),(dot(m[:,[E[3],E[5]]].mean(1),ey)-dot(m[:,[E[2],E[4]]].mean(1),ey))*f,(G(lo,ey)-G(up,ey))*f
    out['眼睛左'],out['眼睛右']=eye('L','le'),eye('R','re')
    # 苹果的 left 是哪一边：看它在画面里靠哪边
    sw=np.nanmedian([v('le',i)[:,0].mean()-v('re',i)[:,0].mean() for i in np.flatnonzero(ok)[:50]])
    if sw<0:a,b=out['眼睛左'],out['眼睛右'];out['眼睛左']=(b[0],a[1],a[2]);out['眼睛右']=(a[0],b[1],b[2])
    def brow(side):
        key='lb' if (side=='L')==(sw>0) else 'rb';ek='le' if (side=='L')==(sw>0) else 're';b=np.flatnonzero(I('left_brow_region' if side=='L' else 'right_brow_region'));E=MP['eye'+side];o=np.flatnonzero(I('left_orbital_region' if side=='L' else 'right_orbital_region'));o=[o[X0[o,0].argmin()],o[X0[o,0].argmax()]]
        base=dot(m[:,list(E[:2])].mean(1),ey)
        return vis(lambda i:(base[i]-(v(key,i)@ey[i]).mean())*f[i]),(base-dot(m[:,list(MP['brow'+side])].mean(1),ey))*f,(base-G(b,ey))*f
    out['眉高左'],out['眉高右']=brow('L'),brow('R')
    print(f'真人{k}  可用 {ok.sum()} 帧       和裁判的相关 现在/GLR      抖动毫米 现在/GLR/裁判')
    for name,(a,b,c) in out.items():
        u=ok&np.isfinite(a)&np.isfinite(b);j=lambda y:np.median(abs(np.diff(np.where(u,y,np.nan),2)[u[2:]&u[1:-1]&u[:-2]]))
        print(name.ljust(6,'　'),f'{spearmanr(a[u],b[u])[0]:6.2f} {spearmanr(a[u],c[u])[0]:6.2f}      {j(b):.2f} {j(c):.2f} {j(a):.2f}')
if __name__=='__main__':
    for k in(1,2):main(k,0)
