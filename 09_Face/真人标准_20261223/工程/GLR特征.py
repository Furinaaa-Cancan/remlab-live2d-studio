"""每张照片用网页里同样的取图方式（按两眼连线转正、贴脸外扩 20%、448 见方）跑一遍 GLR 小模型，只跑一遍。写 sota/g_人.npz：p（裁图里的像素坐标）、v（把握）、k。可重复跑，只补没跑过的"""
import sys,json,glob,os,time,numpy as np,cv2,onnxruntime as ort;from 跑对手 import load,S;Q=S.replace('/mf/','/sota/')
def warp(rgb,pts,w,h,n=448,m=1.2,j=(0,0,1,0)):           # j：故意取偏一点——左右、上下、大小、歪
    P=np.array(pts).reshape(-1,3)[:468,:2]*[w,h];a=np.arctan2(*(P[263]-P[33])[::-1])+j[3];c,s=np.cos(a),np.sin(a);r=P@np.array([[c,-s],[s,c]]);lo,hi=r.min(0),r.max(0);k=n/((hi-lo).max()*m*j[2]);o=(lo+hi)/2+(hi-lo)*np.array(j[:2]);M=np.array([[k*c,k*s,n/2-k*o[0]],[-k*s,k*c,n/2-k*o[1]]],np.float32);return cv2.warpAffine(rgb,M,(n,n),flags=cv2.INTER_AREA if k<1 else cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT)
if __name__=='__main__':
    o=ort.SessionOptions();o.intra_op_num_threads=1;s=ort.InferenceSession(Q+'glr_s.onnx',o,providers=['CPUExecutionProvider'])
    for q in (sys.argv[1].split(',') if len(sys.argv)>1 else [os.path.basename(f)[4:-5] for f in sorted(glob.glob(S+'pts_[0-9]*.json'))]):
        R=json.load(open(S+f'pts_{q}.json'));f=Q+f'g_{q}.npz';old=dict(np.load(f)) if os.path.exists(f) else {};had=set(map(str,old.get('k',[])));K=[k for k in R if R[k] and k not in had and os.path.exists(S+f'img/{k}.png')];t=time.time()
        if not K:continue
        p,v,p2=[],[],[];rng=np.random.default_rng(len(had))
        for k in K:
            im=load(k);go=lambda x:s.run(None,{'image':x.transpose(2,0,1)[None].astype(np.float32)})[:2];a,b=go(warp(im,R[k]['pts'],R[k]['w'],R[k]['h']));p.append(a[0]);v.append(b[0,:,0])
            # 再来一张「普通摄像头」的：取偏一点、糊一点、暗一点、有噪点。练的时候用，考的时候不用
            x=warp(im,R[k]['pts'],R[k]['w'],R[k]['h'],j=(rng.normal(0,.02),rng.normal(0,.02),np.exp(rng.normal(0,.05)),rng.normal(0,.04))).astype(np.float32);x=255*(x/255)**np.exp(rng.normal(0,.25))*np.exp(rng.normal(0,.12,3));c=int(rng.choice([120,160,220,300]));x=cv2.resize(cv2.resize(x,(c,c),interpolation=cv2.INTER_AREA),(448,448))+rng.normal(0,rng.uniform(0,7),x.shape);p2.append(go(np.clip(x,0,255))[0][0])
        n=dict(p=np.array(p,np.float32),v=np.array(v,np.float32),p2=np.array(p2,np.float32),k=np.array(K));np.savez(f,**({a:np.concatenate([old[a],n[a]]) for a in n} if old else n));print(q,len(K),round(time.time()-t),'秒',flush=True)
