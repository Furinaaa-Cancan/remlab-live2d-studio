"""两段别人的视频（只拿来考误触发，不进训练、不进画面）：每 3 帧算一次谷歌的点。写 sota/vid_r1.bin/.json"""
import sys,json,cv2,numpy as np,onnxruntime as ort;from GLR特征 import warp,Q,S;T=S[:-3];VD='../02_Source/tracking_tests/video/'
n=sys.argv[1];z=np.load(S+f'vid_{n}.npz');R=json.load(open(T+f'tongue/{n}.json'));at={int(i):k for k,i in enumerate(z['i'])};c=cv2.VideoCapture(VD+dict(r1='face_test.mp4',r2='face_test2.mp4')[n]);o=ort.SessionOptions();o.intra_op_num_threads=1;s=ort.InferenceSession(Q+'glr_s.onnx',o,providers=['CPUExecutionProvider']);O=[];K=[];i=0
while i<len(R):
    ok,f=c.read()
    if not ok:break
    if i in at and R[i]:h,w=f.shape[:2];p=s.run(None,{'image':warp(f[...,::-1],R[i]['pts'],w,h).transpose(2,0,1)[None].astype(np.float32)})[0][0];e=z['e'][at[i]];O.append(np.r_[e if e.ndim==1 else e[0],p.ravel()]);K.append(i)
    i+=1
np.array(O,np.float32).tofile(Q+f'vid_{n}.bin');json.dump(K,open(Q+f'vid_{n}.json','w'));print(n,len(K),O[0].shape)
