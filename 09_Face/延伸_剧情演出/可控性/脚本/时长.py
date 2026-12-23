"""一拍要写多长才做得足；漫画符号要撑多久才出来；同一拍在片段里换个位置有没有差；小张嘴撑久了会不会自己合上。"""
from 管线 import *
import 通道
from 情绪 import MIX
LR=perform.LR
rest={k:v[20] for k,v in 通道.channels(go([calm(60)],blink=False,name='时')).items()};R={}
def peak(m,n,c,s,gaze=(0,0)):
    d=通道.channels(go([calm(40),beat(m,n,gaze),calm(50)],blink=False,name='时'));y=s*(d[c]-rest[c]);return float(y[30:].max()),float(y[90])
for nm,m,c,s in (('压眉',LR('眉压',.6),'眉内L',1),('瞪眼',LR('瞪眼',.6),'上睑L',-1),('闭眼',LR('闭眼',.7),'眼缝L',-1),('张嘴',{'大张口':.5},'开口',1),('笑',LR('嘴角扬',.6),'嘴角',-1),('鼓腮',LR('腮鼓',.5),'腮鼓L',1),('吐舌',{'吐舌':1.},'舌长',1)):
    full=peak(m,60,c,s)[1];R[nm]={n:round(peak(m,n,c,s)[0]/full,2) for n in (4,6,8,10,12,15,20,30)};print(nm,R[nm],flush=True)
for nm,c in (('生气','怒筋'),('委屈','眼泪')):
    m,e=MIX[nm];R[nm+c]={n:round(peak(m,n,c,1,e)[0],2) for n in (8,12,16,20,26,34,45,60,90)};print(nm,c,R[nm+c],flush=True)
for t in (.15,.2,.3,.45):
    d=通道.channels(go([calm(40),beat({'大张口':t},150),calm(40)],blink=False,name='时'));y=d['开口'];R[f'张嘴{t}']=dict(刚张开=round(float(y[40:60].max()),1),撑两秒=round(float(y[100]),1),撑四秒=round(float(y[160]),1));print(t,R[f'张嘴{t}'],flush=True)
(TMP/'时长.json').write_text(json.dumps(R,ensure_ascii=False))
