"""几处改法先在内存里试，看值不值得改。工程文件一个字没动。"""
from 管线 import *
import 通道,expressive
rest={k:v[20] for k,v in 通道.channels(go([calm(60)],blink=False,name='试')).items()}
def at(m,raw=False):
    f=run if raw else go;d=通道.channels(f([calm(40),beat(m,60),calm(40)],blink=False,name='试'));return {k:round(float(v[90]-rest[k]),1) for k,v in d.items()}
R={}
def show(tag,f=at):
    r={}
    for t in (.1,.2,.3,.5):
        a=f({'眉压L':t});b=f({'眉挑L':t});c=f({'下睑L':t});e=f({'闭眼L':.8*t+.3});r[f'只写左边 {t}']=dict(压眉=[a['眉内L'],a['眉内R']],挑眉=[b['眉外L'],b['眉外R']],下睑=[c['下睑L'],c['下睑R']])
    a=f({'闭眼L':.45});r['闭左眼 0.45']=[a['眼缝L'],a['眼缝R']]
    for k in ('噘嘴','收圆','大张口'):
        a=f({k:1.});r[k+' 1.0']={c:a[c] for c in ('眼缝L','上睑L','眉内L','嘴宽','开口','嘴角','收圆','嘟嘴')}
    a=f({'大张口':.6});r['大张口 0.6']={c:a[c] for c in ('嘴角','眯弯','开口','下睑L')}
    a=f({'歪嘴':.2});r['歪嘴 0.2']=a['嘴移']
    R[tag]=r;print('\n##',tag);[print('  ',k,v) for k,v in r.items()]
show('现在')
keep=expressive.split;expressive.split=lambda l,r,n:(l,r);show('split() 不设左右差死区');expressive.split=keep
old={k:LIB[k].copy() for k in ('噘嘴','收圆','大张口')}
for k in old:LIB[k][:200]=0
show('噘嘴、收圆、大张口去掉眼部系数')
LB=GP.LB
fix=GP.solve({54:(0,6,0),48:(0,6,0),55:(0,2.,0),59:(0,2.,0),53:(0,2.5,0),49:(0,2.5,0)})       # 大张口另补一点嘴角往下
for g in (.3,.6,.9):
    LIB['大张口'][:]=old['大张口'];LIB['大张口'][:200]=0;LIB['大张口']+=g*fix;a=at({'大张口':.6});b=at({'大张口':1.});c=at({'大张口':.3});print('大张口补嘴角下压',g,{k:(c[k],a[k],b[k]) for k in ('嘴角','眯弯','开口','咬牙','下睑L')})
(TMP/'试改.json').write_text(json.dumps(R,ensure_ascii=False))
