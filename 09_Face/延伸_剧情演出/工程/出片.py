"""剧情演示的成片：左三维头、右桑多涅、下面字幕。1920x1080、60 帧、H.264。
python3 -B 工程/出片.py                    读 _运行/剧情演示，出 剧情演示_<片名>_60帧.mp4 和 剧情演示_交互.html"""
import 环境,编译,base64,json,sys,subprocess as sp
from pathlib import Path
PAINT="""([S])=>{
const out=document.createElement('canvas');out.width=1920;out.height=1080;const c=out.getContext('2d',{alpha:false}),ink='#33292e',red='#a23a45',sub='#8a7a76';
const ff=(w,px)=>w+' '+px+'px "PingFang SC","Hiragino Sans GB",sans-serif';
const txt=(s,x,y,px,color,w=550,al='left')=>{c.textAlign=al;c.fillStyle=color;c.font=ff(w,px);c.fillText(s,x,y)};
const sm=(a,b,v)=>{const t=Math.min(1,Math.max(0,(v-a)/(b-a)));return t*t*(3-2*t)};
// 礼物盒和小牌子。牌子换字时翻一面
function gift(t){
  const P=S.道具;if(!P.length)return;let k=0;while(k+1<P.length&&P[k+1][1]<=t)k++;
  const u=k?sm(0,.42,t-P[k][1]):1,name=P[u<.5&&k?k-1:k][0].split(' ')[1],flip=k?Math.abs(Math.cos(Math.PI*u)):1,wob=k?Math.sin((t-P[k][1])*17)*Math.exp(-(t-P[k][1])*4.2)*.06:0;
  c.save();c.translate(1759,889);c.scale(.98,.98);c.lineJoin='round';c.lineCap='round';c.strokeStyle='#5a2c33';c.lineWidth=4;
  c.save();c.rotate(wob*.35);
  const R=(x,y,w,h,r,f)=>{c.beginPath();c.roundRect(x,y,w,h,r);c.fillStyle=f;c.fill();c.stroke()};
  c.imageSmoothingQuality='high';c.drawImage(window.nbArt.礼物盒,-99,-209,198,222);c.restore();
  // 绳子和牌子
  c.lineWidth=3;c.beginPath();c.moveTo(-6,-150);c.quadraticCurveTo(-60,-140,-78,-100);c.stroke();
  c.translate(-88,-70);c.rotate(-.10+wob);c.scale(Math.max(.03,flip),1);c.lineWidth=4;
  const w=name==='？'?112:206,x0=w>150?-26:0;R(x0-w/2,-38,w,78,12,'#fffaf0');
  c.beginPath();c.arc(x0+w/2-16,-22,5,0,7);c.fillStyle='#e6d3bd';c.fill();c.lineWidth=2.5;c.stroke();
  c.textBaseline='middle';if(name==='？')txt('给 ？',x0-4,4,34,'#5a2c33',600,'center');else{txt('给',x0-w/2+16,4,25,sub,550);txt(name,x0-w/2+50,4,name.length>3?33:38,red,700)}
  c.textBaseline='alphabetic';c.restore();
}
window.shot=(at,t,dt)=>{
  trial.draw(at,1,dt);c.fillStyle='#faf6f0';c.fillRect(0,0,1920,1080);
  const W=920,H=850,Y=74;
  for(const [id,x,name,note,col] of [['a',26,'GNM 三维头','照剧本做动作',ink],['b',974,'桑多涅','自动跟着演',red]]){
    txt(name,x+4,52,32,col,640);txt(note,x+W-4,51,23,sub,500,'right');
    c.save();c.beginPath();c.roundRect(x,Y,W,H,18);c.clip();c.drawImage(document.getElementById(id),0,0,960,960,x,Y-34,W,W);if(id==='b')gift(t);c.restore();
  }
  for(const [s,a,b,k] of S.字幕){const v=sm(a-.02,a+.12,t)*(1-sm(b-.12,b,t));if(v<=0)continue;c.globalAlpha=v;
    if(k==='台词')txt('「'+s+'」',960,1000,50,ink,600,'center');else txt(s,960,998,40,sub,500,'center');c.globalAlpha=1}
  // 八拍的进度
  const x0=26,w=1868,T=S.秒;for(const [n,a,b] of S.拍){const xa=x0+w*a/T+3,xb=x0+w*b/T-3,on=t>=a&&t<b;c.fillStyle='#e3d8ce';c.fillRect(xa,1034,xb-xa,4);c.fillStyle=red;c.fillRect(xa,1034,(xb-xa)*Math.min(1,Math.max(0,(t-a)/(b-a))),4);txt(n,xa,1064,20,on?red:'#a99b95',on?650:500)}
  return out;
};
window.jpg=(...v)=>shot(...v).toDataURL('image/jpeg',.96).split(',')[1];
}"""
def main(src=环境.RUN/环境.NAME,out=None,stills=None):
    c,S=编译.take(src);html=环境.page([c],环境.OUT/'剧情演示_交互.html' if stills is None else 环境.TMP/'页_样帧.html');n=int(round(S['秒']*60));out=out or 环境.OUT/f'剧情演示_{S["片名"]}_60帧.mp4'
    with 环境.viewer(html) as p:
        p.evaluate(PAINT,[S]);p.evaluate('trial.view(true)')
        if stills is not None:
            for t in stills:
                for q in range(30,0,-1):p.evaluate('v=>shot(...v)&&0',[max(0,t-q/60)*30,t,1/60])
                (环境.TMP/f'样_{t:05.2f}.jpg').write_bytes(base64.b64decode(p.evaluate('v=>jpg(...v)',[t*30,t,1/60])))
            return
        for _ in range(40):p.evaluate('trial.draw(0,1,1/60)')
        enc=sp.Popen(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','image2pipe','-vcodec','mjpeg','-framerate','60','-i','-','-an','-vf','scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p','-c:v','libx264','-threads','4','-preset','medium','-crf','13','-x264-params','keyint=960:min-keyint=960:scenecut=0','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709','-video_track_timescale','60000','-movflags','+faststart',str(out)],stdin=sp.PIPE)
        for i in range(n):
            enc.stdin.write(base64.b64decode(p.evaluate('v=>jpg(...v)',[min(len(c['frames'])-1,i/2),i/60,1/60])))
            if i%120==0:print(i,n,flush=True)
        enc.stdin.close();assert enc.wait()==0
    print(out)
if __name__=='__main__':main(stills=[float(x) for x in sys.argv[2:]] if sys.argv[1:2]==['样帧'] else None)
