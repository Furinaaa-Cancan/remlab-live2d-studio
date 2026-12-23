"""正式 live.js 整条走一遍：她的腮帮鼓没鼓、左右对不对；不该鼓的时候鼓了几次，是哪种表情。 python3 -B 数鼓腮.py 权重.json 考卷…"""
import subprocess;from 定鼓腮 import *
NET=sys.argv[1];js="""const fs=require('fs'),V=process.argv[1]+'/',M=JSON.parse(fs.readFileSync(V+'_运行/live_model.json')).model,L=require(V+'工程/live.js').makeLiveFace(M),R=JSON.parse(fs.readFileSync(process.argv[2])),{makeTongueRead}=require(V+'工程/tongue_read.js');L.puff=require(V+'工程/puff_read.js').makePuffRead(JSON.parse(fs.readFileSync(process.argv[3])));if(R.find(r=>r&&r.mouth&&r.mouth.b)){L.tongue=makeTongueRead(JSON.parse(fs.readFileSync(V+'工程/tongue_net.json')));R.forEach(r=>{if(r&&r.mouth&&r.mouth.b)r.mouth.rgba=Buffer.from(r.mouth.b,'base64')})}const [a,b]=JSON.parse(process.argv[4]);L.calibrate(1.4);if(b)for(let k=0;k<60;k++)L.observe(R[a+k%(b-a)],-4+k/30);console.log(JSON.stringify(R.map((r,i)=>{L.observe(r,i/30);L.frame(1/60);const f=L.frame(1/60).face.l2d;return [f.fl||0,f.fr||0,...(L.info.puff?L.info.puff.raw:[0,0]).map(v=>+v.toFixed(3))]})))"""
def go(k):return k,np.array(json.loads(subprocess.run(['node','-e',js,str(V),str(Z.SRC(k)),NET,json.dumps(CAL.get(k,(0,0)))],capture_output=True,text=True,check=True).stdout))
if __name__=='__main__':
    N=sys.argv[2:]
    with ThreadPoolExecutor(3) as x:K=dict(x.map(go,N))
    H={};bad_=[];mn={};miss=[]
    for k in N:
        y=K[k];pf=k[0] in 'ckly';tt=np.maximum(*label(k)) if k not in('emo','own') and k[0]!='r' else np.zeros(len(y));L=json.load(open(T/f'weak/labels_{k}.json')) if (T/f'weak/labels_{k}.json').exists() else []
        for l in L if pf else []:
            if l['start']>0 and l['emotion'].startswith('鼓'):
                a=slice(l['apex'][0]+3,l['apex'][1]+8);f=np.median(y[a,:2],0);w=[1,0] if '左边' in l['emotion'] else [0,1] if '右边' in l['emotion'] else [1,1];got=f.max()>.5;H.setdefault({.5:'轻',.75:'中',1.:'重'}[l['intensity']],[]).append((got,got and ((f>.5)==np.array(w,bool)).all()));miss+=[] if got else [k+l['emotion']]
        m=y[:len(tt),:2].max(1);b=(m>.35)&(tt[:len(m)]<.08);b[:55]=0;e=np.flatnonzero(b);g=of(k);mn[g]=mn.get(g,0)+len(y)/1800
        for q in np.split(e,np.flatnonzero(np.diff(e)>3)+1) if len(e) else []:
            l=max((l for l in L if l['start']<=q[0]),key=lambda l:l['start'],default={'emotion':'?','intensity':0,'start':0,'end':9e9});tail=pf and l['emotion'].startswith('鼓');bad_.append((g,'收回去' if tail else l['emotion']+str(l['intensity']),len(q),k,int(q[0])))
    print('认出（左右也对）',{i:f'{sum(a for a,_ in v)}({sum(bool(b) for _,b in v)})/{len(v)}' for i,v in H.items()},'漏',miss);print('不该鼓却鼓：',[b for b in bad_ if b[1]!='收回去'],'｜鼓完收回去时晚几帧：',sorted(b[2] for b in bad_ if b[1]=='收回去')[::-1][:8],'｜分钟',{g:round(v,1) for g,v in mn.items()})
