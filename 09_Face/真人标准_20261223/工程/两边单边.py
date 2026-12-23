"""鼓腮：两边一起鼓的认成两边没有，只鼓一边的认对那一边没有。哪边鼓以量出来的真实三维脸为准（有人听错口令鼓了另一边）。python3 -B 两边单边.py 标记…"""
import sys,json,glob,numpy as np;from 打分 import S;import truth3d
Q=S.replace('/mf/','/sota/');t=truth3d.table()
for tag in sys.argv[1:]:
    A=[];w=0;n=0
    for f in glob.glob(Q+f'out_{tag}_[0-9]*.json'):
        r=json.load(open(f));K=r.pop('_');i,j=K.index('腮鼓R'),K.index('腮鼓L');p=f.split('_')[-1][:-5]
        for k,v in r.items():
            _,e,c,fr=k.split('_');h=(v['a'][i]>.35,v['a'][j]>.35)
            if e not in('E057','E058','E059','E060','E061'):n+=1;w+=any(h);continue
            if fr not in t[p]:continue
            y=(t[p][fr]['腮鼓 右'],t[p][fr]['腮鼓 左'])
            if e in('E057','E061') and min(y)>1:A.append((0,all(h),any(h),False))
            elif e in('E058','E059') and max(y)>2 and min(y)<.45*max(y):s=int(y[1]>y[0]);A.append((1,h[s] and not h[1-s],any(h),all(h)))
    A=np.array(A,float);a,b=A[A[:,0]==0],A[A[:,0]==1];print(tag.ljust(5),f'两边一起鼓 {len(a)} 张：认成两边 {a[:,1].mean():.0%}（只认出一边以上 {a[:,2].mean():.0%}）　只鼓一边 {len(b)} 张：认对 {b[:,1].mean():.0%}，看成两边 {b[:,3].mean():.0%}　别的表情误当 {w}/{n}')
