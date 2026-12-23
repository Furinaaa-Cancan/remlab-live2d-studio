"""python3 -B tongue/train.py 秒数 输出名"""
import sys,glob,time,numpy as np,torch,torch.nn.functional as F
T='_tmp/tongue/';sys.path.insert(0,T)
from net import *;from look import paint
D='mps';torch.manual_seed(0);fs=sorted(glob.glob(T+'set/s[12][0-9][0-9].npz'));hold=[f for f in fs if f[-7:-4] in('101','122','143')];Z=[np.load(f) for f in fs if f not in hold]
B=torch.from_numpy(np.concatenate([z['B'] for z in Z]));y=torch.from_numpy(np.concatenate([z['y'] for z in Z])).float();HB=torch.from_numpy(np.concatenate([np.load(f)['B'] for f in hold])).to(D);hy=torch.from_numpy(np.concatenate([np.load(f)['y'] for f in hold])).float().to(D)
print(len(B),'张练',len(HB),'张考',flush=True);B=B.to(D);y=y.to(D)
def jit(b):
    n=len(b);r=lambda s:torch.randn(n,device=D)*s;a=r(.05);k=torch.exp(r(.05));q=torch.stack([torch.stack([k*torch.cos(a),-torch.sin(a)*116/92+r(.03),r(.05)],1),torch.stack([torch.sin(a)*92/116,k*torch.cos(a)*torch.exp(r(.04)),r(.045)],1)],1)
    return (F.grid_sample(b.float(),F.affine_grid(q,b.shape,align_corners=False),padding_mode='zeros',align_corners=False)).round().to(torch.uint8)
Yg=torch.arange(116,device=D).view(1,-1,1).float()
def paste(b,y):
    # 一部分没伸舌头的嘴，叠上别人的舌头：上唇压在舌头上，嘴可以合着、笑着、张着
    n=len(b);k=torch.nonzero((y[:,0]<.05)&(torch.rand(n,device=D)<.32)).flatten()
    if not len(k):return b,y
    good=torch.nonzero((y[:,0]>.3)&(y[:,2]>200)).flatten();b=b.clone().float();y=y.clone();g=good[torch.randint(0,len(good),(len(k),),device=D)];d=b[g].clone();hc=d[:,2].sum(1,keepdim=True);d[:,2:3]*=torch.sigmoid(30*(hc/hc.amax(2,keepdim=True).clamp(min=1)-.42)).unsqueeze(1);t=d[:,2]/255;has=(t.amax(2)>.5).float();top=(has*(200-Yg[...,0])).argmax(1).float();mx=(t*torch.arange(92,device=D)).sum((1,2))/t.sum((1,2)).clamp(min=1)
    r=lambda a,c:a+(c-a)*torch.rand(len(k),device=D);tall=has.sum(1).clamp(min=4);gap=(y[k,6]-y[k,4]).clamp(min=0);over=r(9,34);sy=((gap+over)/tall).clamp(.35,2.2);sx=r(.8,1.25);cx=y[k,3]+r(-3,3);cy=y[k,4]+r(-2,2)
    th=torch.zeros(len(k),2,3,device=D);th[:,0,0]=1/sx;th[:,1,1]=1/sy;f=lambda v,s:(2*v+1)/s-1
    th[:,0,2]=f(mx,92)-f(cx,92)/sx;th[:,1,2]=f(top,116)-f(cy,116)/sy
    d=F.grid_sample(d,F.affine_grid(th,d.shape,align_corners=False),align_corners=False);t=d[:,2:3]/255;up=b[k,0:1]/255*(Yg[None]<(y[k,4]+.5).view(-1,1,1,1));t=t*(1-up);t=t*torch.sigmoid(2*(Yg[None]-cy.view(-1,1,1,1)))
    q=b[k]*(1-t);q[:,2:3]=255*t;q[:,4:5]+=255*t;q[:,5:]+=d[:,5:]*t;b[k]=q;y[k,0]=((tall*sy-gap)/30).clamp(.12,1.15);y[k,1]=(y[g,1]*sx)*.5;return b.round().clamp(0,255).to(torch.uint8),y
net=Net().to(D);[net.load_state_dict(torch.load(T+sys.argv[3]+'.pt')) if len(sys.argv)>3 else 0];opt=torch.optim.AdamW(net.parameters(),2.5e-3,weight_decay=2e-2);end=float(sys.argv[1]);t0=time.time();it=0;avg=None
def lossf(b,y,net):
    img,m,tg,hid=paint(b);o,sg,_=net(prep(img),True);out=y[:,0];cover=hid>.55;pos=((out>.22)&~cover).float();amb=((out>.06)&(out<.30)).float();w=1-.85*amb;w=w*torch.where(cover&(out>.06),.0,1.)
    l1=(F.binary_cross_entropy_with_logits(o[:,0],pos,reduction='none')*w*(1+.6*(1-pos))).mean();ln=out.clamp(0,1.15);l2=(F.smooth_l1_loss(o[:,1],ln,reduction='none',beta=.1)*torch.where(cover,0.,1.)).mean();p=(out>.3)&~cover;l3=(F.smooth_l1_loss(o[:,2],(y[:,1]*m).clamp(-1.3,1.3),reduction='none',beta=.2)*p).sum()/p.sum().clamp(min=1)
    s=F.interpolate(F.avg_pool2d(tg,9,1,4),sg.shape[-2:],mode='bilinear',align_corners=False);l4=F.binary_cross_entropy_with_logits(sg,s.clamp(0,1));return l1+1.2*l2+.5*l3+.5*l4,(o,pos,w,ln,p,y[:,1]*m)
while time.time()-t0<end:
    f=(time.time()-t0)/end
    for g in opt.param_groups:g['lr']=2.5e-3*min(1,(it+1)/60)*(.5+.5*np.cos(np.pi*f))+2e-5
    i=torch.randint(0,len(B),(256,),device=D);net.train();b_,y_=paste(B[i],y[i]);l,_=lossf(jit(b_),y_,net);opt.zero_grad();l.backward();opt.step();it+=1
    if avg is None:avg={k:v.detach().clone() for k,v in net.state_dict().items()}
    else:
        for k,v in net.state_dict().items():
            if v.dtype.is_floating_point:avg[k].lerp_(v,.01 if it>200 else .1)
            else:avg[k].copy_(v)
    if it%150==0:print(it,round(time.time()-t0),'损失 %.3f'%l.item(),flush=True)
net.load_state_dict(avg);net.eval()
with torch.no_grad():
    R=[lossf(HB,hy,net)[1] for _ in range(4)];o,pos,w,ln,p,sd=[torch.cat(x) for x in zip(*R)];q=torch.sigmoid(o[:,0]);k=w>.5;print('考卷：对 %.3f 漏 %.3f 误 %.3f 长度差 %.3f 偏向差 %.3f'%(((q>.5)==(pos>.5))[k].float().mean(),((q<.5)&(pos>.5))[k].sum()/(pos[k]>.5).sum(),((q>.5)&(pos<.5))[k].sum()/(pos[k]<.5).sum(),(o[:,1]-ln).abs().mean(),(o[:,2]-sd)[p].abs().mean()))
torch.save({k:v.cpu() for k,v in net.state_dict().items()},T+sys.argv[2]+'.pt')
