"""把一段「配比」跑完整条线：三维头动作 -> 读数 -> 桑多涅绑定参数。
和 perform.py + assemble.both() 用的是同一套代码，只是片段写到临时目录，V/_运行 不动。"""
import sys,os,json,functools,shutil
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent;OUT=HERE.parent;V=OUT.parents[1]
TMP=Path(os.environ.get('KEKONG_TMP','_tmp/agents/可控性'))
sys.dont_write_bytecode=True;sys.path.insert(0,str(V/'工程'))
_np_load=np.load
class _Keep(dict):
    files=property(lambda s:list(s));__enter__=lambda s:s;__exit__=lambda s,*a:None
@functools.lru_cache(None)
def _head(path):
    with _np_load(path,allow_pickle=False) as m:return _Keep({k:m[k] for k in m.files})
np.load=lambda f,*a,**k:_head(str(f)) if str(f).endswith('gnm_head.npz') else _np_load(f,*a,**k)      # 三维头只读一次
_einsum=np.einsum
def _fast(f,*a,**k):
    """同一个乘法换成矩阵乘，数值相同，快十几倍。"""
    if f in('te,ejk->tjk','te,e...k->t...k') and len(a)==2:return np.tensordot(a[0],a[1],1)
    return _einsum(f,*a,**k)
np.einsum=_fast
import shared,geometry
_basis=geometry.load_basis;geometry.load_basis=functools.lru_cache(None)(lambda:_basis())
import gnm_pose as GP,perform,puff,flesh,expressive,adapt
puff.patch=functools.lru_cache(None)(puff.patch)
import predict                                         # 要在换目录之前导入，它会检查原来的运行目录
FPS=30
BASE,LIB=GP.library()                                  # 只读 V/_运行/表情变化
RUN=TMP/'run';(RUN/'表情变化').mkdir(parents=True,exist_ok=True)
shutil.copyfile(shared.RUN/'表情变化/poses.json',RUN/'表情变化/poses.json')
shared.RUN=RUN                                         # 从这里起，片段只写到临时目录
NAMES=list(LIB)

def run(scene,name='x',first=0,end=None,blink=True,raw=False):
    """scene 和 perform.SCENE 同格式。返回 {参数名: 每帧的值}，参数名同网页里的绑定参数。"""
    if not blink:                                       # 量静态数值时不要自然眨眼：借 closed 判断跳过
        keep=perform.range if hasattr(perform,'range') else range
        perform.range=lambda *a:range(0) if len(a)==3 and a[0]==26 and a[2]==83 else range(*a)
    try:c,e,H,marks=perform.play(BASE,LIB,scene)
    finally:
        if not blink:del perform.range
    src=GP.clip(name,c,e,H);n=len(c);end=n if end is None else end
    if (first,end)!=(0,n):
        p=json.loads((src/'poses.json').read_text())[first:end];(src/'poses.json').write_text(json.dumps(p))
    r=adapt.transfer(src,first,end)
    out=flat(r)
    return (out,r,c) if raw else out

def flat(r):
    F=r['frames'];q={}
    for k in F[0]['d']:q[k]=np.array([f['d'][k] for f in F])
    for k in F[0]['lip']:q['嘴.'+k]=np.array([f['lip'][k] for f in F])
    for k in F[0]['fx']:q[k]=np.array([f['fx'][k] for f in F])
    for i in range(5):q[f'肉{i}']=np.array([f['flesh'][i] for f in F])
    for i,k in enumerate(('头转','头俯','头歪')):q[k]=np.array([f['head'][i] for f in F])
    return q
def calm(n):return ('平静',n,{},(0,0),(0,0,0),None)
def beat(mix,n=60,gaze=(0,0),head=(0,0,0),name='拍'):return (name,n,mix,gaze,head,None)
sys.path.insert(0,str(OUT))
from 可控性 import 定标
def go(scene,**k):
    """垫上定标段、整段算完再切。"""
    s,a,b=定标(scene);q=run(s,**k);return {k:v[a:b] for k,v in q.items()}
