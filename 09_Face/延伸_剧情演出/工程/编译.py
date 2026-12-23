"""剧本 -> 三维头 26 个基础动作的曲线＋眼神＋头，存成和现有片段相同的文件。
python3 -B 工程/编译.py                       编译 剧本_给谁的礼物.txt，存到 _运行/剧情演示
python3 -B 工程/编译.py 别的剧本.txt 输出目录     存到别处
这里没有任何桑多涅的参数。她怎么动，全由 工程/adapt.py 从三维脸上量出来。"""
import 环境,json,re,sys
from pathlib import Path
from functools import lru_cache
import numpy as np
import gnm_pose as GP
import 口型
FPS=30
ACTS=['眉压','眉挑','眉内扬','瞪眼','下睑','嘴角扬','嘴角撇','腮鼓','闭眼','大张口','收圆','噘嘴','扯嘴','歪嘴','皱鼻','吐舌','舌偏']
PAIR=set(ACTS[:9])                                              # 分左右的
PART=dict(眉=['眉压','眉挑','眉内扬'],眼=['瞪眼','闭眼','下睑'],鼻颊=['皱鼻','腮鼓'],嘴=['嘴角扬','嘴角撇','大张口','收圆','噘嘴','扯嘴','歪嘴','吐舌','舌偏'])
OF={a:p for p,v in PART.items() for a in v}
LEAD=dict(眉=0.,眼=.04,鼻颊=.10,嘴=.16,头=.06,眼神=0.)               # 默认先后：眉眼先动，嘴后动
SIGNS=('眼泪','怒筋','蒸汽','吓青','冒汗','气红','害羞红','蚊香眼')                  # 自动冒出来的漫画符号，剧本里可以 开/关/自动
GAZE=dict(前=(0,0),左=(-1,0),右=(1,0),上=(0,1),下=(0,-1),左上=(-.8,.6),右上=(.8,.6),左下=(-.8,-.6),右下=(.8,-.6))
EASE=('平','猛','慢热','弹')

@lru_cache(1)
def library():
    """26 个基础动作。嘴的三个动作取自真人帧，里面混着眯眼（噘嘴会让眼缝小 4 毫米）；
    前 200 个系数只管两只眼睛周围，清零之后噘嘴就只是噘嘴，这样才能单独控制。"""
    base,d=GP.library();d={k:v.copy() for k,v in d.items()}
    for k in ('大张口','收圆','噘嘴','歪嘴','扯嘴'):d[k][:200]=0
    return base,d
def sides(a):return [a+'L',a+'R'] if a in PAIR else [a]

def load_moods(path):
    out={}
    for line in Path(path).read_text().splitlines():
        line=line.split('#')[0].strip()
        if not line:continue
        name,mix=[x.strip() for x in line.split('=',1)];out[name]=channels(mix.replace('，',','),name)
    return out
def channels(mix,where):
    w={}
    for item in filter(None,(x.strip() for x in mix.split(','))):
        k,v=item.split();w|=action(k,float(v),where)
    return w
def action(k,v,where):
    s=['L','R']
    if k[-1] in '左右' and k[:-1] in PAIR:s=['L' if k[-1]=='左' else 'R'];k=k[:-1]
    if k not in ACTS:raise SystemExit(f'{where}：没有「{k}」这个动作')
    return {k+x:v for x in s} if k in PAIR else {k:v}

# ── 读剧本 ────────────────────────────────────────────────────────────────
def options(tok,where):
    """把一行后面的「起0.3 停0.5 收0.4 只动眉、眼 先后眉0、嘴0.3 左1 右0.5 猛」拆出来，剩下的原样还回去。"""
    o={};rest=[]
    for t in tok:
        m=re.match(r'^(起|停|收|左|右)(-?[\d.]+)$',t)
        if m:o[m[1]]=float(m[2]);continue
        if t.startswith('只动') and len(t)>2:
            o['只动']=t[2:].split('、')
            for p in o['只动']:
                if p not in PART:raise SystemExit(f'{where}：「只动」后面写 眉、眼、鼻颊、嘴')
            continue
        if t.startswith('先后') and len(t)>2:
            o['先后']={}
            for q in t[2:].split('、'):
                m=re.match(r'(\D+)([\d.]+)$',q)
                if not m or m[1] not in LEAD:raise SystemExit(f'{where}：看不懂「{q}」')
                o['先后'][m[1]]=float(m[2])
            continue
        if t in EASE:o['快慢']=t;continue
        rest.append(t)
    return o,rest
