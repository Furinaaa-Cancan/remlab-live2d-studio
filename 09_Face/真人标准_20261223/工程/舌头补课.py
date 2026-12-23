"""看舌头的小网络用真人嘴部小图补课：伸没伸、伸多长、往哪边。从原来只学过三维假脸的权重接着练，练偏了往回拉。
python3 -B 舌头补课.py 折号|全 [秒]   折：10 个人两个两个轮流考 → sota/tn_折.npz；全：全体一起学 → sota/tn_all.pt"""
import sys,json,glob,base64,time,os,numpy as np,torch,torch.nn.functional as F;from pathlib import Path
V=Path(__file__).resolve().parents[2];sys.path[:0]=[str(V/'工程/舌头识别')];from net import Net,prep;from look import paint
S='_tmp/mf/';Q=S.replace('/mf/','/sota/');OUT=['E047','E048','E049','E050','E051','E052','E053','E054','E055'];D='mps' if torch.backends.mps.is_available() else 'cpu'
def load():
    f=Q+'mouth.npz'
    if not os.path.exists(f):
        B=[];K=[]
        for p in sorted(glob.glob(S+'pts_[0-9]*.json')):
            for k,v in json.load(open(p)).items():
                if v and v.get('mouth') and v['mouth'].get('b'):B.append(np.frombuffer(base64.b64decode(v['mouth']['b']),np.uint8).reshape(116,92,-1)[...,:3]);K.append(k)
        np.savez(f,B=np.array(B),k=np.array(K))
    z=np.load(f);return z['B'],z['k']
def fake():
    """三维假脸的嘴（舌头识别/gen.py 造的，只存哪里是唇、牙、舌），每次取图随机上色。混进来一起练，免得只会认影棚里那 10 个人"""
    Z=[np.load(f) for f in sorted(glob.glob(S.replace('/mf/','/tongue/set/s1*.npz')))];return torch.from_numpy(np.concatenate([z['B'] for z in Z])),torch.from_numpy(np.concatenate([z['y'] for z in Z])).float()
def aug(b,s):
    """b n,3,116,92（0–1）。翻面时方向也翻；挪一点、大小歪一点；换光线、换颜色、糊一点、加噪点，像普通摄像头"""
    n=len(b);r=lambda a,*z:torch.randn(n,*z,device=b.device)*a;fl=torch.rand(n,device=b.device)<.5;b=torch.where(fl.view(-1,1,1,1),b.flip(3),b);s=torch.where(fl,-s,s)
    a=r(.07);k=torch.exp(r(.07));q=torch.stack([torch.stack([k*torch.cos(a),-torch.sin(a)*116/92,r(.05)],1),torch.stack([torch.sin(a)*92/116,k*torch.cos(a),r(.05)],1)],1);b=F.grid_sample(b,F.affine_grid(q,b.shape,align_corners=False).clamp(-.985,.985),align_corners=False)
    g=torch.exp(r(.25,1,1,1));c=torch.exp(r(.12,3,1,1));b=(b.clamp(1e-3,1)**g*c*torch.exp(r(.3,1,1,1)));m=torch.rand(n,1,1,1,device=b.device)<.4;b=torch.where(m,F.interpolate(F.avg_pool2d(b,2),scale_factor=2,mode='bilinear'),b);return (b+torch.randn_like(b)*torch.rand(n,1,1,1,device=b.device)*.04).clamp(0,1),s
