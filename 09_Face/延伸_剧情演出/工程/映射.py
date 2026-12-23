"""三维脸 -> 桑多涅，剧本专用。算法照搬 工程/adapt.py、expressive.py、motion.py，只改「标准从哪来」：

原版给陌生视频用，不知道这个人平时长什么样，只好拿整段的中间值当平静脸、拿整段最大的动作定力度。
剧本里我们知道标准：零点永远是基础平静脸，满幅永远是固定的毫米数，和这段戏演了什么无关。
  1. 编译时在正片前面垫一段不播的平静帧和满幅抬眉、张口（编译.py 的 warmup），整段一起读，再把正片切出来。
     这样 expressive.read、motion.live2d 里所有中位数都落在平静脸上，所有分位数都顶到固定上限。
  2. 原版 transfer 里脸颊、鼻子、眼缝另按片段算的几个分位数，在这里换成常数。
验证见 验证.py：只改一拍，别的拍逐帧完全相同。"""
import json
import numpy as np
from scipy.ndimage import gaussian_filter1d,maximum_filter1d
from geometry import project
from motion import live2d
from expressive import read,rig,moods
from adapt import FLIP,LIMIT,head
import head3d
SPAN=dict(cheekX=3.0,cheekY=2.8,noseX=1.5,noseY=1.5)            # 毫米。原版是 max(下限, 整段 95 分位×0.88)，这里固定
SIGN=dict(眼泪='tear',怒筋='vein',蒸汽='steam',吓青='blue',冒汗='sweat',气红='red',害羞红='flush',蚊香眼='spiral')
def transfer(src,first,end):
    rest,delta,ok,radii=project(src);n=len(delta);delta=(delta+delta[:,FLIP]*[-1,1,1])/2;P=rest+delta
    A=json.loads((src/'poses.json').read_text())[:1]*n;a=[r['b'] for r in A];mid=lambda v:np.median(v[ok])        # 平静帧过半，中位数就是平静脸
    zone={};off={}
    def drive(group,name,v):
        y=gaussian_filter1d(np.asarray(v,float),.68,mode='nearest')
        if name in a[0]:y=np.clip(y,0,1)-a[0][name]
        if name in LIMIT:y=np.clip(y,-LIMIT[name],LIMIT[name])
        assert y.shape==(n,) and np.isfinite(y).all();zone[name]=group;off[name]=y
    fixed=lambda v,span,reach:reach*np.tanh((v-mid(v))/span)
    pupil=gaussian_filter1d(radii,1.35);drive(0,'irisRadius',np.clip(1.4*(pupil/mid(pupil)-1),-.08,.08))
    fused={}
    for side,k in zip('LR',([45,44,43,42,47,46],[39,38,37,36,41,40])):
        gap=np.mean(P[:,[k[5],k[4]],1]-P[:,k[1:3],1],axis=1);ref=max(mid(gap),4.25);ratio=np.clip((ref-gap)/max(ref,5.6),0,1);fused[side]=.59*ratio
    for side,j,sign in (('L',68,-1),('R',69,1)):
        drive(1,'cheek'+side+'X',fixed(delta[:,j,0]+sign*.5*delta[:,j,2],SPAN['cheekX'],5.2));drive(1,'cheek'+side+'Y',fixed(delta[:,j,1],SPAN['cheekY'],5.3))
    for x,c in enumerate('XY'):drive(1,'nose'+c,fixed(.65*delta[:,30,x]+.35*delta[:,[31,35],x].mean(1),SPAN['nose'+c],2.7))
    m=live2d(src,0,n);zone['chinY']=3;off['chinY']=np.clip(m['chin'],-10,10)
    R,_=read(src,0,n);face,fx=rig(R,m['lip'],fused)
    for s,w in zip('LR',('Left','Right')):drive(0,'blink'+w,face.pop('shut'+s))
    for k,v in face.items():zone[k]=0;off[k]=v
    fx|=moods(R,m['lip'],fx)
    # 惊喜和惊吓都会睁眼、抬眉、张嘴，差别在嘴角：往上翘着就不是吓到。说话时嘴角会抖，前后各看 0.2 秒
    smile=np.clip((np.array([l['sag'] for l in m['lip']])-1)/2,0,1);fx['blue']=fx['blue']*(1-gaussian_filter1d(maximum_filter1d(smile,13),3.))
    tg=fx['tg'];auto={k:fx[v].copy() for k,v in SIGN.items()}
    story=json.loads((src/'剧情.json').read_text())
    for k,(on,val) in story.get('符号',{}).items():                    # 剧本里写了开/关的符号，盖过自动
        on,val=np.array(on),np.array(val);s=fx[SIGN[k]];s[first:end]=s[first:end]*(1-on)+val*on
    for i,l in enumerate(m['lip']):
        l['x']+=round(float(fx['mx'][i]),3)
        if tg[i]>.03:l['h']=max(l['h'],round(float(5.5*min(1,tg[i]*1.4)),3));l['c']=round(l['c']*(1-min(1,tg[i]*2)),3)
    H=head(src,0,n);eye=np.load(src/'eyes.npz')['gaze']
    frames=[dict(a=a[i],d={k:round(float(v[i]),6) for k,v in off.items()},lip=m['lip'][i],head=np.round(H[i],3).tolist(),flesh=np.round(m['flesh'][i],3).tolist(),
                 fx={k:round(float(v[i]),4) for k,v in fx.items() if k not in('mx','line')},line=np.round(fx['line'][i].ravel(),2).tolist() if tg[i]>.015 else None,eye=np.round(eye[i].ravel(),2).tolist()) for i in range(first,end)]
    return dict(frames=frames,zone=zone,limit=LIMIT,marks=json.loads((src/'marks.json').read_text()),info=m['info'],gnm=head3d.smooth(src,first,end)),story,{k:v[first:end] for k,v in auto.items()}
