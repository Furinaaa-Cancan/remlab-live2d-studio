"""整条链路的成绩：python3 -B 比整条.py 旧 新 新转 …"""
import sys,json,glob,os,numpy as np;import 打分 as D,学读数 as R,动作表,truth3d;Q=R.Q;NEW=D.NEW;t=truth3d.table();names,g=动作表.table();G={k:np.array([g[n][i] for n in NEW]) for i,k in enumerate(names)};skip=[i for i,n in enumerate(NEW) if not n.startswith('腮鼓')]
for tag in sys.argv[1:]:
    q,x,Y,A,MM=[],[],[],[],[]
    for f in sorted(glob.glob(Q+f'out_{tag}_[0-9]*.json')):
        p=f.split('_')[-1][:-5];o=json.load(open(f));K=o.pop('_')
        for k,v in o.items():
            _,e,c,fr=k.split('_')
            if fr not in t[p]:continue
            u=t[p][fr];u={**u,'嘴宽':u['嘴角外 右']+u['嘴角外 左']};q.append(p);x.append(e);Y.append([u[n] for n in NEW]);A.append(sum(a*G[k_] for a,k_ in zip(v['a'],K) if k_ in G));MM.append(v['mm'] or [0]*22)
    q,x,Y,A,MM=map(np.array,(q,x,Y,A,MM));w=R.wt(q,x)
    for n,o in(('动作',A),('毫米',MM)):
        if not np.any(o):continue
        e,z,r=D.score(o,Y,q,x,w);print(tag,n,len(q),'张　没读到',(e/z).mean().round(3),'误差',e.mean().round(3),'相关',r.mean().round(3),'　不算腮',(e/z)[skip].mean().round(3));print('   ',' '.join(f'{a}{v:.2f}' for a,v in zip(NEW,e/z)))
