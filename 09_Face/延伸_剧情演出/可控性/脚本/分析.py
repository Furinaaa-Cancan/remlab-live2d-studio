"""从扫描结果里算：主参数、门槛、单调、饱和、串动、延迟，并做反查校正表。"""
import json,sys,os
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent;OUT=HERE.parent;TMP=Path(os.environ.get('KEKONG_TMP','_tmp/agents/可控性'))
A,AT=40,90                                              # 第 40 帧开始做，第 90 帧（1.67 秒后）取稳定值
# 每个动作拿来衡量「看见多少」的那一项，和正方向
MAIN={'眉压':('眉内',1),'眉挑':('眉外',-1),'眉内扬':('眉内',-1),'瞪眼':('上睑',-1),'下睑':('下睑',-1),'嘴角扬':('嘴角',-1),'嘴角撇':('嘴角',1),'腮鼓':('腮鼓',1),'闭眼':('眼缝',-1),
      '大张口':('开口',1),'收圆':('嘴宽',-1),'噘嘴':('嘴宽',-1),'扯嘴':('嘴宽',1),'歪嘴':('嘴移',1),'歪嘴-':('嘴移',-1),'皱鼻':('鼻',-1),'吐舌':('舌长',1),'舌偏+吐舌':('舌偏',1),'舌偏-吐舌':('舌偏',-1)}
MEAN={'眉内':'眉毛内端','眉外':'眉毛外端','上睑':'上眼皮','下睑':'下眼皮','嘴角':'嘴角高低','腮鼓':'腮帮外鼓','眼缝':'眼睛开合','开口':'嘴张开','嘴宽':'嘴的半宽','嘴移':'整张嘴左右','鼻':'鼻子上提','舌长':'舌头长度','舌偏':'舌头偏向'}
SYM=['红脸','怒筋','蒸汽','吓青','眼泪','转圈','冒汗','脸红','弯眼L','弯眼R','挤眼L','挤眼R']
SEEN=2.                                                 # 动 2 个原画像素算看得见
def base(n):return n[:-1] if n[-1] in 'LR双' and n not in MAIN else n
def load(n):
    with np.load(TMP/'scan'/f'{n}.npz') as z:d={k:z[k] for k in z.files}
    d['嘴角L'],d['嘴角R']=.68*d['嘴角']+d['嘴斜'],.68*d['嘴角']-d['嘴斜'];return d      # 左右嘴角各自的高低，照 live2d_mouth.js 的 shape()
def main_of(n,d,at=AT):
    c,s=MAIN[base(n)];side=n[-1] if base(n)!=n and n[-1] in 'LR' else ('L' if base(n)!=n else '')
    v=s*(d[c+side][:,at]-d[c+side][0,at]);return v,c+side
def names():return sorted((p.stem for p in (TMP/'scan').glob('*.npz') if not p.name.startswith('._')))
def curve(L,v):return np.maximum.accumulate(np.maximum(v,0)),L
def inverse(L,v,x):
    """想看见满幅的 x 成，最小要写多少。满幅＝写 1.0 时。"""
    env=np.maximum.accumulate(np.maximum(v,0));full=float(env[L<=1.].max());goal=x*full
    if goal<=0:return 0.
    if goal>=env[-1]-1e-9:return float(L[np.argmax(env>=env[-1]-1e-6)])
    j=int(np.argmax(env>=goal));a,b=env[j-1],env[j];return float(L[j-1]+(L[j]-L[j-1])*(goal-a)/max(b-a,1e-9))
def when(y,full,frac,start,up=True):
    """从 start 帧起，第一次到达 frac 的时刻，毫秒，帧间插值。"""
    z=y/full if up else 1-y/full;k=np.flatnonzero(z[start-6:]>=frac)
    if not len(k):return None
    j=k[0]+start-6;a,b=z[j-1],z[j];return round(float((j-1+(frac-a)/max(b-a,1e-9)-start)*1000/30))
