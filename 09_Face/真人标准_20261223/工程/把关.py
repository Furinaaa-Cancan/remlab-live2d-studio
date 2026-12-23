"""真鼓腮的最后一道关，单独重学：腮的判断改过以后跑它，不用把整套毫米权重重算。
先 ./全跑.sh 敞（没有这道关的成绩），再 python3 -B 把关.py 看|写。看：留一人考；写：换进 net_real_人.json 和正式的 real_net.json"""
import sys,json,glob,numpy as np;import 学 as L,打分 as D,学读数 as R
Q=L.Q;N=D.NEW;PUFF=L.PUFF;A={}
for f in glob.glob(Q+'out_新敞_[0-9]*.json'):
    r=json.load(open(f));n=r.pop('_');i,j=n.index('腮鼓R'),n.index('腮鼓L');A.update({k:max(v['a'][i],v['a'][j]) for k,v in r.items()})
z=np.load(Q+'both.npz');O,Y,x,q,k=[z[a] for a in('O','Y','x','q','k')];a,b=N.index('腮鼓 右'),N.index('腮鼓 左');A=np.array([A.get(i,0.) for i in k]);X=L.clues(O,A);X[:,7]=2*O[:,22:].sum(1)
puff=np.isin(x,PUFF);hi=np.maximum(Y[:,a],Y[:,b]);lo=np.minimum(Y[:,a],Y[:,b]);pos=puff&((hi>2.5)|(lo>1.2));use=z['same']&~(puff&~pos);w=R.wt(q,x)*np.where(pos,4,1);two=lo>1.2
def gate(out,l):t=use&(q!=out) if out else use;return L.judge(X[t],pos[t]*1.,w[t],l)
def lopo(l):
    Z=np.zeros(len(X))
    for p in np.unique(q):e=q==p;Z[e]=X[e]@gate(p,l)
    return Z
for l in(.3,1.):
    Z=lopo(l);a35=A>.35
    for n in(40,60,75):
        th=np.sort(Z[use&~puff])[-n-1];g=(Z>th)&a35;print(l,n,'线',th.round(2),'两边',f'{g[use&pos&two].mean():.0%}','单边',f'{g[use&pos&~two].mean():.0%}','误当',g[use&~puff].sum(),'没这道关',f'{a35[use&pos&two].mean():.0%}',f'{a35[use&pos&~two].mean():.0%}',a35[use&~puff].sum())
if sys.argv[1]=='写':
    n=int(sys.argv[2]) if len(sys.argv)>2 else 60;th=float(np.sort(lopo(.3)[use&~puff])[-n-1])
    for f,o in [(Q+f'net_real_{p}.json',p) for p in np.unique(q)]+[(str(D.V/'工程/real_net.json') if hasattr(D,'V') else '../../工程/real_net.json',None)]:
        J=json.load(open(f));J['puff']=dict(b=gate(o,.3).round(4).tolist(),th=round(th,3));json.dump(J,open(f,'w'),separators=(',',':'))
    print('写好',round(th,3))
