"""真人说话的片段里，贴上同一个人的舌头（同色、长短会变），做成连续的一段，拿来考「没教」和「教过」。只考，不进训练。"""
import sys,json,base64,numpy as np,torch,cv2
T='_tmp/';sys.path.insert(0,T+'tongue');from look import lab2rgb
to=lambda c:np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4);fro=lambda c:np.where(c<=.0031308,12.92*c,1.055*np.maximum(c,1e-6)**(1/2.4)-.055);Z=[np.load(T+f'tongue/set/s{k}.npz') for k in(101,122,143)];SM=[]
def make(n,k):
    r=np.random.default_rng(k);R=json.load(open(T+f'tongue/{n}.json'));N=len(R);z=Z[k%3];y=z['y'];good=[i for i in range(len(y)) if y[i][0]>.4 and y[i][2]>300 and abs(y[i][1])<.35];ab=(r.uniform(18,32),r.uniform(5,16));br=r.uniform(.8,1.12);seg=[(int(N*.18),int(N*.32)),(int(N*.45),int(N*.6)),(int(N*.76),int(N*.93))];out=[]
    pick=[good[i] for i in r.integers(0,len(good),3)]
    for i,m in enumerate(R):
        o=None if not m or not m['mouth'] else dict(P={},w=92,h=116,b=m['mouth']['b']);s=next((j for j,(a,b) in enumerate(seg) if a<=i<b),None)
        if o and s is not None:
            P=m['mouth']['P'];a=np.frombuffer(base64.b64decode(o['b']),np.uint8).reshape(116,92,3)/255.;q=pick[s];b=z['B'][q]/255.;t=b[2];ys,xs=np.where(t>.5);a0,b0=seg[s];g=min(1,(i-a0+1)/6,(b0-i)/6);M=np.float32([[1,0,P['13'][0]-np.median(xs[ys<ys.min()+4])],[0,g,P['13'][1]+1.5-ys.min()*g]]);w=lambda v:cv2.warpAffine(v.astype(np.float32),M,(92,116));t=cv2.GaussianBlur(w(t),(0,0),.8)[...,None]
            L=to(a);sk=np.median([L[int(np.clip(P[e][1],2,113)),int(np.clip(P[e][0],2,89))] for e in('200','205','425','176')],0);lum=float(sk@[.21,.72,.07]);c=lab2rgb(torch.tensor([[60.,*ab]]).view(1,3,1,1)).numpy().reshape(3);c=c/(c@[.21,.72,.07])*lum*br;v=np.clip(fro(L*(1-t)+t*(c*(.55+.6*w(b[6]))[...,None]+.25*w(b[7])[...,None]*lum))+r.normal(0,.006,a.shape),0,1);o['b']=base64.b64encode((v*255).astype(np.uint8).tobytes()).decode()
            if (i-a0)==(b0-a0)//2:SM.append(v)
        out.append(o and dict(mouth=o,mat=m['mat']))
    json.dump(dict(rows=out,seg=seg),open(T+f'tongue/person_{n}_{k}.json','w'))
for n in('t2','t1','own'):
    for k in range(4):make(n,k)
A=[(cv2.resize(s,None,fx=2,fy=2)*255).astype(np.uint8)[...,::-1] for s in SM];cv2.imwrite(T+'tongue/person.jpg',np.vstack([np.hstack(A[k:k+12]) for k in range(0,36,12)]))
