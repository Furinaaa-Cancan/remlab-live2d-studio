"""四种互相独立的开口量法。只读原片像素做统计，不保存画面。
 mp3  MediaPipe 点按头部矩阵转正   mp2  MediaPipe 点只转平面内倾角
 vis  Apple Vision 内唇点          pix  沿嘴部中线数唇缝里的暗像素"""
import shared,json,cv2,sys
import numpy as np
import sample,truth
from pathlib import Path
VID={'表情变化':'face_test2.mp4','连续说话':'face_test.mp4'}
def measure(name,first,end):
    d=np.load(shared.RUN/f'核对/landmarks_{name}.npz')['pts'].astype(float)[first:end]
    ok,Q,_,_=truth.load(name);ok=ok[first:end];Q=Q[first:end]
    vis=json.loads((shared.RUN/f'核对/vision_{name}.json').read_text())[first:end]
    cap=cv2.VideoCapture(str(sample.REPO/'02_Source/tracking_tests/video'/VID[name]))
    out={k:np.full(end-first,np.nan) for k in ('mp3','mp2','vis','pix','w2','wv')}
    u,l=truth.lips(Q);out['mp3']=np.where(ok,(l-u)[...,1][:,4:7].mean(1),np.nan)
    for i in range(end):
        f=cap.read()[1]
        if i<first:continue
        k=i-first
        if not ok[k]:continue
        p=d[k,:,:2];ex=p[263]-p[33]
        face=np.linalg.norm(p[10]-p[152])           # 额顶到下巴，受偏航影响小
        ex/=np.linalg.norm(ex);ey=np.array([-ex[1],ex[0]])
        out['mp2'][k]=np.mean([(p[b]-p[a])@ey for a,b in((82,87),(13,14),(312,317))])/face*180
        out['w2'][k]=(p[291]-p[61])@ex/face*180
        v=vis[k]
        if v:
            q=np.array(v['inner']);y=q@ey;x=q@ex
            o=np.argsort(x)[1:-1];ys=np.sort(y[o]);out['vis'][k]=(ys[-2:].mean()-ys[:2].mean())/face*180
            z=np.array(v['outer'])@ex;out['wv'][k]=np.ptp(z)/face*180
        # 沿 ey 采样 7 条竖线，外唇之间；暗像素 = 比两侧唇色中位亮度低一截
        g=cv2.GaussianBlur(cv2.cvtColor(f,cv2.COLOR_BGR2GRAY),(0,0),.6).astype(np.float32)
        c=(p[13]+p[14])/2;top=(p[0]-c)@ey;bot=(p[17]-c)@ey
        s=np.linspace(top,bot,120);wid=(p[291]-p[61])@ex;v_=[]
        for t in np.linspace(-.13,.13,7):
            xy=c+np.outer(s,ey)+t*wid*ex
            a=cv2.remap(g,xy[:,0].astype(np.float32)[None],xy[:,1].astype(np.float32)[None],cv2.INTER_LINEAR)[0]
            lipv=np.percentile(a,75);lo=a.min();m=a<lo+.45*(lipv-lo)
            v_.append(m.sum()*(s[1]-s[0])*np.clip((lipv-lo)/45,0,1))
        out['pix'][k]=np.median(v_)/face*180
    return ok,out
if __name__=='__main__':
    import lips as L
    V2=shared.BASE.parent/'GNM自适应面部_v02'
    for name,src,first,end in [('表情变化',shared.ORIGINAL,54,264),('连续说话',shared.RUN/'连续说话',0,210)]:
        ok,o=measure(name,first,end);V,_=L.raw_lips(src);V=V[first:end]
        o['gnm']=(V[:,1,:2,:,1].min(1)-V[:,0,:2,:,1].max(1))[:,12:17].mean(1)
        o['gw']=np.ptp(V[:,:,1:4,:,0].mean(axis=(1,2))[:,[0,-1]],axis=1)
        np.savez(shared.RUN/f'核对/reference_{name}.npz',ok=ok,**o)
        from scipy.stats import spearmanr
        K=['gnm','mp3','mp2','vis','pix'];X=np.array([o[k] for k in K])[:,ok]
        print(name);print('spearman',K);print(np.round(spearmanr(X.T,nan_policy='omit').statistic,2))
        print('range p10/50/90',{k:np.nanpercentile(o[k],[10,50,90]).round(1).tolist() for k in K})
        W=['gw','w2','wv'];print('width',W,np.round(spearmanr(np.array([o[k] for k in W])[:,ok].T,nan_policy='omit').statistic,2).tolist())
        print({k:o[k][[13,51,55,20,204,137,144,99,106,112]].round(1).tolist() for k in K} if name=='连续说话' else '')
