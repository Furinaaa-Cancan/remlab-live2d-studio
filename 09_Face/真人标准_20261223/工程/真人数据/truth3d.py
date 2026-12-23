"""真实三维脸 → 24 个读数（毫米，减掉本人放松时的样子）。左右都按本人的左右。python3 truth.py 检查"""
import numpy as np,json,glob,os,collections,sys
import tru;S=tru.S;F=tru.faces()
REF=np.fromfile(S+'meta/6795937_vert_mean.bin',np.float32).reshape(-1,3).astype(float)
def build():
    M=np.stack([np.fromfile(f,np.float32).reshape(-1,3) for f in sorted(glob.glob(S+'mesh/[0-9]*.bin')) if os.path.getsize(f)==87672][:300]).astype(float);V=np.median(M,0)
    E=np.unique(np.sort(np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]),1),axis=0);l=np.linalg.norm(M[:,E[:,0]]-M[:,E[:,1]],axis=2);mid=(V[E[:,0]]+V[E[:,1]])/2;big=M[np.argmax(np.ptp(M[:,[3363,4053]],1)[:,1])]
    R={}
    def split(k,P):
        up,lo=set(),set()
        for a,b in E[k]:
            if P[a,1]<P[b,1]:a,b=b,a
            up.add(a);lo.add(b)
        both=up&lo;return sorted(up-both),sorted(lo-both)
    k=(np.percentile(l,99,0)-np.percentile(l,1,0)>18)&(np.linalg.norm(mid-[0,-30,48],axis=1)<30);R['唇上'],R['唇下']=split(k,big)
    for s,c in(('右',-33),('左',33)):
        k=(np.median(l,0)>7)&(np.linalg.norm(mid[:,:2]-[c,32],axis=1)<13)&(mid[:,2]>10);R['睑上'+s],R['睑下'+s]=split(k,V)
    mp=np.load(S+'map478.npy');R['mp']=mp;return V,R
def patch(V,c,r):return np.where(np.linalg.norm(V-V[c],axis=1)<r)[0]
if not os.path.exists(S+'sets.npz') or '重建' in sys.argv:
    V,R=build();np.savez(S+'sets.npz',V=V,**{k:np.array(v) for k,v in R.items()})
Z=np.load(S+'sets.npz');V0=Z['V'];mp=Z['mp']
mid=lambda I,w=.34:np.array([i for i in I if abs(V0[i,0]-np.mean([V0[I,0].min(),V0[I,0].max()]))<w*np.ptp(V0[I,0])/1.])
LU,LD=mid(Z['唇上'],.2),mid(Z['唇下'],.2);EU={s:mid(Z['睑上'+s],.3) for s in'右左'};ED={s:mid(Z['睑下'+s],.3) for s in'右左'}
MIR=lambda c:int(np.argmin(np.linalg.norm(V0-V0[c]*[-1,1,1],axis=1)))
def sided(r_pts,rad):                                  # 右边的点，左边取镜像位置
    a=np.unique(np.concatenate([patch(V0,c,rad) for c in r_pts]));b=np.unique(np.concatenate([patch(V0,MIR(c),rad) for c in r_pts]));return {'右':a,'左':b}
BI=sided([mp[55],mp[107]],5);BO=sided([mp[46],mp[70]],5);CO=sided([mp[61]],3);CH=sided([int(np.argmin(np.linalg.norm(V0-[-42,-32,28],axis=1)))],11);AL=sided([mp[48]] ,4);CK=sided([int(np.argmin(np.linalg.norm(V0-[-38,2,42],axis=1)))],8)
STAB=np.where((V0[:,1]>52)&(V0[:,1]<95)&(V0[:,2]<25)&(V0[:,2]>-70)|((np.abs(V0[:,0])<9)&(V0[:,1]>14)&(V0[:,1]<30)&(V0[:,2]>40)))[0]
N0=tru.normals(V0,F);UPO,LOO=patch(V0,mp[0],3),patch(V0,mp[17],3);CHIN=patch(V0,mp[152],7);RIM=np.r_[LU,LD]
def align(P,Q):
    a,b=P[STAB],Q[STAB];w=np.ones(len(a))
    for _ in range(6):
        ma,mb=np.average(a,0,w),np.average(b,0,w);U,_,Vt=np.linalg.svd(((a-ma)*w[:,None]).T@(b-mb));d=np.diag([1,1,np.sign(np.linalg.det(Vt.T@U.T))]);R=Vt.T@d@U.T;r=np.linalg.norm((a-ma)@R.T+mb-b,axis=1);w=1/(1+(r/max(.3,np.median(r)))**2)
    return (P-ma)@R.T+mb
