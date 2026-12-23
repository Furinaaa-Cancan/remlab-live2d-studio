"""Transfer displacement, not identity. The markers only choose review frames."""
from shared import RUN,ORIGINAL
from geometry import project
from motion import live2d,spring
from expressive import read,rig,moods
from scipy.ndimage import gaussian_filter1d
import numpy as np
import json

# 68 点＋两颊的左右对应编号
FLIP=[*range(16,-1,-1),*range(26,16,-1),27,28,29,30,35,34,33,32,31,45,44,43,42,47,46,39,38,37,36,41,40,
      54,53,52,51,50,49,48,59,58,57,56,55,64,63,62,61,60,67,66,65,69,68]
LIMIT={'chinX':8,'chinY':10,'cheekLX':6,'cheekLY':6,'cheekRX':6,'cheekRY':6,
       'noseX':4,'noseY':4,'lipX':6,'lipY':6}
def transfer(source=ORIGINAL,first=54,end=264):
    A=json.loads((source/'poses.json').read_text())
    rest,delta,valid,radii=project(source)
    assert len(A)==end-first
    # Canonical coordinates are in millimetres on the neutral model. 2D
    # control ranges below use pixels of the 960 x 1200 illustration.
    F=FLIP;delta=(delta+delta[:,F]*[-1,1,1])/2
    D=delta[first:end]; P=rest+D; good=valid[first:end]
    a=[r['b'] for r in A]
    t0=len(a)
    def prior(k):return np.array([v[k] for v in a])
    def q(v,p):return np.percentile(v[good],p,axis=0)
    def centered(v):return v-q(v,50)
    def interval(v,minspan,lo=10,hi=95):
        return np.clip((v-q(v,lo))/max(minspan,float(q(v,hi)-q(v,lo))),0,1)
    def adapt(value,minspan,reach):
        v=centered(value)
        return reach*np.tanh(v/max(minspan,.88*q(abs(v),95)))
    # A response smaller than a physical floor is never promoted to a full
    # expression. Keep the scale common to the two sides.
    def paired(pair,minspan,reach):
        u=np.stack(pair,axis=1)
        c=centered(u)
        span=max(minspan,float(np.percentile(abs(c[good]),94)))
        return (reach*np.tanh(c/span)).T
    zone={};offsets={}
    def drive(group,name,values):
        assert name not in zone
        y=gaussian_filter1d(np.asarray(values,float),.68,axis=0,mode='nearest')
        if name in a[0]:y=np.clip(y,0,1)-prior(name)
        if name in LIMIT:y=np.clip(y,-LIMIT[name],LIMIT[name])
        assert y.shape==(t0,) and np.isfinite(y).all()
        zone[name]=group;offsets[name]=y
    # Bind pose: positive X in the source head is anatomical left. The
    # mirrored player places these controls on the image's left.
    brows=[[26,25,24,23,22],[21,20,19,18,17]]
    eyes=[[45,44,43,42,47,46],[39,38,37,36,41,40]]
    pupil=gaussian_filter1d(radii[first:end],1.35)
    drive(0,'irisRadius',np.clip(1.4*(pupil/q(pupil,50)-1),-.08,.08))
    # Recover local aperture from paired upper/lower samples. Horizontal
    # eye corners act as references; a blink closes both curves together.
    fused={}
    for side,word,k in zip('LR',('Left','Right'),eyes):
        upper=P[:,k[1:3],1];lower=P[:,[k[5],k[4]],1]
        gap=np.mean(lower-upper,axis=1)
        open_ref=max(q(gap,93),4.25)
        ratio=np.clip((open_ref-gap)/max(open_ref,5.6),0,1)
        old=prior('blink'+word)
        closed=np.maximum(.84*old,old*.41+ratio*.59)
        closed=np.where(old>.92,np.maximum(old,closed),closed)
        fused[side]=closed
    # Follow the 3D malar patches separately. A forward bulge expands
    # the cheek silhouette; the paper-like head shape stays bounded.
    for side,j,sign in [('L',68,-1),('R',69,1)]:
        drive(1,'cheek'+side+'X',adapt(D[:,j,0]+sign*.5*D[:,j,2],2.8,5.2))
        drive(1,'cheek'+side+'Y',adapt(D[:,j,1],2.8,5.3))
    for axis,c in enumerate('XY'):
        drive(1,'nose'+c,adapt(.65*D[:,30,axis]+.35*D[:,[31,35],axis].mean(1),1.5,2.7))
    m=live2d(source,first,end)
    zone['chinY']=3;offsets['chinY']=np.clip(m['chin'],-10,10)
    # 眉、眼皮、眼神、舌头、脸色：通用读数，左右分开
    R,_=read(source,first,end);face,fx=rig(R,m['lip'],fused)
    for s_,w_ in zip('LR',('Left','Right')):drive(0,'blink'+w_,face.pop('shut'+s_))
    for k_,v_ in face.items():zone[k_]=0;offsets[k_]=v_
    fx|=moods(R,m['lip'],fx);tg=fx['tg']
    for i_,l_ in enumerate(m['lip']):
        l_['x']+=round(float(fx['mx'][i_]),3)
        if tg[i_]>.03:l_['h']=max(l_['h'],round(float(5.5*min(1,tg[i_]*1.4)),3));l_['c']=round(l_['c']*(1-min(1,tg[i_]*2)),3)
    m['fx']=[{k_:round(float(v_[i_]),4) for k_,v_ in fx.items() if k_ not in('mx','line')} for i_ in range(len(a))]
    m['line']=[np.round(fx['line'][i_].ravel(),2).tolist() if tg[i_]>.015 else None for i_ in range(len(a))]
    return package(rest,P,a,zone,offsets,good,m,source,first)

