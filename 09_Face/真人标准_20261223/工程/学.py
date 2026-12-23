"""合学.py 的快版本：先把每个人的「特征两两相乘」攒好，之后换权重、留一个人出来考都只要几秒。
每张照片：平静脸来自同一台／另一台相机 × 正着／照镜子 × 原图／普通摄像头画质。
python3 -B 学.py 看 ｜ 调 ｜ 轮 ｜ 写"""
import sys,json,os,time,numpy as np;import 合学 as H,学读数 as R,打分 as D;from 合学 import NEW,SW,SG,Q,S,T,V,rep
def data(sel=None):
    """同 合学.data，多带一份普通摄像头画质的特征 E1、G1。算一次存起来，照片或选的点变了才重算"""
    import glob,pickle,hashlib;key=hashlib.md5((json.dumps([int(i) for i in sel])+''.join(f'{f[-14:]}{os.path.getmtime(f):.0f}' for f in sorted(glob.glob(Q+'[fg]_[0-9]*.*')+glob.glob(S+'emb_[0-9]*.npz')+[S+'sets.npz']) if os.path.exists(f) and '._' not in f)).encode()).hexdigest()[:10];c=Q+f'd_{key}.pkl'
    if os.path.exists(c):d,H.RW=pickle.load(open(c,'rb'));return d
    d=data_(sel);pickle.dump((d,H.RW),open(c,'wb'));return d
def data_(sel):
    d=H.data(sel);G={};E={};s=d['sel'];X={};Z={}
    for q in set(d['q']):
        g=np.load(Q+f'g_{q}.npz');z=np.load(S+f'emb_{q}.npz');n=z['e'].shape[1]//2;G.update({str(k):a for k,a in zip(g['k'],g['p2'])});E.update({str(k):(a[1],a[n+1]) for k,a in zip(z['k'],z['e'])})
    G1=[];rw=H.RW[s];kk=1
    for i,(q,k,p) in enumerate(zip(d['q'],d['k'],d['zg'])):
        if (q,d['c0'][i]) not in X:X[q,d['c0'][i]]=H.person3d(p[s],rw,T[s])
        G1.append(H.unturn(X[q,d['c0'][i]],G[k][s],rw))
    d['G1']=np.array(G1,np.float32);d['E1']=np.array([E[k][0] for k in d['k']],np.float32)-d['ze'];d['E21']=np.array([E[k][1] for k in d['k']],np.float32)-d['ze2'];return d
GP={'眉':[0,1,2,3],'眼':[4,5,14,15],'嘴角':[6,7,8,11],'唇':[9,10,16,17,21],'腮':[12,13],'鼻翼':[18,19],'下巴歪':[20]}
PUFF=['E057','E058','E059','E060','E061']               # 含着一口气的五种
def puffed(d):
    """是不是含着气、鼓到几成：[右, 左]。只有这五种表情算，别的表情腮再动也是 0"""
    return np.clip((d['Y'][:,[NEW.index('腮鼓 右'),NEW.index('腮鼓 左')]]-1)/2.5,0,1)*np.isin(d['x'],PUFF)[:,None]
def clues(O,A):
    """判断「真鼓腮还是嘴在使劲」用的几条线索。O：24 个读数；A：原来鼓腮识别给的 0–1"""
    i=NEW.index;return np.c_[O[:,[i('嘴角高 右'),i('嘴角高 左'),i('嘴宽'),i('张嘴'),i('下巴落')]]/3,np.abs(O[:,i('嘴歪')])/3,np.maximum(O[:,i('腮鼓 右')],O[:,i('腮鼓 左')])/3,4*O[:,22:].max(1),A,np.ones(len(O))]
def judge(X,t,w,l=.3):
    b=np.zeros(X.shape[1]);r=np.r_[np.ones(len(b)-1),0]*l
    for _ in range(25):p=1/(1+np.exp(-X@b));b-=np.linalg.solve((X*(w*p*(1-p))[:,None]).T@X+np.diag(r)+1e-6*np.eye(len(b)),X.T@(w*(p-t))+r*b)
    return b
