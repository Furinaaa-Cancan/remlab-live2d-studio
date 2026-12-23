"""GLR-Small 逐帧跑一段视频：python3 -B 跑GLR.py 视频 输出.npz [起秒 止秒]
裁脸照官方：正方形、外扩 0.2、空处填黑；第一帧用 MediaPipe 的脸框（没有就用整幅），之后用上一帧自己的点。"""
import sys,time;from pathlib import Path
H=Path(__file__).resolve().parent;sys.path.insert(0,str(H.parents[1]/'工程'));import shared
import numpy as np,cv2,json
from ai_edge_litert.interpreter import Interpreter
def crop(rgb,box):
    x,y,r,b=box;s=448/(max(r-x,b-y)*1.2);M=np.array([[s,0,224-s*(x+r)/2],[0,s,224-s*(y+b)/2]],np.float32)
    return cv2.warpAffine(rgb,M,(448,448),flags=cv2.INTER_AREA if s<1 else cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT)[None],M
class GLR:
    def __init__(s,threads=2):
        s.run=Interpreter(model_path=str(H.parent/'权重/model.tflite'),num_threads=threads).get_signature_runner('serving_default');s.box=None;s.ms=[]
    def __call__(s,bgr,box=None):
        h,w=bgr.shape[:2];box=box if box is not None else s.box if s.box is not None else [0,0,w,h];rgb=cv2.cvtColor(bgr,cv2.COLOR_BGR2RGB)
        for _ in range(1 if s.box is not None else 3):          # 刚开始时让框自己收敛
            x,M=crop(rgb,box);t=time.perf_counter();o=s.run(image=x);s.ms.append((time.perf_counter()-t)*1000)
            q=(o['landmarks_pixel'][0]-M[:,2])/M[0,0];sd=np.sqrt(o['landmarks_variances'][0,:,0])/M[0,0];f=q[:663];box=[*f.min(0),*f.max(0)]
        s.box=box;return q,sd
if __name__=='__main__':
    v=cv2.VideoCapture(sys.argv[1]);fps=v.get(cv2.CAP_PROP_FPS);a,b=(float(x) for x in sys.argv[3:5]) if len(sys.argv)>4 else (0,1e9);i=0;P=[];S=[];g=GLR();mp=sys.argv[1][:-4]+'.json'
    first=None
    if Path(mp).exists():
        d=json.load(open(mp))[0];q=np.array(d['pts']).reshape(-1,3)[:,:2]*[d['w'],d['h']];first=[*q.min(0),*q.max(0)]
    while True:
        ok,f=v.read()
        if not ok or i/fps>=b:break
        if i/fps>=a:p,s=g(f,first if not P else None);P.append(p);S.append(s)
        i+=1
    np.savez_compressed(sys.argv[2],pts=np.array(P,np.float32),sd=np.array(S,np.float32),fps=fps,ms=np.array(g.ms));print(sys.argv[2][-12:],len(P),'帧 中位',round(float(np.median(g.ms)),1),'毫秒 平均不确定',round(float(np.mean(S)),2))
