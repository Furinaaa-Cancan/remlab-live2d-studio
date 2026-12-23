import sys;from pathlib import Path
import 跑GLR as G,求动作 as S,cv2,numpy as np
R="../02_Source/tracking_tests/video/";O=[];u,l=S.IN('upper_lip'),S.IN('lower_lip');br=S.IN('left_brow_region')|S.IN('right_brow_region');orb=S.IN('left_orbital_region')|S.IN('right_orbital_region')
import json
for f,k,I in (('face_test','r1',(100,300)),('face_test2','r2',(100,300))):
    v=cv2.VideoCapture(R+f+'.mp4');z=np.load(G.H.parent/f'数据/{k}.npz')['pts'];vis=json.load(open(f'_tmp/vis_{dict(r1="t1",r2="t2")[k]}.json'));g=G.GLR()
    for i in range(max(I)+1):
        a=v.read()[1]
        if i not in I:continue
        c=z[i][:663];b0=np.array([*c.min(0),*c.max(0)]);w=max(b0[2]-b0[0],b0[3]-b0[1]);tiles=[]
        for grow in (0,-.1,.15,.3):
            b=b0+np.array([-1,-1,1,1])*grow*w/2;g.box=None
            # 固定裁切范围，只跑一次
            x,M=G.crop(cv2.cvtColor(a,cv2.COLOR_BGR2RGB),b);p=(g.run(image=x)['landmarks_pixel'][0]-M[:,2])/M[0,0]
            m=p[u|l].mean(0);s=300/(w*.42);A=np.float32([[s,0,150-s*m[0]],[0,s,150-s*m[1]]]);t=cv2.warpAffine(a,A,(300,300),flags=cv2.INTER_CUBIC)
            for q,(X,Y) in enumerate(p):
                if u[q] or l[q]:cv2.circle(t,(int((X*s+A[0,2])*8),int((Y*s+A[1,2])*8)),18,(255,200,40) if u[q] else (60,60,255),-1,cv2.LINE_AA,3)
            if vis[i] and grow==0:[cv2.circle(t,(int((X*s+A[0,2])*8),int((Y*s+A[1,2])*8)),14,(60,255,60),-1,cv2.LINE_AA,3) for X,Y in vis[i]['outer']]
            tiles.append(t)
        O.append(np.vstack(tiles[:2]+tiles[2:]) if 0 else np.hstack(tiles))
cv2.imwrite('_tmp/glr_mouth.jpg',np.vstack(O))