class Fit:
    def __init__(s,d,aug=True):
        s.d=d;q=d['q'];s.P=np.unique(q);w=R.wt(q,np.char.add(d['x'],np.where(d['same'],'a','b')));s.w=w/w.sum();sb=R.swap_bs(d['BS']);n=len(d['sel']);MI=H.mirror_ix(T[d['sel']]);s.kk=np.repeat(1/np.clip(np.sqrt(d['v']/np.median(d['v'])),.6,3),2);f=lambda G:G.reshape(len(G),-1)*s.kk;m=lambda G:f(G[:,MI]*[-1,1])
        s.F=np.c_[d['P'],d['B'],d['E'][:,:1280],f(d['G'])].astype(np.float32);Fm=[np.c_[R.flipP(d['P']),d['B'][:,sb],d['E2'][:,:1280],m(d['G'])]];s.lab=puffed(d);yx=np.c_[d['Y'],s.lab];Y=[yx,np.c_[d['Y'][:,SW]*SG,s.lab[:,::-1]]];L=[s.F,*Fm]
        if aug:L+=[np.c_[d['P'],d['B'],d['E1'][:,:1280],f(d['G1'])],np.c_[R.flipP(d['P']),d['B'][:,sb],d['E21'][:,:1280],m(d['G1'])]];Y=Y*2
        s.at={};a=0
        for k,v in [('P',1404),('B',d['B'].shape[1]),('E',1280),('G',2*n)]:s.at[k]=slice(a,a+v);a+=v
        s.sc=np.ones(a);
        for k,b in s.at.items():s.sc[b]=1/np.sqrt(((s.F[:,b]**2).sum(1)*s.w).sum())
        s.A={};s.b={}
        for p in s.P:
            t=q==p;r=np.sqrt(np.tile(s.w[t],len(L))/len(L))[:,None].astype(np.float32);X=(np.concatenate([l[t] for l in L])*s.sc*r).astype(np.float32);s.A[p]=(X.T@X).astype(np.float64);s.b[p]=X.T.astype(np.float64)@(np.concatenate([y[t] for y in Y])*r)
        s.SA=sum(s.A.values());s.Sb=sum(s.b.values())
    def solve(s,use,lam,out=None):
        """use：{块名:权重}；out：留在外面的人。返回能直接乘原始特征的权重"""
        a=np.zeros(len(s.sc))
        for k,v in use.items():a[s.at[k]]=v
        j=a>0;a=a[j];A=(s.SA-s.A[out] if out is not None else s.SA)[np.ix_(j,j)]*a[:,None]*a;b=(s.Sb-s.b[out] if out is not None else s.Sb)[j]*a[:,None];W=np.zeros((len(s.sc),b.shape[1]));W[j]=np.linalg.solve(A+lam*np.trace(A)*np.eye(len(A)),b)*(a*s.sc[j])[:,None];return W
    def lopo(s,use,lam,more=False):
        O=np.zeros((len(s.F),24))
        for p in s.P:e=s.d['q']==p;O[e]=s.F[e]@s.solve(use,lam,p)
        return O if more else O[:,:22]
    def cost(s,O,same=None):
        d=s.d;r=[]
        for m in(d['same'],~d['same']):e,z,_=D.score(O[m],d['Y'][m],d['q'][m],d['x'][m],R.wt(d['q'][m],d['x'][m]));r.append(e/z)
        return np.array(r)                               # 2（同一角度／转了头）× 22
