"""把 MediaPipe 478 点转回正脸坐标，量出内唇开口、宽度、嘴角，作为 GNM 之外的独立参照。"""
import shared
import numpy as np
UP=[78,191,80,81,82,13,312,311,310,415,308]
LO=[78,95,88,178,87,14,317,402,318,324,308]
OUTU=[61,185,40,39,37,0,267,269,270,409,291]
OUTL=[61,146,91,181,84,17,314,405,321,375,291]
def load(name):
    d=np.load(shared.RUN/f'核对/landmarks_{name}.npz')
    P=d['pts'].astype(float);M=d['mat'].reshape(-1,4,4).transpose(0,2,1).astype(float)
    ok=np.isfinite(P[:,0,0])
    R=M[:,:3,:3];s=np.cbrt(np.abs(np.linalg.det(np.where(ok[:,None,None],R,np.eye(3)))))
    R=R/s[:,None,None]
    Q=P*[1,-1,-1]                       # 图像 y 向下、z 向里 -> 与头部矩阵同向
    Q=Q-Q[:,[168]]
    Q=np.einsum('tji,tkj->tki',R,Q)     # R^-1
    unit=np.linalg.norm(Q[:,33]-Q[:,263],axis=1)   # 两外眼角
    Q=Q/unit[:,None,None]*90            # 近似毫米
    Q[...,1]*=-1                        # y 向下
    return ok,Q,d['bs'],[str(n) for n in d['names']]
def lips(Q):
    """镜像到画面方向（与 GNM 一致），返回 内唇上/下、嘴角。"""
    u=Q[:,UP];l=Q[:,LO]
    return u,l
