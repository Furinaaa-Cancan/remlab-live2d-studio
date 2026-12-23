"""弱表情测试集：真人幅度的动作配比 -> GNM 系数 + 真值标签。只写 weak/ 目录。"""
import sys;sys.path.insert(0,'工程')
import shared,json
import numpy as np
import gnm_pose as GP
from motion import spring
D='_tmp/weak/'
FPS=30
def LR(k,v):return {k+'L':v,k+'R':v}
def library():
    base,lib=GP.library()
    for k in('大张口','收圆','噘嘴'):lib[k][:200]=0        # 和 live_model.py 一致：嘴的动作不带眼睛
    names=list(lib)                                        # 26 个，和 live.js 同名同序
    # 桑多涅动作库里没有、真人生气和想哭时一定有的两个动作：AU24 抿唇，AU17 抬下巴
    ext={'抿嘴':GP.solve({51:(0,1.6,-1.5),50:(0,1.3,-1),52:(0,1.3,-1),57:(0,-1.8,-1.5),56:(0,-1.5,-1),58:(0,-1.5,-1),62:(0,.5,-1),66:(0,-.5,-1),48:(1.2,.3,0),54:(-1.2,.3,0)},ridge=.2),
         '翘下巴':GP.solve({57:(0,-3.,1.5),56:(0,-2.6,1.2),58:(0,-2.6,1.2),66:(0,-1.8,.5),65:(0,-1.6,.5),67:(0,-1.6,.5),51:(0,-1.3,.8),50:(0,-1.1,.5),52:(0,-1.1,.5),62:(0,-1.6,.5),61:(0,-1.4,.5),63:(0,-1.4,.5),8:(0,-1.8,1.),7:(0,-1.2,.5),9:(0,-1.2,.5)},ridge=.2)}
    lib.update(ext);A=np.stack([*[lib[k] for k in names],*GP.SEAL,GP.GUM,*ext.values()])
    return base,names,list(ext),A                          # A: 26 动作 + 闭唇3 + 盖牙龈1 + 2 个额外动作
# 每种表情在强度 1.0 时的配比：普通人认真做出来的程度，不是漫画式做满
MIX={
 'mild_anger':   ({**LR('眉压',.65),**LR('下睑',.35),**LR('嘴角撇',.30),'皱鼻':.15,'抿嘴':.3},(0,0),(0,-2,0),None,'AU4+7+15(+24)'),
 'held_anger':   ({**LR('眉压',.85),**LR('下睑',.6),**LR('闭眼',.12),**LR('嘴角撇',.3),'皱鼻':.35,'抿嘴':1.,'翘下巴':.4},(0,0),(2,-4,1),None,'AU4+7+17+24+38'),
 'shout_anger':  ({**LR('眉压',.95),**LR('瞪眼',.35),**LR('下睑',.4),**LR('嘴角撇',.4),'大张口':.9,'扯嘴':.55,'皱鼻':.65},(0,0),(0,3,0),'shout','AU4+5+7+9/10+16+20+27'),
 'sad':          ({**LR('眉内扬',.8),**LR('嘴角撇',.7),**LR('闭眼',.22),**LR('下睑',.15),'翘下巴':.25},(0,-8),(0,-6,3),None,'AU1+4+15(+17)'),
 'about_to_cry': ({**LR('眉内扬',.75),**LR('眉压',.2),**LR('嘴角撇',.65),**LR('下睑',.6),**LR('闭眼',.3),'翘下巴':1.,'抿嘴':.35},(0,-4),(0,-4,2),'tremble','AU1+4+7+15+17+24'),
 'sobbing':      ({**LR('眉压',.55),**LR('眉内扬',.4),**LR('闭眼',.85),**LR('下睑',1.),**LR('嘴角撇',.45),**LR('嘴角扬',.12),'大张口':.5,'扯嘴':.9,'皱鼻':.5},(0,0),(2,-4,-3),'sob','AU1+4+6+7+9/10+20+25/26+43'),
 'scared':       ({**LR('眉挑',.7),**LR('眉内扬',.45),**LR('瞪眼',.8),**LR('嘴角撇',.2),'大张口':.25,'扯嘴':.5},(0,0),(0,4,0),'shiver','AU1+2+4+5+20+26'),
 'surprised':    ({**LR('眉挑',.95),**LR('瞪眼',.8),'大张口':.6,'收圆':.2},(0,0),(0,3,0),None,'AU1+2+5+26'),
 'disgust':      ({**LR('眉压',.45),**LR('下睑',.5),**LR('闭眼',.2),**LR('嘴角撇',.5),'皱鼻':1.,'歪嘴':.15,'翘下巴':.3},(4,-2),(-4,3,-2),None,'AU4+7+9+10+15+17'),
 'smug':         ({'嘴角扬R':.75,'嘴角扬L':.2,'眉挑L':.5,**LR('闭眼',.25),'歪嘴':.2},(-6,-4),(-4,5,3),None,'AU2(L)+12(R)+43'),
 'shy_smile':    ({**LR('嘴角扬',.55),**LR('下睑',.35),**LR('眉内扬',.25),**LR('闭眼',.2),'抿嘴':.4},(-10,-12),(6,-6,4),None,'AU6+12+24'),
 'big_laugh':    ({**LR('嘴角扬',1.),**LR('下睑',.9),**LR('闭眼',.65),**LR('眉挑',.15),'大张口':.75},(0,0),(0,3,3),'laugh','AU6+12+26+43')}
