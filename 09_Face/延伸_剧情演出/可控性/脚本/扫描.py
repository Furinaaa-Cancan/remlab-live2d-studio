"""每个动作 × 每档强度单独做一次（前面垫定标段，不眨眼），存下所有看得见的量。
python3 -B 扫描.py 0 2   两个进程时分别给 0 2 和 1 2"""
import sys
from 管线 import *
import 通道
LEVEL=[.05,.1,.15,.2,.25,.3,.35,.4,.45,.5,.6,.7,.8,.9,1.,1.1,1.2]
PAIR=['眉压','眉挑','眉内扬','瞪眼','下睑','嘴角扬','嘴角撇','腮鼓','闭眼']
JOB={}
for k in NAMES:
    if k!='舌偏':JOB[k]=lambda t,k=k:{k:t}
JOB['歪嘴-']=lambda t:{'歪嘴':-t}
JOB['舌偏+吐舌']=lambda t:{'吐舌':1.,'舌偏':t};JOB['舌偏-吐舌']=lambda t:{'吐舌':1.,'舌偏':-t}
for k in PAIR:JOB[k+'双']=lambda t,k=k:perform.LR(k,t)
A,N,Z=40,60,40                                            # 平静、做动作、平静
def main(k,m):
    for i,(nm,f) in enumerate(JOB.items()):
        o=TMP/'scan'/f'{nm}.npz';o.parent.mkdir(exist_ok=True)
        if i%m!=k or o.exists():continue
        rows=[通道.channels(go([calm(A),beat(f(t),N),calm(Z)],blink=False,name=f'扫{k}')) for t in [0.,*LEVEL]]
        np.savez_compressed(o,level=[0.,*LEVEL],**{c:np.stack([r[c] for r in rows]) for c in rows[0]});print(nm,flush=True)
if __name__=='__main__':main(int(sys.argv[1]),int(sys.argv[2]))