@lru_cache(None)
def strength():return json.loads((环境.HERE/'强度校正表.json').read_text())
def by_look(m):
    """单个动作：写几成，桑多涅脸上就看着几成。左右一起做和只做一边是两条曲线。"""
    T=strength();n={k[:-1] for k in m if k[:-1] in PAIR and len(m)==2};o={}
    for k,v in m.items():r=T[k+'-' if v<0 and k+'-' in T else k[:-1] if k[:-1] in n else k];o[k]=float(np.sign(v)*np.interp(abs(v),r['看见'],r['写']))
    return o
def by_share(mix,t):
    """整套情绪：配比是按做足调好的，t<1 时让每个部位看着都是做足时的 t 成。t≥1 原样。
    眯眼、下眼皮、噘嘴会一起把眼睛合上，分别换算再叠起来会合过头，所以闭眼按两只眼总共合多少来算。"""
    if t>=1:return {k:v*t for k,v in mix.items()}
    T=strength();LID=dict(闭眼=.991,下睑=.34,瞪眼=-.565,眉压=.112,眉挑=-.228,腮鼓=.1,收圆=.2,噘嘴=.53,大张口=.016)
    name=lambda k,v:k+'-' if v<0 and k+'-' in T else k[:-1] if k[:-1] in PAIR and mix.get(k[:-1]+'L')==mix.get(k[:-1]+'R') else k
    def seen(n,v):x,i=np.unique(T[n]['写'],return_index=True);return float(np.interp(v,x,np.array(T[n]['看见'])[i]))       # 写到顶以后不再多算
    write=lambda n,v:float(np.interp(v,T[n]['看见'],T[n]['写']))
    o={k:float(np.sign(v))*write(name(k,v),t*seen(name(k,v),abs(v))) for k,v in mix.items()}
    lid=lambda m,s:sum(LID.get(k[:-1] if k[:-1] in PAIR else k,0)*v for k,v in m.items() if not(k[:-1] in PAIR and k[-1]!=s))/LID['闭眼']
    for s in 'LR':
        k='闭眼'+s
        if k in mix:o[k]=0.;o[k]=min(max(write('闭眼',t*seen('闭眼',max(lid(mix,s),0)))-lid(o,s),0),1.2)
    return o
def weights(rest,moods,where,fix=0):
    """「委屈 0.8 + 强笑 0.3」或「眉挑左 0.5」-> 动作配比。"""
    w={};name=[]
    for part in ' '.join(rest).split('+'):
        t=part.split()
        if not t:continue
        k,v=t[0],float(t[1]) if len(t)>1 else 1.
        if abs(v)>1.2:raise SystemExit(f'{where}：强度 {v} 超过 1.2')
        name.append(f'{k} {v:g}');m=(by_share(moods[k],v) if fix and v>0 else {a:x*v for a,x in moods[k].items()}) if k in moods else action(k,v,where)
        if fix and k not in moods:m=by_look(m)
        for a,x in m.items():w[a]=w.get(a,0)+x
    return w,' + '.join(name)
