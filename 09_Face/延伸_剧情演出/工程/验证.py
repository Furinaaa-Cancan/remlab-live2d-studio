"""可控性的核对，全部用数字说话，不渲染。
1 只改一拍的强度，别的拍逐帧不变；2 只动一个部位，别的部位不变；3 强度和桑多涅的反应成比例；4 各部位先后照剧本来；5 没有单帧跳变、嘴合得拢、眼皮不穿。"""
import 环境,编译,映射,json,re,sys
from pathlib import Path
import numpy as np
TMP=环境.TMP/'片段';SCRIPT=环境.OUT/'剧本_给谁的礼物.txt'
def run(text,name):
    f=TMP/f'{name}.txt';f.write_text(text);S=编译.read(f);编译.compile_(S,TMP/name);return 编译.take(TMP/name)
def flat(c):
    """桑多涅这一侧的全部输出，逐帧。"""
    keys=[('d',k) for k in c['frames'][0]['d']]+[('lip',k) for k in c['frames'][0]['lip']]+[('fx',k) for k in c['frames'][0]['fx']]
    X=np.array([[f[a][b] for a,b in keys]+f['head']+f['eye']+f['flesh'] for f in c['frames']],float);return X,[f'{a}.{b}' for a,b in keys]+['head.转','head.仰','head.歪']+[f'eye.{i}' for i in range(4)]+[f'flesh.{i}' for i in range(len(c['frames'][0]['flesh']))]
def part(k):
    a,b=k.split('.',1)
    if a in('head','eye','flesh'):return dict(head='头',eye='眼神',flesh='颊')[a]
    if a=='lip' or b in('chinY','tg','tx'):return '嘴'
    if b.startswith(('brow','arch')):return '眉'
    if b.startswith(('ex','ey')):return '眼神'
    if b.startswith(('lid','blink')):return '眼皮'
    if b.startswith(('iris','is')):return '瞳孔'
    if b.startswith(('cheek','nose')):return '颊'
    return '符号'
VARY=[('只改眉','情绪 生气 1 只动眉 起0.2'),('只改右眉','动作 眉挑右 1.2 起0.2'),('只改眼皮','动作 闭眼 1.2 起0.2'),('只改一只眼','动作 闭眼左 1.2 起0.2'),('只改嘴','情绪 得意 1 只动嘴 起0.2'),('只改眼神','眼神 右上 24 起0.1'),('只改头','头 转10 仰6 歪6 起0.3')]
def insert(text,line,beat='委屈硬撑',at=2.05):
    """在某一拍末尾加一行。"""
    L=text.splitlines();i=next(k for k,x in enumerate(L) if x.startswith(f'【{beat}】'));j=next(k for k in range(i+1,len(L)) if L[k].startswith('【'));return '\n'.join(L[:j]+[f'  +{at} {line}']+L[j:])
