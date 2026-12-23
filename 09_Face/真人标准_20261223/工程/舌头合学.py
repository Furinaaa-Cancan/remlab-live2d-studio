"""舌头伸没伸、往哪边：谷歌的舌头点＋补过课的小网络＋整张脸的看法合起来判断。留一个人出来考。
先 舌头补课.py 0–4、舌头点.py、./全跑.sh 新嘴情；再 python3 -B 舌头合学.py 看|写"""
import sys,json,glob,numpy as np;import 学 as L,学读数 as R,打分 as D
Q=L.Q;z=np.load(Q+'tl2.npz');x,q,k,m=z['x'],z['q'],z['k'],z['same'];kk=z['kk'][:,None];mi=z['mi'];JJ=json.load(open('舌头没伸.json'));x=x.copy();x[np.isin(k,JJ['没伸'])]='没伸';drop=np.isin(k,JJ['看不清']);OUT=['E047','E048','E049','E050','E051','E052','E053','E054','E055'];LAT=['E048','E049','E051','E052','E053','E054','E055']
m=m&~drop;T=(z['T']*kk).reshape(len(x),-1);T1=(z['T1']*kk).reshape(len(x),-1);fl=lambda A:(A.reshape(len(A),-1,2)[:,mi]*[-1,1]).reshape(len(A),-1);out=np.isin(x,OUT);side=(x=='E055')*1.-(x=='E054')*1.;C={(a,b):np.sum((x==a)&(q==b)) for a,b in set(zip(x,q))};w0=1/np.array([C[a,b] for a,b in zip(x,q)],float)
N={}
for i in range(5):r=np.load(Q+f'tn_{i}.npz');N.update({str(a):b for a,b in zip(r['k'],r['o'])})
W={}
for f in glob.glob(Q+'out_新嘴情_[0-9]*.json'):r=json.load(open(f));r.pop('_');W.update(r)
have=np.array([a in N and a in W and W[a].get('tn') is not None and W[a].get('wf') is not None for a in k])&~drop;n=np.array([N.get(a,[0,0,0]) for a in k]);zero={p:np.median(n[(q==p)&(x=='E001')&have,0]) for p in np.unique(q)};dz=np.clip(n[:,0]-np.array([zero[a] for a in q]),-4,9)
wf=np.array([(W[a]['wf'] if h else [0]*4) for a,h in zip(k,have)],float);tn=np.array([(W[a]['tn'] if h else [0]*6) for a,h in zip(k,have)],float);gap,tall=tn[:,4],tn[:,5]
def ridge(tr,y,sg,l):
    X=np.concatenate([T[tr],fl(T[tr]),T1[tr],fl(T1[tr])]);Y=np.r_[y[tr],sg*y[tr]];Y=np.r_[Y,Y];w=np.tile(w0[tr],4);w=w/w.sum();A=(X*w[:,None]).T@X;return np.linalg.solve(A+l*np.trace(A)/len(A)*np.eye(len(A)),(X*w[:,None]).T@Y)
wo=lambda ho:ridge((~drop)&(q!=ho) if ho else ~drop,out*1.,1,.02);lt=np.isin(x,LAT)&~drop;ws=lambda ho:ridge(lt&(q!=ho) if ho else lt,side,-1,.05)
O=np.zeros(len(x));Sd=np.zeros(len(x))
for p in np.unique(q):e=q==p;O[e]=T[e]@wo(p);Sd[e]=T[e]@ws(p)
st=lambda a,b,v:(lambda t:t*t*(3-2*t))(np.clip((v-a)/(b-a),0,1));big=st(8,22,gap)
# 两条线索都说偏向同一边：没伸舌头时两边都在 0 附近，凑不到一起
same=lambda full:np.sqrt(np.clip(n[:,2]*Sd,0,1.5)) if full else 0*Sd
def clue(full=True):return np.c_[same(full),(O*2 if full else 0*O),dz/4,wf[:,3]*2,wf[:,2],big,(O*2*big if full else 0*O),np.ones(len(x))]
use=m&have;wt=w0*np.where(out,3,1)*np.where(x=='SENa',4,1)
def judge(full,ho=None):t=use&(q!=ho) if ho else use;return L.judge(clue(full)[t],out[t]*1.,wt[t],.3)
def lopo(full):
    Z=np.zeros(len(x))
    for p in np.unique(q):e=q==p;Z[e]=clue(full)[e]@judge(full,p)
    return Z
