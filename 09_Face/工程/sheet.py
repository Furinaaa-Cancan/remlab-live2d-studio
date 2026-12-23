"""各种情绪的静帧总览：大图是桑多涅，右下角小图是输入的三维头。"""
import base64,io
from PIL import Image,ImageDraw,ImageFont
from shared import BASE
from view import viewer
C=[]
with viewer(gpu=True) as p:
    p.evaluate('()=>{trial.loadClip(4);trial.view(true)}')
    for name,i in p.evaluate('trial.markers'):
        if name=='左右鼓':i=max(range(i-24,i+20,2),key=lambda k:p.evaluate("k=>{trial.draw(k,1);return parseFloat((document.getElementById('reading').textContent.match(/鼓气 (\\d+)/)||[0,0])[1])}",k))
        i={'暴怒':84,'大哭':150}.get(name,i)
        raw=p.evaluate("i=>{for(let k=8;k>=0;k--)trial.draw(Math.max(0,i-k*.5),1,1/60);const k=document.createElement('canvas');k.width=k.height=960;const x=k.getContext('2d');x.drawImage(document.getElementById('b'),0,0);x.fillStyle='#faf6f0';x.fillRect(690,680,270,280);x.drawImage(document.getElementById('a'),130,60,700,726,700,690,260,270);return k.toDataURL('image/png').split(',')[1]}",i)
        C.append((name,Image.open(io.BytesIO(base64.b64decode(raw))).convert('RGB').resize((600,600),Image.LANCZOS)))
n=5;P=Image.new('RGB',(614*n+14,652*3+14),'#faf6f0');d=ImageDraw.Draw(P);f=ImageFont.truetype('/System/Library/Fonts/Hiragino Sans GB.ttc',28)
for k,(name,im) in enumerate(C):
    x,y=14+k%n*614,14+k//n*652;P.paste(im,(x,y));d.text((x+4,y+606),name,fill='#8f3440',font=f)
P.save(BASE/'桑多涅_v03_各种情绪.jpg',quality=92)
# 鼓气、嘟嘟嘴两张。嘟嘟嘴：左取「表情变化」的嘟嘴，右取「鼓气（合成动作）」
import subprocess as sp
sp.run(['ffmpeg','-v','error','-y','-ss','1.0','-i',str(BASE/'桑多涅_v03_三维鼓气与Live2D嘴形_60帧.mp4'),'-frames:v','1','-q:v','2',str(BASE/'桑多涅_v03_鼓气.jpg')],check=True)
with viewer(gpu=True) as p:
    P=Image.new('RGB',(1340,660),'#fff')
    for k,(clip,i) in enumerate(((0,171),(3,50))):
        p.evaluate('c=>{trial.loadClip(c);trial.view(true)}',clip)
        for j in range(i-24,i+1):p.evaluate('i=>trial.draw(i,1,1/30)',j)
        b=p.evaluate("()=>{const k=document.createElement('canvas');k.width=k.height=660;const x=k.getContext('2d');x.fillStyle='#faf6f0';x.fillRect(0,0,660,660);x.drawImage(document.getElementById('b'),150,250,660,660,0,0,660,660);return k.toDataURL('image/png').split(',')[1]}")
        P.paste(Image.open(io.BytesIO(base64.b64decode(b))).convert('RGB'),(680*k,0))
P.save(BASE/'桑多涅_v03_嘟嘟嘴.jpg',quality=94)
