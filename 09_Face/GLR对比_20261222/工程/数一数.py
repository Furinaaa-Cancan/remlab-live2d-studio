"""正式 live.js：一边嘴角的表情认出几次；本该对称时她的嘴歪了几次。LIVE= 可换算法。"""
import sys,os;from 学左右差2 import *;from concurrent.futures import ThreadPoolExecutor
LIVE=os.environ.get('LIVE',str(V/'工程/live.js'))
js="""const fs=require('fs'),V=process.argv[1]+'/',M=JSON.parse(fs.readFileSync(V+'_运行/live_model.json')).model,L=require(process.argv[2]).makeLiveFace(M),R=JSON.parse(fs.readFileSync(process.argv[3])),{makeTongueRead}=require(V+'工程/tongue_read.js');if(R.find(r=>r&&r.mouth&&r.mouth.b)){L.tongue=makeTongueRead(JSON.parse(fs.readFileSync(V+'工程/tongue_net.json')));R.forEach(r=>{if(r&&r.mouth&&r.mouth.b)r.mouth.rgba=Buffer.from(r.mouth.b,'base64')})}L.calibrate(1.4);console.log(JSON.stringify(R.map((r,i)=>{L.observe(r,i/30);L.frame(1/60);return L.frame(1/60).face.l2d.k})))"""
def go(k):return k,np.array(json.loads(subprocess.run(['node','-e',js,str(V),LIVE,str(SRC(k))],capture_output=True,text=True,check=True).stdout))
import subprocess
N=os.environ.get('N','d0 d1 d2 v0 v1 v2 w0 w1 w2 p0 p1 p2 s0 s1 s2 u0 u1 u2 t0 t1 t2 g0 g1 g2 c0 c1').split()
with ThreadPoolExecutor(3) as x:K=dict(x.map(go,N))
hit={};fa={}
for k in N:
    y=K[k];t=truth(k);n=min(len(y),len(t));y,t=y[:n],t[:n]
    if k[0] in 'dvw':
        for l in json.load(open(T/f'weak/labels_{k}.json')):
            if l['emotion'] in('左笑','右笑','左撇','右撇','坏笑','张嘴歪笑'):s=slice(l['start'],l['end']+4);m=np.sign(np.median(t[slice(*l['apex'])]));hit.setdefault('张嘴歪笑' if l['emotion']=='张嘴歪笑' else '闭嘴 轻' if l['intensity']<.6 else '闭嘴 中重',[]).append(bool(((np.sign(y[s])==m)&(abs(y[s])>.8)).sum()>=8))
    bad=(abs(y)>.8)&((abs(t)<.6)|(np.sign(y)!=np.sign(t)));bad[:50]=0;g={'d':'一边动','v':'一边动','w':'一边动','p':'普通','s':'对称','u':'对称','t':'转头','g':'吐舌','c':'鼓腮'}[k[0]];a=fa.setdefault(g,[0,0]);a[0]+=int((bad[1:]&~bad[:-1]).sum());a[1]+=n/1800
print(Path(LIVE).name,'认出',{k:f'{sum(v)}/{len(v)}' for k,v in hit.items()},'不该歪却歪了',{k:f'{a} 次／{b:.1f} 分钟' for k,(a,b) in fa.items()})