def read(path,moods=None):
    path=Path(path);moods=moods or load_moods(环境.OUT/'情绪表.txt')
    S=dict(片名=path.stem,拍=[],事件=[],字幕=[],道具=[],先后=dict(LEAD),起=.35,眨眼=0.,呼吸=1.,校正=0.);at=0.;end=None
    for no,raw in enumerate(path.read_text().splitlines(),1):
        line=raw.split('#')[0].strip();where=f'{path.name} 第 {no} 行'
        if not line:continue
        m=re.match(r'^【(.+?)】\s*([\d.]+)\s*秒',line)
        if m:
            at=end or 0.;end=at+float(m[2]);S['拍'].append([m[1],round(at,3),round(end,3)]);continue
        if line.startswith('片名'):S['片名']=line[2:].strip();continue
        if line.startswith('默认'):
            o,rest=options(line.split()[1:],where);S['先后']|=o.get('先后',{});S['起']=o.get('起',S['起'])
            for k,v in zip(rest[::2],rest[1::2]):
                if k not in('眨眼','呼吸','校正'):raise SystemExit(f'{where}：不认识「{k}」')
                S[k]=float(v)
            continue
        if end is None:raise SystemExit(f'{where}：先写一拍的标题，例如【偷看】 1.8秒')
        t=at;m=re.match(r'^\+([\d.]+)\s+(.+)$',line)
        if m:t+=float(m[1]);line=m[2]
        kind,*tok=line.split();sec=[x for x in tok if re.match(r'^[\d.]+秒$',x)];tok=[x for x in tok if x not in sec];dur=float(sec[0][:-1]) if sec else None
        if kind in('字幕','旁白','台词'):
            snd=None
            if '音' in tok:i=tok.index('音');snd=tok[i+1];del tok[i:i+2]
            size=1.
            if tok[-1].startswith('张口'):size=float(tok.pop()[2:])
            text=' '.join(tok)
            if kind=='台词':
                n=len(re.findall('[\u4e00-\u9fff]',text));dur=dur or .22*n;S['事件'].append(dict(类='台词',t=t,长=dur,文=text,音=snd,张口=size));S['字幕'].append([text,t,None,'台词'])
            else:S['字幕'].append([text,t,t+dur if dur else None,kind])
            continue
        if kind=='道具':S['道具'].append([' '.join(tok),t]);continue
        o,rest=options(tok,where);e=dict(类=kind,t=t,**o,行=no)
        if kind=='眼神':
            if rest[0] not in GAZE:raise SystemExit(f'{where}：眼神写 {"、".join(GAZE)}')
            d=float(rest[1]) if len(rest)>1 else 18.;e['值']=[d*x for x in GAZE[rest[0]]]
        elif kind=='头':
            v=[0.,0.,0.]
            for x in rest:
                m=re.match(r'(转|仰|歪)(-?[\d.]+)$',x)
                if not m:raise SystemExit(f'{where}：头写「转8 仰5 歪-3」')
                v['转仰歪'.index(m[1])]=float(m[2])
            for k,s in (('左',-1),('右',1)):
                if k in o:v[0]=s*o[k]
            e['值']=v
        elif kind=='符号':
            if rest[0] not in SIGNS or rest[1] not in('开','关','自动'):raise SystemExit(f'{where}：写「符号 眼泪 开 0.6」「符号 吓青 关」「符号 冒汗 自动」，可用 {"、".join(SIGNS)}')
            e|=dict(名=rest[0],开=rest[1]!='自动',量=0. if rest[1]!='开' else float(rest[2]) if len(rest)>2 else 1.)
        elif kind=='眨眼':e['样']=rest[0] if rest else '普通'
        elif kind in('情绪','叠加','动作'):
            w,e['名']=weights(rest,moods,where,S['校正'])
            for k,s in (('左','L'),('右','R')):
                if k in o:w={a:x*(o[k] if a[-1]==s and a[:-1] in PAIR else 1) for a,x in w.items()}
            if kind=='动作':e['覆盖']=list(w)
            if '只动' in o:
                w={a:x for a,x in w.items() if OF[a[:-1] if a[:-1] in PAIR else a] in o['只动']}
            e['配比']=w
        elif kind=='颤':e['名'],e['幅'],e['频']=rest[0],float(rest[1]),float(rest[2]);e['长']=dur or .8
        else:raise SystemExit(f'{where}：不认识「{kind}」')
        S['事件'].append(e)
    S['长']=end
    # 字幕没写时长的，留到下一条字幕或这一拍结束
    talk=[(e['t'],e['t']+e['长']) for e in S['事件'] if e['类']=='台词'];cap=sorted(S['字幕'],key=lambda c:c[1])
    for i,c in enumerate(cap):
        if c[2] is None:
            beat=next(b for b in S['拍'] if b[1]<=c[1]<b[2]);stop=max([beat[2]-.06]+[b+.35 for a,b in talk if a==c[1]])
            nxt=[d[1]-.05 for d in cap[i+1:]];c[2]=min([stop]+nxt[:1]+[end])
    S['字幕']=cap;return S

