"""把四样东西合起来学「脸上每处走了几毫米」：快的（MediaPipe 点＋52 读数，每帧）＋慢的（情绪网络的整脸特征＋谷歌小模型的点，每秒约 10 次）。
每张照片算两份：平静脸来自同一台相机／另一台相机（等于平静后转了二十来度头）。留一个人出来考。
python3 -B 合学.py 看 ｜ 点 ｜ 轮 ｜ 写"""
import sys,json,os,glob,base64,numpy as np;from pathlib import Path
import 打分 as D,学读数 as R;S=D.S;Q=R.Q;NEW=D.NEW;V=D.V;SW,SG=R.SW,R.SG;TP=json.load(open(Path(__file__).parent/'glr_点.json'));T=np.array(TP['T']);HEAD=np.array(TP['head'])>0;TONGUE=np.array(TP['tongue'])>0
# ── 谷歌的点：先估出头转了多少，转回正面，再减去本人平静时的样子
def affine(X,p,w):A=np.c_[X,np.ones(len(X))]*w[:,None];return np.linalg.lstsq(A.T@A+1e-6*np.eye(4)*len(X),A.T@(p*w[:,None]),rcond=None)[0].T   # 2×4
def rigid():                                            # 不随表情动的地方说了算：额头、鼻梁、耳朵
    w=RW;return w
RW=None
def person3d(z,w,T=T):                                      # 平静的脸 → 这个人的立体位置（左右上下按他的，前后按平均脸）
    M=affine(T,z,w);X=T.copy();X[:,:2]+=(z-T@M[:,:3].T-M[:,3])@np.linalg.inv(M[:,:2]).T;return X
def unturn(X,p,w):M=affine(X,p,w);return (p-X@M[:,:3].T-M[:,3])@np.linalg.inv(M[:,:2]).T
def data(sel=None):
    global RW
    t=__import__('truth3d').table();rows=[];BS=None
    for q in sorted(t):
        if not os.path.exists(Q+f'f_{q}.json') or not os.path.exists(Q+f'g_{q}.npz'):continue
        m=json.load(open(Q+f'f_{q}.json'));BS=m['bs'];f=np.fromfile(Q+f'f_{q}.bin',np.float32).reshape(len(m['k']),-1);g=np.load(Q+f'g_{q}.npz');gi={str(k):i for i,k in enumerate(g['k'])};z=np.load(S+f'emb_{q}.npz');n=z['e'].shape[1]//2;ei={str(k):i for i,k in enumerate(z['k'])}
        rest={c:[k for k in gi if k in ei and k.split('_')[1]=='E001' and k.split('_')[2]==c and k.split('_')[3] in t[q]] for c in('400016','400023')}
        for i,kk in enumerate(m['k']):
            k,c0=kk.split('@');_,x,c,fr=k.split('_')
            if k in gi and k in ei and fr in t[q] and rest[c0]:u=t[q][fr];u={**u,'嘴宽':u['嘴角外 右']+u['嘴角外 左']};rows.append((q,x,c==c0,k,c0,[u[a] for a in NEW],f[i],g['p'][gi[k]],np.mean([g['p'][gi[r]] for r in rest[c0]],0),z['e'][ei[k]][0]-np.mean([z['e'][ei[r]][0] for r in rest[c0]],0),z['e'][ei[k]][n]-np.mean([z['e'][ei[r]][n] for r in rest[c0]],0),g['v'][gi[k]],np.mean([z['e'][ei[r]][0] for r in rest[c0]],0),np.mean([z['e'][ei[r]][n] for r in rest[c0]],0)))
    C=list(zip(*rows));q,x,same,key=map(np.array,C[:4]);Y=np.array(C[5]);F=np.array(C[6]);v=np.median(C[11],0)
    w0=HEAD*1./np.clip(np.sqrt(v),.8,6)
    if RW is None:                                      # 第一遍用整张脸估，看谁不动；第二遍只信不动的
        d=np.array([unturn(person3d(z,w0),p,w0) for p,z in zip(C[7][::9],C[8][::9])]);mv=np.sqrt((d**2).sum(2).mean(0));RW=w0/(.5+(mv/np.median(mv[HEAD]))**2)
    X3={};G=[];s=np.arange(729) if sel is None else np.asarray(sel)      # sel：只留下这几个点，估头转也只用它们，和网页一样
    for r in rows:
        a=(r[0],r[4])
        if a not in X3:X3[a]=person3d(r[8][s],RW[s],T[s])
        G.append(unturn(X3[a],r[7][s],RW[s]))
    return dict(q=q,x=x,same=same,k=key,Y=Y,P=F[:,:1404],B=F[:,1404:-1],turn=F[:,-1],E=np.array(C[9]),E2=np.array(C[10]),G=np.array(G),v=v[s],BS=BS,sel=s,c0=np.array(C[4]),zg=np.array(C[8]),ze=np.array(C[12]),ze2=np.array(C[13]))
