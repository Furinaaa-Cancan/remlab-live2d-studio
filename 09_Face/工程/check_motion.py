"""数值核对：开口与两种独立读数的一致性、延迟、单帧跳变、左右差来源。"""
import shared,json,sys
import numpy as np
from scipy.stats import spearmanr
from scipy.ndimage import gaussian_filter1d as G
import reference,truth
sys_v=sys.argv[1]
rep={}
for name,ref,first in [('表情变化','表情变化',54),('连续说话','连续说话',0),('大声说话','连续说话',240)]:
    import adapt,adapt_v02
    src=shared.RUN/name;f=54 if name=='表情变化' else 0
    new=json.loads((src/'controls.json').read_text())['frames'];old=adapt_v02.transfer(src,f,f+210)['frames']
    v=shared.RUN/f'核对/vision_{ref}.json'
    if ref=='连续说话':v.write_text(open(sys_v).read())
    ok,o=reference.measure(ref,first,first+210)
    A=np.array([[x['lip'][k] for k in('w','sag','h','k','c')] for x in new]).T
    h0=np.array([np.mean(np.subtract(x['lip']['bottom'],x['lip']['top'])[12:17]) for x in old]);w0=np.array([x['lip']['w'] for x in old]);k0=np.array([x['lip']['top'][0]-x['lip']['top'][-1] for x in old])
    r=lambda a,b:round(float(spearmanr(a[ok],b[ok],nan_policy='omit').statistic),3)
    def lag(a,b):
        a=G(np.interp(np.arange(210),np.flatnonzero(ok),a[ok]),.7);best=max((np.corrcoef(np.interp(np.arange(8,202)+s,np.arange(210),a),b[8:202])[0,1],s) for s in np.arange(-5,5.1,.25));return best[1]
    # 左右差：Vision 外唇两角高差（扣掉偏航、俯仰）是这里没用过的读数
    vis=json.loads(v.read_text())[first:first+210];d=np.load(shared.RUN/f'核对/landmarks_{ref}.npz');P=d['pts'][first:first+210].astype(float);M=d['mat'].reshape(-1,4,4).transpose(0,2,1)[first:first+210]
    ex=P[:,263,:2]-P[:,33,:2];L=np.linalg.norm(ex,axis=1);ex/=L[:,None];ey=np.c_[-ex[:,1],ex[:,0]]
    blip=lambda h:int(((np.diff(h)[:-1]*np.diff(h)[1:]<0)&(np.minimum(abs(np.diff(h)[:-1]),abs(np.diff(h)[1:]))>1.5)).sum())   # 一帧跳开又跳回
    def tilt(x,e,l):
        if not x or not np.isfinite(l):return np.nan
        p=np.array(x['outer']);return (p[p[:,0].argmax()]-p[p[:,0].argmin()])@e/l*90
    q=np.array([tilt(x,e,l) for x,e,l in zip(vis,ey,L)])
    s=np.cbrt(np.linalg.det(np.where(ok[:,None,None],M[:,:3,:3],np.eye(3))));yaw=np.arctan2(M[:,0,2],M[:,2,2]);pit=np.arcsin(np.clip(-M[:,1,2]/s,-1,1))
    X=np.c_[np.ones(210),yaw,pit,yaw**2,pit**2];m=ok&np.isfinite(q);q=np.where(m,q-X@np.linalg.lstsq(X[m],q[m],rcond=None)[0],np.nan);qs=G(np.where(m,q,0),1.5)
    closed=A[2]==0;closed0=np.array([max(np.subtract(x['lip']['bottom'],x['lip']['top']))==0 for x in old])
    rep[name]=dict(有效帧=int(ok.sum()),
      开口与Vision=(r(h0,o['vis']),r(A[2],o['vis'])),开口与暗缝=(r(h0,o['pix']),r(A[2],o['pix'])),
      嘴宽与Vision=(r(w0,o['wv']),r(A[0],o['wv'])),延迟_帧=(lag(o['vis'],h0),lag(o['vis'],A[2])),
      左右差与Vision=(r(k0,qs),r(A[3],qs)),左右差幅度=(round(float(k0.std()),2),round(float(A[3].std()),2)),偏航起伏=round(float(np.degrees(yaw[ok]).std()),1),闭嘴帧=(int(closed0.sum()),int(closed.sum())),
      开口范围=(np.percentile(h0,[25,50,75,98]).round(1).tolist(),np.percentile(A[2],[25,50,75,98]).round(1).tolist()),
      最大单帧变化=(round(float(abs(np.diff(h0)).max()),1),round(float(abs(np.diff(A[2])).max()),1)),
      单帧毛刺=(blip(h0),blip(A[2])))
    print(name);[print('   ',k,'v02 / v03 =',v) if isinstance(v,tuple) else print('   ',k,v) for k,v in rep[name].items()]
(shared.RUN/'核对/数值核对.json').write_text(json.dumps(rep,ensure_ascii=False,indent=1))
