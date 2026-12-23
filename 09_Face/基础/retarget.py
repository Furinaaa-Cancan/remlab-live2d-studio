"""把 68 路 OpenXR 回归结果映射到已有画件。保留旧版视线、头姿和眨眼。
A / B 读取完全相同的源帧，B 额外提供左右眼睑、笑肌、眉弓及抿唇信号。
"""
import json
import numpy as np
from scipy.ndimage import gaussian_filter1d
from render_face import RUNTIME

FIRST=54
END=264

def retarget():
    mp=json.loads((RUNTIME/'mp.json').read_text())
    xr=json.loads((RUNTIME/'openxr.json').read_text())
    assert len(mp)==len(xr) and len(mp)>=END and mp[FIRST]['ready']
    K=list(xr[0])
    X=np.array([[row[k] for k in K] for row in xr])
    assert X.shape==(len(mp),68)
    # Symmetric filtering intentionally uses both neighbours for offline playback.
    S=gaussian_filter1d(X,sigma=.95,axis=0,mode='nearest')
    def pair(base,span,dead=.015):
        raw=S[:,[K.index(base+'_'+s) for s in ('l','r')]]
        # Shared scale retains asymmetry. Subtract resting level but keep a floor
        # on dynamic range so inactive or very noisy channels cannot saturate.
        lo,hi=np.percentile(raw,[8,96])
        return np.clip((raw-lo-dead)/max(span,hi-lo-dead),0,1)
    smile=pair('lip_corner_puller',.33)
    cheek=pair('cheek_raiser',.24)
    squint=pair('lid_tightener',.22)
    close=pair('eyes_closed',.58)
    outer=pair('outer_brow_raiser',.25)
    inner=pair('inner_brow_raiser',.25)
    knit=pair('brow_lowerer',.32)
    down=pair('lip_corner_depressor',.18)
    press=pair('lip_pressor',.17).mean(axis=1)
    stretch=pair('lip_stretcher',.26).mean(axis=1)
    purse=pair('lip_pucker',.22).mean(axis=1)
    wide=pair('upper_lid_raiser',.34).mean(axis=1)
    def scalar(key,span):
        v=S[:,K.index(key)]
        a,b=np.percentile(v,[8,98])
        return np.clip((v-a-.01)/max(span,b-a-.01),0,1)
    jaw=scalar('jaw_drop',.42)
    chin=scalar('chin_raiser_b',.48)
    lower=pair('lower_lip_depressor',.52).mean(axis=1)
    tension=pair('lip_tightener',.30).mean(axis=1)
    frames=[]
    for i in range(FIRST,END):
        a=mp[i]['face']; b=a.copy()
        # A value of one on xr enables the new shape controls. Store values in
        # display order (the player mirrors the performer).
        b['xr']=1.
        grin=float(smile[i].mean())
        lifted=float(cheek[i].mean())
        tight=float(squint[i].mean())
        # Laughing with a lifted lower lid is distinct from an ordinary blink.
        # Gate on smile and a persistent narrowed eye, not closure on its own.
        gate=np.clip((.72*grin+.28*a['smile']-.16)/.48,0,1)
        crinkle=min(1.,1.14*tight+.47*lifted)
        joy=gate*crinkle
        sulk=chin[i]*(1-min(1.,2.4*grin))*(1-jaw[i])*(.62+.38*tension[i])
        b['smile']=.24*a['smile']+.76*grin
        b['laugh']=min(1.,.25*a['laugh']+1.16*joy)
        b['cheek']=min(1.,.16*a['cheek']+.42*lifted+.55*joy)
        b['wow']=.26*a['wow']+.30*wide[i]
        b['lidup']=.32*a['lidup']+.68*wide[i]
        b['pout']=(.54*a['pout']+.46*purse[i])*(1-.58*grin)
        b['brow_worry']=.19*a['brow_worry']
        b['brow_up']=.30*a['brow_up']+.7*outer[i].mean()
        b['mouth']=max(.45*a['mouth']+.55*jaw[i],.24*lower[i]*gate)
        b['press']=press[i]*(1-b['mouth'])
        b['stretch']=stretch[i]
        for j,key in enumerate(('Left','Right')):
            s=key[0]
            b['smile'+key]=.33*a['smile'+key]+.67*smile[i,j]
            b['brow'+key]=.28*a['brow'+key]+.72*outer[i,j]
            b['tight'+s]=squint[i,j]
            b['lift'+s]=min(1.,cheek[i,j]+.65*joy)
            b['inner'+s]=inner[i,j]
            b['knit'+s]=knit[i,j]
            # A raised chin and compressed lips suggest a pout. This is a
            # stylistic rig response, not a measured corner depression.
            b['down'+s]=max(down[i,j]*(1-grin),min(1.,1.58*sulk))
            # Eyelids: a measured closed eye stays closed, and laughter can
            # raise the lower lid without causing a complete blink.
            blink=a['blink'+key]
            rest=.72*blink+.28*close[i,j]
            if blink>.88:rest=max(rest,blink)
            b['blink'+key]=rest+(1-rest)*(.79*joy+.05*squint[i,j])
        b['blink']=min(b['blinkLeft'],b['blinkRight'])
        clean=lambda obj:{k:round(float(v),6) for k,v in obj.items()}
        assert all(0<=v<=1.00001 for v in b.values())
        frames.append(dict(a=clean(a),b=clean(b)))
    # Filter the final rig controls too. Multiplication and min/max otherwise
    # turn small channel jitter into short flashes around the smile peaks.
    for key in frames[0]['b']:
        if key in ('xr','blink','wink'):continue
        width=.69 if key.startswith('blink') or key=='mouth' else 1.08
        values=gaussian_filter1d([row['b'][key] for row in frames],width,mode='nearest')
        for row,value in zip(frames,values):
            row['b'][key]=float(np.round(value,6))
    for row in frames:
        f=row['b']
        f['blink']=min(f['blinkLeft'],f['blinkRight'])
    marks=[['眯眼笑',120-FIRST],['张口笑',69-FIRST],['抿唇',148-FIRST],['闭眼',215-FIRST]]
    (RUNTIME/'poses.json').write_text(json.dumps(frames,allow_nan=False))
    return frames,marks
if __name__=='__main__':retarget()
