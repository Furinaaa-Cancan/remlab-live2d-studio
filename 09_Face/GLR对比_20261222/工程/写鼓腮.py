"""把学好的鼓腮权重写成 工程/puff_net.json。python3 -B 写鼓腮.py 维数 约束 [输出 不参加学习的考卷字母]"""
from 定鼓腮 import *
import base64
n,lam=int(sys.argv[1]),float(sys.argv[2]);OUT=Path(sys.argv[3]) if len(sys.argv)>3 else V/'工程/puff_net.json';skip=sys.argv[4] if len(sys.argv)>4 else ''
ks,rl=prep();tr=[k for k in ks if k!='emo' and k[0] not in skip];S={k:data2(k) for k in tr};U=basis(S,tr,n);ZS={k:([x@U for x in S[k][0]],*S[k][1:]) for k in tr};G={k:gram(ZS,k) for k in tr}
w=U@solve(G,tr,lam,np.ones(n));q=np.abs(w).max()/32000;L,R,M=layout()
OUT.write_text(json.dumps(dict(id='puff-1222',l=L.tolist(),r=R.tolist(),m=M.tolist(),pair=PAIR,one=ONE,w=dict(s=float('%.8g'%q),b=base64.b64encode(np.round(w/q).astype('<i2').tobytes()).decode())),separators=(',',':')));print(OUT.name,round(OUT.stat().st_size/1024,1),'KB 参加学习',len(tr),'段',len(w),'个量')
