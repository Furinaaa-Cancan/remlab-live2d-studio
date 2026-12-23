"""通用的脸部读数：GNM 三维脸 -> 桑多涅的眉、眼、舌、脸色。
没有「生气」「震惊」这样的预设。每个量都是三维头上量出来的毫米或角度，左右分开，
按这个人自己的幅度定增益，再连续地映射到绑定参数，所以任意组合都有结果。
只有最后的 moods() 是半写死的：把几个读数的强弱合成脸色和漫画符号，页面里可以关。"""
import shared,json
import numpy as np
from scipy.ndimage import gaussian_filter1d as G,minimum_filter1d,grey_closing,grey_opening
# 眨一下眼不到 10 帧。判断情绪时把它抹掉，瞳孔、脸色和笑眼才不会跟着闪
steady=lambda v,n=11:grey_opening(np.asarray(v,float),n,mode='nearest')
bridge=lambda v,n=13:grey_closing(np.asarray(v,float),n,mode='nearest')
from geometry import project,W
from motion import spring,step,fill
import gnm_pose as GP,oral

# 真人视频里 GNM 的左右差大多是模型噪声（镜像再推理几乎不相关）。
# 下面是三段真人素材里各量左右差的 98 分位，毫米；小于它不当真，超过一倍才完全相信。
NOISE=dict(browIn=1.5,browOut=1.9,lid=.75,low=.65)
# 一个人把这个动作做足大约多少毫米。幅度小的人会被放大，但最多放大到 1/FLOOR 倍，静止时的抖动不会被当成表情。
FULL=dict(browIn=6.,browOut=6.,wide=3.,low=2.6)
FLOOR=.6
BROW=dict(L=([22,23],[26,25]),R=([21,20],[17,18]))          # 内端、外端
EYE=dict(L=(44,43,46,47,45,42),R=(38,37,40,41,39,36))       # 画面左上、右上、左下、右下、左角、右角

def soft(u):
    a=abs(u);return np.sign(u)*np.where(a<.8,a,.8+.4*np.tanh((a-.8)/.4))
def split(l,r,noise):
    """左右差先过死区，再加回到平均值上。"""
    c,d=(l+r)/2,l-r;d=d*step(noise,2*noise,abs(d));return c+d/2,c-d/2

