"""整条链路里舌头认出几张、往哪边。没伸出来的那些照片不算进「该认出」，算进「不该认出」。python3 -B 舌头细看.py 标记…"""
import sys,json,glob,collections,numpy as np;from 打分 import S
Q=S.replace('/mf/','/sota/');J=json.load(open('舌头没伸.json'));no,un=set(J['没伸']),set(J['看不清']);OUT=['E047','E048','E049','E050','E051','E052','E053','E054','E055']
for t in sys.argv[1:]:
    H=collections.defaultdict(list);bad=collections.Counter();n=0;sd=[];mid=[]
    for f in glob.glob(Q+f'out_{t}_[0-9]*.json'):
        for k,v in json.load(open(f)).items():
            if k=='_' or k in un or not v.get('tn'):continue
            e=k.split('_')[1];on=v['tg']>.3
            if e in OUT and k not in no:
                H[e].append(on)
                if e in('E054','E055') and on:sd.append(v['tx']*(1 if e=='E055' else -1))
                elif on and e in('E048','E049','E051','E052'):mid.append(v['tx'])
            else:n+=1;bad[e if k not in no else '没伸']+=on
    print(t,'她伸了舌头：','  '.join(f'{e[1:]}:{np.mean(H[e]):.0%}' for e in OUT),'平均',f'{np.mean([np.mean(H[e]) for e in OUT]):.0%}','｜不该伸时伸了',f'{sum(bad.values())}/{n}',{a:b for a,b in bad.most_common(9) if b},'｜偏向对',f'{np.mean(np.array(sd)>.1):.0%}','偏多少 中位',np.median(sd).round(2),'正中时',np.percentile(np.abs(mid),[50,80]).round(2))
