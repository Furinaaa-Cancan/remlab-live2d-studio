"""压到几十个方向再学（以后教她认你自己的鼓腮也用这几十个数），按「一次表情」数认没认出、左右对不对，按「每分钟几次」数误报。"""
from 学鼓腮 import *
SRC_=Z.SRC;EXTRA={'own':T/'live/own.json'}
Z.SRC=lambda k:EXTRA.get(k) or SRC_(k);globals()['SRC']=Z.SRC;CAL.setdefault('own',(0,30))
GR={'鼓腮卷':'ckly','普通':'p','单边':'dvw','转头':'t','吐舌':'g','对称':'su'};of=lambda k:'灰模' if k=='emo' else '真人'+k if k in('r1','r2','own') else next(g for g,v in GR.items() if k[0] in v)
def prep():
    ks=[k for k in NAMES if have(k)];re_=[k for k in('r1','r2','own') if Z.SRC(k).exists()]
    with ThreadPoolExecutor(3) as x:list(x.map(cache,ks+re_))
    return ks,re_
def data2(k):
    if k=='own':
        r=raw(k);return [side(*r[:4],s) for s in(0,1)],[np.zeros(len(r[4]))]*2,r[4],r[1]
    return data(k)
st=lambda a,b,x:(lambda u:u*u*(3-2*u))(np.clip((x-a)/(b-a),0,1))
def basis(S,ks,n):
    C=0
    for k in ks:
        A=np.concatenate([x[S[k][2]] for x in S[k][0]]);C=C+A.T@A/len(A)
    s=np.sqrt(np.diag(C)/len(ks))+.15;w,V=np.linalg.eigh(C/s/s[:,None]);return (V[:,::-1][:,:n]/s[:,None])
def gates(k,ok):
    z=np.load(F/f'{k}_mp.npz');Q=z['Q'].astype(float);a,b=CAL.get(k,(5,45));N0=np.median(Q[a:b],0);gap=Q[:,13,1]-Q[:,14,1];gap=gap-np.median(gap[a:b]);ang=z['ang'];y0=np.median(ang[a:b],0);turn=np.hypot(ang[:,0],.8*(ang[:,1]-y0[1]));sp=np.r_[0,np.linalg.norm(np.diff(ang,axis=0),axis=1)]*30
    return ((1-st(1.6,3.2,gap))*(1-st(14,25,turn))*(1-st(35,80,np.convolve(sp,np.ones(5)/5,'same'))))[:len(ok)]*ok
def track(p,g,lo,hi,hold=8,k=.22):
    """两侧各自：过门槛 → 要持续 → 再平滑。一边明显比另一边小，小的那边不算"""
    out=[];c=[np.convolve(np.maximum(v,0),np.ones(6)/6)[:len(v)] for v in p];top=np.maximum(*c)+1e-3;p=[np.where(1,v*st(.5,.72,q/top),0) for v,q in zip(p,c)]
    for s in(0,1):
        q=st(lo,hi,p[s])*g[:len(p[s])];h=np.array([q[max(0,i-hold):i+1].min() if i>=hold else 0 for i in range(len(q))]);y=np.zeros_like(h);v=0
        for i,t in enumerate(h):v+=k*(t-v);y[i]=v
        out.append(y)
    return out
if __name__=='__main__':
    n,lam=int(sys.argv[1]),float(sys.argv[2]);ks,rl=prep();S={k:data2(k) for k in ks+rl};tr=[k for k in ks if k!='emo'];U=basis(S,tr,n);ZS={k:([x@U for x in S[k][0]],*S[k][1:]) for k in S};G={k:gram(ZS,k) for k in ks};s=np.ones(n);P={k:[x@solve(G,[j for j in tr if j!=k],lam,s) for x in ZS[k][0]] for k in S};GA={k:gates(k,S[k][2]) for k in S}
    pf=[k for k in ks if k[0] in 'ckly'];p=np.concatenate([np.concatenate([a[S[k][2]] for a in P[k]]) for k in pf]);t=np.concatenate([np.concatenate([a[S[k][2]] for a in S[k][1]]) for k in pf]);print(f'{len(ks)} 段 {n} 维 约束 {lam} 没见过的脸 相关 {np.corrcoef(p,t)[0,1]:.3f} 跟随 {p@t/(t@t):.2f}')
    for lo,hi in((.12,.32),(.16,.38),(.2,.45),(.25,.5)):
        H={};fa={};miss=[]
        for k in ks+rl:
            y=track(P[k],GA[k],lo,hi);m=np.maximum(*y);tt=np.maximum(*S[k][1])
            if k[0] in 'ckly':
                for l in json.load(open(T/f'weak/labels_{k}.json')):
                    if l['start']>0 and l['emotion'].startswith('鼓'):
                        a=slice(l['apex'][0],l['apex'][1]+8);r,q=np.median(y[0][a]),np.median(y[1][a]);w='L' if '左边' in l['emotion'] else 'R' if '右边' in l['emotion'] else 'B';got=max(r,q)>.5;sd=got and (('B' if min(r,q)>.4*max(r,q) else 'L' if q>r else 'R')==w);H.setdefault(l['intensity'],[]).append((got,sd));miss+=[] if got else [f"{k}{l['emotion']}{l['intensity']}"]
            bad=(m>.35)&(tt[:len(m)]<.08);bad[:50]=0;g=of(k);f=fa.setdefault(g,[0,0,0]);f[0]+=int((bad[1:]&~bad[:-1]).sum());f[1]+=len(m)/1800;f[2]+=int(bad.sum())
        print(f'门槛 {lo}-{hi} 认出（左右也对）',{i:f"{sum(a for a,_ in v)}({sum(b for _,b in v)})/{len(v)}" for i,v in sorted(H.items())},'误报',{g:f'{a}次{c}帧/{b:.1f}分' for g,(a,b,c) in fa.items()});print('   漏',miss) if lo==.2 else 0
