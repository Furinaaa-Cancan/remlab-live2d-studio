"""带自然眨眼、按 可控性.py 开头写的用法走一遍：同一拍在四种片段里是不是一样大；原剧本垫定标后动作有没有错位。"""
from 管线 import *
import 通道
LR=perform.LR;S={v[0]:v for v in perform.SCENE};strong=[S['暴怒'],calm(30),S['震惊'],calm(30)];hold=[beat({**LR('眉压',1.),**LR('闭眼',.4),**LR('嘴角撇',.8)},260)]
tail=[calm(40),beat(LR('眉压',.5),60),calm(40),beat({'大张口':.3},60),calm(40),beat(LR('瞪眼',.6),60),calm(40)];n=sum(v[1] for v in tail)
WHO=(('压眉0.5 眉内','眉内L',40),('张嘴0.3 开口','开口',140),('瞪眼0.6 上睑','上睑L',240))
for nm,f in (('现在',run),('垫定标段',go)):
    o={w[0]:[] for w in WHO}
    for pre in ([],[beat(LR('眉压',.3),40),calm(40)],strong,hold):
        d=通道.channels(f(pre+tail,raw=False,blink=True,name='核'))
        for w,c,k in WHO:y=d[c][-n:];o[w].append(round(float(np.median(y[k+12:k+52])-0*y[0]),1))
    print(nm,o)
sc=perform.SCENE;s,a,b=定标(sc);print('SCENE 原长',sum(v[1] for v in sc),'垫好后',sum(v[1] for v in s),'起止',a,b)
x=run(sc,blink=True,name='核');y=go(sc,blink=True,name='核');X,Y=通道.channels(x),通道.channels(y)
for c in ('眉内L','开口','眼缝L','嘴角','上睑L'):print(c,'相关',round(float(np.corrcoef(X[c],Y[c])[0,1]),4),'最大差',round(float(abs(X[c]-Y[c]).max()),1),'中位差',round(float(np.median(X[c]-Y[c])),2))