# ── 起收快慢 ──────────────────────────────────────────────────────────────
def shape(u,kind='平'):
    u=np.clip(u,0,1)
    if kind=='猛':return 1-(1-u)**3*(1+2.2*u*(1-u))                 # 一下子就到，最后轻轻停住
    if kind=='慢热':u=u**1.7
    if kind=='弹':return np.where(u<1,1-np.exp(-5*u)*(np.cos(6*u)+5/6*np.sin(6*u))+.005*u,1.)      # 过头 7% 再回来
    return u*u*u*(u*(6*u-15)+10)
class Track:
    """一个通道：若干次「走到某个值」相加。任何时候打断都不会跳。"""
    def __init__(s,v=0.):s.v0=v;s.k=[];s.add=[]
    def to(s,t,rise,v,ease='平'):s.k.append((t,max(rise,.034),v,ease))
    def over(s,t,a,hold,r,v,ease='平'):s.add.append((t,max(a,.034),hold,max(r,.034),v,ease))
    def at(s,t):
        y=np.full(len(t),s.v0);p=s.v0
        for a,r,v,e in sorted(s.k,key=lambda k:k[0]):y+=(v-p)*shape((t-a)/r,e);p=v
        for a,r,h,d,v,e in s.add:y+=v*(shape((t-a)/r,e)-shape((t-a-r-h)/d))
        return y

def perform(S,tail=.5):
    """剧本 -> 每帧的动作量 w、眼神 e、头 H（30 帧/秒）。tail 是结尾多算的几帧，给后面的弹簧用。"""
    names=list(library()[1]);n=int(round((S['长']+tail)*FPS));t=np.arange(n)/FPS;T={k:Track() for k in names};E=[Track(),Track()];Hd=[Track() for _ in range(3)];blinks=[];say=[]
    for e in S['事件']:
        lead=S['先后']|e.get('先后',{});rise=e.get('起',S['起']);ease=e.get('快慢','平');k=e['类'];delay=lambda a:lead[OF[a[:-1] if a[:-1] in PAIR else a]]
        if k=='情绪':
            scope=[a for a in names if '只动' not in e or OF[a[:-1] if a[:-1] in PAIR else a] in e['只动']]
            for a in scope:T[a].to(e['t']+delay(a),rise,e['配比'].get(a,0.),ease)
        elif k=='动作':
            for a in e['覆盖']:T[a].to(e['t']+(e.get('先后') and delay(a) or 0),rise,e['配比'].get(a,0.),ease)
        elif k=='叠加':
            for a,v in e['配比'].items():T[a].over(e['t']+(delay(a) if '先后' in e or len(e['配比'])>2 else 0),rise,e.get('停',.4),e.get('收',.35),v,ease)
        elif k=='眼神':
            for tr,v in zip(E,e['值']):tr.to(e['t'],e.get('起',.10),v,ease)
        elif k=='头':
            for tr,v in zip(Hd,e['值']):tr.to(e['t']+(lead['头'] if '先后' in e else 0),e.get('起',.55),v,ease)
        elif k=='眨眼':
            for d in dict(普通=[0],慢=[0],两下=[0,.27],三下=[0,.24,.48])[e['样']]:blinks.append((e['t']+d,1.9 if e['样']=='慢' else 1.))
        elif k=='台词':say.append(e)
        elif k=='颤':
            env=shape((t-e['t'])/.15)-shape((t-e['t']-e['长'])/.25);wave=e['幅']*env*np.sin(2*np.pi*e['频']*(t-e['t']))
            tr=Hd['转仰歪'.index(e['名'][1])] if e['名'][0]=='头' else None
            e['_波']=wave
    w=np.stack([T[a].at(t) for a in names],1);eye=np.stack([x.at(t) for x in E],1);H=np.stack([x.at(t) for x in Hd],1);j=names.index
    for e in S['事件']:
        if e['类']!='颤':continue
        v=e.pop('_波')
        if e['名'][0]=='头':H[:,'转仰歪'.index(e['名'][1])]+=v
        else:
            for a in action(e['名'],1.,'颤'):w[:,j(a)]+=v
    # 台词：嘴的开合换成口型，嘴角仍然是情绪的
    sylls=[]
    for e in say:
        M,on,sy=口型.track(e['文'],e['t'],e['长'],FPS,n,e['音'],e['张口']);sylls+=sy
        for i,(a,keep) in enumerate((('大张口',0.),('收圆',.1),('噘嘴',.35),('扯嘴',.3))):w[:,j(a)]=w[:,j(a)]*(1-on*(1-keep))+M[:,i]*on
        for a in ('嘴角撇L','嘴角撇R'):w[:,j(a)]*=1-.35*on
        smile=np.clip((w[:,j('嘴角扬L')]+w[:,j('嘴角扬R')])/2,0,1);w[:,j('扯嘴')]*=1-.85*on*smile          # 笑着说话：嘴已经咧开了，咬「i」音时不再往两边扯，嘴角也松一点，不然像龇牙
        for a in ('嘴角扬L','嘴角扬R'):w[:,j(a)]*=1-.22*on*smile
    # 眨眼：写明的，加上自动补的（避开闭眼、写明的前后 0.9 秒，也避开正在笑的时候：笑着闭眼会画成弯弯的笑眼）
    if S['眨眼']:
        c=.8*S['眨眼'];r=np.random.default_rng(5)
        while c<S['长']-.3:
            i=int(c*FPS)
            if all(abs(c-b)>.9 for b,_ in blinks) and w[max(0,i-9):i+10,j('闭眼L')].max()<.7 and w[max(0,i-9):i+10,j('嘴角扬L')].max()<.3:blinks.append((c,1.))
            c+=S['眨眼']*r.uniform(.75,1.25)
    for c,slow in blinks:
        d=t-c;b=np.where(d<0,1+d/.085/slow,np.where(d<.035*slow,1,1-(d-.035*slow)/.15/slow));b=np.clip(b,0,1);b=b*b*(3-2*b)
        for s in 'LR':k=j('闭眼'+s);w[:,k]=w[:,k]*(1-b)+np.maximum(w[:,k],1.6)*b
    if S['呼吸']:
        a=S['呼吸'];H+=a*np.stack([.55*np.sin(2*np.pi*.21*t+.4)+.25*np.sin(2*np.pi*.47*t),.5*np.sin(2*np.pi*.27*t+1.3),.45*np.sin(2*np.pi*.17*t+2.)],1)
    lo=np.array([-1.2 if a in('歪嘴','舌偏') else 0. for a in names]);w=np.clip(w,lo,np.where([a.startswith('闭眼') for a in names],2.,1.3))
    return w,np.repeat(eye[:,None],2,1),H,sorted(sylls)

