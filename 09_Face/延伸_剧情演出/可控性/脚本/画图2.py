"""脸图：同一拍放在不同片段里、六种情绪做三成和六成。不 import 工程模块。"""
import os;os.environ.setdefault('MPLCONFIGDIR','_tmp/agents/可控性/mpl')
import json
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
HERE=Path(__file__).resolve().parent;OUT=HERE.parent;TMP=Path('_tmp/agents/可控性');F=TMP/'faces';N=json.loads((F/'数.json').read_text())
FP='/System/Library/Fonts/Hiragino Sans GB.ttc';font=lambda s,b=False:ImageFont.truetype(FP,s,index=2 if b else 0);INK,SUB,LINE='#1f2933','#5b6673','#e3e7ec'
def face(k,w):
    im=Image.open(F/f'{k}.png').convert('RGBA');bg=Image.new('RGBA',im.size,'#f3f5f8');bg.alpha_composite(im);W,H=im.size;bg=bg.crop(BOX);return bg.resize((w,round(w*bg.height/bg.width)),Image.LANCZOS).convert('RGB')
BOX=(150,250,810,850)
def sheet(title,sub,cols,rows,cell,out,note,w=430,left=210):
    """rows: [(行名, 行说明, [图名…], [字…])]"""
    h=round(w*(BOX[3]-BOX[1])/(BOX[2]-BOX[0]));G=18;top=230;R=h+70;im=Image.new('RGB',(left+len(cols)*(w+G)+40,top+len(rows)*R+110),'white');d=ImageDraw.Draw(im)
    d.text((44,40),title,font=font(46,True),fill=INK);d.text((44,108),sub,font=font(23),fill=SUB)
    for j,c in enumerate(cols):d.text((left+j*(w+G)+w/2,top-34),c,font=font(25,True),fill=INK,anchor='mm')
    for i,(nm,say,ks,ts) in enumerate(rows):
        y=top+i*R;d.text((44,y+h/2-24),nm,font=font(30,True),fill=INK,anchor='lm')
        for q,l in enumerate(say.split('\n')):d.text((44,y+h/2+16+q*28),l,font=font(20),fill=SUB,anchor='lm')
        for j,(k,t) in enumerate(zip(ks,ts)):
            x=left+j*(w+G);im.paste(face(k,w),(x,y));d.text((x+w/2,y+h+26),t,font=font(22),fill=INK,anchor='mm')
    d.text((44,im.height-54),note,font=font(20),fill=SUB,anchor='lm');im.save(OUT/out);print(OUT/out,im.size)
def pit():
    cx=['单独','强片段','一直生气','定标'];cols=['只有这一拍','片段里另有暴怒、震惊','前面一直在生气','前面一直在生气，垫了定标段'];rows=[]
    for nm,wr,c,u in (('压眉','写 0.5','眉内L','眉头下压'),('张嘴','写 0.3','开口','嘴张开')):rows.append((nm,wr,[f'坑_{nm}_{x}' for x in cx],[f"{u} {N[f'坑_{nm}_{x}'][c]:+.1f} 像素" for x in cx]))
    sheet('同一拍，放在不同片段里，大小不一样','强度写的完全一样。expressive.py 按整段的分位数放大、按整段的中位数归零，所以结果跟着片段走；垫一段定标就固定了。',cols,rows,None,'可控性_增益坑.png','像素按原画 960×1200 量。一直生气那一列：眉毛被当成平常位置，压眉反而读成了抬眉。')
def mood():
    A=json.loads((TMP/'情绪分析.json').read_text());rows=[]
    for n in ('生气','委屈','得意','惊喜','害羞','大笑'):
        ks=[f'情绪_{n}_直接乘_0.3',f'情绪_{n}_直接乘_0.6',f'情绪_{n}_直接乘_1',f'情绪_{n}_按几成_0.6',f'情绪_{n}_按几成_0.3'];a,b=A['原始'][n],A['按几成'][n]
        rows.append((n,f"偏离 {a['平均误差']*100:.0f}%\n→ {b['平均误差']*100:.0f}%",ks,[f"{a['总幅度'][0]*100:.0f}%",f"{a['总幅度'][1]*100:.0f}%",'100%',f"{b['总幅度'][1]*100:.0f}%",f"{b['总幅度'][0]*100:.0f}%"]))
    sheet('整套情绪做三成、六成','左边两列是把每个数直接乘 0.3／0.6，右边两列是用 按几成(配比, 强度)。图下的百分比是全脸实际动了几成。',['直接乘 0.3','直接乘 0.6','做足','按几成 0.6','按几成 0.3'],rows,None,'可控性_情绪三档.png','偏离：0–1 每 0.05 一档，各部位实际几成和想要几成之差，按幅度加权平均。',w=330)
if __name__=='__main__':
    import sys
    for k in sys.argv[1:] or ['pit','mood']:globals()[k]()
