from 定门槛2 import *
syn,S,G,R=prep();tr=[k for k in syn if k!='emo'];w=fit([S[j] for j in tr],.3);X,lift,ang,ok=R['r2'];d=X@w;y=Q.shown(d,lift,G['r2'],.6,.2)
V_=json.load(open(T/'vis_t2.json'));J=json.load(open(SRC('r2')));n=min(len(d),len(V_));t=np.full(n,np.nan)
for i in range(n):
    if V_[i] and J[i]:
        m=np.array(J[i]['pts']).reshape(-1,3)[:,:2]*[J[i]['w'],J[i]['h']];e=m[263]-m[33];l=np.linalg.norm(e);e/=l;f=np.array([-e[1],e[0]]);q=np.array(V_[i]['outer']);x=q@e;t[i]=(q[x.argmax()]-q[x.argmin()])@f/l*89.4
t-=np.nanmedian(t[20:40]);on=np.flatnonzero((abs(y[:n])>.3)&ok[:n]);seg=np.split(on,np.flatnonzero(np.diff(on)>1)+1)
for s in seg:
    if len(s)>1:print(s[0],s[-1],'估计 %.1f'%np.median(d[s]),'苹果 %.1f'%np.nanmedian(t[s]),'笑开 %.1f'%np.median(lift[s]),'转头 %.0f 俯仰 %.0f 歪头 %.0f'%tuple(np.median(ang[s],0)-[0,np.median(ang[20:40,1]),np.median(ang[20:40,2])]),'转头速度 %.0f 度/秒'%(np.median(np.linalg.norm(np.gradient(ang,axis=0)[s],axis=1))*30),'丢脸前后' if (~ok[max(0,s[0]-8):s[-1]+8]).any() else '')
