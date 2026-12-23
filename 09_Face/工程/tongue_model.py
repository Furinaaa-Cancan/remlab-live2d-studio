"""把练好的看舌头小网络压成网页能直接用的一份：批归一化并进卷积，权重每个通道一个比例、存 8 位整数。
python3 -B 工程/tongue_model.py 权重.pt"""
import sys,json,base64,hashlib,numpy as np,torch
from pathlib import Path
def pack(pt,out=Path(__file__).with_name('tongue_net.json')):
    d={k:v.double().numpy() for k,v in torch.load(pt).items()};L=[];raw=[]
    def add(W,b,**kw):
        n=len(W);F=W.reshape(n,-1);s=np.maximum(np.abs(F).max(1),1e-9)/127;q=np.clip(np.round(F/s[:,None]),-127,127).astype(np.int8);raw.append(q.tobytes());L.append(dict(out=n,w=int(q.size),s=[float('%.6g'%x) for x in s],b=[float('%.6g'%x) for x in b],**kw))
    def bn(c,b,**kw):
        g=d[b+'.weight']/np.sqrt(d[b+'.running_var']+1e-5);add(d[c+'.weight']*g[:,None,None,None],d[b+'.bias']-g*d[b+'.running_mean'],**kw)
    bn('c1.0','c1.1',k=5,st=2,g=1)
    for i,st in enumerate((1,2,1,2,1)):bn(f'b.{i}.0',f'b.{i}.1',k=3,st=st,g=2);bn(f'b.{i}.3',f'b.{i}.4',k=1,st=1,g=1)
    bn('h.0','h.1',k=1,st=1,g=1);add(d['f1.weight'],d['f1.bias'],k=0);add(d['f2.weight'],d['f2.bias'],k=0);r=b''.join(raw)
    out.write_text(json.dumps(dict(id=hashlib.md5(r).hexdigest()[:8],layers=L,data=base64.b64encode(r).decode()),separators=(',',':')));print(out.name,round(out.stat().st_size/1e3),'KB')
if __name__=='__main__':pack(sys.argv[1])
