import sys;import 毫米 as Q,numpy as np,json
def line(ks,var,f,y=1):
    D=[Q.load(k,var)[0] for k in ks];T=np.concatenate([f(d[0])[50:] for d in D]);best=max((np.corrcoef(T,np.concatenate([Q.shift(f(d[y])[50:],l) for d in D]))[0,1],l) for l in range(5));G=np.concatenate([Q.shift(f(d[y])[50:],best[1]) for d in D]);return f'{best[0]:.2f}/{(G@T)/(T@T):.2f}/{abs(G-T).mean():.2f}'
F={'嘴角差':lambda d:d['嘴角高 左']-d['嘴角高 右'],'嘴角左':lambda d:d['嘴角高 左'],'嘴角右':lambda d:d['嘴角高 右'],'嘴左右':lambda d:d['嘴左右'],'嘴宽':lambda d:d['嘴宽'],'开口':lambda d:d['开口']};V=['',*[v+'/' for v in sys.argv[1:]]]
for name,ks in(('普通',('p0','p1','p2')),('单边',('d0','d1','d2')),('转头',('t0','t1','t2'))):
    print(name,'  相关/跟随/误差毫米',*F)
    for v in V:print('  ',(v or '现在').ljust(4,'　'),*[line(ks,v,f) for f in F.values()])
    print('   GLR　',*[line(ks,'',f,2) for f in F.values()])
for k in('r1','r2'):
    for v in V:
        d=json.load(open(Q.H/f'数据/{v}{k}_现在.json'));N=d['names'];a=np.array([r['a'] for r in d['rows']])[60:];q=a[:,N.index('嘴角扬L')]-a[:,N.index('嘴角扬R')]-a[:,N.index('嘴角撇L')]+a[:,N.index('嘴角撇R')];print('真人',k,(v or '现在').ljust(3,'　'),'左右差 平均',f'{abs(q).mean():.3f}','95%%分位 %.2f'%np.percentile(abs(q),95),'逐帧跳 平均 %.4f 最大 %.2f'%(abs(np.diff(q)).mean(),abs(np.diff(q)).max()))