def rep(nm,s,r,d=None):
    g=~out&use;th=np.sort(s[g])[-int(r*g.sum())-1];o=' '.join(f'{e[1:]}:{(s[(x==e)&use]>th).mean():.0%}' for e in OUT);bad=dict(zip(*np.unique(x[g&(s>th)],return_counts=True)));print(nm.ljust(12),f'误报{r:.1%} 线{th:.2f}',o,'平均',f'{np.mean([(s[(x==e)&use]>th).mean() for e in OUT]):.0%}','误报在',{str(a):int(b) for a,b in bad.items()});return th
if __name__=='__main__':
    old=tn[:,0];print('现在的网页：','  '.join(f'{e[1:]}:{(old[(x==e)&use]>.4).mean():.0%}' for e in OUT),'误报',f'{(old[~out&use]>.4).mean():.1%}',dict(zip(*np.unique(x[~out&use&(old>.4)],return_counts=True))))
    for r in(.005,.01):rep('小网络',dz,r);rep('舌头点',O,r);rep('整脸',wf[:,3],r);ZF=lopo(True);ZM=lopo(False);rep('合 有显卡',ZF,r);rep('合 没显卡',ZM,r)
    a=(side!=0)&use;b=(side!=0)&~m&have;mid=np.isin(x,['E048','E049','E051','E052'])&use
    for nm,d in(('小网络原来',tn[:,2]),('小网络',n[:,2]),('舌头点',Sd),*((f'合 {c}',n[:,2]*c+Sd) for c in(.3,.6,1.,1.5))):print(nm.ljust(8),f'方向对 {(np.sign(d[a])==side[a]).mean():.0%} 转头 {(np.sign(d[b])==side[b]).mean():.0%}　伸到边 中位 {np.median(d[a]*side[a]):.2f}　正中晃 ±{np.percentile(np.abs(d[mid]),80):.2f}　能分开（边>正中八成线）{(d[a]*side[a]>np.percentile(np.abs(d[mid]),80)).mean():.0%}')
    print('系数',judge(True).round(2),judge(False).round(2))
    if sys.argv[1]=='写':
        import importlib.util as U,os
        sp=U.spec_from_file_location('tm',str(D.V/'工程/tongue_model.py'));tm=U.module_from_spec(sp);sp.loader.exec_module(tm);K2=np.repeat(kk[:,0],2);P=np.unique(q);g=~out&use
        th=[float(np.sort(Z[g])[-int(.01*g.sum())-1]) for Z in(lopo(True),lopo(False))];from pathlib import Path
        for ho,pt,fo in [(p,Q+f'tn_{i//2}.pt',Path(Q+f'net_tongue_{p}.json')) for i,p in enumerate(P)]+[(None,Q+'tn_all.pt',D.V/'工程/tongue_net.json')]:
            tm.pack(pt,fo);J=json.load(open(fo));J['tip']=dict(out=(wo(ho)*K2).round(5).tolist(),side=(ws(ho)*K2).round(5).tolist(),full=dict(b=judge(True,ho).round(4).tolist(),th=round(th[0],3)),part=dict(b=judge(False,ho).round(4).tolist(),th=round(th[1],3)),mix=.6,solo=1.25);json.dump(J,open(fo,'w'),separators=(',',':'))
        T3=__import__('合学').T
        for f in [Q+f'net_real_{p}.json' for p in P]+[D.V/'工程/real_net.json']:J=json.load(open(f));J['glr']['more']=np.round(T3[z['keep']],2).tolist();J['glr']['keep']=[int(i) for i in z['keep']];json.dump(J,open(f,'w'),separators=(',',':'))
        print('写好　门槛',np.round(th,2))