def mirror_ix(T=T):                                     # 谷歌的点左右对应
    a=T*[-1,1,1];d=((a[:,None]-T[None])**2).sum(2);return d.argmin(1)
def pick(d,K):
    w=R.wt(d['q'],d['x']);mv=np.sqrt((d['G']**2).sum(2).T@w/w.sum());m=np.clip(np.sqrt(d['v']/np.median(d['v'])),.6,2.2);v=np.sqrt(mv/np.median(mv)+.15)/m;v[TONGUE]=0;m0=T[:,:2]/np.ptp(T[:663,0]);MI=mirror_ix();s=[];dd=np.full(729,9.)
    for j in np.argsort(-RW*np.where(HEAD,1,0))[:0]:pass
    while len(s)<K:
        j=int(np.argmax(dd*v))
        for a in{j,int(MI[j])}:
            if a not in s:s.append(a);dd=np.minimum(dd,np.linalg.norm(m0-m0[a],axis=1))
    return np.sort(s)
def norms(L,w):return [1/np.sqrt((f**2).sum(1)@w/w.sum()) for f in L]
def blocks(d,use,sel=None,m=None):
    """各样特征，正着和照镜子的一份。use：{名:权重}"""
    A=[];ix=d['sel'];MI=mirror_ix(T[ix]);sel=np.arange(len(ix)) if sel is None else sel;kk=1/np.clip(np.sqrt(d['v']/np.median(d['v'])),.6,3);sb=R.swap_bs(d['BS']);g2=d['G'][:,MI]*[-1,1]
    for n,a in use.items():
        if n=='P':f,h=d['P'],R.flipP(d['P'])
        if n=='B':f,h=d['B'],d['B'][:,sb]
        if n=='E':f,h=d['E'][:,:1280],d['E2'][:,:1280]
        if n=='G':f,h=[(u*kk[None,:,None])[:,sel].reshape(len(u),-1) for u in(d['G'],g2)]
        A.append((n,f,h,a))
    return A
def lopo(d,use,lam,sel=None,mir=True,train=None,ret=False):
    q,x,Y=d['q'],d['x'],d['Y'];w=R.wt(q,np.char.add(x,np.where(d['same'],'a','b')));L=blocks(d,use,sel);sc=norms([l[1] for l in L],w);K=sum((a*s)**2*(f@f.T) for (n,f,h,a),s in zip(L,sc));r=np.sqrt(w);O=np.zeros_like(Y)
    if mir:Kx=sum((a*s)**2*(h@f.T) for (n,f,h,a),s in zip(L,sc));Km=sum((a*s)**2*(h@h.T) for (n,f,h,a),s in zip(L,sc));Ym=Y[:,SW]*SG
    for p in np.unique(q):
        t=q!=p if train is None else (q!=p)&train;e=q==p;rt=r[t]
        if mir:
            A=np.block([[K[np.ix_(t,t)],Kx[np.ix_(t,t)].T],[Kx[np.ix_(t,t)],Km[np.ix_(t,t)]]]);rr=np.r_[rt,rt];A=A*rr[:,None]*rr;yy=np.r_[Y[t],Ym[t]]*rr[:,None];C=np.c_[K[np.ix_(e,t)],Kx[np.ix_(t,e)].T]*rr
        else:A=K[np.ix_(t,t)]*rt[:,None]*rt;yy=Y[t]*rt[:,None];C=K[np.ix_(e,t)]*rt
        O[e]=C@np.linalg.solve(A+lam*np.trace(A)*np.eye(len(A)),yy)
    return O
def primal(d,use,lam,t):
    """对偶解换成网页里直接乘的权重：每样特征一块"""
    w=R.wt(d['q'],np.char.add(d['x'],np.where(d['same'],'a','b')));L=blocks(d,use);sc=norms([l[1] for l in L],w);kk=1/np.clip(np.sqrt(d['v']/np.median(d['v'])),.6,3);rr=np.sqrt(np.r_[w[t],w[t]]);F=[np.r_[f[t],h[t]]*rr[:,None]*(a*s) for (n,f,h,a),s in zip(L,sc)];K=sum(f@f.T for f in F);yy=np.r_[d['Y'][t],d['Y'][t][:,SW]*SG]*rr[:,None];al=np.linalg.solve(K+lam*np.trace(K)*np.eye(len(K)),yy)
    W={n:(f.T@al)*(a*s) for (n,_,_,a),s,f in zip(L,sc,F)}
    if 'G' in W:W['G']=W['G']*np.repeat(kk,2)[:,None]
    return W
