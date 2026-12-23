"""两张对照图：同一拍换强度；只改一个部位。画面都是真渲出来的，旁边的数是量出来的。
python3 -B 工程/对照.py"""
import 环境,编译,json,base64,io
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from geometry import load_basis
from 验证 import run,insert,VARY,SCRIPT
LB=load_basis()[1];F=lambda px,b=False:ImageFont.truetype('/System/Library/Fonts/Hiragino Sans GB.ttc',px,index=2 if b else 0)
INK,RED,SUB,BG=(51,41,46),(162,58,69),(130,112,106),(250,246,240)
def shot(text,t,tag):
    """按剧本演到第 t 秒，截三维头和桑多涅，同时量几个数。"""
    d=环境.TMP/'片段'/'对照';c,S=run(text,'对照');at=int(round(t*30));html=环境.page([c],环境.TMP/'页_对照.html')
    with 环境.viewer(html) as p:
        p.evaluate('trial.view(true)')
        for q in range(60,-1,-1):p.evaluate('v=>trial.draw(v,1,1/60)&&0',max(0,at-q/2))
        im=[Image.open(io.BytesIO(base64.b64decode(p.evaluate("v=>{trial.draw(v[0],1,1/60);return document.getElementById(v[1]).toDataURL('image/png').split(',')[1]}",[at,i])))).convert('RGB') for i in 'ab']
    g=np.load(d/'expression.npz')['pca'][S['起']+at].astype(float);D=np.einsum('e,ejk->jk',g,LB);f=c['frames'][at]
    m=dict(眉=-D[17:27,1].mean(),嘴角=-(D[48,1]+D[54,1])/2,眉2=-(f['d']['browYL']+f['d']['browYR'])/2,嘴角2=f['lip']['sag']);print(tag,{k:round(float(v),2) for k,v in m.items()},flush=True);return im,m
def cell(W,x,y,s,im,title,line,hot=False):
    d=ImageDraw.Draw(W);d.text((x+4,y),title,font=F(30,True),fill=RED if hot else INK)
    for k,i in enumerate(im):
        i=i.crop((40,70,920,950)).resize((s,s),Image.LANCZOS);M=Image.new('L',(s*2,s*2),0);ImageDraw.Draw(M).rounded_rectangle((0,0,s*2-1,s*2-1),28,fill=255);W.paste(i,(x+k*(s+8),y+44),M.resize((s,s),Image.LANCZOS))
    for k,l in enumerate(line):d.text((x+4,y+52+s+k*28),l,font=F(21),fill=SUB)
def main():
    base=SCRIPT.read_text();s=300;w=2*s+8+36
    # 一：同一拍，三档强度
    def scale(pairs,k):
        t=base
        for a,b in pairs:assert t.count(a)==1,a;t=t.replace(a,b(k))
        return t
    rows=[('惊喜',4.35,[('情绪 惊喜 1 起0.24',lambda k:f'情绪 惊喜 {k} 起0.24')]),('委屈硬撑（最后撑不住）',9.95,[('情绪 委屈 1 只动眉、眼',lambda k:f'情绪 委屈 {k} 只动眉、眼'),('情绪 委屈 1.1 只动嘴',lambda k:f'情绪 委屈 {k} 只动嘴')])]
    W=Image.new('RGB',(60+3*w-36,150+2*(s+150)),BG);d=ImageDraw.Draw(W);d.text((30,26),'同一拍，只改剧本里的强度',font=F(44,True),fill=INK);d.text((30,86),'左边是 GNM 三维头，右边是桑多涅自动跟着演。其余一个字没动。',font=F(24),fill=SUB)
    for r,(name,t,pairs) in enumerate(rows):
        for j,k in enumerate((.4,.7,1.)):
            im,m=shot(scale(pairs,k),t,f'{name} {k}');cell(W,30+j*w,140+r*(s+150),s,im,f'{name} {k}',[f'三维头：眉 {m["眉"]:+.1f} 毫米，嘴角 {m["嘴角"]:+.1f} 毫米',f'桑多涅：眉 {m["眉2"]:+.1f} 像素，嘴角 {m["嘴角2"]:+.1f}'])
    W.save(环境.OUT/'对照_同一拍三档强度.png')
    # 二：只改一个部位
    W=Image.new('RGB',(60+4*w-36,150+2*(s+130)),BG);d=ImageDraw.Draw(W);d.text((30,26),'在「委屈硬撑」末尾加一行，只改一个部位',font=F(44,True),fill=INK);d.text((30,86),'灰字就是加进剧本的那一行。嘴、眼神、头互不牵连；眉和眼皮像真人一样，会互相带动一点。',font=F(24),fill=SUB)
    for j,(label,line) in enumerate([('原样',None)]+VARY):
        im,m=shot(insert(base,line) if line else base,9.95,label);cell(W,30+j%4*w,140+j//4*(s+130),s,im,label,[f'+2.05 {line}' if line else '（没有加）'],bool(line))
    W.save(环境.OUT/'对照_只改一个部位.png')
if __name__=='__main__':main()
