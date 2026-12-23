"""测试脸同一时刻：上排表演，中排合并的那版，下排现在。python3 -B 漏掉的表情图.py 旧帧目录 新帧目录 出图.jpg"""
import sys;from PIL import Image,ImageDraw,ImageFont
A,B,O=sys.argv[1:];F=[(60,'皱眉'),(110,'怒吼'),(168,'大哭'),(210,'震惊'),(313,'单眼吐舌'),(570,'大笑'),(612,'挤眼')];w=300;L=110;T=54
f=lambda s:ImageFont.truetype('/System/Library/Fonts/Hiragino Sans GB.ttc',s);S=Image.new('RGB',(L+w*len(F),T+3*w),'white');d=ImageDraw.Draw(S)
for r,n in enumerate(('表演','改之前','现在')):d.text((L/2,T+w*r+w/2),n,fill='#222',font=f(24),anchor='mm')
for c,(i,n) in enumerate(F):
    d.text((L+w*c+w/2,T/2),n,fill='#222',font=f(26),anchor='mm');a,b=[Image.open(f'{p}/f{i:03d}.png').convert('RGB') for p in(A,B)];h=a.height
    for r,(im,x) in enumerate(((a,0),(a,2*h),(b,2*h))):S.paste(im.crop((x,0,x+h,h)).resize((w,w),Image.LANCZOS),(L+w*c,T+w*r))
S.save(O,quality=92)
