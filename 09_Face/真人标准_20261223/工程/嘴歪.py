"""嘴角歪向一边的跟对几成、歪反几张（真实差 2.5 毫米以上才算）。python3 -B 嘴歪.py 标记…"""
import sys,json,glob,collections,numpy as np;import 打分 as D,动作表,truth3d,学读数 as R;t=truth3d.table();names,g=动作表.table();dG={k:g['嘴角高 右'][i]-g['嘴角高 左'][i] for i,k in enumerate(names)};Q=R.Q
for tag in sys.argv[1:]:
    y,o,e,p_=[],[],[],[]
    for f in sorted(glob.glob(Q+f'out_{tag}_[0-9]*.json')):
        p=f.split('_')[-1][:-5];r=json.load(open(f));K=r.pop('_')
        for k,v in r.items():
            fr=k.split('_')[3]
            if fr in t[p]:y.append(t[p][fr]['嘴角高 右']-t[p][fr]['嘴角高 左']);o.append(sum(a*dG[k_] for a,k_ in zip(v['a'],K) if k_ in dG));e.append(k.split('_')[1]);p_.append(p)
    y,o,e=map(np.array,(y,o,e));big=np.abs(y)>2.5;sm=np.abs(y)<1.;hit=(np.sign(y)==np.sign(o))&(np.abs(o)>1.1)
    print(tag,'两边差 2.5 毫米以上',big.sum(),'张：她也歪对了',(hit&big).sum(),f'{hit[big].mean():.0%}','歪反了',((np.sign(y)!=np.sign(o))&(np.abs(o)>1.1)&big).sum(),'　本来差不多（<1 毫米）',sm.sum(),'张：她却歪了',(np.abs(o)>1.1)[sm].sum(),f'{(np.abs(o)>1.1)[sm].mean():.0%}','　相关',np.corrcoef(y,o)[0,1].round(3))