# ── 三维头上的几条物理规矩，照搬 工程/perform.py 的 play() ─────────────────────
REST=GP.load_basis()[0]
def signs(S,n):
    """符号的手动开关：每个写过的符号一条「是否手动」和一条「手动时多强」。没写过的完全自动。"""
    t=np.arange(n)/FPS;out={}
    for k in dict.fromkeys(e['名'] for e in S['事件'] if e['类']=='符号'):
        on,v=Track(),Track()
        for e in S['事件']:
            if e['类']=='符号' and e['名']==k:
                r=e.get('起',.034 if e['t']==0 else .25);on.to(e['t']-(.1 if e['t']==0 else 0),r,float(e['开']),e.get('快慢','平'));v.to(e['t'],r,e['量'],e.get('快慢','平'))
        out[k]=[np.round(np.clip(on.at(t),0,1),4).tolist(),np.round(np.clip(v.at(t),0,1.15),4).tolist()]
    return out
def solid(w,base,lib):
    names=list(lib);j=names.index;w=w.copy();M=np.array([lib[k] for k in names])
    w[:,j('大张口')]=np.maximum(w[:,j('大张口')],.60*np.clip(w[:,j('吐舌')]*1.15,0,1))        # 舌头伸出来之前嘴先张开
    gap=lambda c,s:(lambda D,e:(D[...,e['low'][0],1]+D[...,e['low'][1],1]-D[...,e['up'][0],1]-D[...,e['up'][1],1])/2)(np.einsum('...e,ejk->...jk',c,GP.LB),GP.EYE[s])
    for s in 'LR':                                                                        # 上下眼皮刚好碰上就停，不互相穿过去
        k=j('闭眼'+s);dg=np.array([gap(v,s) for v in M]);R=REST[:,1];e=GP.EYE[s];g0=gap(base,s)+(R[e['low'][0]]+R[e['low'][1]]-R[e['up'][0]]-R[e['up'][1]])/2
        o=w.copy();o[:,k]=0;w[:,k]=np.minimum(w[:,k],np.maximum(0,(g0+o@dg+.45)/-dg[k]))
    ajar=np.max([w[:,j(k)]*g for k,g in(('大张口',1),('吐舌',1),('扯嘴',.1),('收圆',1))],0)                # 该闭上的嘴闭严
    return GP.seal(GP.cover(base+w@M),REST,1-np.clip((ajar-.04)/.12,0,1)),w

