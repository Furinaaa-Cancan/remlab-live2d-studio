"""整条链路的几件具体小事：鼓腮、单边嘴、闭眼、误冒符号。python3 -B 小项.py 旧情 新情 …"""
import sys,json,glob,numpy as np;import 打分 as D,truth3d;t=truth3d.table();Q=D.S.replace('/mf/','/sota/');PUFF=('E057','E058','E059','E060','E061')
for tag in sys.argv[1:]:
    hit=n=fa=m=0;sy=np.zeros(3,int);talk=0;C=[];T=[];E={}
    for f in sorted(glob.glob(Q+f'out_{tag}_[0-9]*.json')):
        p=f.split('_')[-1][:-5];r=json.load(open(f));K=r.pop('_');i,j=K.index('腮鼓R'),K.index('腮鼓L');lo=-np.percentile([t[p][a]['睁眼 右'] for a in t[p]],1);er=[]
        for k,v in r.items():
            e,fr=k.split('_')[1],k.split('_')[3]
            if e in('SENa','SENT'):talk+=1;sy+=np.array(v['fx'])>.5
            if fr not in t[p]:continue
            h=max(v['a'][i],v['a'][j])>.35;u=t[p][fr]
            if e in PUFF:
                if max(u['腮鼓 右'],u['腮鼓 左'])>2.5:n+=1;hit+=h
            else:m+=1;fa+=h
            a=dict(zip(K,v['a']));C.append(np.clip(a['闭眼R'],0,1));T.append(np.clip(-u['睁眼 右']/lo,0,1))
    C,T=np.array(C),np.array(T);h=(T>=.35)&(T<.8);s=T>=.9
    print(f'{tag}　真鼓腮认出 {hit}/{n} {hit/n:.0%}　别的表情误当鼓腮 {fa}/{m}　说话时误冒 怒筋/眼泪/吓青 {sy.tolist()}（{talk} 张）　半闭的眼睛差 {np.abs(C-T)[h].mean():.2f}　全闭时闭到八成以上 {(C[s]>.8).mean():.0%}')
