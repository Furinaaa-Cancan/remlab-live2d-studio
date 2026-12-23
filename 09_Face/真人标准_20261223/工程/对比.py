"""正式对比表：同一批真人照片、同一份三维标准答案、同样的「留一个人出来考」，各家的读法都给同样的机会（转正、照镜子、挑配比）。python3 -B 对比.py"""
import sys,json,os,numpy as np;import 学 as L,合学 as H,学读数 as R,打分 as D;from 合学 import T,S,Q,SW,SG,NEW
def ridge(d,F,Fm,lams):
    """F：一家的特征；Fm：照镜子的一份（没有就不用）。λ 在几档里挑最好的，对谁都一样"""
    q=d['q'];w=R.wt(q,np.char.add(d['x'],np.where(d['same'],'a','b')));w=w/w.sum();F=F/np.sqrt((F**2).sum(1)@w);A={};b={};M=[(F,d['Y'])]
    if Fm is not None:M.append((Fm/1.,d['Y'][:,SW]*SG))
    P=np.unique(q)
    for p in P:
        t=q==p;r=np.sqrt(w[t])[:,None];X=np.concatenate([f[t]*r for f,_ in M]).astype(np.float32);A[p]=(X.T@X).astype(float);b[p]=X.T@np.concatenate([y[t]*r for _,y in M])
    SA,Sb=sum(A.values()),sum(b.values());best=None
    for l in lams:
        O=np.zeros_like(d['Y'])
        for p in P:G=SA-A[p];O[q==p]=F[q==p]@np.linalg.solve(G+l*np.trace(G)*np.eye(len(G)),Sb-b[p])
        c=score(d,O);best=min(best or (9,),(c[0]['没读到'],l,O,c),key=lambda v:v[0])
    return best[2],best[1]
def score(d,O):
    r=[]
    for m in(d['same'],~d['same']):e,z,c=D.score(O[m],d['Y'][m],d['q'][m],d['x'][m],R.wt(d['q'][m],d['x'][m]));r.append(dict(没读到=(e/z).mean(),误差=e.mean(),相关=c.mean(),每项=e/z))
    return r
if __name__=='__main__':
    ix=np.array(json.load(open(Q+'ix.json')));d=L.data(ix);n0=len(d['q']);RV={}
    for p in set(d['q']):
        z=dict(np.load(S+f'riv_{p}.npz'))
        for i,k in enumerate(z['k']):RV[str(k)]=(z['lp'][i],z['e'][i],z['ls'][i])
    rest={}
    for k in RV:
        p,x,c,_=k.split('_')
        if x=='E001':rest.setdefault((p,c),[]).append(k)
    ok=np.array([k in RV and (q,c) in rest for k,q,c in zip(d['k'],d['q'],d['c0'])]);d={k:(v[ok] if isinstance(v,np.ndarray) and len(v)==n0 else v) for k,v in d.items()};f=L.Fit(d);print(len(set(d['k'])),'张',len(set(d['q'])),'人',len(set(d['x'])),'种',flush=True)
    X3={};GL=[];GM=[];Z={};rw=H.RW
    for q,k,c in zip(d['q'],d['k'],d['c0']):
        if (q,c) not in X3:X3[q,c]=H.person3d(np.mean([RV[r][0] for r in rest[q,c]],0),rw);Z[q,c]=np.mean([RV[r][1] for r in rest[q,c]],0)
        GL.append(H.unturn(X3[q,c],RV[k][0],rw));GM.append(RV[k][1]-Z[q,c])
    GL=np.array(GL,np.float32);GM=np.array(GM,np.float32);v=np.median([RV[k][2] for k in d['k'][::7]],0);kk=1/np.clip(v/np.median(v),.6,3);MI=H.mirror_ix();lams=(1e-4,3e-4,1e-3,3e-3,1e-2);sb=R.swap_bs(d['BS']);at=f.at;F=f.F;Tn={}
    def nm(A):return A/np.sqrt((A**2).sum(1)@(lambda w:w/w.sum())(R.wt(d['q'],np.char.add(d['x'],np.where(d['same'],'a','b')))))
    def two(A,B):s=np.sqrt((A**2).sum(1)@(lambda w:w/w.sum())(R.wt(d['q'],np.char.add(d['x'],np.where(d['same'],'a','b')))));return A/s,B/s
    ff=lambda G:(G*kk[None,:,None]).reshape(len(G),-1)
    for n,(a,b) in {'MediaPipe 52 个读数':(d['B'],d['B'][:,sb]),'MediaPipe 478 点':(d['P'],R.flipP(d['P'])),'GMR':(GM,None),'GLR 大（1.6 GB）':(ff(GL),ff(GL[:,MI]*[-1,1]))}.items():
        if b is not None:a,b=two(a,b)
        O,l=ridge(d,a,b,lams);Tn[n]=score(d,O);print(n,l,[f"{r['没读到']:.3f}/{r['误差']:.2f}/{r['相关']:.3f}" for r in Tn[n]],flush=True)
    cfg=json.load(open(Q+'cfg.json')) if os.path.exists(Q+'cfg.json') else None
    for n,(u,l) in {'GLR 小（240 点）':(dict(G=1.),.0003),'我们·每帧那路':H.FAST,'我们·没有显卡':H.MID,'我们·全':H.FULL}.items():Tn[n]=score(d,f.lopo(u,l));print(n,[f"{r['没读到']:.3f}/{r['误差']:.2f}/{r['相关']:.3f}" for r in Tn[n]],flush=True)
    G_=ff(GL);gl=np.c_[F*f.sc*np.r_[[.2]*1404,[.2]*(at['B'].stop-1404),[.25]*1280,[.6]*(at['G'].stop-at['G'].start)],nm(G_)];O,l=ridge(d,gl,None,lams);Tn['我们＋GLR 大']=score(d,O);print('我们＋GLR 大',l,[f"{r['没读到']:.3f}/{r['误差']:.2f}" for r in Tn['我们＋GLR 大']])
    json.dump({n:[{k:(v.tolist() if hasattr(v,'tolist') else v) for k,v in r.items()} for r in t] for n,t in Tn.items()},open(Q+'对比.json','w'),ensure_ascii=False)
