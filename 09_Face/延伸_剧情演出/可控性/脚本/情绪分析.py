"""情绪整体乘强度后：各部位是不是按比例变，哪里会突然跳。"""
from 分析 import *
from 通道 import PART
AT2=95;MIXES=['生气','委屈','得意','惊喜','害羞','大笑']
POP=['红脸','怒筋','蒸汽','吓青','眼泪','冒汗','弯眼L','弯眼R','挤眼L','挤眼R','咬牙','嘟嘴','收圆','眯弯']
UNIT={**{c:p for p,q in PART.items() for c in q}}
def get(kind,n):
    with np.load(TMP/'combo'/f'{kind}_{n}.npz') as z:d={k:z[k] for k in z.files}
    return d
def look(kind,n):
    d=get(kind,n);L=d['level'];k1=int(np.argmin(abs(L-1)));dv={c:d[c][:,AT2]-d[c][0,AT2] for c in d if c!='level'}
    amp={p:np.max([abs(dv[c]) for c in cs],0) for p,cs in PART.items()};big=[p for p in amp if amp[p][k1]>=3]
    at=lambda t:int(np.argmin(abs(L-t)));ratio={p:[round(float(amp[p][at(t)]/amp[p][k1]),2) for t in (.3,.6)] for p in big}
    w=np.array([amp[p][k1] for p in big]);err=[float(np.average([abs(amp[p][at(t)]/amp[p][k1]-t) for p in big],weights=w)) for t in (.3,.6)]
    tot=np.sum([amp[p] for p in big],0);tot=tot/tot[k1]
    U=L<=1.0001;err_all=float(np.mean([np.average([abs(amp[p][i]/amp[p][k1]-L[i]) for p in big],weights=w) for i in np.flatnonzero(U)]))
    pops={}
    for c in POP:
        v=d[c][:,AT2];
        if v[:k1+5].max()>.3:
            on=float(L[np.argmax(v>.3)]);off=[float(L[i]) for i in range(1,len(L)) if v[i]<=.3<v[i-1]];pops[c]=dict(出现=round(on,2),最大一步=round(float(abs(np.diff(v)).max()),2),**({'又消失':[round(x,2) for x in off]} if off else {}))
    jump=[]
    for c,p in UNIT.items():
        if abs(dv[c][k1])<3 and abs(dv[c]).max()<4:continue
        s=np.diff(dv[c][:k1+1]);j=int(np.argmax(abs(s)));tp=max(abs(dv[c]).max(),1e-6)
        if abs(s[j])>=4 and abs(s[j])/tp>.2:jump.append((c,round(float(L[j]),2),round(float(L[j+1]),2),round(float(s[j]),1)))
    turn=[(c,round(float(dv[c][np.argmax(abs(dv[c][:k1])*(np.sign(dv[c][:k1])!=np.sign(dv[c][k1])))],),1),round(float(dv[c][k1]),1)) for c in UNIT if abs(dv[c][k1])>=3 and (abs(dv[c][:k1])*(np.sign(dv[c][:k1])!=np.sign(dv[c][k1]))).max()>=2]
    return dict(按比例误差_三档=[round(e,2) for e in err],平均误差=round(err_all,3),总幅度=[round(float(tot[at(t)]),2) for t in (.3,.6)],各部位=ratio,符号=pops,突跳=jump,中途反向=turn)
if __name__=='__main__':
    R={k:{n:look(k,n) for n in MIXES if (TMP/'combo'/f'{k}_{n}.npz').exists()} for k in ('原始','校正','按几成')};(TMP/'情绪分析.json').write_text(json.dumps(R,ensure_ascii=False,indent=1))
    for k in R:
        print('\n#####',k)
        for n,r in R[k].items():
            print('##',n)
            for a,b in r.items():print('   ',a,b)
