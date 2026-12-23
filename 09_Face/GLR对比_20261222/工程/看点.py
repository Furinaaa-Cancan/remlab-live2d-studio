import sys;from pathlib import Path
import 跑GLR as G,cv2,numpy as np
R="../02_Source/tracking_tests/video/";O=[]
for f,k,I in (('face_test','r1',(100,300)),('face_test2','r2',(100,400))):
    z=np.load(G.H.parent/f'数据/{k}.npz')['pts'];v=cv2.VideoCapture(R+f+'.mp4');g=G.GLR()
    for i in range(max(I)+1):
        a=v.read()[1]
        if i not in I:continue
        g.box=None;c=z[i][:663];p,_=g(a,[*c.min(0),*c.max(0)]);d=np.linalg.norm(p-z[i],axis=1)
        x0,y0,x1,y1=*c.min(0),*c.max(0);s=620/max(x1-x0,y1-y0);M=np.float32([[s,0,-s*x0+10],[0,s,-s*y0+10]]);b=cv2.warpAffine(a,M,(640,640));[cv2.circle(b,(int((x*s-s*x0+10)*8),int((y*s-s*y0+10)*8)),16,(80,230,60),-1,cv2.LINE_AA,3) for x,y in z[i]];O.append(b);print(k,i,'多修正三次框，点挪了',d.mean().round(2),'像素 最多',d.max().round(1))
cv2.imwrite('_tmp/glr_real.jpg',np.hstack(O))