def read(src,first,end):
    rest,D,ok,_=project(src);n=len(D);P=rest+D
    F=lambda v:G(fill(v,ok),.8,mode='nearest')
    zero=lambda v:v-np.median(v[ok])
    def gain(x,full):
        """这个人的幅度：97 分位，限制在 FLOOR 到 1 倍标准幅度之间。"""
        p=float(np.percentile(abs(np.concatenate([v[ok] for v in x])),97));return [soft(v/np.clip(p,FLOOR*full,full)) for v in x]
    y=lambda ids:zero(F(D[:,ids,1].mean(1)))
    q={}
    for part,j in (('browIn',0),('browOut',1)):
        l,r=split(y(BROW['L'][j]),y(BROW['R'][j]),NOISE[part]);q[part+'L'],q[part+'R']=gain((l,r),FULL[part])
    for part,j,full in (('up',(0,1),FULL['wide']),('low',(2,3),FULL['low'])):
        for k,i in enumerate(j):
            # 按离鼻子远近配对，左右眼的同一位置互相比较
            a=y([EYE['L'][i]]);b=y([EYE['R'][j[1-k]]]);a,b=split(a,b,NOISE['lid' if part=='up' else 'low'])
            q[f'{part}L{"AB"[k]}']=a;q[f'{part}R{"BA"[k]}']=b
    ap={}
    for s in 'LR':
        gap=(P[:,EYE[s][2],1]+P[:,EYE[s][3],1]-P[:,EYE[s][0],1]-P[:,EYE[s][1],1])/2;ap[s]=F(gap)
    l,r=split(ap['L'],ap['R'],1.4)
    for s,v in (('L',l),('R',r)):
        ref=max(float(np.percentile(v[ok],60)),5.);q['shut'+s]=np.clip(1-v/ref,0,1);q['wide'+s]=bridge(np.clip((v-ref)/4.,0,1.2))
    # 眼球：GNM 有左右两个眼球关节。GMR 不输出眼神，真人视频里没有这份数据时为 0
    f=src/'eyes.npz';q['gaze']=np.load(f)['gaze'].astype(float) if f.exists() else np.zeros((n,2,2))
    # 舌尖伸出下唇多少、往哪边偏
    O=oral.rig(np.load(src/'expression.npz')['pca'].astype(float));out=F(O['out'])
    q['tongue']=step(.16,.5,out);q['tongueLen']=np.clip(out,0,1.15)
    # 舌头 7 个截面的中线：和左边三维头里看到的是同一条。相对下唇内沿，毫米，x 向画面右、y 向下、z 向外
    C=np.stack([np.stack([np.interp(oral.CUTS,oral.SS,l[:,k]) for k in range(3)],1) for l in O['line']])*[-1,-1,1];L0=(rest[66]+D[:,66])[:,None]
    q['tongueX']=np.clip(F(C[:,-1,0]-L0[:,0,0])/14,-1.2,1.2)
    q['tongueLine']=G(C-L0,.9,axis=0,mode='nearest')
    # 整张嘴往一边歪
    x=zero(F(D[:,48:60,0].mean(1)-D[:,30,0]));q['mouthX']=np.sign(x)*np.maximum(0,abs(x)-1.2)
    q['nose']=np.clip(-y([31,32,34,35])/2.4,0,1)
    f=src/'blend.json'
    if f.exists():fuse(q,json.loads(f.read_text()))
    return {k:v[first:end] for k,v in q.items()},ok[first:end]

def fuse(q,rows):
    """真人视频另有 MediaPipe 的 52 个读数。GMR 对皱眉、哭眉、挤眼不敏感，两边取更强的那个。
    每个量先减掉这个人平时的底数，天生眉压得低的人不会一直显得在生气。"""
    def v(k,cap=.3):
        x=np.array([(r or {}).get(k,np.nan) for r in rows],float);ok=np.isfinite(x)
        if ok.sum()<20:return np.zeros(len(x))
        return G(np.interp(np.arange(len(x)),np.flatnonzero(ok),x[ok])-min(cap,float(np.median(x[ok]))),1.,mode='nearest')
    up=v('browInnerUp',.8)
    for s,w in (('L','Left'),('R','Right')):
        down=np.clip((v('browDown'+w)-.10)/.36,0,1.1);lift=np.clip((up-.7*v('browOuterUp'+w,.8)-.08)/.20,0,1.1)*(1-np.clip(down,0,1))
        q['browIn'+s]=np.where(lift>.02,np.minimum(q['browIn'+s],-lift),np.maximum(q['browIn'+s],down))
        tight=step(.18,.34,v('eyeSquint'+w))
        for k in 'AB':q[f'low{s}{k}']=np.minimum(q[f'low{s}{k}'],-2.4*tight)

