"""同一批三维脸考卷，两套识别各认出几成，对标准答案。"""
import json,numpy as np;from pathlib import Path
H=Path(__file__).resolve().parent.parent;W=Path('工程/舌头识别')
def load(k):
    z=np.load(W/f'truth_{k}.npz');N=[str(x) for x in z['names']][:26];t=z['rendered'][:,:26].astype(float);t=t-np.median(t[5:45],0);d=json.load(open(H/f'数据/{k}_现在.json'));assert d['names']==N
    a=np.array([r['a'] for r in d['rows']]);o=np.load(H/f'数据/{k}_动作.npz');g=o['act'];n=min(len(t),len(a),len(g));return N,t[:n],a[:n],g[:n]-np.median(g[5:45],0),json.load(open(W/f'labels_{k}.json')),np.array([r['t'] for r in d['rows']])[:n]
r_=lambda a,b:np.corrcoef(a,b)[0,1] if a.std()>1e-6 and b.std()>1e-6 else 0
if __name__=='__main__':
    P=[load(k) for k in('p0','p1','p2')];N=P[0][0];sk=50;cat=lambda i:np.concatenate([p[i][sk:] for p in P]);t,a,g=cat(1),cat(2),cat(3);rows=[]
    # 延迟：现在的带平滑，允许晚几帧，取最好的
    lag=lambda y,x:max((np.mean([r_(p[1][sk:len(p[1])-l,j],p[y][sk+l:,j]) for p in P for j in x]),l) for l in range(5))
    print('动作'.ljust(8),'相关 现在/GLR     平均误差 现在/GLR   做满时认出几成 现在/GLR  没做时误报 现在/GLR')
    for b in ('眉压','眉挑','眉内扬','瞪眼','下睑','闭眼','嘴角扬','嘴角撇','大张口','收圆','噘嘴','扯嘴','歪嘴','皱鼻'):
        J=[j for j,n in enumerate(N) if n in(b,b+'L',b+'R')];T,A,G=(x[:,J].ravel() for x in(t,a,g));on=T>.6*T.max();off=abs(T)<.03;row=[r_(T,A),r_(T,G),abs(T-A).mean(),abs(T-G).mean(),(A[on]/T[on]).mean(),(G[on]/T[on]).mean(),np.percentile(abs(A[off]),95),np.percentile(abs(G[off]),95)];rows.append((b,row));print(b.ljust(6,'　'),*[f'{v:6.2f}' for v in row])
    R=np.array([r for _,r in rows]);print('平均'.ljust(6,'　'),*[f'{v:6.2f}' for v in R.mean(0)])
    for b in('嘴角扬','嘴角撇','眉挑','闭眼'):
        l,r=N.index(b+'L'),N.index(b+'R');T,A,G=(x[:,l]-x[:,r] for x in(t,a,g));on=abs(T)>.15;print('左右差',b,'帧数',on.sum(),'相关',*[f'{r_(T,x):.2f}' for x in(A,G)],'认出几成',*[f'{(x[on]*np.sign(T[on])).mean()/abs(T[on]).mean():.2f}' for x in(A,G)])
    print('静止时的抖动（逐帧二阶差，动作量）',*[f'{np.concatenate([abs(np.diff(p[i][5:45],2,axis=0)).ravel() for p in P]).mean():.4f}' for i in(2,3)])
    for k in('g0','g1','g2'):
        N,t,a,g,L,tr=load(k);j,s=N.index('吐舌'),N.index('舌偏');print(k)
        for l in L:
            if l.get('apex'):q=slice(*l['apex']);print('  ',(l['emotion']+str(l['intensity'])).ljust(12,'　'),'标准',f"{np.median(t[q,j]):.2f} 偏{np.median(t[q,s]):+.2f}",'｜现在',f"{np.median(tr[q]):.2f}",'｜GLR',f"{np.median(g[q,j]):.2f} 偏{np.median(g[q,s]):+.2f}")
