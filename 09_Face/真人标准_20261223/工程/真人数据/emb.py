"""每张照片：情绪模型分类前的 1280 个特征（裁法和网页里 emotion_engine.js 一样），再加照镜子的一份。python3 -B emb.py 人,…"""
import sys,json,glob,os,numpy as np,cv2,onnxruntime as ort
V='./';S='_tmp/mf/'
src=open(S+'marks.py').read();exec(src[src.index('def tone'):src.index('with sample')])
o=ort.SessionOptions();o.intra_op_num_threads=2;N=ort.InferenceSession(V+'_运行/情绪模型/emotion.onnx',o,providers=['CPUExecutionProvider']);inp=N.get_inputs()[0].name
def crop(im,pts,jit=(0,0,1,0)):                      # pts: 478×3（0–1）；jit：左右、上下、大小、歪
    h,w=im.shape[:2];P=np.asarray(pts).reshape(-1,3)[:468,:2]*[w,h];a=np.arctan2(P[263,1]-P[33,1],P[263,0]-P[33,0])+jit[3];c,s=np.cos(a),np.sin(a);x=P[:,0]*c+P[:,1]*s;y=-P[:,0]*s+P[:,1]*c;x0,x1,y0,y1=x.min(),x.max(),y.min(),y.max();bw,bh=(x1-x0)*jit[2],(y1-y0)*jit[2];x0=(x0+x1)/2-bw/2+jit[0]*bw;y0=(y0+y1)/2-bh/2+jit[1]*bh
    A=np.array([[224/bw*c,224/bw*s,-224/bw*x0],[-224/bh*s,224/bh*c,-224/bh*y0]]);k=bw/224;src=im
    if k>1.6:src=cv2.GaussianBlur(im,(0,0),.38*k)
    return cv2.warpAffine(src,A,(224,224),flags=cv2.INTER_LINEAR)
def feat(B):
    x=(np.stack(B)[...,::-1].astype(np.float32)/255-[.485,.456,.406])/[.229,.224,.225];x=x.transpose(0,3,1,2).astype(np.float32);return np.concatenate([N.run(None,{inp:x[i:i+1]})[1].reshape(1,-1) for i in range(len(x))])
if __name__=='__main__':
    rng=np.random.default_rng(0)
    for q in sys.argv[1].split(','):
        R=json.load(open(S+f'pts_{q}.json'));done=np.load(S+f'emb_{q}.npz') if os.path.exists(S+f'emb_{q}.npz') else None;had=set(map(str,done['k'])) if done is not None else set();K=[k for k in R if R[k] and k not in had];E,Z,G=[],[],[]
        if not K:continue
        for k in K:
            im=cv2.imread(S+f'img/{k}.png');im=cv2.resize(tone(im),None,fx=.72,fy=.72,interpolation=cv2.INTER_AREA);h,w=im.shape[:2];W=int(h*4/3);pad=(W-w)//2;im=cv2.copyMakeBorder(im,0,0,pad,W-w-pad,cv2.BORDER_CONSTANT,value=(70,66,60));C=[crop(im,R[k]['pts'])]
            for _ in range(2):
                g=np.exp(rng.normal(0,.18));t=np.clip((crop(im,R[k]['pts'],(rng.normal(0,.015),rng.normal(0,.015),np.exp(rng.normal(0,.03)),rng.normal(0,.03))).astype(np.float32)/255)**g*np.exp(rng.normal(0,.12,3))*255,0,255);
                if rng.random()<.6:t=cv2.GaussianBlur(t,(0,0),rng.uniform(.4,1.6))
                C.append(np.clip(t+rng.normal(0,rng.uniform(0,6),t.shape),0,255).astype(np.uint8))
            G.append(cv2.resize(C[0],(112,112)));C+=[c[:,::-1] for c in C];E.append(feat(C))
        EE=np.array(E,np.float32);np.savez(S+f'emb_{q}.npz',k=np.array(list(map(str,done['k']))+K if done is not None else K),e=np.concatenate([done['e'],EE]) if done is not None else EE,c=np.concatenate([done['c'],np.array(G)]) if done is not None else np.array(G));print(q,len(K),np.array(E).shape,flush=True)
