"""用 Google GMR v4 和 OpenXR Mapper 的官方 LiteRT 权重直接做离线预测。
输入是同帧 RGB。原 MediaPipe 只给 GMR 提供人脸矩形，未参与 383 维回归。
"""
from sample import VIDEO, RUNTIME
import time, hashlib, json, argparse
import numpy as np
import cv2
from ai_edge_litert.interpreter import Interpreter
W=RUNTIME/'weights'
CHECKSUMS={
'gmr':'6ad55f8ce0404940b7ac1da758ec7a663f7b433de20f6d3146c41506ddf7e877',
'mapper':'3ad858ea7c74dc6f01af3a76f442717d99de555d19616254a2271d0b5df97ea1'
}
def check(k):
    p=W/(k+'.tflite')
    with p.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=CHECKSUMS[k]:
            raise ValueError(f'校验失败 {p}')
    return str(p)

def extract(frame,box,info):
    x,y,r,b=box
    assert info['padding_mode']=='replicate'
    side=max(r-x,b-y)*(1+info['expansion_factor'])
    n=info['roi_size']['width']
    z=n/side
    M=np.array([[z,0,n/2-z*(x+r)/2],[0,z,n/2-z*(y+b)/2]],np.float32)
    rgb=cv2.cvtColor(frame,cv2.COLOR_BGR2RGB)
    patch=cv2.warpAffine(rgb,M,(n,n),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
    return patch[None]

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--threads',type=int,default=5)
    ap.add_argument('--test',action='store_true')
    args=ap.parse_args()
    mp=json.loads((RUNTIME/'mp.json').read_text())
    indices=np.array([r['i'] for r in mp if r['rect']])
    boxes=np.array([r['rect'] for r in mp if r['rect']])
    dense=np.stack([np.interp(np.arange(len(mp)),indices,col) for col in boxes.T],axis=1)
    mi=json.loads((W/'mapper.json').read_text())
    gi=json.loads((W/'gmr.json').read_text())
    names=mi['output_expression_names']
    assert len(names)==len(set(names))==68 and mi['input_dimension']==383
    core=Interpreter(model_path=check('gmr'),num_threads=args.threads)
    print('GMR',core.get_signature_list().get('inference'),flush=True)
    infer=core.get_signature_runner(gi['default_signature'])
    mapper=Interpreter(model_path=check('mapper'),num_threads=1)
    mapper.allocate_tensors()
    ix=mapper.get_input_details()[0]['index']
    ox=mapper.get_output_details()[0]['index']
    video=cv2.VideoCapture(str(VIDEO))
    frames=[];timer=[];pca=[]
    for i,box in enumerate(dense):
        ok,frame=video.read()
        assert ok
        if args.test and i not in (0,45,105,155,205,254):continue
        patch=extract(frame,box,gi['roi_info'])
        start=time.perf_counter()
        p=infer(color_image=patch)['expression.coefficients']
        mid=time.perf_counter()
        mapper.set_tensor(ix,p)
        mapper.invoke()
        y=mapper.get_tensor(ox)[0]
        end=time.perf_counter()
        timer.append([(mid-start)*1000,(end-mid)*1000])
        assert p.shape==(1,383) and len(y)==68 and np.isfinite(y).all() and y.min()>=-1e-5 and y.max()<=1.00001
        frames.append(dict(zip(names,map(float,y),strict=True)))
        pca.append(p[0])
        if len(frames)==1 or len(frames)%60==0 or args.test:
            print(i,round(timer[-1][0],1),'ms',[(n,round(float(c),3)) for n,c in sorted(frames[-1].items(),key=lambda v:-v[1])[:5]],flush=True)
    video.release()
    print('ms median/p95 excluding first',np.round(np.percentile(timer[1:],[50,95],axis=0),3),flush=True)
    if not args.test:
        assert len(frames)==len(mp)
        np.savez_compressed(RUNTIME/'expression.npz',pca=np.asarray(pca),timing_ms=np.asarray(timer))
        (RUNTIME/'openxr.json').write_text(json.dumps(frames,allow_nan=False))
if __name__=='__main__':
    main()
