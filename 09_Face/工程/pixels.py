"""识别模型不给的读数，直接从画面里量：伸舌、翻白眼。每帧只看嘴和眼睛那一小块，不保存图像。

伸舌  识别模型会把伸出来的舌头当成下嘴唇。这里沿嘴的中线往下走，找一整条连着的、又红又亮的颜色：
      从嘴里一直连到嘴唇外面才是舌头；平时张嘴，中间会被下牙或口腔的暗处断开。
翻白眼 眼睛睁着，眼眶里却几乎看不到虹膜。"""
import cv2,numpy as np
EYES=dict(R=[33,7,163,144,145,153,154,155,133,173,157,158,159,160,161,246],L=[263,249,390,373,374,380,381,382,362,398,384,385,386,387,388,466])
KEYS=('run','top','side','irisL','irisR','openL','openR')
def measure(img,pts):
    """img 是 BGR，pts 是 478 个关键点的像素坐标。长度都除以嘴宽，面积除以眼宽的平方。"""
    q=np.asarray(pts,float)[:,:2];lab=cv2.cvtColor(img,cv2.COLOR_BGR2LAB).astype(float);H,W=lab.shape[:2]
    def at(p):p=np.round(p).astype(int);return lab[np.clip(p[...,1],0,H-1),np.clip(p[...,0],0,W-1)]
    skin=np.median(at(q[[50,280,205,425,117,346]]),0);out=dict.fromkeys(KEYS,0.)
    mw=np.linalg.norm(q[61]-q[291]);down=q[152]-q[13];down/=np.linalg.norm(down);ac=np.array([down[1],-down[0]]);ac=ac if ac@(q[291]-q[61])>0 else -ac
    v=np.arange(0,.95,.012);u=np.linspace(-.26,.26,27)
    P=q[13]+v[:,None,None]*mw*down+u[None,:,None]*mw*ac;C=at(P)
    red=(C[...,1]>skin[1]+11)&(C[...,0]>.52*skin[0])&(C[...,2]>skin[2]-14)
    lip=float((q[14]-q[13])@down/mw)                          # 内唇开口
    row=red[:,3:-3].mean(1)>.42;k=int(np.argmin(abs(v-lip)))
    if lip>.10 and row[k]:
        a=k
        while a>0 and row[a-1]:a-=1
        b=k
        while b+1<len(v) and row[b+1]:b+=1
        out['run']=float(v[b]-v[a]);out['top']=float((lip-v[a])/lip)
        m=red[(a+b)//2:b+1];out['side']=float((m*u).sum()/max(1,m.sum()))
    for s,ids in EYES.items():
        c=q[ids];w=np.linalg.norm(c[0]-c[8]);x0,y0=np.maximum(np.floor(c.min(0)).astype(int)-2,0);x1,y1=np.ceil(c.max(0)).astype(int)+3
        L=lab[y0:y1,x0:x1,0]
        if L.size<20:continue
        m=np.zeros(L.shape,np.uint8);cv2.fillPoly(m,[np.round(c-[x0,y0]).astype(np.int32)],1);m=cv2.erode(m,np.ones((3,3),np.uint8))>0;out['open'+s]=float(m.sum()/w**2)
        if m.sum()>=12:out['iris'+s]=float((np.clip((np.percentile(L[m],92)-L-18)/50,0,1)*m).sum()/w**2)
    return [round(out[k],4) for k in KEYS]

def refine(out):
    """把量到的伸舌、闭眼、翻白眼折成 GNM 自己的系数和眼球角度，左边三维头和右边桑多涅读的是同一份。只加不减。"""
    import json,gnm_pose as GP
    from scipy.ndimage import gaussian_filter1d as G,grey_opening,median_filter
    from motion import step
    E=dict(np.load(out/'expression.npz'));pca=E['pca'].astype(float);n=len(pca);px=np.load(out/'pixels.npz')['px'];g=dict(zip(KEYS,px.T))
    _,lib=GP.library();D=lambda c:np.einsum('...e,ejk->...jk',c,GP.LB);smooth=lambda v,k=5:G(grey_opening(median_filter(v,3,mode='nearest'),k,mode='nearest'),1.1,mode='nearest')
    # ── 伸舌：量到的长度换成舌尖该伸多远，再求要加几份「吐舌」
    long=smooth(np.interp(g['run'],[.24,.38,.49],[0,.66,.90]));side=smooth(np.maximum(0,g['side']))-smooth(np.maximum(0,-g['side']))
    if long.max()>.12:
        import oral
        now=oral.rig(pca)['out']
        z=lambda c:np.einsum('te,ejk->tjk',c,GP.B[:,GP.tip])[...,2].mean(1);per=float(z(lib['吐舌'][None])[0])/27
        pca+=(np.maximum(0,long-now)/per*step(.06,.2,long))[:,None]*lib['吐舌']+(np.clip(side/.12,-1,1)*step(.2,.5,long))[:,None]*lib['舌偏']
    # ── 闭眼：眼皮读数已经合上、三维头还睁着时补到位。先扣掉这个人平时的底数，眼睛小的人不会一直显得在闭眼
    rows=json.loads((out/'blend.json').read_text())
    for s,w in (('L','Left'),('R','Right')):
        b=np.array([(r or {}).get('eyeBlink'+w,np.nan) for r in rows],float);ok=np.isfinite(b)
        if ok.sum()<20:continue
        b=np.interp(np.arange(n),np.flatnonzero(ok),b[ok]);goal=step(.36,.52,b-max(0,min(.2,np.median(b)-.15)))
        e=dict(L=(44,43,46,47),R=(38,37,40,41))[s];gap=lambda c:(D(c)[...,e[2],1]+D(c)[...,e[3],1]-D(c)[...,e[0],1]-D(c)[...,e[1],1])/2
        ap=gap(pca);ref=np.percentile(ap,60);full=-gap(lib['闭眼'+s]);have=np.clip((ref-ap)/full,0,1)
        pca+=np.clip(goal-have,0,1)[:,None]*lib['闭眼'+s]
    # ── 翻白眼：两只眼都睁得不比平时小，虹膜却只剩一点
    op=g['openL']+g['openR'];ratio=(g['irisL']+g['irisR'])/np.maximum(op,.02);use=op>.7*np.median(op)
    base=np.median(ratio[use]) if use.sum()>20 else .5
    roll=smooth((1-step(.42,.66,ratio/base))*step(.75,.95,op/np.median(op)),7)
    eyes=np.load(out/'eyes.npz')['gaze'];eyes[...,1]=eyes[...,1]*(1-roll[:,None])+36*roll[:,None];eyes[...,0]*=1-.8*roll[:,None]
    E['pca']=pca.astype(np.float32);np.savez_compressed(out/'expression.npz',**E);np.savez_compressed(out/'eyes.npz',gaze=eyes)
    return f'画面读数 伸舌 {int((long>.12).sum())} 帧，翻白眼 {int((roll>.5).sum())} 帧'