if __name__=='__main__':
    base=SCRIPT.read_text();c0,i0=run(base,'验_原');X0,K=flat(c0);G0=np.array(c0['gnm']);fps=30
    print('— 1 只改一拍，别的拍变不变 —')
    for old,new,beat in (('情绪 惊喜 1 起0.24','情绪 惊喜 0.4 起0.24','惊喜'),('情绪 委屈 1 只动眉、眼 起0.45','情绪 生气 1.2 只动眉、眼 起0.45','委屈硬撑'),('情绪 得意 1 起0.3','情绪 得意 0.5 起0.3','得意')):
        assert base.count(old)==1,old;c,_=run(base.replace(old,new),'验_改');X,_=flat(c);bad=np.abs(X-X0)>2e-6;d=np.flatnonzero(bad.any(1));a,b=next((a,b) for n,a,b in i0['拍'] if n==beat)
        print(f'  「{old}」→「{new}」：本拍 {a:.1f}–{b:.1f} 秒，变了的帧 {d[0]/fps:.2f}–{d[-1]/fps:.2f} 秒，其余 {len(X)-d[-1]+d[0]-1}/{len(X)} 帧逐项相同（{X.shape[1]} 个量）')
    print('  对照，原来的编排（perform.play，整段定标）：')
    import perform,assemble,copy,gnm_pose as GP
    def old(sc,name):
        lib0,L=GP.library();co,e,H,m=perform.play(lib0,L,sc);o=GP.clip(TMP/name,co,e,H);(o/'marks.json').write_text(json.dumps(m));return flat(assemble.both(o,0,len(co)))
    Y0,KY=old(perform.SCENE,'验_旧原');sc=copy.deepcopy(perform.SCENE);k=[v[0] for v in sc].index('震惊');sc[k]=(*sc[k][:2],{a:.4*v for a,v in sc[k][2].items()},*sc[k][3:]);Y,_=old(sc,'验_旧改')
    a=sum(v[1] for v in sc[:k]);b=a+sc[k][1];far=np.r_[0:a-15,b+45:len(Y)];rng=np.ptp(Y0,0)+1e-9;D=np.abs(Y-Y0)[far];w=D.max(0)/rng;o=np.argsort(-w)[:4]
    print(f'  只把「震惊」从 1 改成 0.4：别的段落 {len(far)} 帧里 {(D>2e-6).any(1).mean():.0%} 跟着变，变得最多的 '+'、'.join(f'{KY[j]} {w[j]:.0%}' for j in o))
    print('— 2 只动一个部位 —')
    G=np.load(TMP/'验_原/expression.npz')['pca'][i0['起']:i0['止']].astype(float)
    from geometry import load_basis
    LB=load_basis()[1];zone=dict(眉=range(17,27),眼皮=range(36,48),鼻=range(27,36),嘴=range(48,68));at=int(9.95*fps)
    for label,line in VARY:
        c,_=run(insert(base,line),'验_部位');X,_=flat(c);g=np.load(TMP/'验_部位/expression.npz')['pca'][i0['起']:i0['止']].astype(float);mm=np.linalg.norm(np.einsum('e,ejk->jk',g[at]-G[at],LB),axis=1)
        rng=np.ptp(Y0,0)+1e-9;P={}
        for j,k in enumerate(K):
            if k in KY:P.setdefault(part(k),[]).append(abs(X[at,j]-X0[at,j])/rng[KY.index(k)])
        print(f'  {label:<6} 三维头（毫米） '+' '.join(f'{z} {mm[list(r)].max():.1f}' for z,r in zone.items())+'   桑多涅（占满幅） '+' '.join(f'{p} {max(v):.0%}' for p,v in P.items()))
    print('— 3 强度成不成比例（「委屈」「惊喜」各放 1.2 秒，取停住时）—')
    for m,ks in (('委屈',('d.browSlopeL','lip.sag')),('惊喜',('d.browYL','lip.h','lip.sag')),('生气',('d.browYL','lip.sag'))):
        t='默认 呼吸 0\n'+''.join(f'【{v}】 1.3秒\n  情绪 平静 1 起0.2\n  +0.4 情绪 {m} {v} 起0.3\n' for v in (.2,.4,.6,.8,1.,1.2));c,i=run(t,'验_强度');X,_=flat(c)
        print(f'  {m} 0.2→1.2：'+'；'.join(f'{k} '+' '.join(f'{X[int((b[2]-.08)*fps),K.index(k)]:.2f}' for b in i['拍']) for k in ks))
    print('— 4 先后照不照剧本（同一个「惊喜」，桑多涅各部位走到一半的时刻）—')
    for lead in ('眉0、眼0、嘴0','眉0、眼0.1、嘴0.3','眉0.3、眼0.3、嘴0'):
        c,i=run(f'默认 呼吸 0 先后{lead}\n【一】 2.5秒\n  +0.8 情绪 惊喜 1 起0.25\n','验_先后');X,_=flat(c)
        def half(k):
            v=X[:,K.index(k)];v=(v-v[5])/(np.median(v[-20:])-v[5]);j=np.flatnonzero(v>=.5)[0];return (j-1+(.5-v[j-1])/(v[j]-v[j-1]))/fps
        a,b=half('d.browYL'),half('lip.h');print(f'  先后{lead}：眉 {a:.2f} 秒，嘴 {b:.2f} 秒，嘴比眉晚 {b-a:+.2f} 秒')
    print('— 5 画面规矩 —')
    W=np.array(i0['动作']);N=i0['动作名'];D=np.einsum('te,ejk->tjk',G,LB)[...,1];lipgap=D[:,66]-D[:,62];mute=(W[:,[N.index(k) for k in('大张口','收圆','吐舌')]].max(1)<.02)&(W[:,N.index('扯嘴')]<.05)
    print(f'  该闭嘴的 {mute.sum()} 帧，桑多涅张口最大 {X0[mute][:,K.index("lip.h")].max():.2f} 像素；三维头内唇间距比自然闭合多出最大 {lipgap[mute].max():.2f} 毫米')
    import gnm_pose as GP
    R=编译.REST[:,1]
    for s in 'LR':
        e=GP.EYE[s];gap=(D[:,e['low'][0]]+D[:,e['low'][1]]-D[:,e['up'][0]]-D[:,e['up'][1]]+R[e['low'][0]]+R[e['low'][1]]-R[e['up'][0]]-R[e['up'][1]])/2;print(f'  画面{"左" if s=="L" else "右"}眼缝最小 {gap.min():.2f} 毫米（负数超过 0.5 才算穿过去）')
