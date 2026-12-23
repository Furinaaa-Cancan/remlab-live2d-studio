"""门槛 = 底 + 比例 × 笑得很开的那部分；脸要真的正对镜头；要朝同一边持续一会儿。按「一次表情」数认没认出，按「每分钟几次」数误报。"""
from 学左右差 import *
FACE=lambda y,p:np.clip((14-np.hypot(y,.8*p))/7,0,1)
SRC=lambda k:T/('live/emo.json' if k=='emo' else f'weak/{k}.json' if k[0]=='p' else f'tongue/{k}.json')
def gate(k):
    o=[]
    for r in json.load(open(SRC(k))):
        if not r:o.append((99,99));continue
        M=np.array(r['mat']).reshape(4,4).T[:3,:3];M=M/np.cbrt(np.linalg.det(M));o.append((np.degrees(np.arctan2(M[0,2],M[2,2])),np.degrees(np.arcsin(np.clip(M[1,2],-1,1)))))
    o=np.array(o);y0=np.median(o[5:45,1]);return FACE(o[:,0],o[:,1]-y0)
def shown(d,lift,G,a,b,L0=3.,hold=6):
    d=d*G[:len(d)];e=np.sign(d)*np.maximum(0,abs(d)-(a+b*np.maximum(0,abs(lift)-L0)));n=len(e);pos=np.array([e[max(0,i-hold):i+1].min() for i in range(n)]);neg=np.array([(-e[max(0,i-hold):i+1]).min() for i in range(n)]);return np.maximum(0,pos)-np.maximum(0,neg)
def sets():
    names=[k for k in('p0 p1 p2 d0 d1 d2 t0 t1 t2 g0 g1 g2 c0 c1 s0 s1 s2 u0 u1 u2 v0 v1 v2 w0 w1 w2 emo').split() if (F/f'{k}.json').exists()];return names,{k:load(k) for k in names}
GRP={'普通':'p','单边':'dvw','转头':'t','吐舌':'g','鼓腮':'c','对称':'su'};of=lambda k:'灰模' if k=='emo' else next(g for g,v in GRP.items() if k[0] in v)
ONE={'左笑','右笑','左撇','右撇','坏笑','张嘴歪笑'}
def score(names,S,D,G,a,b,L0,real):
    hit={.5:[],.75:[],1.:[]};fa={};sec={}
    for k in names:
        X,t,keep,K,lift=S[k];y=shown(D[k],lift,G[k],a,b,L0);on=abs(y)>.3;bad=on&keep&((abs(t)<.6)|(np.sign(y)!=np.sign(t)));ev=int((bad[1:]&~bad[:-1]).sum());g=of(k);fa[g]=fa.get(g,0)+ev;sec[g]=sec.get(g,0)+keep.sum()/1800
        if g=='单边':
            for l in json.load(open(T/f'weak/labels_{k}.json')):
                if l['emotion'] in ONE:s=slice(l['start'],min(len(y),l['end']+4));q=t[slice(*l['apex'])];m=np.sign(np.median(q));hit[l['intensity']].append(bool((on[s]&(np.sign(y[s])==m)).sum()>=8))
    r=[]
    for k in('r1','r2'):
        X,K,keep,lift,d,Gk=real[k];y=shown(d,lift,Gk,a,b,L0);on=(abs(y)>.3)&keep;r.append(f'{(on[1:]&~on[:-1]).sum()/(len(y)/1800):.0f}次 {on.mean():.0%}')
    return ' '.join(f'{np.mean(v):4.0%}' for v in hit.values())+' ｜ '+' '.join(f'{fa[g]/sec[g]:5.1f}' if g in fa else '  -  ' for g in('普通','单边','对称','转头','吐舌','鼓腮','灰模'))+' ｜ '+'  '.join(r)
if __name__=='__main__':
    names,S=sets();print(len(names),'段');G={k:gate(k) for k in names};K=S[names[0]][3];corner=K.index('y48');RF={k:feat(json.load(open(F/f'{k}.json'))) for k in('r1','r2')};RG={k:gate(k) for k in RF};print('  做法 底 比例 起 ｜ 一边嘴角 认出 轻 中 重 ｜ 误报 每分钟几次 '+' '.join(['普通','单边','对称','转头','吐舌','鼓腮','灰模'])+' ｜真人 r1 r2')
    for lam in(None,.03,.1):
        if lam is None:D={k:S[k][0][:,corner] for k in names};rd={k:v[0][:,corner] for k,v in RF.items()}
        else:
            D={k:S[k][0]@fit([S[j] for j in names if j!=k and j!='emo'],lam) for k in names};w=fit([S[j] for j in names if j!='emo'],lam);rd={k:v[0]@w for k,v in RF.items()}
        real={k:(*RF[k],rd[k],RG[k]) for k in RF}
        for a in((.8,1.2,1.6) if lam is None else(.35,.5,.65,.8)):
            for b in(0,.3):print(f'  {"嘴角点" if lam is None else "学"+str(lam)} {a:.2f} {b:.1f} 3 ｜',score(names,S,D,G,a,b,3.,real))
