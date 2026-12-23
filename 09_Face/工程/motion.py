"""真人读数 -> Live2D 嘴形参数。

GNM 只决定表演内容：张多大、嘴角往哪走、收不收圆、露不露牙。画成什么样由 live2d_mouth.js 负责。
左右差不取自 GNM：同一帧镜像后重测，左右差的相关只有 0.08 / -0.01，是模型自己的偏向，不是表情。
"""
from shared import ORIGINAL
from geometry import W
from lips import grid
from scipy.ndimage import gaussian_filter1d as G,maximum_filter1d,minimum_filter1d
import numpy as np
import json
import puff,flesh

KEYS=('w','sag','h','r','k','t','c','g','p','fl','fr','x','y')
def step(a,b,v):
    t=np.clip((v-a)/(b-a),0,1);return t*t*(3-2*t)

def read(src):
    """每帧的左右平均量，单位毫米，y 向下。"""
    E=np.load(src/'expression.npz')['pca'].astype(float)
    with np.load(W/'gnm_head.npz') as m:
        lip=np.stack([grid(m,k) for k in ('upper_lip','lower_lip')])
        T=m['template_vertex_positions'].astype(float);B=m['expression_basis'];vg=m['vertex_groups']
        names=[str(n) for n in m['vertex_group_names']]
        teeth=vg[names.index('teeth')]>.5
        front=(np.abs(T[:,0])<.008)&(T[:,2]>.112)
        up=np.flatnonzero(teeth&(vg[names.index('upper_teeth_and_gums')]>.5)&front)
        lo=np.flatnonzero(teeth&(vg[names.index('lower_teeth_and_gums')]>.5)&front)
        f=lambda ix:(T[ix]+np.einsum('te,e...k->t...k',E,B[:,ix].astype(float),optimize=True))*[-1000,-1000,1000]
        V,bite=f(lip),f(lo)[...,1].min(1)
        edge=(-1000*T[up,1]).max()          # 上切牙边缘固定在头骨上
        rest=T[lip]*[-1000,-1000,1000]
    def features(V):
        V=V.copy();mir=V[...,::-1,:]*[-1,1,1];V=(V+mir)/2
        U=V[...,0,:2,:,1].max(-2);L=V[...,1,:2,:,1].min(-2)
        c=(U+L)/2;x=V[...,:,1:4,:,0].mean((-3,-2))
        mid=lambda a:a[...,12:17].mean(-1)
        return dict(top=mid(U),low=mid(L),corner=c[...,[0,-1]].mean(-1),width=x[...,-1]-x[...,0],
                    depth=V[...,:,2,9:20,2].mean((-2,-1)))
    a=features(V);r=features(rest)
    a['gap']=a['low']-a['top'];a['teeth']=edge-a['top'];a['bite']=bite-edge;a['V']=(V+V[...,::-1,:]*[-1,1,1])/2
    r['bite']=(-1000*T[lo,1]).min()-edge
    return a,r

def spring(x,hz,zeta,fps=30,sub=8):
    """弹簧跟随。先加速后减速，带一点点过冲；离线数据按平均延迟整体提前，口型不拖后。"""
    n=len(x);t=np.arange(n*sub)/sub
    lag=2*zeta/(2*np.pi*hz)*fps
    goal=np.interp(t+lag,np.arange(n),x)
    w=2*np.pi*hz;dt=1/fps/sub;y=np.empty_like(goal);p,v=goal[0],0.
    for i,g in enumerate(goal):
        v+=dt*(w*w*(g-p)-2*zeta*w*v);p+=dt*v;y[i]=p
    return y[::sub]

def lean(src,n):
    """嘴角左右差。取自关键点，扣掉转头、点头带来的假高低，再留一段死区。"""
    rows=json.loads((src/'mp.json').read_text())
    if 'corner' not in rows[0]:return np.zeros(n)
    if rows[0].get('exact'):return G(np.array([r['corner'][0] for r in rows]),1.2,mode='nearest')      # 三维头直接给的，没有镜头误差
    ok=np.array([r['corner'] is not None for r in rows])
    if ok.sum()<20:return np.zeros(n)
    C=np.array([r['corner'] or [0,0,0] for r in rows],float)
    A=np.c_[np.ones(n),C[:,1:],C[:,1:]**2/30]
    keep=ok.copy()
    for _ in range(4):
        q=np.linalg.lstsq(A[keep],C[keep,0],rcond=None)[0];e=C[:,0]-A@q
        keep=ok&(abs(e)<2.5*max(.3,np.median(abs(e[ok]))*1.48))
    e=np.interp(np.arange(n),np.flatnonzero(ok),e[ok])
    e=G(e,1.6,mode='nearest')
    # 头转得离平时的角度越远，单目量出的高低差越不可信，逐渐收回到左右对称
    turn=np.interp(np.arange(n),np.flatnonzero(ok),np.abs(C[ok,1]-np.median(C[ok,1])))
    trust=1-step(5,11,G(turn,2,mode='nearest'))
    trust*=1-step(6,11,float(np.std(C[ok,1])))
    return np.sign(e)*np.maximum(0,abs(e)-.7)*trust

