"""写剧情时用的四个小工具。只依赖同目录的 强度校正表.json。

calibrate('眉压L', .5)   想让她做到五成，三维头上该写多少（左右同时做就写 calibrate('眉压', .5)）
calibrate_mix({...})     整个配比一起换算，左右都有时自动用「两边一起」那条曲线
按几成(mix, .5)          已经调好的整套表情（写 1 倍时好看的那种）只做五成，每个部位都落到五成附近
定标(scene)              在剧本前面垫一段平静和一次做足，让同一个强度在任何片段里都一样大

用法（接 perform.py 的格式）：
    新剧本, 起, 止 = 定标([(名,帧数,calibrate_mix(配比),眼神,头,None) for ...])
    c,e,H,marks = perform.play(base,lib,新剧本);out=GP.clip(名字,c,e,H)
    r = assemble.both(out,0,len(c))              # 必须整段一起算
    frames = r['frames'][起:止]                  # 再切，别把 起、止 传进 both()"""
import json
from functools import lru_cache
from math import ceil
from pathlib import Path
@lru_cache(None)
def table():return json.loads((Path(__file__).parent/'强度校正表.json').read_text())['动作']
def _at(xs,ys,v):
    if v>=xs[-1]:return ys[-1]
    i=next(k for k in range(1,len(xs)) if v<=xs[k]);a,b=xs[i-1],xs[i];return ys[i-1]+(ys[i]-ys[i-1])*(v-a)/(b-a)
def calibrate(name,strength):
    """strength：想看见几成（0–1，1＝这个动作写 1.0 时的样子）。返回该写给三维头的强度。"""
    T=table();c=T[name+'-' if strength<0 and name+'-' in T else name];v=abs(float(strength))
    return 0. if v<1e-6 else round(_at(c['看见'],c['写'],v),4)*(1 if strength>0 else -1)
def _pair(mix,k,f):
    """左右都有时，按两边有多接近，在「两边一起」和「单边」两条曲线之间取。"""
    v=mix[k];o=k[:-1]+{'L':'R','R':'L'}[k[-1]] if k[-1] in 'LR' else None;w=min(abs(v),abs(mix.get(o,0)))/max(abs(v),abs(mix.get(o,0)),1e-9) if o else 0
    return w*f(k[:-1],v)+(1-w)*f(k,v) if w else f(k,v)
def calibrate_mix(mix):return {k:round(_pair(mix,k,calibrate),4) for k in mix}
def seen(name,strength):
    """反过来：写了这么多，她脸上看见几成。"""
    T=table();c=T[name+'-' if strength<0 and name+'-' in T else name];return _at(c['看见'],c['原来'],abs(float(strength)))*(1 if strength>=0 else -1)
def 按几成(mix,t):
    """眯眼、下眼皮、噘嘴会一起把眼缝合上，单独换算再叠起来会合过头，所以眼睛按总的合眼量算。"""
    if t>=1:return {k:v*t for k,v in mix.items()}
    T=table();out={k:_pair(mix,k,lambda n,v:calibrate(n,t*seen(n,v))) for k in mix}
    lid=lambda m,s:sum(T.get(k,{}).get('合眼',0)*v for k,v in m.items() if k[-1]==s or k[-1] not in 'LR');one=T['闭眼L']['合眼']
    for s in 'LR':
        k='闭眼'+s
        if k in mix:out[k]=0.;out[k]=min(max((calibrate('闭眼',t*seen('闭眼',max(lid(mix,s),0)/one))*one-lid(out,s))/one,0),1.2)
    return {k:round(v,4) for k,v in out.items()}
def 定标(scene):
    """scene 同 perform.SCENE。返回 (新剧本, 起, 止)，止-起＝原来的帧数。"""
    calm=lambda n:('平静',n,{},(0,0),(0,0,0),None);n=sum(v[1] for v in scene)
    wide=sum(v[1]+20 for v in scene if any(k[:2] in('瞪眼','眉挑') for k in v[2]))
    lead=max(ceil(1.9*n)+60,14*wide);full=max(24,ceil(.07*(lead+n+123)));pad=-(lead+full+40)%83                     # 每 83 帧自然眨一次眼，补齐后眨眼时刻不变
    pre=[calm(lead+pad),('定标',full,{'眉挑L':1.2,'眉挑R':1.2,'大张口':1.1},(0,0),(0,0,0),None),calm(40)];a=sum(v[1] for v in pre);return pre+list(scene),a,a+n
