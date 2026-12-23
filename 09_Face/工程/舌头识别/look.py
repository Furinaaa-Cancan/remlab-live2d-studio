"""给每一块随机上色、打光、糊化。torch，批量。"""
import torch,math
import torch.nn.functional as F
def rnd(n,a,b,d,c=1):return a+(b-a)*torch.rand(n,c,1,1,device=d)
def lab2rgb(c):                                     # c: n,3,1,1  -> 线性 RGB
    L,a,b=c[:,0:1],c[:,1:2],c[:,2:3];y=(L+16)/116;x=y+a/500;z=y-b/200;f=lambda t:torch.where(t>.2069,t**3,(t-16/116)/7.787);X,Y,Z=.950456*f(x),f(y),1.088754*f(z)
    return torch.cat([3.240479*X-1.53715*Y-.498535*Z,-.969256*X+1.875991*Y+.041556*Z,.055648*X-.204043*Y+1.057311*Z],1).clamp(.003,1.)
def down(x,H):
    k=1 if H>100 else 3;return F.interpolate(F.avg_pool2d(x,k,1,k//2) if k>1 else x,(H,int(H*92/116)),mode='bilinear',align_corners=False)
def field(n,d,k,h=116,w=92):return F.interpolate(torch.randn(n,1,k,k,device=d),(h,w),mode='bicubic',align_corners=False)
def paint(B,gen=None):
    n,d=len(B),B.device;b=B.float()/255;lip,teeth,tg,cav,face,nz,f,s,dk=b.split(1,1);R=lambda a,c,*z:rnd(n,a,c,d,*z)
    flip=torch.rand(n,device=d)<.5
    t=torch.rand(n,1,1,1,device=d);skin=torch.cat([32+50*t**.8+R(-6,6),13-3*t+R(-4,5),20-6*t+R(-7,6)],1)
    # 嘴唇：从和皮肤差不多到大红都有；舌头：偏粉、偏红、偏灰、带白苔都有，常常和嘴唇很接近
    strong=torch.rand(n,1,1,1,device=d)**1.5;lipc=skin+torch.cat([R(-22,3)*(.3+.7*strong),4+30*strong+R(-3,5),R(-9,8)-4*strong],1)
    near=(torch.rand(n,1,1,1,device=d)<.35).float();tc=torch.cat([skin[:,:1]*.55+28+R(-14,13),R(15,38),R(4,20)],1);tc=near*(lipc+torch.cat([R(-4,14),R(-6,6),R(-6,5)],1))+(1-near)*tc
    tone=lambda c,k=1.:lab2rgb(c)*k
    # 下唇通常比上唇浅、亮、粉，上唇在阴影里
    lowc=lipc+torch.cat([R(-3,20),R(-5,9),R(-7,3)],1);upc=lipc+torch.cat([R(-16,3),R(-4,4),R(-4,4)],1);lw=(nz/lip.clamp(min=.02)).clamp(0,1)
    amb=R(.25,.85);sh=amb+(1-amb)*f*R(.9,1.35);S,T_,G=tone(skin),tone(tc),tone(tc+torch.cat([R(-14,4),R(-4,8),R(-4,6)],1));Lp=tone(upc)*(1-lw)+tone(lowc)*lw
    # 咬唇妆：中间红，往嘴角和唇边淡成肤色；也有整圈唇色都很淡、只有下唇中间一团红的
    px=torch.arange(92,device=d).view(1,1,1,-1).float();py=torch.arange(116,device=d).view(1,1,-1,1).float();ws=lip.sum((2,3),keepdim=True).clamp(min=1);mx=(lip*px).sum((2,3),keepdim=True)/ws;my=(lip*py).sum((2,3),keepdim=True)/ws;dx=((lip*(px-mx)**2).sum((2,3),keepdim=True)/ws).sqrt().clamp(min=4);dy=((lip*(py-my)**2).sum((2,3),keepdim=True)/ws).sqrt().clamp(min=2)
    grad=(torch.rand(n,1,1,1,device=d)<.35).float()*R(.5,1.);rr=((px-mx)/(dx*R(.7,1.5)))**2+((py-my-dy*R(-.3,.9))/(dy*R(.8,1.8)))**2;keepc=1-grad*(1-torch.exp(-.6*rr));strongc=tone(lipc+torch.cat([R(-10,8),R(4,22),R(-6,4)],1));Lp=torch.where(grad>0,strongc*keepc+tone(skin+torch.cat([R(-8,2),R(0,6),R(-3,2)],1))*(1-keepc),Lp)
    tex=1+.05*field(n,d,60)+.10*field(n,d,8);Y=torch.linspace(0,1,116,device=d).view(1,1,-1,1);Xx=torch.linspace(-1,1,92,device=d).view(1,1,1,-1)
    # 舌面：中间和根部可能发白，有细颗粒
    coat=R(0,.55)*(torch.rand(n,1,1,1,device=d)<.6)*torch.sigmoid(4*field(n,d,5));tw=T_*(1-coat)+torch.tensor([.80,.70,.62],device=d).view(1,3,1,1)*coat
    cavb=R(.10,1.);inn=cavb+(1-cavb)*dk;tb=R(.55,1.);T1=tone(torch.cat([R(60,94),R(-2,4),R(3,20)],1))
    out=torch.sigmoid(3*field(n,d,4)) # 背景或衣服
    bg=torch.rand(n,3,1,1,device=d)*(.4+.9*out);cv=G*R(.25,1.)
    sk=(face-lip-teeth-tg-cav).clamp(0,1)
    # 胡子：嘴唇以外的下半张脸，深色细噪声
    beard=(torch.rand(n,1,1,1,device=d)<.22).float()*R(.1,.75)*torch.sigmoid(2.5*field(n,d,70)+R(-1.5,2.5));S1=S*(1-beard*torch.sigmoid(12*(Y-.12)))
    img=(sk*S1*tex+lip*Lp*(1+.08*field(n,d,50)))*sh+teeth*T1*sh*inn*tb.clamp(.5)+tg*tw*sh*(1+.06*field(n,d,70))*(.35*inn+.65)+cav*cv*sh*inn+(1-face)*bg
    img=img+s*(R(0,.12)*sk+R(0,.6)*lip+R(0,.8)*tg)*(torch.rand(n,1,1,1,device=d)<.8)
    # 影子、色温、曝光
    img=img*(1+R(0,.35)*field(n,d,3))*(1+R(-.5,.5)*Xx)*torch.exp(R(-.7,.5)+R(-.13,.13,3));img=img.clamp(1e-4,None)
    # 挡住：话筒、手、头发
    occ=(torch.rand(n,1,1,1,device=d)<.20).float();cx,cy=R(-.9,.9),R(.2,1.);rr=((Xx-cx)/R(.15,.5))**2+((Y-cy)/R(.10,.35))**2;mk=occ*torch.sigmoid(12*(1-rr));occc=torch.where(torch.rand(n,1,1,1,device=d)<.4,S*R(.6,1.1),torch.rand(n,3,1,1,device=d)*.25);img=img*(1-mk)+occc*sh*mk
    img=torch.where(img<=.0031308,12.92*img,1.055*img.clamp(min=1e-6)**(1/2.4)-.055);img=(img-.5)*R(.8,1.25)+.5
    g=img.mean(1,keepdim=True);img=g+(img-g)*R(.6,1.35)
    # 清晰度：先缩小再放大，颜色比亮度更糊，再加噪点
    # 转头、说话时的拖影
    if torch.rand(1).item()<.3:
        L=int(torch.randint(3,9,(1,)).item());kr=torch.zeros(3,1,L,L,device=d);j=torch.arange(L,device=d);a_=torch.rand(1).item()*2-1;kr[:,:,(L/2+(j-L/2)*a_).long().clamp(0,L-1),j]=1/L;img=torch.where(torch.rand(n,1,1,1,device=d)<.5,F.conv2d(F.pad(img,(L//2,L-1-L//2,L//2,L-1-L//2),mode='replicate'),kr,groups=3),img)
    k=torch.randint(0,4,(1,)).item();H=[116,84,58,42][k];q=F.interpolate(down(img,H),(116,92),mode='bilinear',align_corners=False)
    g=q.mean(1,keepdim=True);c=F.interpolate(F.avg_pool2d(q-g,3 if k<2 else 5,2,1 if k<2 else 2),(116,92),mode='bilinear',align_corners=False);img=g+c+.05*torch.rand(n,1,1,1,device=d)**2*F.interpolate(torch.randn(n,3,H,int(H*92/116),device=d),(116,92),mode='bilinear',align_corners=False)
    img=img.clamp(0,1);m=torch.ones(n,device=d);m[flip]=-1;img[flip]=img[flip].flip(-1);tg=tg.clone();tg[flip]=tg[flip].flip(-1);mk=mk.clone();mk[flip]=mk[flip].flip(-1)
    return img,m,tg,(mk*tg).flatten(1).sum(1)/tg.flatten(1).sum(1).clamp(min=1)
if __name__=='__main__':
    import sys,numpy as np,cv2
    z=np.load(sys.argv[1]);torch.manual_seed(3);i,_,_,_=paint(torch.from_numpy(z['B'][:40]));i=(i.permute(0,2,3,1).numpy()*255).astype(np.uint8)[...,::-1];R=[]
    for a,l in zip(i,z['y']):a=cv2.resize(a,None,fx=2.4,fy=2.4);cv2.putText(a,'%.2f %.1f'%(l[0],l[1]),(4,14),0,.45,(255,0,255) if l[0]>.12 else (0,120,0),1);R.append(a)
    cv2.imwrite(sys.argv[2],np.vstack([np.hstack(R[k:k+10]) for k in range(0,40,10)]))
