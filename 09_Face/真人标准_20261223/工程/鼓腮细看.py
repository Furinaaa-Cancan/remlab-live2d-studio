"""真人鼓腮：两边／单边，她左右各鼓几成。python3 -B 鼓腮细看.py 旧情 新情 …"""
import sys,json,glob,collections,numpy as np;import 打分 as D,truth3d;t=truth3d.table();Q=D.S.replace('/mf/','/sota/');N={'E057':'鼓两边','E058':'鼓右','E059':'鼓左','E060':'往外吹','E061':'唇鼓气'}
for tag in sys.argv[1:]:
    G=collections.defaultdict(list)
    for f in sorted(glob.glob(Q+f'out_{tag}_[0-9]*.json')):
        p=f.split('_')[-1][:-5];r=json.load(open(f));K=r.pop('_')
        for k,v in r.items():
            e,fr=k.split('_')[1],k.split('_')[3]
            if e in N and fr in t[p]:a=dict(zip(K,v['a']));u=t[p][fr];G[e].append((p,u['腮鼓 右'],u['腮鼓 左'],a['腮鼓R'],a['腮鼓L'],v['fr'],v['fl']))
    print('==',tag)
    for e in N:
        A=np.array([g[1:] for g in G[e]],float);y=A[:,:2];h=A[:,2:4];real=np.minimum(*y.T)>1 if e in('E057','E061','E060') else y.max(1)>2.5
        B=A[real];lo,hi=np.sort(B[:,2:4],1).T;print(f'{N[e]} {len(B)}/{len(A)} 张真鼓　真的毫米 右{B[:,0].mean():.1f} 左{B[:,1].mean():.1f}　她 右{B[:,2].mean():.2f} 左{B[:,3].mean():.2f}　两边都 >.35：{(lo>.35).mean():.0%}　至少一边：{(hi>.35).mean():.0%}　画面鼓起 >.4 两边都：{(B[:,4:].min(1)>.4).mean():.0%}')
    print('  鼓两边 每个人 (张, 真右, 真左, 她右, 她左)',{p:[len(z:=[g for g in G['E057'] if g[0]==p])]+np.mean([g[1:5] for g in z],0).round(2).tolist() for p in sorted({g[0] for g in G['E057']})})
    F=[(max(v['a'][K_.index('腮鼓R')],v['a'][K_.index('腮鼓L')]),k.split('_')[1]) for f in glob.glob(Q+f'out_{tag}_[0-9]*.json') for r in [json.load(open(f))] for K_ in [r['_']] for k,v in r.items() if k!='_' and k.split('_')[1] not in N];c=collections.Counter(e for a,e in F if a>.35);print('  别的表情误当',sum(c.values()),'/',len(F),dict(c.most_common(8)))
