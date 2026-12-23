"""用真人（Multiface，CC BY-NC 4.0）学鼓腮、抿嘴、吐舌。一个人当考生、其余的人当老师，轮一遍，最后全体学一次写进网页。
python3 -B 真人_学.py [写]    照片先过 marks.py（认点）、emb.py（整脸特征）、geo.py（点位特征），都在移动硬盘 _Claude临时/sandrone_gnm_film/mf"""
import sys,json,glob,base64,numpy as np
from pathlib import Path
S='_tmp/mf/';V=Path(__file__).resolve().parents[2]
# 每种照片该读出：本人右腮、左腮、抿嘴、吐舌
SAY={'E057':(1,1,0,0),'E058':(1,0,0,0),'E059':(0,1,0,0),'E021':(0,0,1,0),'E023':(0,0,1,0),'E048':(0,0,0,1),'E049':(0,0,0,1),'E051':(0,0,0,1)}
# 这两个人拍的时候鼓反了边：鼓一边会把嘴推向另一边，他们的嘴移动方向和别人相反，照片上也看得出来
FLIP={('2183941','E058'),('2183941','E059'),('8870559','E058')}
SKIP={'E061','E060'}                                  # 嘴唇里鼓气、张着嘴往外吹：两可的，只看不学
NAME={'E001':'平静','E057':'鼓两边','E060':'往外吹','E058':'鼓右','E059':'鼓左','E021':'抿嘴皱眉','E023':'藏起嘴唇','E048':'吐舌闭唇','E049':'张嘴吐舌','E051':'吐舌放平','E008':'闭嘴笑','E009':'张嘴笑','SEN_':'说话','E026':'哦','E036':'翘下唇','E035':'嘟嘴','E024':'亲亲','E019':'撇嘴','E011':'张大嘴','E030':'张嘴卷舌','E037':'咬下唇','E012':'大笑','E061':'唇鼓气','E056':'吸腮'}
def load():
    D=[]                                             # 每张：人 表情 镜头 该读 点位两侧 整脸若干份 嘴形
    for f in sorted(glob.glob(S+'geo_*.npz')):
        if '/._' in f:continue
        q=f.split('geo_')[1][:-4];g=np.load(f);e=np.load(S+f'emb_{q}.npz');ix={str(k):i for i,k in enumerate(e['k'])};K=[str(k).split('_') for k in g['k']];T={}
        for _,x,c,n in K:T.setdefault(x,[]).append(int(n))
        N=e['e'].shape[1]//2;base={c:[e['e'][ix['_'.join(k)]] for k in K if k[1]=='E001' and k[2]==c] for c in('400016','400023')}
        for i,k in enumerate(K):
            _,x,c,n=k;t=(int(n)-min(T[x]))/max(1,max(T[x])-min(T[x]))
            if not base[c]:continue
            y=SAY.get(x,(0,)*4);y=(y[1],y[0])+tuple(y[2:]) if (q,x) in FLIP else y;tag=x
            if x!='E001':
                if t>.88:y,tag=(0,)*4,'松开'
                elif t>.36 and x in SAY:continue
            b=np.array(base[c]);E=e['e'][ix['_'.join(k)]];D.append(dict(q=q,x=tag,c=c,y=np.array(y,float),g=g['x'][i].astype(float),e=np.r_[E[:N]-b[:,0].mean(0),E[N:]-b[:,N].mean(0)],n=N,m=g['m'][i],k='_'.join(k)))
    return D
def ridge(X,Y,w,lam):
    """样本少、特征多：在样本这一边解。lam 相对平均能量"""
    w=w/w.sum();r=np.sqrt(w)[:,None];A=X*r;K=A@A.T;return A.T@np.linalg.solve(K+lam*np.trace(K)/len(K)*len(K)/max(1,np.linalg.matrix_rank(K[:1])*1)*np.eye(len(K))/len(K)*1.,Y*r)
def weigh(D,on):
    """同一个人的同一种表情合起来算一份；该亮的和不该亮的各占一半"""
    k=[d['q']+d['x'] for d in D];u,i,n=np.unique(k,return_inverse=True,return_counts=True);w=1/n[i];on=np.asarray(on);w[on]*=.5/w[on].sum();w[~on]*=.5/w[~on].sum();return w
