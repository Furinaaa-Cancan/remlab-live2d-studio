"""三维假脸的考题（weak/*.mp4，标准答案已知）：每 3 帧算一次整脸特征和谷歌的点。python3 -B 考题特征.py d0 v0 …　写 sota/w_名.bin/.json"""
import sys,json,os,cv2,numpy as np,onnxruntime as ort;from GLR特征 import warp,Q,S;sys.path.insert(0,S);import emb;T=S[:-3];ix=np.array(json.load(open(Q+'ix.json')))
o=ort.SessionOptions();o.intra_op_num_threads=1;s=ort.InferenceSession(Q+'glr_s.onnx',o,providers=['CPUExecutionProvider'])
for n in sys.argv[1:]:
    p=next(f for f in(T+f'tongue/{n}.json',T+f'weak/{n}.json') if os.path.exists(f));R=json.load(open(p));c=cv2.VideoCapture(T+f'weak/{n}.mp4');K,B,G=[],[],[];i=0
    while i<len(R):
        ok,f=c.read()
        if not ok:break
        if i%3==0 and R[i]:h,w=f.shape[:2];G.append(s.run(None,{'image':warp(f[...,::-1],R[i]['pts'],w,h).transpose(2,0,1)[None].astype(np.float32)})[0][0][ix].ravel());B.append(emb.crop(f,R[i]['pts']));K.append(i)
        i+=1
    E=emb.feat(B);E=E[:,0] if E.ndim==3 else E;np.c_[E,np.array(G)].astype(np.float32).tofile(Q+f'w_{n}.bin');json.dump(K,open(Q+f'w_{n}.json','w'));print(n,E.shape,flush=True)