def main(fold,sec):
    torch.manual_seed(0);B,k=load();q=np.array([a.split('_')[0] for a in k]);x=np.array([a.split('_')[1] for a in k]);P=np.unique(q);ho=P[2*int(fold):2*int(fold)+2] if fold!='全' else [];J=json.load(open(Path(__file__).with_name('舌头没伸.json')));no=np.isin(k,J['没伸']);x[no]='没伸';tr=~np.isin(q,ho)&~np.isin(k,J['看不清']);X=torch.from_numpy(B.transpose(0,3,1,2)).float()/255
    out=torch.tensor(np.isin(x,OUT)*1.).float();side=torch.tensor((x=='E055')*1.-(x=='E054')*1.).float()      # 正＝舌尖在画面里偏右（本人往左伸），和三维假脸的标法一样
    lab=torch.tensor(np.isin(x,['E048','E049','E051','E052','E054','E055'])*1.).float()                       # 方向说得准的几种
    assert x.dtype.itemsize>=8;ln=torch.tensor([dict(E047=.35,E048=.4,E049=.85,E050=.4,E051=.8,E052=.7,E053=.6,E054=.6,E055=.6).get(a,0) for a in x]).float()
    cnt={a:(x==a)[tr].sum() for a in set(x)};w=np.array([(1/max(1,cnt[a]))*(3 if a in OUT else 1)*(4 if a in('E054','E055') else 1)*(3 if a=='SENa' else 1) for a in x])*tr;w=torch.tensor(w/w.sum())
    net=Net();net.load_state_dict(torch.load(V/'工程/舌头识别/舌头_最终.pt',map_location='cpu'));net.to(D);old={a:p.detach().clone() for a,p in net.named_parameters()};opt=torch.optim.AdamW(net.parameters(),1.2e-3,weight_decay=1e-2);FB,FY=fake();FB=FB.to(D);FY=FY.to(D);X=X.to(D);out,side,lab,ln=[a.to(D) for a in(out,side,lab,ln)];t0=time.time();it=0;avg=None
    while time.time()-t0<sec:
        f=(time.time()-t0)/sec
        for g in opt.param_groups:g['lr']=1.2e-3*min(1,(it+1)/50)*(.5+.5*np.cos(np.pi*f))+1e-5
        i=torch.multinomial(w,160,replacement=True).to(D);net.train();b,s=aug(X[i],side[i]);j=torch.randint(0,len(FB),(96,),device=D);fi,fm,ft,fh=paint(FB[j]);fy=FY[j];oo=net(prep(torch.cat([b,fi])));o,fo=oo[:160],oo[160:];l=F.binary_cross_entropy_with_logits(o[:,0],out[i]*.98+.01)+.5*(F.smooth_l1_loss(o[:,1],ln[i],reduction='none',beta=.1)).mean()+2*(F.smooth_l1_loss(o[:,2],s,reduction='none',beta=.2)*lab[i]).sum()/lab[i].sum().clamp(min=1)
        fo_=fy[:,0];cov=fh>.55;fw=(1-.85*((fo_>.06)&(fo_<.30)).float())*torch.where(cov&(fo_>.06),0.,1.);fp=((fo_>.22)&~cov).float();fs=((fo_>.3)&~cov).float()
        l=l+.6*((F.binary_cross_entropy_with_logits(fo[:,0],fp,reduction='none')*fw).mean()+.5*(F.smooth_l1_loss(fo[:,1],fo_.clamp(0,1.15),reduction='none',beta=.1)*(~cov)).mean()+(F.smooth_l1_loss(fo[:,2],(fy[:,1]*fm).clamp(-1.3,1.3),reduction='none',beta=.2)*fs).sum()/fs.sum().clamp(min=1))
        l=l+5e-4*sum(((p-old[a])**2).sum() for a,p in net.named_parameters());opt.zero_grad();l.backward();opt.step();it+=1
        with torch.no_grad():
            if avg is None:avg={a:v.clone() for a,v in net.state_dict().items()}
            else:
                for a,v in net.state_dict().items():
                    if v.dtype.is_floating_point:avg[a].lerp_(v,.01 if it>150 else .1)
                    else:avg[a].copy_(v)
    net.load_state_dict(avg);net.eval()
    torch.save({a:v.cpu() for a,v in net.state_dict().items()},Q+f'tn_{"all" if fold=="全" else fold}.pt')
    if fold=='全':print('练完',it);return
    e=np.where(~tr)[0]
    with torch.no_grad():O=torch.cat([net(prep(X[torch.tensor(j).to(D)])).cpu() for j in np.array_split(e,8)]).numpy();E=torch.cat([net(prep(X[torch.tensor(j).to(D)]),True)[2].cpu() for j in np.array_split(e,8)]).numpy()
    np.savez(Q+f'tn_{fold}.npz',k=k[e],o=O,e=E);print(fold,it,'步',round(l.item(),3),flush=True)
if __name__=='__main__':
    for f in sys.argv[1].split(','):main(f,float(sys.argv[2]) if len(sys.argv)>2 else 35)
