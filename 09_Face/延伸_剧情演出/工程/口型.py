"""台词 -> 嘴的张合。没有配音，只按拼音韵母估：每个字几个口型点，声母 b p m f 先把嘴闭上。
输出仍然是三维头上的动作量：大张口、收圆、噘嘴、扯嘴。"""
import re,sys
import numpy as np
# 韵母里每个音的口型：张、圆、噘、咧
V=dict(a=(.40,.0,.0,.05),o=(.20,.75,.25,0),e=(.22,.10,0,.03),i=(.17,0,0,.28),u=(.07,.85,.45,0),v=(.07,.75,.55,0),E=(.26,0,0,.22),n=(.14,0,0,.08),g=(.16,.05,0,.05),r=(.12,.25,.10,0))
FINAL=dict(a='a',o='uo',e='e',i='i',u='u',v='v',er='er',ai='aE',ei='Ei',ao='ao',ou='ou',an='an',en='en',ang='ag',eng='eg',ong='ug',ia='ia',ie='iE',iao='iao',iu='iou',ian='iEn',iang='iag',iong='vug',
           ua='ua',uo='uo',uai='uaE',ui='uEi',uan='uan',un='uen',uang='uag',ue='vE',ve='vE',vn='vn',van='vEn',ueng='ueg')
FINAL['in']='in';FINAL['ing']='ig'
PAUSE={'，':.7,'、':.5,'。':.5,'？':.6,'！':.5,'…':.9,'—':.5,'~':.5,'～':.5}
def pinyin(text):
    try:import pypinyin
    except ImportError:
        sys.path.append('/opt/homebrew/lib/python3.13/site-packages')
        try:import pypinyin
        except ImportError:raise SystemExit(f'这台电脑没有 pypinyin，请在台词后面写上拼音，例如：台词 礼物 1秒 音 li-wu（{text}）')
    return [p[0] for p in pypinyin.pinyin(text,style=pypinyin.Style.NORMAL,errors='ignore')]
def split(p):
    p=p.lower().replace('ü','v');m=re.match(r'(zh|ch|sh|[bpmfdtnlgkhjqxrzcsyw])?(.+)$',p);c,f=m.group(1) or '',m.group(2)
    if c=='y':f=dict(u='v',ue='ve',uan='van',un='vn',ong='iong').get(f,f if f.startswith('i') else 'i'+f);f={'io':'ou','ie':'ie'}.get(f,f)
    if c=='w':f=f if f=='u' else 'u'+f;f=dict(uei='ui',uen='un').get(f,f)
    if c in('j','q','x') and f[0]=='u':f='v'+f[1:]
    if c in('zh','ch','sh','r','z','c','s') and f=='i':f='e'
    return c,FINAL.get(f,'e')
def track(text,start,dur,fps,n,sound=None,size=1.):
    """返回 n x 4 的口型量，和 n 帧「正在说话」的程度。"""
    say=sound.split('-') if sound else None;unit=[];k=0
    for ch in text:
        if '\u4e00'<=ch<='\u9fff':unit.append(('字',ch))
        elif ch in PAUSE and unit:unit.append(('停',PAUSE[ch]*.8))
    while unit and unit[-1][0]=='停':unit.pop()
    chars=''.join(c for t,c in unit if t=='字');say=say or pinyin(chars)
    if len(say)!=len(chars):raise SystemExit(f'拼音个数对不上：{chars} / {say}')
    w=[1. if t=='字' else c for t,c in unit];last=max(i for i,u in enumerate(unit) if u[0]=='字');w[last]*=1.35
    edge=start+dur*np.r_[0,np.cumsum(w)]/sum(w);P=[(start-.07,(0,0,0,0))];sylls=[]
    for (t,c),a,b in zip(unit,edge[:-1],edge[1:]):
        if t=='停':P+=[(a+.04,(.03,0,0,0)),(b-.03,(.02,0,0,0))];continue
        s=say[k];k+=1;con,vow=split(s);L=b-a;sylls.append((round(a,3),c,s))
        if con in('b','p','m'):P.append((a+.01,(0,0,.05,0)));u=.32
        elif con=='f':P.append((a+.01,(.03,0,0,.1)));u=.32
        else:P.append((a+.01,tuple(.45*x for x in V[vow[0]])));u=.28
        for j,x in enumerate(vow):P.append((a+L*(u+(.84-u)*(j/max(1,len(vow)-1) if len(vow)>1 else .4)),V[x]))
    P.append((start+dur+.09,(0,0,0,0)));T=np.array([p[0] for p in P]);X=np.array([p[1] for p in P],float)
    o=np.argsort(T,kind='stable');T,X=T[o],X[o];keep=np.r_[True,np.diff(T)>1e-3];T,X=T[keep],X[keep]
    sub=8;t=np.arange(n*sub)/sub/fps;from scipy.interpolate import PchipInterpolator as Q;from scipy.ndimage import gaussian_filter1d as G
    M=np.where((t>=T[0])&(t<=T[-1]),1,0)[:,None]*np.nan_to_num(Q(T,X,axis=0,extrapolate=False)(t));M=G(M,.022*fps*sub,axis=0)[::sub]*size
    on=np.clip((np.arange(n)/fps-(start-.12))/.14,0,1)*np.clip(((start+dur+.16)-np.arange(n)/fps)/.18,0,1);on=on*on*(3-2*on)
    return np.maximum(0,M),on,sylls