def head(source,first,n):
    """头部角度。跟踪器已扣掉原本的坐姿，这里只去抖并限幅，再给一点惯性。"""
    rows=json.loads((source/'mp.json').read_text())
    ok=np.array([r['rect'] is not None for r in rows]);i=np.arange(len(rows))
    A=np.array([r['angle'] for r in rows],float)
    A=np.stack([np.interp(i,i[ok],A[ok,j]) for j in range(3)],1)
    A=A-np.median(A[ok],axis=0)*[.75,.75,.6]
    A=gaussian_filter1d(A,2.0,axis=0,mode='nearest')
    A=np.array([17,13,11])*np.tanh(A*[.95,.95,.85]/[17,13,11])
    return np.stack([spring(A[:,j],3.2,.85) for j in range(3)],1)[first:first+n]

def package(rest,P,a,zone,offsets,good,m,source,first):
    q={k:np.array([l[k] for l in m['lip']]) for k in m['lip'][0]}
    groups=[('大张口',q['h']*(1-q['c'])),('露齿笑',q['c']*q['h']),('闭嘴笑',np.where(q['h']<.4,q['sag'],-9)),
            ('鼓气',np.minimum(q['fl'],q['fr'])),('单边鼓',np.maximum(q['fl'],q['fr'])-np.minimum(q['fl'],q['fr'])),
            ('收圆',q['r']*(q['h']>2)*q['h']),('嘟嘴',q['p']),('闭嘴',np.where(q['h']<.4,-abs(q['sag']),-99))]
    floor=dict(大张口=6,露齿笑=2.5,闭嘴笑=2,收圆=2,鼓气=.5,单边鼓=.5,嘟嘴=.35,闭嘴=-9)
    marks=[];ix=np.arange(len(a))
    for label,score in groups:
        mask=good.copy()
        for _,k in marks:mask &= abs(ix-k)>min(9,len(ix)//10)
        s=np.where(mask,score,-np.inf);k=int(np.argmax(s))
        if s[k]>=floor[label]:marks.append([label,k])
    if not marks:marks=[['开头',0]]
    H=head(source,first,len(a))
    frames=[dict(a=v,d={name:round(float(d[i]),6) for name,d in offsets.items()},lip=m['lip'][i],
                 head=np.round(H[i],3).tolist(),flesh=np.round(m['flesh'][i],3).tolist(),fx=m['fx'][i],line=m['line'][i]) for i,v in enumerate(a)]
    return dict(frames=frames,zone=zone,limit=LIMIT,marks=marks,info=m['info'])