if __name__=='__main__':
    t0=time.time();ix=np.array(json.load(open(Q+'ix.json')));d=data(ix);print(len(set(d['k'])),'张',len(set(d['q'])),'人',len(set(d['x'])),'种',round(time.time()-t0),'秒',flush=True);f=Fit(d);print('攒好',round(time.time()-t0),'秒',flush=True)
    if sys.argv[1]=='看':
        for n,(u,l) in dict(只有快的=H.FAST,没有显卡=H.MID,谷歌小模型=(dict(G=1.),.0003),全合起来=H.FULL).items():rep(n,f.lopo(u,l),d)
    if sys.argv[1]=='调':
        # 每组读数各挑各的配比。给每个人出成绩时，配比只用另外 9 个人挑，被考的人不参与
        n=int(sys.argv[2]) if len(sys.argv)>2 else 16;rng=np.random.default_rng(1);best={};w=R.wt(d['q'],np.char.add(d['x'],np.where(d['same'],'a','b')));final={}
        for what,keys in dict(快='PB',中='PBE',全='PBEG').items():
            C=[{'快':H.FAST,'中':H.MID,'全':H.FULL}[what]]+[({k:float(np.exp(rng.uniform(np.log(.12),np.log(1.3)))) for k in keys},float(np.exp(rng.uniform(np.log(1e-4),np.log(3e-3))))) for _ in range(n)];O=np.array([f.lopo(u,l) for u,l in C],np.float32);er=np.array([[(np.abs(o-d['Y'])*w[:,None])[d['q']==p].sum(0) for p in f.P] for o in O]);Z=O[0].copy();best[what]={}
            for g,j in GP.items():
                z=er[:,:,j]/er[0].sum(0)[j];tot=z.sum(1).mean(1);best[what][g]=C[int(tot.argmin())]
                for i,p in enumerate(f.P):k=int((z.sum(1)-z[:,i]).mean(1).argmin());m=d['q']==p;Z[np.ix_(m,j)]=O[k][np.ix_(m,j)]
            final[what]=Z;rep(what+' 原配比',O[0],d);rep(what+' 分组配比',Z,d,what=='全')
        json.dump(best,open(Q+'cfg.json','w'),ensure_ascii=False);np.savez(Q+'oof.npz',**final)
    if sys.argv[1] in('轮','写'):
        CF=json.load(open(Q+'cfg.json'));oof={k:f.lopo(*c) for k,c in dict(快=H.FAST,中=H.MID,全=H.FULL).items()};np.savez(Q+'oof.npz',**oof);names,g=__import__('动作表').table();M=np.array([g[n] for n in NEW])
        def full(out):
            W=[]
            for what in('快','中','全'):
                w=np.zeros((f.F.shape[1],24));memo={}
                for gn,j in [*GP.items(),('腮',[22,23])]:
                    u,l=CF[what][gn];k=json.dumps([u,l]);memo.setdefault(k,None)
                    if memo[k] is None:memo[k]=f.solve(u,l,out)
                    w[:,j]=memo[k][:,j]
                W.append(w)
            return W
        # 真鼓腮的判断：A 用「没有这道关」时整条链路给出的鼓腮（sota/puffA.json），留人考
        A=json.load(open(Q+'puffA.json'));A=np.array([A.get(k,0.) for k in d['k']]);O4=f.lopo(*H.FULL,more=True);X=clues(O4,A);puff=np.isin(d['x'],PUFF);pos=f.lab.max(1)>.6;use=d['same']&~(puff&~pos);wp=R.wt(d['q'],d['x'])*np.where(pos,4,1);Z=np.zeros(len(X))
        def gate(out):
            t=use&(d['q']!=out) if out else use;return judge(X[t],pos[t]*1.,wp[t])
        for p in f.P:e=d['q']==p;Z[e]=X[e]@gate(p)
        th=float(np.sort(Z[use&~puff])[-61]);print('鼓腮把关：认出',f'{(Z>th)[use&pos].mean():.0%}','误当',(Z>th)[use&~puff].sum(),'　没有这道关：',f'{(A>.35)[use&pos].mean():.0%}',(A>.35)[use&~puff].sum(),'线',round(th,2))
        def pack(W,cfg,tag,out=None):
            a=f.at;pb=lambda w:R.pack(w[:a['B'].stop]);e=lambda w:R.pack(w[a['E']]);s=d['sel'];gk=W[2][a['G']]*f.kk[:,None];return dict(id=tag,names=NEW,bs=d['BS'],dim=1280,fast=pb(W[0]),mid=dict(pb=pb(W[1]),e=e(W[1])),full=dict(pb=pb(W[2]),e=e(W[2]),g=R.pack(gk)),glr=dict(ix=[int(i) for i in s],T=np.round(T[s],2).tolist(),w=np.round(H.RW[s],4).tolist()),tau=.12,turn=[24,40],dead=[.3,.04],puff=dict(b=gate(out).round(4).tolist(),th=round(th,3)),fit=cfg)
        w=R.wt(d['q'],np.char.add(d['x'],np.where(d['same'],'a','b')));sig=np.sqrt((((oof['全']-d['Y'])**2)*w[:,None]).sum(0)/w.sum());cfg=R.fitcfg(sig,1.);print('每项把握（毫米）',dict(zip(NEW,sig.round(2).tolist())))
        if sys.argv[1]=='写':json.dump(pack(full(None),cfg,'real-1223b'),open(V/'工程/real_net.json','w'),separators=(',',':'));print('写好',os.path.getsize(V/'工程/real_net.json')//1024,'KB')
        else:
            for p in (sys.argv[2].split(',') if len(sys.argv)>2 else f.P):json.dump(pack(full(p),cfg,'real-'+p,p),open(Q+f'net_real_{p}.json','w'),separators=(',',':'));print(p,round(time.time()-t0),'秒',flush=True)
