"""真实三维脸：读相机和网格，投到照片上，找出 478 个识别点各对应网格上哪个点"""
import numpy as np,json,os,glob,re
S='_tmp/mf/'
def krt(q):
    L=[l.split() for l in open(S+f'meta/{q}_KRT') if l.strip()];C={};i=0
    while i+8<=len(L):
        C[L[i][0]]=(np.array(L[i+1:i+4],float),np.array(L[i+5:i+8],float));i+=8
    return C
def mesh(q,f):
    V=np.fromfile(S+f'mesh/{q}_{f}.bin',np.float32).reshape(-1,3).astype(float);T=np.loadtxt(S+f'mesh/{q}_{f}.txt');return V,T
def faces():
    o=S+'tri.npy'
    if not os.path.exists(o):
        import sys;sys.path.insert(0,S);from tarhop import Tar
        t=Tar(re.findall(r'identities/([^"]+tracked_mesh--E001[^"]+)"',open(S+'6795937.html').read())[0])
        while 1:
            h=t.step()
            if h[0].endswith('.obj'):b=t.get(h[1],h[2]).decode();break
        F=[[int(x.split('/')[0])-1 for x in l.split()[1:]] for l in b.splitlines() if l.startswith('f ')];np.save(o,np.array([[a[0],a[i],a[i+1]] for a in F for i in range(1,len(a)-1)]))
    return np.load(o)
def cam(V,T,KR):
    K,R=KR;w=V@T[:,:3].T+T[:,3];return w@R[:,:3].T+R[:,3]
def proj(V,T,KR,det=True):
    c=cam(V,T,KR);p=c@KR[0].T;p=p[:,:2]/p[:,2:]
    return (p*.36+[251,0] if det else p),c[:,2]
def normals(V,F):
    n=np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]]);N=np.zeros_like(V);[np.add.at(N,F[:,i],n) for i in range(3)];return N/(np.linalg.norm(N,axis=1,keepdims=True)+1e-9)
