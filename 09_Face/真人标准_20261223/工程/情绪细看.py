"""漫画符号该出的出了几成、不该出的误出几成。标准答案用量出来的三维脸，不靠表情名字猜。先跑 情绪整条.js，再 python3 -B 情绪细看.py 标记…"""
import json,glob,sys,numpy as np
H=__import__('pathlib').Path(__file__).resolve().parent;sys.path[:0]=[str(H/'真人数据'),str(H)];import truth3d;t=truth3d.table()
def load(tag):
    L=[]
    for f in glob.glob(f'_tmp/miss/o_{tag}_*.json'):
        r=json.load(open(f));r.pop('_');p=f.split('_')[-1][:-5]
        for k,v in r.items():
            e,fr=k.split('_')[1],k.split('_')[3]
            if fr in t[p]:
                u=t[p][fr];m=lambda n:(u[n+' 右']+u[n+' 左'])/2;L.append((e,v['fx'],dict(brow=m('眉头'),low=m('下睑'),open=m('睁眼'),up=m('嘴角高'))))
    return L
S=lambda *a:lambda e,u:e in a
R=[('真在笑（四种笑，嘴角真的上去 3 毫米以上）→ 出开心',lambda e,u:e in('E008','E009','E010','E012','E018') and u['up']>3,'beam'),
('真的使劲挤眼（下眼皮上来 1 毫米以上）→ 出 > <',lambda e,u:e=='E027' and u['low']>1,'gtL'),
('抿嘴压眉，眉真的压了 2 毫米以上 → 怒筋或 > <',lambda e,u:e=='E021' and u['brow']<-2,'vein|gtL'),
('张大嘴、抬眉 → 吓青',S('E006'),'blue'),
None,('放松张嘴、闭眼、眨眼 → 误出眼泪',S('E003','E004','E074'),'tear'),('伸脖子抬眉 → 误出眼泪',S('E007'),'tear'),('只提眉心 → 误出眼泪',S('E022'),'tear'),('只压眉 → 误出怒筋',S('E020'),'vein'),('睁大眼 → 误出吓青',S('E005'),'blue'),('说话的 369 张 → 误出怒筋、眼泪、吓青',S('SENa','SENT'),'vein|tear|blue'),
('平常脸 → 误出任何符号',S('E001'),'vein|tear|blue|gtL|beam')]
D={g:load(g) for g in sys.argv[1:]};print(' '*44,*sys.argv[1:])
for q in R:
    if not q:print();continue
    n,c,fx=q;o=[]
    for g in D:
        v=[max(f[x] for x in fx.split('|'))>.3 for e,f,u in D[g] if c(e,u)];o.append(f'{sum(v)}/{len(v)} {100*np.mean(v):.0f}%')
    print(n,'｜','｜'.join(o))
