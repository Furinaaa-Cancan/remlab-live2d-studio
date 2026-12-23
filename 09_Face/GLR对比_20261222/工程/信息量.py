"""不看算法，只看点里有没有这个信息：原始点直接量，和标准答案比。MediaPipe 478 点 ／ 它的 52 个读数 ／ GLR 729 点"""
import sys,json;import 毫米 as Q,求动作 as S,numpy as np
T='_tmp/';H=Q.H
MB=dict(L=(300,293,334,296,336,276,283,282,295,285),R=(70,63,105,66,107,46,53,52,65,55));X0=S.GP.T[S.IX];I=S.IN;lip=np.flatnonzero(I('upper_lip')|I('lower_lip'));gR,gL=lip[X0[lip,0].argmin()],lip[X0[lip,0].argmax()]
def canon(d):                                            # 和 live.js 的 canonical 一样：去掉头的转动和远近，换成毫米
    out=[]
    for r in d:
        p=np.array(r['pts']).reshape(-1,3)*[r['w'],-r['h'],-r['w']];M=np.array(r['mat']).reshape(4,4).T[:3,:3];M=M/np.cbrt(np.linalg.det(M));q=(p-p[168])@M;out.append(q*89.4/np.linalg.norm(q[33]-q[263]))
    return np.array(out)
def raw(k):
    p='weak/' if k[0]=='p' else 'tongue/';d=json.load(open(T+p+k+'.json'));C=canon(d);Dm=C-np.median(C[5:45],0);bs=lambda n:(lambda a:a-np.median(a[5:45]))(np.array([r['bs'][n] for r in d]));RG=[6,197,195,168,133,362,33,263];y=Dm[:,:,1]-Dm[:,RG,1].mean(1,keepdims=True)
    z=np.load(H/f'数据/{k}.npz')['pts'].astype(float);o=np.load(H/f'数据/{k}_动作.npz');R=o['R'];P0=S.T+np.einsum('i,ijk->jk',o['id'],S.S);J=np.flatnonzero(I('nose_region')|I('ears')|I('forehead_region'));q=S.start(z[0]);G=np.zeros((len(z),729))
    for i in range(len(z)):
        for _ in range(3):uv,J6,_,_=S.jac(P0[J],q,float(o['far']));A=J6.reshape(-1,6);q=S.move(q,np.linalg.solve(A.T@A+1e-6*np.eye(6),A.T@(z[i][J]-uv).ravel()))
        G[i]=-(z[i]-S.project(P0,q,float(o['far']))[0])[:,1]/q['s']
    G-=np.median(G[5:45],0);b=lambda s:np.flatnonzero(I('left_brow_region' if s=='L' else 'right_brow_region'))
    return {'嘴角差':(y[:,291]-y[:,61],bs('mouthSmileLeft')-bs('mouthSmileRight')-bs('mouthFrownLeft')+bs('mouthFrownRight'),G[:,gL]-G[:,gR]),'眉差':(y[:,MB['L']].mean(1)-y[:,MB['R']].mean(1),bs('browOuterUpLeft')-bs('browOuterUpRight')-bs('browDownLeft')+bs('browDownRight'),G[:,b('L')].mean(1)-G[:,b('R')].mean(1)),
      '嘴角均':(y[:,[291,61]].mean(1),bs('mouthSmileLeft')+bs('mouthSmileRight')-bs('mouthFrownLeft')-bs('mouthFrownRight'),(G[:,gL]+G[:,gR])/2),'眉均':(y[:,MB['L']+MB['R']].mean(1),bs('browOuterUpLeft')+bs('browOuterUpRight')-bs('browDownLeft')-bs('browDownRight')+bs('browInnerUp'),(G[:,b('L')].mean(1)+G[:,b('R')].mean(1))/2)}
c=lambda a,b:np.corrcoef(a,b)[0,1]
for name,ks in(('普通',('p0','p1','p2')),('单边',('d0','d1','d2')),('转头',('t0','t1','t2'))):
    A={}
    for k in ks:
        (t,a,g),_,n=Q.load(k);r=raw(k);tr={'嘴角差':t['嘴角高 左']-t['嘴角高 右'],'眉差':t['眉头高 左']+t['眉尾高 左']-t['眉头高 右']-t['眉尾高 右'],'嘴角均':(t['嘴角高 左']+t['嘴角高 右'])/2,'眉均':(t['眉头高 左']+t['眉尾高 左']+t['眉头高 右']+t['眉尾高 右'])/4};tr['眉差']=tr['眉差']/2
        for m in r:A.setdefault(m,[]).append((tr[m][50:n],*[v[50:n] for v in r[m]]))
    for m,L in A.items():
        t,a,b,g=(np.concatenate([l[i] for l in L]) for i in range(4));print(name,m,'相关  478点 %.2f  52读数 %.2f  GLR %.2f   跟随 478点 %.2f GLR %.2f'%(c(t,a),c(t,b),c(t,g),t@a/(t@t),t@g/(t@t)))
