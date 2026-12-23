"""量出「剧本里写几成，桑多涅脸上看着几成」，做成反查表 强度校正表.json，给「默认 校正 1」用。
每个动作从 0.1 写到 1.2，各保持 1 秒，走的就是剧本这条线（编译.py + 映射.py，零点和满幅都固定）。
看见多少，借 可控性/脚本/通道.py 按画法换算成原画像素。改了映射、画法或动作库之后重跑：
  python3 -B 量强度.py        三路同时跑，两分钟上下
  python3 -B 量强度.py 核对    过表以后再量一遍没用来做表的 0.15、0.35…，列出误差"""
import sys,json,subprocess as sp
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np
HERE=Path(__file__).resolve().parent;sys.path.insert(0,str(HERE))
X=[.1,.15,.2,.25,.3,.35,.4,.45,.5,.55,.6,.65,.7,.8,.9,1.,1.1,1.2];CHECK=[.15,.35,.55,.75,.95]
SEE={'眉压':('眉内',1),'眉挑':('眉外',-1),'眉内扬':('眉内',-1),'瞪眼':('上睑',-1),'下睑':('下睑',-1),'嘴角扬':('嘴角',-1),'嘴角撇':('嘴角',1),'腮鼓':('腮鼓',1),'闭眼':('眼缝',-1),
     '大张口':('开口',1),'收圆':('嘴宽',-1),'噘嘴':('嘴宽',-1),'扯嘴':('嘴宽',1),'歪嘴':('嘴移',1),'皱鼻':('鼻',-1),'吐舌':('舌长',1),'舌偏':('舌偏',1)}
def jobs():
    two=list(SEE)[:9];return [(k+s,k) for k in two for s in ('','L','R')]+[(k,k) for k in list(SEE)[9:]]+[('歪嘴-','歪嘴'),('舌偏-','舌偏')]
def chunk(k,m,level,fix):
    """第 k 份：一串「平静 → 做到 x → 平静」连着编译，取做稳时和收回以后的差。"""
    import 环境,编译
    J=[(n,b,x) for n,b in jobs() for x in level][k::m];T=[f'片名 量{k}',f'默认 眨眼 0 呼吸 0 校正 {fix}'];tilt=lambda b:b=='舌偏'
    for i,(n,b,x) in enumerate(J):
        s=n[-1] if n[-1] in 'LR' else '';v=-x if n[-1]=='-' else x;where={'L':'左','R':'右','':''}[s]
        T+=[f'【{i}】 1.6秒']+([f'  动作 吐舌 1 起0.1'] if tilt(b) else [])+[f'  动作 {b}{where} {v} 起0.15',f'  +1.05 动作 {b}{where} 0 起0.12']+([f'  +1.05 动作 吐舌 0 起0.12'] if tilt(b) else [])
    f=环境.TMP/f'量_{k}.txt';f.write_text('\n'.join(T));S=编译.read(f);o=环境.TMP/f'量_{k}';编译.compile_(S,o);c,_=编译.take(o);F=c['frames'];q={}
    for g in ('d','lip','fx'):
        for a in F[0][g]:q[('嘴.' if g=='lip' else '')+a]=np.array([r[g][a] for r in F])
    np.savez(环境.TMP/f'量_{k}.npz',**q);(环境.TMP/f'量_{k}.json').write_text(json.dumps(J))
def gather(m):
    import 环境
    sys.path.insert(0,str(环境.OUT/'可控性/脚本'));import 通道
    out={}
    for k in range(m):
        with np.load(环境.TMP/f'量_{k}.npz') as z:d=通道.channels({a:z[a] for a in z.files})
        d['嘴角L'],d['嘴角R']=.68*d['嘴角']+d['嘴斜'],.68*d['嘴角']-d['嘴斜']
        for i,(n,b,x) in enumerate(json.loads((环境.TMP/f'量_{k}.json').read_text())):
            c,s=SEE[b];side=n[-1] if n[-1] in 'LR' else 'L' if b in list(SEE)[:9] and c!='嘴角' else '';a=int(round(i*48));y=s*(d[c+side][a+27:a+31].mean()-d[c+side][a+44:a+47].mean())
            out.setdefault(n,{})[x]=float(-y if n[-1]=='-' else y)
    return {n:dict(sorted(r.items())) for n,r in out.items()}      # 各份是打散的，按强度排好
def run(level,fix,m=15):
    go=lambda k:sp.run([sys.executable,'-B',__file__,'份',str(k),str(m),json.dumps(level),str(fix)],check=True,stderr=sp.DEVNULL)
    with ThreadPoolExecutor(3) as ex:list(ex.map(go,range(m)))
    return gather(m)
def table(R):
    G=[0,*[round(.05*i,2) for i in range(1,21)],1.1,1.2];T={}
    for n,r in R.items():
        L=np.array([0,*r]);env=np.maximum.accumulate(np.maximum([0,*r.values()],0));full=env[L<=1].max();w=[]
        for x in G:
            goal=min(x*full,env[-1]);j=int(np.argmax(env>=goal-1e-9));w.append(0. if x==0 else float(L[j] if j==0 else L[j-1]+(L[j]-L[j-1])*(goal-env[j-1])/max(env[j]-env[j-1],1e-9)))
        T[n]=dict(看见=G,写=[round(v,4) for v in w],满幅像素=round(float(full),1))
    return T
if __name__=='__main__':
    F=HERE/'强度校正表.json'
    if sys.argv[1:2]==['份']:chunk(int(sys.argv[2]),int(sys.argv[3]),json.loads(sys.argv[4]),int(sys.argv[5]))
    elif sys.argv[1:2]==['核对']:
        T=json.loads(F.read_text());R=run(CHECK,1,6);print('写 '+' '.join(f'{x:.0%}' for x in CHECK)+'，看见：')
        for n,r in R.items():v=[y/T[n]['满幅像素'] for y in r.values()];print(f'{n:5s}',' '.join(f'{x:.0%}' for x in v),f'　最大偏差 {max(abs(a-b) for a,b in zip(v,CHECK)):.0%}')
    else:
        F.write_text(json.dumps(table(run(X,0)),ensure_ascii=False,indent=0));print(F)