def warmup(n,names):
    """片头不播的「定标段」。读数是按整段的分位数定标的：谁都不动它，改一拍会连带改掉别的拍。
    所以在前面固定放一遍满幅的抬眉和张口，再垫上足够的平静帧，标准就钉死了。"""
    j=names.index;hold=max(54,int(.045*2.4*n));m=2*hold+60;pad=int(1.25*(n+m));w=np.zeros((pad+m+45,len(names)));t=np.arange(len(w))-pad
    for k,(acts,v) in enumerate(((('眉挑L','眉挑R'),1.15),(('大张口',),1.))):
        a=10+k*(hold+25);env=shape((t-a)/10)-shape((t-a-10-hold)/10)
        for x in acts:w[:,j(x)]=v*env
    return w
def compile_(S,out,tail=.5):
    base,lib=library();names=list(lib);w,eye,H,sylls=perform(S,tail);n=int(round(S['长']*FPS));pre=warmup(len(w),names);a=len(pre)
    W=np.concatenate([pre,w]);coef,W=solid(W,base,lib);z=np.zeros((a,2,2));out=Path(out);out.parent.mkdir(parents=True,exist_ok=True)
    GP.clip(out,coef,np.concatenate([z,eye]),np.concatenate([np.zeros((a,3)),H]))
    # poses.json 只要放映的那一段（和「表情变化」一样，取用时写起止帧）
    p=json.loads((out/'poses.json').read_text());(out/'poses.json').write_text(json.dumps(p[:n]))
    (out/'marks.json').write_text(json.dumps([[b[0],int(min(n-1,(b[1]+.62*(b[2]-b[1]))*FPS))] for b in S['拍']],ensure_ascii=False))
    info=dict(片名=S['片名'],fps=FPS,起=a,止=a+n,秒=S['长'],拍=S['拍'],字幕=S['字幕'],道具=S['道具'],符号=signs(S,n),字=sylls,动作名=names,动作=np.round(W[a:a+n],4).tolist(),眼神=np.round(eye[:n,0],2).tolist(),头=np.round(H[:n],2).tolist())
    (out/'剧情.json').write_text(json.dumps(info,ensure_ascii=False));return info
def take(src):
    """读回编译好的片段，变成 assemble.build 能直接用的一条。固定零点和满幅，见 映射.py。"""
    import 映射
    src=Path(src);i=json.loads((src/'剧情.json').read_text());c,i,auto=映射.transfer(src,i['起'],i['止']);take.auto=auto;return c,i
if __name__=='__main__':
    script=Path(sys.argv[1]) if len(sys.argv)>1 else 环境.OUT/'剧本_给谁的礼物.txt';out=Path(sys.argv[2]).resolve() if len(sys.argv)>2 else 环境.RUN/环境.NAME
    if not (out==环境.RUN/环境.NAME or out.is_relative_to(环境.TMP) or not out.exists()):raise SystemExit('输出目录已经存在，换个名字')
    S=read(script);i=compile_(S,out);c,_=take(out);(out/'controls.json').write_text(json.dumps({k:v for k,v in c.items() if k!='gnm'},ensure_ascii=False,allow_nan=False))
    print(f'{S["片名"]}：{len(S["拍"])} 拍 {S["长"]:.1f} 秒，{i["止"]-i["起"]} 帧；取用时起止帧 {i["起"]}–{i["止"]}\n{out}')