def fill(x,ok):
    i=np.arange(len(x));return np.interp(i,i[ok],x[ok])

def live2d(src=ORIGINAL,first=54,end=264):
    a,rest=read(src);n=len(a['gap'])
    rows=json.loads((src/'mp.json').read_text())
    ok=np.array([r['rect'] is not None for r in rows]);assert len(rows)==n and ok.sum()>=20
    flat=lambda v:np.stack([fill(c,ok) for c in v.reshape(n,-1).T],1).reshape(v.shape)
    a={k:G(flat(v),.7,axis=0,mode='nearest') for k,v in a.items()}
    gap=a['gap'];pc=lambda v,p:float(np.percentile(v[ok],p))
    # ── 开口。零点取这个人真正闭嘴时的读数，满幅取他自己的大张口，并限制在合理范围
    shut=np.median(gap[ok&(gap<=pc(gap,8)+.35)]);shut=float(np.clip(shut,-1.,.9))
    full=float(np.clip(pc(gap,97),10.,22))
    o=np.clip((gap-shut-.45)/(full-shut-.45),0,1.15)
    # 说话的开合幅度本来就小。小开口多放大一些，再把音节之间的起伏拉开。
    o=o**.78
    beat=o-G(o,6,mode='nearest')
    talk=1-step(.45,.8,G(o,12,mode='nearest'))
    o=np.clip(o+.3*talk*beat*step(.02,.2,o),0,1)
    # 听别人说话时嘴会微微张着不动。这种静止的小开口收成自然微张，真正开合时立刻放开。
    speed=G(abs(np.gradient(gap))*30,5,mode='nearest')
    idle=(1-step(2.5,7,speed))*(1-step(5.,8.,gap))
    o=o*(1-idle)+np.minimum(o,.13+.4*o)*idle
    o=np.where(gap-shut<.45,0,o)
    # ── 嘴角。闭嘴时直接看唇线弯度；张嘴后唇线被下颌拉弯，改看嘴角相对上唇的高度
    still=ok&(o<.03)
    bend=(a['top']+a['low'])/2-a['corner']
    base=.6*((rest['top']+rest['low'])/2-rest['corner'])+.4*(np.median(bend[still]) if still.sum()>9 else np.median(bend[ok]))
    base=float(np.clip(base,-3.2,.5))
    wide=a['width']-rest['width']
    lift=(rest['corner']-a['corner'])
    closed_form=(bend-base)*1.9+.34*wide
    xr=json.loads((src/'openxr.json').read_text())
    au=lambda k:G(fill(np.mean([[v for q,v in row.items() if q.startswith(k)] for row in xr],axis=1),ok),.9,mode='nearest')
    pull,pucker,funnel=au('lip_corner_puller'),au('lip_pucker'),au('lip_funneler')
    # 大张口时嘴角本来就会跟着下颌降一点；比这条线更低才是真的往下扯，这时嘴拉宽不再当成笑
    down=np.maximum(0,-(lift+1.2+.06*np.maximum(gap,0)));fear=np.clip(down/3.5,0,1)
    drop=au('lip_corner_depressor')
    open_form=15*np.maximum(0,pull-.05)+.42*wide*(1-fear)+.35*lift-2.2*down-5*np.maximum(0,drop-.08)
    mixo=step(.04,.3,o)
    # 嘴角落在开口高度的哪里：笑的时候在上三成；落到下半截、笑肌又没用力，嘴再宽也不是笑
    rel=(a['corner']-a['top'])/np.maximum(gap,4);glum=step(.60,.92,rel)*(1-step(.08,.2,pull))
    open_form=np.minimum(open_form,10*(1-glum)-1.8*glum)
    sag=(1-mixo)*closed_form+mixo*open_form
    sag=np.where(sag>0,9.6*np.tanh(sag/8.2),-5.8*np.tanh(-sag/6.2))
    # ── 宽度与收圆
    w=43+np.where(wide>0,15.5*np.tanh(wide*1.2/13),-17*np.tanh(-wide*1.55/15))
    front=a['depth']-np.median(a['depth'][ok])
    r=step(.42,1.1,.12*np.maximum(0,-wide)+1.7*funnel+.10*np.maximum(0,front)-.10*np.maximum(0,wide)-2.2*pull)
    w=w-r*(w-24)*.72
    # ── 牙。上牙露出多少、上下牙有没有咬合，都由头模直接算
    # 咬牙笑要停得住才算。带着笑说话时，字与字之间上下牙也会挨在一起，那是在说话，不该闪出一整排牙：
    # 前后 0.35 秒里嘴唇来回开合的路程，减去净变化，就是「在说话」的程度
    m=11;q_=np.pad(gap,m,mode='edge');path=np.convolve(np.r_[0,np.maximum(0,abs(np.diff(q_))-.02)],np.ones(2*m),'full')[2*m:2*m+n]
    talk_=G(step(1.2,3.,path-abs(q_[2*m:2*m+n]-q_[:n])),2.5,mode='nearest')
    c=(1-step(1.,3.2,a['bite']))*step(2.2,4.2,gap)*step(2.2,5.2,sag)*(1-r)*(1-talk_)
    c=np.minimum(c,maximum_filter1d(minimum_filter1d(c,5),5))         # 一晃而过（不到 0.15 秒）的也不算
    h=27.5*o
    t=np.clip(a['teeth'],0,9)*1.05*step(.02,.2,o)
    t=np.minimum(t,.36*h+.3)
    # ── 嘟嘴：闭着、收窄、又往前噘，才画成两片小嘴唇
    p=(1-step(.01,.07,o))*step(.05,.12,pucker)*step(.5,4.,-wide+.8)*(1-step(.5,3.,sag))
    # ── 鼓气。平时说话、大笑时腮部外鼓不超过 2.5 毫米，鼓气在 4 毫米以上，两者分得开
    push,cp=puff.measure(src)
    push=np.stack([G(fill(push[:,j]+2.5*cp[:,j],ok),1.,mode='nearest') for j in (0,1)],1)
    both=push.mean(1);side=push[:,0]-push[:,1]
    side=np.sign(side)*np.maximum(0,abs(side)-2.)       # 小于 2 毫米的左右差是模型偏向，不当真
    f=[step(2.7,4.4,both+s*side*.75)*(1-step(.1,.3,o)) for s in (1,-1)]
    puffed=np.maximum(*f)
    p=np.maximum(p,puffed)*(1-step(.05,.2,o));sag=sag*(1-.8*puffed);w=w-(w-24)*p*.55;w=w+(24-w)*puffed*.92;h=h*(1-puffed)
    g=step(.03,.2,o)*(1-.25*r)
    k=np.clip(2.1*lean(src,n),-7.5,7.5)*(1-.55*mixo)*(1-p)
    raw=dict(w=w,sag=sag,h=h,r=r,k=k,t=t,c=c,g=g,p=p,fl=f[0],fr=f[1])
    # ── 动作。开口最快，嘴角和宽度稍慢，略有回弹；这是 Live2D 嘴部物理的手感
    tune=dict(h=(9.5,.82),w=(6.2,.68),sag=(5.2,.72),r=(6.5,.85),k=(4.,.9),t=(8.,.95),c=(7.,1.),g=(7.,1.),p=(5.,.8),
              fl=(3.3,.38),fr=(3.1,.38))         # 腮帮子阻尼很低，鼓起和泄气后会轻轻抖一两下
    q={s:spring(raw[s],*tune[s]) for s in raw}
    q['c']=step(.22,.72,q['c'])          # 咬牙和张嘴是两张画，中间态尽快走过去
    q['h']=np.where(q['h']<.35,0,q['h'])*(1-.18*q['c'])
    q['w']=np.clip(q['w'],17.5,60)
    for s in ('r','c','g','p'):q[s]=np.clip(q[s],0,1)
    for s in ('fl','fr'):q[s]=np.where(q[s]<0,.22*np.tanh(q[s]/.22),np.minimum(q[s],1.35))*(abs(q[s])>.004)
    q['t']=np.clip(q['t'],0,.45*q['h']+.2)
    q['x']=np.zeros(n);q['y']=np.zeros(n)
    # 脸颊和下颌的前后起伏。零点取安静闭嘴的那些帧，跟随得松一点，肉有滞后和余颤
    C=np.stack([G(fill(v,ok),1.2,mode='nearest') for v in flesh.comps(src).T],1)
    calm=np.argsort(np.where(ok,q['h']+abs(q['sag'])+20*q['p'],1e9))[:max(12,n//8)]
    C=C-np.median(C[calm],0);C=np.stack([spring(v,4.2,.42) for v in C.T],1)
    info=dict(shut=round(shut,2),full=round(full,2),base=round(base,2))
    # 下巴跟着上下牙的实际距离走，咬牙笑时嘴张开但下巴不掉
    jaw=np.clip(a['bite']-rest['bite'],0,14)/12
    chin=spring(8.6*np.clip(.45*q['h']/27.5+.6*jaw,0,1),5.4,.7)
    grid=np.stack([V for V in a['V']])
    return dict(lip=[{s:round(float(q[s][i]),3) for s in KEYS} for i in range(first,end)],
                flesh=C[first:end],chin=chin[first:end],grid=grid[first:end],info=info,raw=raw)
