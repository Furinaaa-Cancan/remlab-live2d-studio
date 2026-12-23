"""回测：把三维头的「情绪表演」渲成一段普通视频，当成真人视频重新识别，再和已知动作比。
python3 -B 工程/backtest.py      约 1.5 分钟"""
import shared,json,base64,subprocess as sp,sys
import numpy as np
from shared import RUN,HERE
from scipy.stats import pearsonr
OUT=RUN/'回测';OUT.mkdir(exist_ok=True)
def film():
    from view import viewer
    with viewer(gpu=True) as p:
        p.evaluate('()=>{trial.loadClip(4);trial.view(true)}');n=p.evaluate('trial.length')
        e=sp.Popen(['ffmpeg','-v','error','-y','-f','image2pipe','-vcodec','mjpeg','-framerate','30','-i','-','-vf','hflip,format=yuv420p','-c:v','libx264','-crf','14',str(OUT/'三维头.mp4')],stdin=sp.PIPE)
        for i in range(n):e.stdin.write(base64.b64decode(p.evaluate("i=>{trial.draw(i,1,1/30);const k=document.createElement('canvas');k.width=k.height=960;const x=k.getContext('2d');x.fillStyle='#d8cdbf';x.fillRect(0,0,960,960);x.drawImage(document.getElementById('a'),120,150,720,720);return k.toDataURL('image/jpeg',.95).split(',')[1]}",i)))
        e.stdin.close();assert e.wait()==0
def compare():
    import adapt
    from expressive import read
    A=RUN/'情绪表演';n=len(json.loads((A/'mp.json').read_text()));a,b=adapt.transfer(A,0,n)['frames'],adapt.transfer(OUT,0,n)['frames'];qa,qb=read(A,0,n)[0],read(OUT,0,n)[0]
    r=lambda x,y:round(float(pearsonr(x,y)[0]),2) if np.std(x)>1e-6 and np.std(y)>1e-6 else None
    op=np.maximum(qa['shutL'],qa['shutR'])<.35
    print('吻合度 开口',r([f['lip']['h'] for f in a],[f['lip']['h'] for f in b]),'嘴角',r([f['lip']['sag'] for f in a],[f['lip']['sag'] for f in b]),*[x for k,t in(('browInL','左眉头'),('browInR','右眉头'),('browOutL','左眉尾'),('browOutR','右眉尾'),('shutL','左眼闭'),('shutR','右眼闭')) for x in(t,r(qa[k],qb[k]))],'眼神左右',r(qa['gaze'][op].mean(1)[:,0],qb['gaze'][op].mean(1)[:,0]),'眼神上下',r(qa['gaze'][op].mean(1)[:,1],qb['gaze'][op].mean(1)[:,1]))
    print('腮鼓 最大',max(max(f['lip']['fl'],f['lip']['fr']) for f in b),'舌头 最大',max(f['fx']['tg'] for f in b))
    for name,i in json.loads((A/'marks.json').read_text()):
        w=slice(max(0,i-14),i+14);print(name,{t:(round(max(f['fx'][k] for f in a[w]),1),round(max(f['fx'][k] for f in b[w]),1)) for k,t in(('vein','怒筋'),('tear','泪'),('blue','吓青'),('gtL','挤眼'),('joyL','笑眼'),('spiral','转晕'),('tg','舌'))})
if __name__=='__main__':
    if '--只比较' not in sys.argv:film();sp.run([sys.executable,'-B',str(HERE/'from_video.py'),str(OUT/'三维头.mp4'),str(OUT)],check=True)
    compare()
