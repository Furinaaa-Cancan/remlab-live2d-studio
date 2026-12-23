"""谷歌点里的舌头：先只用脸上那 240 个点估出头怎么转（和网页一样），转回正面，再看舌头那 29 个点离平静时走了多少。
python3 -B 舌头点.py：算好存 sota/tl2.npz"""
import json,numpy as np,学 as L,合学 as H
Q=L.Q;IX=np.array(json.load(open(Q+'ix.json')));KEEP=np.array([i for i in json.load(open(Q+'ix2.json')) if i not in set(IX.tolist())])
def move(z,p,T,w,s,k):
    """z 平静、p 现在（729×2）。返回舌头点（平均脸的尺寸，毫米级）"""
    M=H.affine(T[s],z[s],w);Mi=np.linalg.inv(M[:,:2]).T;X=T[s].copy();X[:,:2]+=(z[s]-T[s]@M[:,:3].T-M[:,3])@Mi;K=T[k].copy();K[:,:2]+=(z[k]-T[k]@M[:,:3].T-M[:,3])@Mi
    N=H.affine(X,p[s],w);return (p[k]-K@N[:,:3].T-N[:,3])@np.linalg.inv(N[:,:2]).T
if __name__=='__main__':
    d=L.data(IX);g={};MI=H.mirror_ix()
    for q in set(d['q']):z=np.load(Q+f'g_{q}.npz');g.update({str(a):(b,c,v) for a,b,c,v in zip(z['k'],z['p'],z['p2'],z['v'])})
    w=H.RW[IX];F=[];F1=[];V=[]
    for k,z in zip(d['k'],d['zg']):p,p2,v=g[str(k)];F.append(move(z,p,H.T,w,IX,KEEP));F1.append(move(z,p2,H.T,w,IX,KEEP));V.append(v[KEEP])
    mi=np.array([list(KEEP).index(MI[j]) for j in KEEP]);kk=1/np.clip(np.sqrt(np.median(V,0)),.6,3);np.savez(Q+'tl2.npz',T=np.array(F,np.float32),T1=np.array(F1,np.float32),mi=mi,kk=kk,keep=KEEP,q=d['q'],x=d['x'],same=d['same'],k=d['k']);print(len(F),np.abs(F).mean().round(2),kk.round(2)[:6],(MI[KEEP][mi]==KEEP).mean())
