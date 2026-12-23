"""逐帧导出 1920x1080、60 帧的对照视频。左边输入，右边桑多涅。分成几段同时渲染，再无损接起来。
python3 工程/film.py          全片
python3 工程/film.py 情绪     各种情绪＋随机组合那条
最后再带一个段号时只渲一段（由上面两种自动调用）"""
from view import viewer
from shared import RUN,BASE
from concurrent.futures import ThreadPoolExecutor
import subprocess as sp,base64,sys
OUT=BASE/'桑多涅_v03_三维鼓气与Live2D嘴形_60帧.mp4'
# 片段号、起止数据帧（30 帧/秒）、放映速度、左侧画面、标题、说明
CUTS=[(3,0,209,1.,True,'鼓气','GNM 三维头鼓气 → 三维腮肉打光 → 二次元明暗。这段是合成动作，不是真人视频'),
      (3,16,34,.35,True,'鼓气 · 慢放','鼓起后轻轻回弹'),
      (3,64,82,.35,True,'泄气 · 慢放','泄气时嘴先张开，腮肉再晃回来'),
      (0,0,209,1.,True,'表情变化','由真人视频读出表情；左右对称的部分用 GNM，嘴角高低用关键点'),
      (1,0,209,1.,False,'听与说','左边是上一版 v02，右边是 v03'),
      (2,0,209,1.,False,'大声说话','左边是上一版 v02，右边是 v03')]
def titles(scene,label=None):
    out=[];n=0
    for k,(name,m,*_) in enumerate(scene):out.append((n,label(k) if label else name));n+=m
    return out
if len(sys.argv)>1 and sys.argv[1]=='情绪':
    import json
    from perform import SCENE
    OUT=BASE/'桑多涅_v03_各种情绪_60帧.mp4';total=sum(v[1] for v in SCENE)
    CUTS=[(4,0,total-1,1.,True,titles(SCENE),'只在左边的三维头上做动作，右边由读数自动得到'),
          (5,0,671,1.,True,[(0,'随机组合')]+[(12+22*k,f'随机组合 {k+1} / 30') for k in range(30)],'动作、左右、强弱、眼神都是随机抽的，算法事先没见过')]
ARGS=sys.argv[1:2] if sys.argv[1:2]==['情绪'] else []
PAINT="""()=>{
const out=document.createElement('canvas');out.width=1920;out.height=1080;window._warm=-1;
const c=out.getContext('2d',{alpha:false}),ink='#33292e',red='#a23a45';
const label=(s,x,y,px,color,w=550,al='left')=>{c.textAlign=al;c.fillStyle=color;c.font=w+' '+px+'px "PingFang SC",sans-serif';c.fillText(s,x,y)};
window.shot=(cut,at,dt,title,note,frac,gnm)=>{
  trial.draw(at,1,dt);
  c.fillStyle='#faf6f0';c.fillRect(0,0,1920,1080);
  const cells=[['a',20,gnm?'GNM 三维头':'上一版 v02','输入',ink],['b',970,'桑多涅 v03','Live2D',red]];if(!gnm)cells[0][3]='描真人唇形';
  for(const [id,x,name,sub,col] of cells){
    label(name,x+4,58,36,col,640);label(sub,x+926,56,25,'#786964',500,'right');
    c.save();c.beginPath();c.roundRect(x,80,930,930,18);c.clip();
    c.drawImage(document.getElementById(id),0,0,960,960,x,80,930,930);c.restore();
  }
  label(title,24,1054,28,red,640);label(note,24+c.measureText(title).width+28,1053,23,'#665751');
  c.fillStyle='#dbcec4';c.fillRect(1500,1042,390,5);c.fillStyle=red;c.fillRect(1500,1042,390*frac,5);
  return out.toDataURL('image/jpeg',.96).split(',')[1];
}}"""
def part(k):
    clip,a,b,speed,gnm,title,note=CUTS[k];n=int(round((b-a)/30/speed*60));out=RUN/'tmp'/f'film_{"".join(ARGS)}{k}.mp4'
    with viewer(gpu=True) as p:
        p.evaluate(PAINT);p.evaluate('([c,g])=>{trial.loadClip(c);trial.view(g)}',[clip,gnm])
        for i in range(30):p.evaluate('([a])=>trial.draw(a,1,1/60)',[a])          # 头发先静下来
        enc=sp.Popen(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','image2pipe','-vcodec','mjpeg','-framerate','60','-i','-','-an',
            '-vf','scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p','-c:v','libx264','-threads','3','-preset','medium','-crf','15',
            '-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709','-video_track_timescale','60000',str(out)],stdin=sp.PIPE)
        for i in range(n):
            at=min(b,a+i*30*speed/60)
            head=title if isinstance(title,str) else [t for f,t in title if f<=at][-1]
            enc.stdin.write(base64.b64decode(p.evaluate('v=>shot(...v)',[clip,at,speed/60,head,note,(i+1)/n,gnm])))
        enc.stdin.close();assert enc.wait()==0
    print(k,n,flush=True)
def main():
    # 同时最多三段，留出余量，电脑不会卡
    with ThreadPoolExecutor(3) as pool:
        assert not any(pool.map(lambda k:sp.call(['nice','-n','8',sys.executable,'-B',__file__,*ARGS,str(k)]),range(len(CUTS))))
    lst=RUN/'tmp/film.txt';lst.write_text(''.join(f"file 'film_{"".join(ARGS)}{k}.mp4'\n" for k in range(len(CUTS))))
    sp.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','concat','-safe','0','-i',str(lst),'-c','copy','-movflags','+faststart',str(OUT)],check=True)
    for k in range(len(CUTS)):(RUN/'tmp'/f'film_{"".join(ARGS)}{k}.mp4').unlink()
    lst.unlink();print(OUT)
if __name__=='__main__':part(int(sys.argv[-1])) if len(sys.argv)>1+len(ARGS) else main()