LEVELS=[.25,.4,.6,.8,1.]
TARGET=['mild_anger','held_anger','shout_anger','sad','about_to_cry','sobbing','scared','surprised']
WANT={'mild_anger':'anger','held_anger':'anger','shout_anger':'anger','sad':'sad','about_to_cry':'cry','sobbing':'cry','scared':'fear','surprised':'fear','disgust':'disgust','smug':'smug','shy_smile':'smile','big_laugh':'laugh','talking':'neutral','neutral':'neutral','sweep':'sweep'}
SWEEP=[('眉压',LR('眉压',1.)),('眉内扬',LR('眉内扬',1.)),('眉挑',LR('眉挑',1.)),('下睑',LR('下睑',1.)),('闭眼',LR('闭眼',1.)),('瞪眼',LR('瞪眼',1.)),('嘴角撇',LR('嘴角撇',1.)),('嘴角扬',LR('嘴角扬',1.)),('皱鼻',{'皱鼻':1.}),('大张口',{'大张口':1.}),('扯嘴',{'扯嘴':1.}),('抿嘴',{'抿嘴':1.}),('翘下巴',{'翘下巴':1.})]
# 三个人：GNM 身份系数的随机种子、平静时脸上本来就带着的一点样子
PEOPLE=[dict(id=0,seed=11,amp=.0,rest={}),dict(id=1,seed=21,amp=1.,rest={**LR('眉压',.12),**LR('嘴角撇',.15)}),dict(id=2,seed=34,amp=1.,rest={**LR('眉挑',.12),**LR('闭眼',.10)})]
smooth=lambda u:np.clip(u,0,1)**2*(3-2*np.clip(u,0,1))
def envelope(n,on=.5,top=1.,off=.5):
    t=np.arange(n)/FPS;return smooth(t/on)*(1-smooth((t-on-top)/off))