def read(P,Q):
    """P 这一帧，Q 本人放松"""
    P=align(P,Q);D=P-Q;o={};m=lambda I,k:D[I,k].mean()
    for s in'右左':
        sg=-1 if s=='右' else 1
        o['眉头 '+s]=m(BI[s],1);o['眉尾 '+s]=m(BO[s],1);o['上睑 '+s]=m(EU[s],1);o['下睑 '+s]=m(ED[s],1);o['睁眼 '+s]=o['上睑 '+s]-o['下睑 '+s]
        o['嘴角高 '+s]=m(CO[s],1);o['嘴角外 '+s]=sg*m(CO[s],0);o['腮鼓 '+s]=(D[CH[s]]*N0[CH[s]]).sum(1).mean();o['鼻翼 '+s]=m(AL[s],1);o['颧 '+s]=m(CK[s],1)
    o['张嘴']=m(LU,1)-m(LD,1);o['上唇']=m(LU,1);o['下唇']=m(LD,1);o['唇前后']=m(np.r_[UPO,LOO],2);o['上唇厚']=m(UPO,1)-m(LU,1);o['下唇厚']=m(LD,1)-m(LOO,1);o['下巴落']=-m(CHIN,1);o['下巴歪']=m(CHIN,0);o['嘴歪']=(D[CO['右'],0].mean()+D[CO['左'],0].mean())/2
    return o
NAMES=None
def table():
    """{人: {帧: 读数}}，放松样子取自己 E001 的中位"""
    fr=collections.defaultdict(dict)
    for f in glob.glob(S+'img/*.png'):
        n=os.path.basename(f)
        if not n.startswith('._'):q,e,c,i=n[:-4].split('_');fr[q][i]=e
    O={}
    for q,I in fr.items():
        L={}
        for i in I:
            b=S+f'mesh/{q}_{i}.bin'
            if os.path.exists(b) and os.path.getsize(b)==87672:L[i]=np.fromfile(b,np.float32).reshape(-1,3).astype(float)
        c=[i for i in L if I[i]=='E001']
        if not c:continue
        Q=np.median([align(L[i],L[c[0]]) for i in c],0);O[q]={i:dict(e=I[i],**read(L[i],Q)) for i in L}
    return O
if __name__=='__main__':
    print({k:len(v) for k,v in(('唇上',LU),('唇下',LD),('睑上右',EU['右']),('睑下右',ED['右']),('睑上左',EU['左']),('睑下左',ED['左']),('眉头',BI['右']),('腮',CH['右']),('稳',STAB))})
    T=table();ks=[k for k in next(iter(next(iter(T.values())).values())) if k!='e'];by=collections.defaultdict(list)
    for q in T:
        for i,r in T[q].items():by[r['e']].append([r[k] for k in ks])
    want=['E001','E057','E058','E059','E021','E009','E012','E011','E019','E035','E024','E036','E005','E003'];print('平均毫米'.ljust(6),*[e.rjust(6) for e in want if e in by])
    for j,k in enumerate(ks):print(k.ljust(7,'　')[:7],*[f'{np.mean(by[e],0)[j]:6.1f}' for e in want if e in by],' 放松时来回',round(float(np.abs(np.array(by['E001'])[:,j]).mean()),2))