def out(d,W):f=dict(P=d['P'],B=d['B'],E=d['E'][:,:1280],G=d['G'].reshape(len(d['G']),-1));return sum(f[n]@w for n,w in W.items())
def rep(n,O,d,show=False,bs=((True,'同一角度'),(False,'转了头'))):
    s=n.ljust(14,'　')
    for b,t in bs:m=d['same']==b;w=R.wt(d['q'][m],d['x'][m]);e,z,r=D.score(O[m],d['Y'][m],d['q'][m],d['x'][m],w);s+=f'　{t} 没读到 {(e/z).mean():.3f} 误差 {e.mean():.2f} 相关 {r.mean():.3f}'+('\n   '+' '.join(f'{a}{v:.2f}' for a,v in zip(NEW,e/z))+'\n' if show else '')
    print(s,flush=True)
FAST=(dict(P=1.,B=.4),.0005);MID=(dict(P=.4,B=.2,E=.4),.0005);FULL=(dict(P=.2,B=.2,E=.25,G=1.),.0003)
def net(d,t,cfg,tag):
    f,m,a=[primal(d,u,l,t) for u,l in(FAST,MID,FULL)];pb=lambda w:R.pack(np.r_[w['P'],w['B']]);s=d['sel'];return dict(id=tag,names=NEW,bs=d['BS'],dim=1280,fast=pb(f),mid=dict(pb=pb(m),e=R.pack(m['E'])),full=dict(pb=pb(a),e=R.pack(a['E']),g=R.pack(a['G'])),glr=dict(ix=[int(i) for i in s],T=np.round(T[s],2).tolist(),w=np.round(RW[s],4).tolist()),tau=.12,turn=[22,38],fit=cfg),(f,m,a)
if __name__=='__main__':
    ix=np.array(json.load(open(Q+'ix.json'))) if os.path.exists(Q+'ix.json') else None;what=sys.argv[1];d=data(None if what in('看','点') else ix);print(len(d['q']),'行',len(set(d['k'])),'张',len(set(d['q'])),'人',len(set(d['x'])),'种',d['G'].shape[1],'个点')
    if what=='看':
        for n,(u,l) in dict(只有快的=FAST,网页里已有=MID,谷歌小模型=(dict(G=1.),.0003),全合起来=FULL).items():rep(n,lopo(d,u,l),d)
    if what=='点':json.dump([int(i) for i in pick(d,int(sys.argv[2]))],open(Q+'ix.json','w'))
    if what in('轮','写'):
        X=[r for r in D.data() if r['a'] is not None];names,g=__import__('动作表').table();X0={r['k']:np.r_[r['a'],np.zeros(len(names)-len(r['a']))] for r in X};M=np.array([g[n] for n in NEW]);O={n:lopo(d,u,l) for n,(u,l) in dict(快=FAST,中=MID,全=FULL).items()}
        for n,o in O.items():rep(n,o,d,n=='全')
        w=R.wt(d['q'],np.char.add(d['x'],np.where(d['same'],'a','b')));sig=np.sqrt((((O['全']-d['Y'])**2)*w[:,None]).sum(0)/w.sum());m=np.array([k in X0 for k in d['k']])&d['same'];A=np.array([X0[k] for k in d['k'][m]]);sub={k:(v[m] if isinstance(v,np.ndarray) and len(v)==len(m) else v) for k,v in d.items()};one=((True,'换成动作以后'),);rep('原来的动作',A@M.T,sub,True,one)
        best=[]
        for t in(.35,.6,1.,1.6):cfg=R.fitcfg(sig,t);o=R.toacts(O['全'][m],A,cfg)@M.T;ww=R.wt(sub['q'],sub['x']);e,z,_=D.score(o,sub['Y'],sub['q'],sub['x'],ww);best.append(((e/z).mean(),t));rep(f'校准后 τ{t}',o,sub,False,one)
        cfg=R.fitcfg(sig,min(best)[1]);rep('　标准答案进',R.toacts(sub['Y'],A,cfg)@M.T,sub,False,one)
        if what=='写':json.dump(net(d,np.ones(len(d['q']),bool),cfg,'real-1223')[0],open(V/'工程/real_net.json','w'),separators=(',',':'));print('写好',os.path.getsize(V/'工程/real_net.json')//1024,'KB')
        else:
            for p in np.unique(d['q']):n,W=net(d,d['q']!=p,cfg,'real-'+p);json.dump(n,open(Q+f'net_real_{p}.json','w'),separators=(',',':'));e=d['q']==p;assert np.abs(out(d,W[2])[e]-O['全'][e]).max()<.02,np.abs(out(d,W[2])[e]-O['全'][e]).max()