def build(person,seed):
    """一个人的一段：平静 1.5 秒 + 轮到这个人的表情 + 说话 3 秒。返回每帧动作（含额外动作）、眼神、头、事件表"""
    base,names,ext,_=library();K=names+['闭唇0','闭唇1','闭唇2','盖牙龈']+ext;ix={k:i for i,k in enumerate(K)};r=np.random.default_rng(seed)
    W=[];E=[];H=[];ev=[];n0=0
    def push(name,level,n,w,e,h,**kw):
        nonlocal n0
        W.append(w);E.append(e);H.append(h);ev.append(dict(emotion=name,intensity=level,identity=person['id'],start=n0,end=n0+n,**kw));n0+=n
    flat=lambda n:(np.zeros((n,len(K))),np.zeros((n,2,2)),np.zeros((n,3)))
    push('neutral',0,45,*flat(45),note='calibration')
    order=[];p=person['id']
    if p<3:
        for a,name in enumerate(MIX):
            for b,l in enumerate(LEVELS):
                if (a+b)%3==p and (name in TARGET or l in(.4,.6,1.)):order.append((name,l))
        r.shuffle(order)
    for name,l in order:
        l=float(l);mix,gz,hd,act,au=MIX[name];n=int(2.*FPS);w,e,h=flat(n);v=envelope(n);t=np.arange(n)/FPS;tilt=float(r.uniform(-.18,.18));asym={}
        for k,x in mix.items():
            g=1+(tilt if k[-1]=='L' else -tilt if k[-1]=='R' else 0)*(0 if name=='smug' else 1);g*=float(r.uniform(.92,1.08));lag=int(r.integers(0,4))
            w[:,ix[k]]=l*x*g*np.r_[np.zeros(lag),v[:n-lag]];asym[k]=round(l*x*g,3)
        wob=lambda f,a:a*np.sin(2*np.pi*f*t+float(r.uniform(0,6)))*v
        if act=='shout':w[:,ix['大张口']]+=l*wob(3.1,.12)
        if act=='tremble':w[:,ix['翘下巴']]+=l*wob(8.,.14);w[:,ix['嘴角撇L']]+=l*wob(7.,.06);w[:,ix['嘴角撇R']]+=l*wob(7.,.06)
        if act=='sob':w[:,ix['大张口']]+=l*wob(3.,.18);w[:,ix['下睑L']]+=l*wob(3.,.12);w[:,ix['下睑R']]+=l*wob(3.,.12);h[:,1]+=l*wob(3.,1.5)
        if act=='shiver':h[:,0]+=l*wob(6.,.7)
        if act=='laugh':w[:,ix['大张口']]+=l*wob(4.4,.15);h[:,1]+=l*wob(4.4,1.8)
        e[:]=(np.array(gz)*(.4+.6*l))[None,None]*v[:,None,None];h+=np.array(hd)*(.4+.6*l)*v[:,None]
        push(name,l,n,w,e,h,want=WANT[name],au=au,side_tilt=round(tilt,3),apex=[n0+15,n0+45],peak_shares=asym)
    n=90 if p<2 else 60;w,e,h=flat(n);t=np.arange(n)/FPS;f=smooth(t/.2)*smooth((t[-1]-t)/.2)
    syll=np.clip(.16+.15*np.sin(2*np.pi*4.1*t+p)+.09*np.sin(2*np.pi*2.7*t+2*p)+.06*np.sin(2*np.pi*6.3*t),0,.5);w[:,ix['大张口']]=syll*f
    w[:,ix['噘嘴']]=np.clip(.32*np.sin(2*np.pi*1.3*t+p),0,1)*f;w[:,ix['收圆']]=np.clip(.30*np.sin(2*np.pi*1.7*t+1+p),0,1)*f;w[:,ix['扯嘴']]=np.clip(.22*np.sin(2*np.pi*1.1*t+2),0,1)*f
    for s in 'LR':w[:,ix['嘴角扬'+s]]=np.clip(.15*np.sin(2*np.pi*.7*t+2+p),0,1)*f;w[:,ix['眉挑'+s]]=np.clip(.35*np.sin(2*np.pi*.55*t+p),0,1)*f
    if p==1:                                                 # 说话时习惯性地微皱眉
        for s in 'LR':w[:,ix['眉压'+s]]=np.clip(.25*np.sin(2*np.pi*.5*t+1),0,1)*f
    h[:,0]=5*np.sin(2*np.pi*.6*t)*f;h[:,1]=3*np.sin(2*np.pi*1.1*t)*f;push('talking',1.,n,w,e,h,want='neutral')
    if p==0:                                                 # 单个动作慢慢做满：量响应曲线
        for k,mix in SWEEP:
            n=54;w,e,h=flat(n);v=np.r_[np.linspace(0,1,48),1-smooth(np.arange(1,7)/6)]
            for a,x in mix.items():w[:,ix[a]]=x*v
            push('sweep',1.,n,w,e,h,want='sweep',action=k)
    W=np.concatenate(W);E=np.concatenate(E);H=np.concatenate(H);N=len(W);t=np.arange(N)/FPS
    # 平静时本来就带着的样子、头和眼睛的小动作、自然眨眼
    truth=W.copy()                                           # 相对这个人平静脸的真值
    for k,x in person['rest'].items():W[:,ix[k]]+=x
    for j,(f,a) in enumerate([(.31,1.3),(.23,.9),(.17,.7)]):H[:,j]+=a*np.sin(2*np.pi*f*t+r.uniform(0,6))
    E[:,:,0]+=(1.2*np.sin(2*np.pi*.4*t))[:,None]
    for c in range(33,N,97):
        b=np.clip(1.2-abs(np.arange(N)-c)/2.2,0,1)
        for s in 'LR':
            j=ix['闭眼'+s]
            if not any(q['emotion']=='sweep' and q['start']-2<c<q['end']+2 for q in ev) and W[max(0,c-14):c+15,j].max()<.6:W[:,j]=np.maximum(W[:,j],b)
    return K,ix,W,truth,E,H,ev
def finish(W,ix,K):
    """闭唇和盖牙龈，和 perform.py 同一套；上下眼皮碰上就停"""
    base,names,ext,A=library();REST=GP.load_basis()[0];W=W.copy()
    gap=lambda c,s:(lambda D_,e:(D_[...,e['low'][0],1]+D_[...,e['low'][1],1]-D_[...,e['up'][0],1]-D_[...,e['up'][1],1])/2)(np.einsum('...e,ejk->...jk',c,GP.LB),GP.EYE[s])
    for s in 'LR':
        j=ix['闭眼'+s];dg=np.array([gap(v,s) for v in A]);R=REST[:,1];e_=GP.EYE[s];g0=gap(base,s)+(R[e_['low'][0]]+R[e_['low'][1]]-R[e_['up'][0]]-R[e_['up'][1]])/2
        o=W.copy();o[:,j]=0;W[:,j]=np.minimum(W[:,j],np.maximum(0,(g0+o@dg+.45)/-dg[j]))
    ajar=np.max([W[:,ix[k]]*g for k,g in(('大张口',1),('扯嘴',.1),('收圆',1))],0)
    c=GP.seal(GP.cover(base+W@A),REST,1-np.clip((ajar-.04)/.12,0,1))
    X=np.linalg.lstsq(A.T,(c-base).T,rcond=None)[0].T;print('重投影误差',abs(base+X@A-c).max());return X
if __name__=='__main__':
    base,names,ext,A=library();print(len(names),names,ext)
    for v,k in zip(A[-2:],ext):print(k,np.abs(np.einsum('e,ejk->jk',v,GP.LB)).max(0).round(1),'系数',abs(v).max().round(2))
    tot=0
    for p in PEOPLE:
        K,ix,W,truth,E,H,ev=build(p,100+p['id']);tot+=len(W);print(p['id'],len(W),len(W)/30,[(e['emotion'],e['intensity']) for e in ev])
    print(tot,tot/30)
