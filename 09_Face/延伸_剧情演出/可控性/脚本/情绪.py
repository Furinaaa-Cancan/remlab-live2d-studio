"""六种情绪的配比整体乘一个强度（0–1.2），看输出是不是按比例变、有没有突然跳出来的东西。
生气、得意、害羞、大笑照 perform.SCENE 里的配比；委屈、惊喜是这里拼的。
python3 -B 情绪.py 原始      写多少就给多少
python3 -B 情绪.py 校正      每个动作先过 calibrate()
python3 -B 情绪.py 按几成    整套表情用 按几成(配比, 强度)"""
import sys,os
from 管线 import *
import 通道
LR=perform.LR;S={v[0]:v for v in perform.SCENE}
MIX={'生气':(S['生气'][2],S['生气'][3]),'委屈':({**LR('眉内扬',.95),**LR('闭眼',.3),**LR('下睑',.45),**LR('嘴角撇',.85),'噘嘴':.25},(0,-6)),
     '得意':(S['得意'][2],S['得意'][3]),'惊喜':({**LR('眉挑',.9),**LR('瞪眼',.9),**LR('嘴角扬',.9),'大张口':.5},(0,0)),
     '害羞':(S['害羞'][2],S['害羞'][3]),'大笑':(S['大笑'][2],S['大笑'][3])}
LEVEL=np.round(np.arange(0,1.2001,.05),2)
def main(kind,names):
    f=(lambda m,t:{k:v*t for k,v in m.items()})
    if kind=='校正':
        from 可控性 import calibrate_mix;g=f;f=lambda m,t:calibrate_mix(g(m,t))
    if kind=='按几成':from 可控性 import 按几成 as f
    for nm in names or MIX:
        m,e=MIX[nm];o=TMP/'combo'/f'{kind}_{nm}.npz';o.parent.mkdir(exist_ok=True);rows=[]
        for t in LEVEL:rows.append(通道.channels(go([calm(40),beat(f(m,t),70,tuple(v*t for v in e)),calm(40)],blink=False,name=f'情绪{os.getpid()}')))
        np.savez_compressed(o,level=LEVEL,**{c:np.stack([r[c] for r in rows]) for c in rows[0]});print(kind,nm,flush=True)
if __name__=='__main__':main(sys.argv[1],sys.argv[2:])