def rig(q,lip,blink):
    """读数 -> 绑定参数。返回眉眼的位移 d、眼神舌头等 fx、合眼量。"""
    n=len(blink['L']);d={};fx={}
    L=lambda k:np.array([v[k] for v in lip]);sp=lambda v,hz=5.5,z=.62:spring(np.asarray(v,float),hz,z)
    # 两只眼闭合程度差不多时当成一起动，差得明显才是单眼
    lids={s:np.maximum(step(.10,.86,q['shut'+s]),blink[s]) for s in 'LR'};mean=(lids['L']+lids['R'])/2;apart=(lids['L']-lids['R'])/2;apart=apart*step(.10,.26,abs(apart));lids=dict(L=mean+apart,R=mean-apart)
    for s in 'LR':q['lid'+s]=np.clip(lids[s],0,1)
    for s,sign in (('L',1),('R',-1)):
        i,o=q['browIn'+s],q['browOut'+s]
        # 往下压比往上挑幅度小一些，否则会盖住眼睛
        f=lambda v:np.where(v>0,11.5*v,13*v);i,o=f(i),f(o)
        d['browY'+s]=sp(1.05*(.55*i+.45*o));d['browSlope'+s]=sp(sign*np.clip((i-o)/36,-.42,.42))
        d['browX'+s]=sp(sign*5.5*np.clip(q['browIn'+s],0,1));d['arch'+s]=sp(-2.6*np.clip(-o/13,0,1))
        shut=np.clip(lids[s],0,1);half=.62*step(.10,.66,shut)*(1-step(.66,.92,shut));d['shut'+s]=np.clip(sp(np.maximum(step(.45,.95,shut)*shut,step(.66,.86,shut)),9,.9),0,1)
        # 上眼皮的倾斜 = 头模眼皮自己的斜度 + 被眉头压下来的部分；眉头扬起时外眼角往下垂
        press=np.clip(i,0,12)*.95;droop=np.clip(-(i-o),0,20)*.42;wide=9.5*np.clip(q['wide'+s],0,1)
        a,b=q[f'up{s}A'],q[f'up{s}B'];tilt=1.5*(b-a)*(1-.7*shut)
        inner,outer=press-wide,droop-wide+.25*press
        inner,outer=inner+20*half,outer+20*half
        A,Bp=(outer,inner) if s=='L' else (inner,outer)
        d['lidUpA'+s]=sp(np.clip(A-tilt/2,-10,22));d['lidUpB'+s]=sp(np.clip(Bp+tilt/2,-10,22))
        lowA,lowB=(np.clip(2.6*q[f'low{s}{k}'],-9,5) for k in 'AB');d['lidLowA'+s]=sp(lowA);d['lidLowB'+s]=sp(lowB)
        g=q['gaze'][:,0 if s=='L' else 1]
        # 眼白露出多少跟着转角走：往上翻到 35 度只剩一条虹膜边
        # 往鼻子转时少走一点，虹膜不会被内眼角切掉
        inward=1 if s=='L' else -1;ex=np.tanh(g[:,0]/24);fx['ex'+s]=sp(np.where(ex*inward>0,13.5,17)*ex,7,.8);fx['ey'+s]=sp(np.where(g[:,1]>0,-33*np.tanh(g[:,1]/26),-17*np.tanh(g[:,1]/22)),7,.8)
        fx['is'+s]=sp(1-.46*step(.35,1.,(q['wideL']+q['wideR'])/2),6,.6)          # 两只眼珠永远一样大
    fx['brow']=step(.3,.75,G(np.max([abs(q[k+s]) for k in('browIn','browOut') for s in 'LR'],0),2))
    fx['tg']=np.clip(sp(q['tongueLen']*q['tongue'],5.5,.5),0,1.25);fx['tx']=sp(q['tongueX'],3.4,.32)
    # 舌头每一段都有自己的弹簧，越靠舌尖越软、越慢，甩起来会拖后
    hz=np.linspace(6.5,3.3,7);ze=np.linspace(.8,.30,7);tl=q['tongueLine']
    fx['line']=np.stack([np.stack([sp(tl[:,j,c],hz[j],ze[j]) for c in range(3)],1) for j in range(7)],1)
    fx['mx']=sp(np.clip(1.15*q['mouthX'],-9,9))
    return d,fx

