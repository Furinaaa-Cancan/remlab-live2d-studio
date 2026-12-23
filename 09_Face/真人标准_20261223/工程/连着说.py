"""连续说话：和真实三维脸逐帧比。晚多少毫秒（把她的曲线往前挪到最吻合）、误差、比真人多抖多少。"""
import sys,json,glob,numpy as np;import 打分 as D,动作表,truth3d;t=truth3d.table();names,g=动作表.table();G={k:np.array([g[n][i] for n in D.NEW]) for i,k in enumerate(names)};Q=S=D.S.replace('/mf/','/sota/');pick=['张嘴','嘴宽','上唇','下唇','嘴角高 右','嘴角高 左','唇前后','下巴落','睁眼 右','眉头 右']
for tag in('旧','新'):
    R={}
    for f in sorted(glob.glob(Q+f'say_{tag}_[0-9]*.json')):
        p=f.split('_')[-1][:-5];o=json.load(open(f));K=o.pop('_');k=[k for k in o if k.split('_')[3] in t[p]]
        if len(k)<25:continue
        Y=[];
        for q in k:u=t[p][q.split('_')[3]];u={**u,'嘴宽':u['嘴角外 右']+u['嘴角外 左']};Y.append([u[n] for n in D.NEW])
        Y=np.array(Y);X=np.array([sum(a*G[c] for a,c in zip(o[q]['a'],K) if c in G) for q in k])
        for n in pick:R.setdefault(n,[]).append((Y[:,D.NEW.index(n)],X[:,D.NEW.index(n)]))
    s=f'{tag} {len(R[pick[0]])} 人'
    for n in pick:
        best=[];e=[];j=[]
        for y,x in R[n]:
            e.append(np.abs(x-y).mean());j.append(np.abs(np.diff(x,2)).mean()/max(np.abs(np.diff(y,2)).mean(),.02))
        for l in range(0,8):
            c=[np.corrcoef(y[:len(y)-l] if l else y,x[l:])[0,1] for y,x in R[n] if y.std()>.3 and x.std()>1e-3];best.append(np.mean(c) if c else 0)
        l=int(np.argmax(best));s+=f'\n  {n} 误差 {np.mean(e):.2f} 毫米　吻合 {best[0]:.2f}（晚 {l*33} 毫秒时最吻合 {best[l]:.2f}）　抖动是真人的 {np.mean(j):.2f} 倍'
    print(s)
