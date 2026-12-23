"""真人照片串成一段，正式算法整条走，考的都是没参加学习的那个人。数每种表情认成了什么。python3 -B 真人_数.py [旧] [灵敏度] [不看整脸] [教鼓|教舌]"""
import sys,subprocess,json,concurrent.futures as cf;from 真人_学 import *
old='旧' in sys.argv;sense=next((a for a in sys.argv[1:] if a[0] in '01'),'.4');use='0' if '不看整脸' in sys.argv else '1';teach='鼓' if '教鼓' in sys.argv else '舌' if '教舌' in sys.argv else '';W=Path(__file__).parent
def go(q):
    n=(V/'GLR对比_20261222/改前备份/puff_net_真人前.json') if old else S+f'net_puff_{q}.json'
    r=subprocess.run(['node',str(W/'真人_整条.js'),q,str(n),S+f'net_face_{q}.json',sense,use,'1' if old else '0',teach],capture_output=True,text=True)
    if r.returncode:print(q,r.stderr[-600:])
    if teach:print(r.stderr.strip()[:300])
    return json.loads(r.stdout or '[]')
D={d['k']:d for d in load()};H={}
with cf.ThreadPoolExecutor(4) as p:R=[o for r in p.map(go,sorted({d['q'] for d in D.values()})) for o in r]
if not teach:json.dump(R,open(S+('run_old.json' if old else 'run_new.json'),'w'),ensure_ascii=False)
for o in R:
    d=D.get(o['k'])
    if d:H.setdefault(d['x'],[]).append((d,o))
print('旧版' if old else '新版','灵敏度',sense,'整脸',use);print('表情　　　张数｜腮帮鼓起（停住时>0.5）左右对｜舌头伸出（停住时>0.3）｜中途冒过：腮 舌（≥4 帧）')
for x in sorted(H,key=lambda x:(x not in SAY,x)):
    v=H[x];pf=sum(max(o['L'],o['R'])>.5 for d,o in v);lr=sum(((o['R']>.4)==(d['y'][0]>0))and((o['L']>.4)==(d['y'][1]>0)) for d,o in v);tg=sum(o['tg']>.3 for d,o in v)
    print((NAME.get(x,x)+'　'*5)[:5],str(len(v)).rjust(4),'｜',str(pf).rjust(3),(str(lr) if x in('E057','E058','E059') else '-').rjust(3),'｜',str(tg).rjust(3),'｜',str(sum(o['frP']>=4 for d,o in v)).rjust(3),str(sum(o['frT']>=4 for d,o in v)).rjust(3))