def one(n):
    d=load(n);L=d['level'];v,c=main_of(n,d);full=float(v[L<=1.].max());r=dict(主参数=c,满幅像素=round(full,1))
    U=np.linspace(0,1,101);V=np.interp(U,L,v)/full
    r['看得见门槛']=next((round(float(t),2) for t in np.linspace(0,1.2,241) if np.interp(t,L,v)>=SEEN),None)
    r['起效门槛']=next((round(float(t),2) for t in U if np.interp(t,L,v)>=.1*full),None)
    r['饱和点']=next(round(float(t),2) for t in np.linspace(0,1.2,241) if np.interp(t,L,v)>=.97*v.max())
    r['倒退']=round(float((np.maximum.accumulate(V)-V).max()),3);r['最大偏离']=round(float(abs(V-U).max()),2);r['平均偏离']=round(float(abs(V-U).mean()),2)
    r['最陡']=round(float(max((V[j+5]-V[j])/.05 for j in range(96))),1)
    s=n[-1];k1=int(np.argmin(abs(L-1.)));b=base(n)
    if b!=n and s in 'LR':
        o=c[:-1]+{'L':'R','R':'L'}[s];w=MAIN[b][1]*(d[o]-d[o][0,AT])[:,AT];r['另一边跟着动']={str(t):round(float(np.interp(t,L,w)/max(np.interp(t,L,v),1e-6)),2) for t in (.2,.3,.5,1.)}
        t=np.linspace(.05,1,96);ra=np.interp(t,L,w)/np.maximum(np.interp(t,L,v),1e-6);bad=t[abs(ra)>.2];r['左右分得开']=round(float(bad.max())+.01,2) if len(bad) else 0.
    from 通道 import PART
    own=next((p for p,q in PART.items() if c in q),{'眼缝L':'左眼','眼缝R':'右眼','嘴角L':'嘴','嘴角R':'嘴'}.get(c,'舌'))
    twin={'左':'右','右':'左'}.get(own[0]);skip={own}|({twin+own[1:]} if twin else set())
    def spill(j):
        return {p:round(float(max(abs(d[q][j,AT]-d[q][0,AT]) for q in cs)),1) for p,cs in PART.items() if p not in skip}
    for t in (.5,1.):
        j=int(np.argmin(abs(L-t)));r[f'串到别处_{t:g}']={p:x for p,x in sorted(spill(j).items(),key=lambda e:-e[1]) if x>=SEEN}
    r['顺带出现']={k:round(float(d[k][k1,AT]-d[k][0,AT]),2) for k in SYM+['眯弯','咬牙'] if abs(d[k][k1,AT]-d[k][0,AT])>.08}
    mid={k:[round(float(L[j]),2) for j in range(len(L)) if d[k][j,AT]>.3] for k in SYM+['咬牙'] if d[k][:,AT].max()>.3};r['跳出来']={k:[x[0],x[-1]] for k,x in mid.items()}
    y=MAIN[b][1]*(d[c][k1]-d[c][k1][20]);f=y[AT];r['延迟毫秒']={'一成':when(y,f,.1,A),'一半':when(y,f,.5,A),'九成':when(y,f,.9,A)};r['收回毫秒']={'一半':when(y,f,.5,A+60,False),'九成':when(y,f,.9,A+60,False)}
    j5=int(np.argmin(abs(L-(inverse(L,v,.5)))));y5=MAIN[b][1]*(d[c][j5]-d[c][j5][20]);r['半强度时先冲后落']=round(float(y5[A:A+60].max()/max(y5[AT],1e-6)),2)
    return r,L,v/full
# 写 1.0 时把眼缝合上几成（三维头上量的，成正比，几个动作直接相加）
LID={'闭眼':.991,'下睑':.34,'瞪眼':-.565,'眉压':.112,'眉挑':-.228,'腮鼓':.1,'收圆':.2,'噘嘴':.53,'大张口':.016}
def table():
    X=[0,.05,.1,.15,.2,.25,.3,.35,.4,.45,.5,.55,.6,.65,.7,.75,.8,.85,.9,.95,1.,1.1,1.2];T={};R={}
    for n in names():
        r,L,v=one(n);R[n]=r;key={'舌偏+吐舌':'舌偏','舌偏-吐舌':'舌偏-'}.get(n,n[:-1] if n[-1]=='双' else n)
        w=[inverse(L,v,x) for x in X];T[key]=dict(看见=X,写=[round(t,4) for t in w],最多能到=round(float(v.max()),2),原来=[round(float(np.interp(x,L,v)),3) for x in X],**({'合眼':LID[base(key)]} if base(key) in LID else {}))
    return R,T
if __name__=='__main__':
    R,T=table();(TMP/'每个动作.json').write_text(json.dumps(R,ensure_ascii=False,indent=1))
    (OUT/'强度校正表.json').write_text('{\n"说明":"看见＝想看见几成（1＝写 1.0 时的样子），写＝该写给三维头的强度。名字不带 L/R 的是左右一起做。要配合 可控性.py 里的 定标() 用，否则同一强度在不同片段里大小不同。舌偏是在 吐舌 1.0 时量的。",\n"动作":{\n'+',\n'.join(json.dumps(k,ensure_ascii=False)+':'+json.dumps(v,ensure_ascii=False) for k,v in T.items())+'\n}}\n')
    print(f'{"动作":8s} 主参数 满幅 看得见 起效 饱和 倒退 最大偏离 最陡 左右分得开')
    for n,r in R.items():print(f"{n:8s} {r['主参数']} {r['满幅像素']} {r['看得见门槛']} {r['起效门槛']} {r['饱和点']} {r['倒退']} {r['最大偏离']} {r['最陡']} {r.get('左右分得开','')} | 另一边 {r.get('另一边跟着动','')} | 串 {r['串到别处_0.5']} {r['串到别处_1']} | {r['顺带出现']} 跳{r['跳出来']} | {r['延迟毫秒']} 收{r['收回毫秒']} 冲{r['半强度时先冲后落']}")
