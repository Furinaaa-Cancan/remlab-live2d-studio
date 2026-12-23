"""把几组状态画成桑多涅的脸，给图用。存到临时目录 faces/。一个无头浏览器。"""
import sys
from 管线 import *
import 画面,通道
from 情绪 import MIX
from 可控性 import 按几成
LR=perform.LR;S={v[0]:v for v in perform.SCENE};F=TMP/'faces';F.mkdir(exist_ok=True)
def frame(scene,i,fix):
    """取第 i 帧（负数从尾巴数）。"""
    n=sum(v[1] for v in scene);i=i%n
    if fix:s,a,b=定标(scene)
    else:s,a=scene,0
    q,r,c=run(s,raw=True,blink=False,name='脸');d=通道.channels({k:v[a+i:a+i+1] for k,v in q.items()});return r['frames'][a+i-2:a+i+3],r,{k:float(v[0]) for k,v in d.items()}
strong=[S['暴怒'],calm(30),S['震惊'],calm(30)];hold=[beat({**LR('眉压',1.),**LR('闭眼',.4),**LR('嘴角撇',.8)},260)]
JOBS={}
for nm,m in (('压眉',LR('眉压',.5)),('张嘴',{'大张口':.3})):
    for cx,pre in (('单独',[]),('强片段',strong),('一直生气',hold)):JOBS[f'坑_{nm}_{cx}']=(pre+[calm(40),beat(m,60),calm(40)],-55,False)
    JOBS[f'坑_{nm}_定标']=(hold+[calm(40),beat(m,60),calm(40)],-55,True)
for n,(m,e) in MIX.items():
    for t in (.3,.6,1.):
        for k,g in (('直接乘',lambda m,t:{a:v*t for a,v in m.items()}),('按几成',按几成)):
            if t<1 or k=='直接乘':JOBS[f'情绪_{n}_{k}_{t:g}']=([calm(40),beat(g(m,t),70,tuple(v*t for v in e)),calm(40)],95,True)
for nm,m in (('只写左边0.2',{'眉压L':.2}),('只写左边0.5',{'眉压L':.5}),('噘嘴1',{'噘嘴':1.}),('张嘴0.3',{'大张口':.3}),('张嘴0.5',{'大张口':.5}),('笑0.8',LR('嘴角扬',.8)),('笑1.2',LR('嘴角扬',1.2)),('半闭0.35',LR('闭眼',.35)),('半闭0.5',LR('闭眼',.5)),('半闭0.65',LR('闭眼',.65)),('扯嘴1',{'扯嘴':1.}),('皱鼻1',{'皱鼻':1.}),('平静',{})):JOBS['例_'+nm]=([calm(40),beat(m,60),calm(40)],90,True)
def main(pick):
    V_={}
    with 画面.viewer() as p:
        for k,(sc,i,fix) in JOBS.items():
            if pick and not any(k.startswith(x) for x in pick):continue
            f,r,d=frame(sc,i,fix);画面.load(p,f,r);im,_,_=画面.shot(p,2);im.save(F/f'{k}.png');V_[k]=d
    o=F/'数.json';old=json.loads(o.read_text()) if o.exists() else {};o.write_text(json.dumps({**old,**V_},ensure_ascii=False))
if __name__=='__main__':main(sys.argv[1:])
