"""同一帧用几种裁法各推理一次（原图 / 镜像 / 略放大），给每帧的 383 个系数留下多份独立读数。
python3 -B 工程/multiview.py 视频 原结果目录 镜像|放大"""
import shared,json,sys
import numpy as np
from pathlib import Path
import sample,predict
from from_video import images
def views(video,src,kind,threads=4,limit=None):
    predict.W=shared.ORIGINAL/'weights'
    info=json.loads((predict.W/'gmr.json').read_text());rows=json.loads((src/'mp.json').read_text())
    core=predict.Interpreter(model_path=predict.check('gmr'),num_threads=threads)
    infer=core.get_signature_runner(info['default_signature'])
    idx,rect=zip(*[(r['i'],r['rect']) for r in rows if r['rect']])
    B=np.stack([np.interp(np.arange(len(rows)),idx,s) for s in zip(*rect)],axis=1)
    out=np.empty((len(rows),383),np.float32)
    for i,(bmp,b) in enumerate(zip(images(video,len(rows)),B)):
        f=sample.cv2.imdecode(np.frombuffer(bmp,np.uint8),sample.cv2.IMREAD_COLOR);b=b.copy()
        if kind=='镜像':f=f[:,::-1].copy();b[[0,2]]=f.shape[1]-b[[2,0]]
        if kind=='放大':
            c=(b[:2]+b[2:])/2;h=(b[2:]-b[:2])/2*.93;b=np.r_[c-h,c+h]
        out[i]=infer(color_image=predict.extract(f,b,info['roi_info']))['expression.coefficients'][0]
    return out
if __name__=='__main__':
    src=Path(sys.argv[2]).resolve();o=views(Path(sys.argv[1]),src,sys.argv[3]);np.save(shared.RUN/'核对'/f'{sys.argv[4]}_{sys.argv[3]}.npy',o);print(sys.argv[3:],o.shape)
