"""Transfer displacement, not identity. The markers only choose review frames."""
from shared import RUN,ORIGINAL
from geometry import project
from scipy.ndimage import gaussian_filter1d
import numpy as np
import json

LIMIT={'chinX':8,'chinY':10,'cheekLX':6,'cheekLY':6,'cheekRX':6,'cheekRY':6,
       'noseX':4,'noseY':4,'lipX':6,'lipY':6}
def transfer(source=ORIGINAL,first=54,end=264):
    A=json.loads((source/'poses.json').read_text())
    rest,delta,valid,radii=project(source)
    assert len(A)==end-first
    # Canonical coordinates are in millimetres on the neutral model. 2D
    # control ranges below use pixels of the 960 x 1200 illustration.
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
    for prefix,raw,scale,reach in [
        ('browY',[D[:,k,1].mean(1) for k in brows],3.2,4.5),
        ('browX',[D[:,k,0].mean(1) for k in brows],2,2.6),
        ('browSlope',[D[:,k[-1],1]-D[:,k[0],1] for k in brows],3,.085),
        ('arch',[D[:,k[2],1]-.5*(D[:,k[0],1]+D[:,k[-1],1]) for k in brows],1.5,2.5)]:
        for side,v in zip('LR',paired(raw,scale,reach)):drive(0,prefix+side,v)
    pupil=gaussian_filter1d(radii[first:end],1.35)
    drive(0,'irisRadius',np.clip(1.4*(pupil/q(pupil,50)-1),-.08,.08))
    # Recover local aperture from paired upper/lower samples. Horizontal
    # eye corners act as references; a blink closes both curves together.
    for side,word,k in zip('LR',('Left','Right'),eyes):
        upper=P[:,k[1:3],1];lower=P[:,[k[5],k[4]],1]
        gap=np.mean(lower-upper,axis=1)
        open_ref=max(q(gap,93),4.25)
        ratio=np.clip((open_ref-gap)/max(open_ref,5.6),0,1)
        old=prior('blink'+word)
        closed=np.maximum(.84*old,old*.41+ratio*.59)
        closed=np.where(old>.92,np.maximum(old,closed),closed)
        drive(0,'blink'+word,closed)
        ref=D[:,[k[0],k[3]],1].mean(1)
        for letter,t,b in zip('AB',k[1:3],[k[5],k[4]]):
            up=D[:,t,1]-ref
            low=D[:,b,1]-ref
            drive(0,'lidUp'+letter+side,adapt(up,3.1,3.35))
            drive(0,'lidLow'+letter+side,adapt(low,1.9,4.6))
    # Follow the 3D malar patches separately. A forward bulge expands
    # the cheek silhouette; the paper-like head shape stays bounded.
    for side,j,sign in [('L',68,-1),('R',69,1)]:
        drive(1,'cheek'+side+'X',adapt(D[:,j,0]+sign*.5*D[:,j,2],2.8,5.2))
        drive(1,'cheek'+side+'Y',adapt(D[:,j,1],2.8,5.3))
    for axis,c in enumerate('XY'):
        drive(1,'nose'+c,adapt(.65*D[:,30,axis]+.35*D[:,[31,35],axis].mean(1),1.5,2.7))
    jaw=D[:,[7,8,9],1].mean(1)
    chin_x=D[:,[7,8,9],0].mean(1)
    drive(3,'chinY',9.2*interval(jaw,13,12,98)-1.15*interval(-jaw,20))
    drive(3,'chinX',adapt(chin_x,3,5.7))
    from lips import transfer_lips
    lips,horiz,vert=transfer_lips(source,first,end)
    drive(2,'lipX',horiz)
    drive(2,'lipY',vert)
    return package(rest,P,a,zone,offsets,good,lips)

def package(rest,P,a,zone,offsets,good,lips):
    def points(q):return np.round(q[:,:2].reshape(-1),3).tolist()
    xy=np.concatenate([rest[None,:,:2],P[:,:,:2]],axis=0)
    lo=xy.min((0,1));hi=xy.max((0,1))
    origin=(lo+hi)/2
    u=np.array([s['top'] for s in lips])
    l=np.array([s['bottom'] for s in lips])
    gap=(l-u).max(1)
    w=np.array([s['w'] for s in lips])
    groups=[
        ('张口',gap),
        ('合唇',np.minimum(u[:,0],u[:,-1])-gap),
        ('嘴角高低',abs(u[:,0]-u[:,-1])),
        ('收窄',-w),
        ('展唇',w-.22*gap)]
    marks=[]
    ix=np.arange(len(a))
    for label,score in groups:
        mask=good.copy()
        for _,k in marks:mask &= abs(ix-k)>min(9,len(ix)//10)
        if not mask.any():mask=good
        marks.append([label,int(np.argmax(np.where(mask,score,-np.inf)))])
    frames=[dict(a=v,d={name:round(float(d[i]),6) for name,d in offsets.items()},pts=points(P[i]),lip=lips[i]) for i,v in enumerate(a)]
    return dict(frames=frames,rest=points(rest),zone=zone,limit=LIMIT,marks=marks,view=[*origin,715/max(hi-lo)])