SYN=np.load(S+'syn.npz');SK=[k[:-2] for k in SYN.files if k.endswith('_A')]
def geo_fit(D,lam=.05,beta=.3):
    D=[d for d in D if d['x'] not in SKIP];X=np.concatenate([d['g'] for d in D]);y=np.concatenate([d['y'][:2] for d in D]);w=np.repeat(weigh(D,[d['y'][:2].any() for d in D]),2);w=w/w.sum();A=(X*w[:,None]).T@X;b=(X*w[:,None]).T@y
    for k in SK:A=A+beta/len(SK)*SYN[k+'_A'];b=b+beta/len(SK)*SYN[k+'_b']
    s=np.sqrt(np.diag(A))+.15;return np.linalg.solve(A/s/s[:,None]+lam*np.eye(len(s)),b/s)/s
def emb_fit(D,lam=.002):
    D=[d for d in D if d['x'] not in SKIP];X=[];Y=[];w=[]
    X=np.concatenate([d['e'] for d in D]);n=D[0]['n'];Y=np.concatenate([np.r_[np.repeat(d['y'][None],n,0),np.repeat(d['y'][None][:,[1,0,2,3]],n,0)] for d in D]);O=[]
    for h in(0,1,2,3):
        on=[d['y'][h]>0 or (h<2 and d['y'][1-h]>0) for d in D];w=np.repeat(weigh(D,on),2*n);w=w/w.sum();r=np.sqrt(w)[:,None];A=X*r;K=A@A.T;O.append(A.T@np.linalg.solve(K+lam*np.trace(K)*np.eye(len(K)),Y[:,h]*r[:,0]))
    return np.stack(O,1)
def table(D,P,heads):
    for x in sorted({d['x'] for d in D},key=lambda x:(x not in SAY,x)):
        i=[j for j,d in enumerate(D) if d['x']==x];print('  ',(NAME.get(x,x)+'　'*5)[:5],str(len(i)).rjust(3),' ｜ '.join(f"{h} {np.percentile(P[i,j],10):5.2f} {np.median(P[i,j]):5.2f} {np.percentile(P[i,j],90):5.2f}" for j,h in enumerate(heads)))
def lopo(D,lam,beta,lam2):
    G=np.zeros((len(D),2));E=np.zeros((len(D),4))
    for q in sorted({d['q'] for d in D}):
        tr=[d for d in D if d['q']!=q];wg=geo_fit(tr,lam,beta);we=emb_fit(tr,lam2)
        for i,d in enumerate(D):
            if d['q']==q:G[i]=d['g']@wg;E[i]=d['e'][0]@we
    return G,E
def pack(W,bits=32000):
    q=np.abs(W).max(0)/bits;return dict(s=[float('%.8g'%v) for v in q],b=base64.b64encode(np.round(W/q).T.astype('<i2').tobytes()).decode())
def write(D,pf,ff,a):
    old=json.loads((V/'GLR对比_20261222/改前备份/puff_net_真人前.json').read_text());w=geo_fit(D,*a[:2])[:,None];o=pack(w);old.update(id='puff-real-1222',w=dict(s=o['s'][0],b=o['b']));Path(pf).write_text(json.dumps(old,separators=(',',':')))
    Path(ff).write_text(json.dumps(dict(id='face-1222',dim=1280,w=pack(emb_fit(D,a[2]))),separators=(',',':')))
if __name__=='__main__':
    if '写' in sys.argv or '轮' in sys.argv:
        D=load();a=(.02,.3,.002)
        if '写' in sys.argv:write(D,V/'工程/puff_net.json',V/'工程/face_net.json',a);print('写好',len(D),'张',(V/'工程/face_net.json').stat().st_size//1024,'KB')
        else:
            for q in sorted({d['q'] for d in D}):write([d for d in D if d['q']!=q],S+f'net_puff_{q}.json',S+f'net_face_{q}.json',a)
            # 整脸特征也存成 JSON 给整条检查用
            for q in sorted({d['q'] for d in D}):z=np.load(S+f'emb_{q}.npz');Path(S+f'emb_{q}.json').write_text(json.dumps({str(k):[round(float(v),4) for v in e[0]] for k,e in zip(z['k'],z['e'])}))
        sys.exit()
    D=load();print(len(D),'张',len({d['q'] for d in D}),'人')
    a=[float(v) for v in sys.argv[1:4]] or [.02,.3,.002];G,E=lopo(D,*a);np.savez(S+'lopo.npz',G=G,E=E);table(D,np.c_[G,E],('点右','点左','脸右','脸左','抿','吐'))
