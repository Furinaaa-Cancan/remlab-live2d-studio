"""把舌头贴到真人的嘴上考一考（只考，不存图、不进训练）。python3 semi.py 模型 [看图]"""
import sys,json,base64,glob,numpy as np,torch,cv2
T='_tmp/';sys.path.insert(0,T+'tongue');from net import *;from look import lab2rgb
net=Net();net.load_state_dict(torch.load(T+f'tongue/{sys.argv[1]}.pt'));net.eval();r=np.random.default_rng(4);torch.manual_seed(4);Z=np.load(T+'tongue/set/s122.npz');good=[i for i in range(len(Z['y'])) if Z['y'][i][0]>.35 and Z['y'][i][2]>250];sh=[];S={}
to=lambda c:np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4);fro=lambda c:np.where(c<=.0031308,12.92*c,1.055*np.maximum(c,1e-6)**(1/2.4)-.055)
for n in ('t2','t1','own'):
    R=json.load(open(T+f'tongue/{n}.json'));X=[];Y=[];LN=[]
    for i in range(0,len(R),6):
        if not R[i]:continue
        m=R[i]['mouth'];a=np.frombuffer(base64.b64decode(m['b']),np.uint8).reshape(116,92,3)/255.;q=good[r.integers(len(good))];b=Z['B'][q]/255.;t=b[2];ys,xs=np.where(t>.5);P=m['P'];M=np.float32([[1,0,P['13'][0]-np.median(xs[ys<ys.min()+4])],[0,1,P['13'][1]+1.5-ys.min()]]);w=lambda z:cv2.warpAffine(z.astype(np.float32),M,(92,116));t=cv2.GaussianBlur(w(t),(0,0),.8)[...,None]
        L=to(a);sk=np.median([L[int(np.clip(P[k][1],2,113)),int(np.clip(P[k][0],2,89))] for k in('200','205','425','176')],0);lum=float(sk@[.21,.72,.07]);c=lab2rgb(torch.tensor([[60.,r.uniform(20,32),r.uniform(6,16)]]).view(1,3,1,1)).numpy().reshape(3);c=c/(c@[.21,.72,.07])*lum*r.uniform(.8,1.1)
        shade=.55+.6*w(b[6]);o=L*(1-t)+t*(c*shade[...,None]+.25*w(b[7])[...,None]*lum);o=np.clip(fro(o)+r.normal(0,.008,o.shape),0,1);X+=[a,o];Y+=[0,1];LN+=[0,Z['y'][q][0]];
        if len(sh)<44 and i%18==0:sh.append(o)
    with torch.no_grad():o=net(prep(torch.from_numpy(np.stack(X).transpose(0,3,1,2)).float())).numpy()
    Y=np.array(Y);p=o[:,0];print(n,'没舌头 中位 %.1f 95%% %.1f　贴了舌头 中位 %.1f 5%% %.1f　认出 %.0f%%　误认 %.0f%%　长度差 %.2f'%(np.median(p[Y==0]),np.percentile(p[Y==0],95),np.median(p[Y==1]),np.percentile(p[Y==1],5),100*(p[Y==1]>0).mean(),100*(p[Y==0]>0).mean(),np.abs(o[Y==1,1]-np.array(LN)[Y==1]).mean()))
if len(sys.argv)>2:sh=[(cv2.resize(s,None,fx=2.2,fy=2.2)*255).astype(np.uint8)[...,::-1] for s in sh[:33]];cv2.imwrite(sys.argv[2],np.vstack([np.hstack(sh[k:k+11]) for k in range(0,len(sh)//11*11,11)]))