def moods(q,lip,fx):
    """半写死的一层：几个读数一起变强时，脸色和漫画符号自动浮出来。"""
    L=lambda k:np.array([v[k] for v in lip]);c=lambda v:np.clip(v,0,1)
    m=lambda k:(q[k+'L']+q[k+'R'])/2;lo=lambda k:np.minimum(q[k+'L'],q[k+'R'])
    down,upin=c(m('browIn')),c(-m('browIn'));rise=c(-m('browOut'));wide,shut=m('wide'),steady(lo('shut'))
    frown=c(-L('sag')/3.6);smile=c(L('sag')/6);opened=c(L('h')/20);tight=c(-(q['lowLA']+q['lowLB']+q['lowRA']+q['lowRB'])/4/2.2)
    sadbrow=c(upin-rise*.9)
    anger=c(1.25*down*(.45+.35*frown+.3*opened+.2*c(q['nose']))*(1-smile))*(1-.45*step(.15,.55,shut))*(1-.55*step(.45,.8,abs(q['gaze'].mean(1)[:,0])/26))     # 眼神别开是嫌弃，不是冲着人发火
    # 光皱着眉心只是发愁；眼睛也眯起来、并且持续一小会儿，才算哭
    hold=lambda v,n:minimum_filter1d(np.asarray(v,float),n,mode='nearest')
    narrow=np.maximum(step(.18,.5,shut),step(.45,.85,tight))
    sad=hold(c(1.7*sadbrow*(.35+.65*np.maximum(frown,opened))*(1-smile)*narrow),7)
    shock=c(1.2*c(wide*1.3)*(.4+.6*rise)*(.45+.55*opened))*(1-q['tongue'])
    g=q['gaze'];speed=np.hypot(*np.gradient(g.mean(1),axis=0).T)*30
    # 闭着的眼睛是哪一种：笑出来的弯成 ^，用力挤的才折成 ><。看眉头和鼻梁有没有一起使劲。左右分开算
    strain=np.maximum(step(.35,.85,down),step(.45,.9,c(q['nose']))*step(.1,.4,down));low1=lambda s:c(-(q['low'+s+'A']+q['low'+s+'B'])/2/2.2)
    # 两只眼一样闭着时，要两边下眼皮都使劲才算挤眼；单边的读数抖一下不算
    both=1-step(.12,.35,steady(abs(q['lidL']-q['lidR'])));push=np.minimum(low1('L'),low1('R'))
    kind={}
    for s in 'LR':
        k=step(.60,.92,steady(q['lid'+s]));kind['gt'+s]=hold(k*step(.45,.9,both*push+(1-both)*low1(s))*strain,5);kind['joy'+s]=k*step(.22,.7,smile)*(1-strain)
    # 笑的时候眼睛往弯了眯（半眯也算），不是压成一条平线
    kind['beam']=step(.15,.62,smile)*(1-strain)*(1-step(.3,.6,anger))
    out=dict(**kind,red=anger*step(.38,.66,anger),vein=step(.50,.68,anger),steam=step(.6,.9,anger)*step(.3,.7,opened),
             blue=step(.45,.95,shock),tear=step(.35,.8,sad),
             spiral=step(150,320,G(speed,5)),                                  # 眼珠一直打转
             sweat=step(.5,.9,c(abs(g.mean(1)[:,0])/26)*c(.3+frown+.5*opened))*(1-anger)*(1-smile),
             flush=c(sadbrow*.35+.8*smile*c(-g.mean(1)[:,1]/16)))
    return {k:np.clip(spring(G(np.asarray(v,float),1.2,mode='nearest'),3.2,.75),0,1.15) for k,v in out.items()}

def noise():
    """重新量 NOISE 用的。"""
    for n in ('表情变化','连续说话','大声说话'):
        rest,D,ok,_=project(shared.RUN/n);D=D-np.median(D[ok],0);y=lambda i:D[ok][:,i,1].mean(1);p=lambda a:round(float(np.percentile(abs(a),98)),2)
        print(n,'眉内',p(y(BROW['L'][0])-y(BROW['R'][0])),'眉外',p(y(BROW['L'][1])-y(BROW['R'][1])),'上睑',p(y([44,43])-y([38,37])),'下睑',p(y([46,47])-y([40,41])),
              '幅度 眉内',p((y(BROW['L'][0])+y(BROW['R'][0]))/2),'眉外',p((y(BROW['L'][1])+y(BROW['R'][1]))/2),'上睑',p((y([44,43])+y([38,37]))/2))
if __name__=='__main__':noise()
