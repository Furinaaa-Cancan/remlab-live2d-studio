"""造训练用的嘴：只存「这里是唇／牙／舌／口腔」和明暗，颜色以后随机上。python3 -B tongue/gen.py 种子 张数"""
import sys;sys.path.insert(0,'工程');sys.path.insert(0,'工程/舌头识别')
import scene,render,shared,sample,json,base64,time,numpy as np
import gnm_pose as GP
from geometry import W as WEIGHT
from pathlib import Path
T=Path('_tmp/tongue')
seed,n=int(sys.argv[1]),int(sys.argv[2]);r=np.random.default_rng(seed);t0=time.time()
base,names,ext,A=scene.library();K=names+['闭唇0','闭唇1','闭唇2','盖牙龈']+ext;ix={k:i for i,k in enumerate(K)};W=np.zeros((n,len(K)));u=lambda a,b:float(r.uniform(a,b));P=lambda p:r.random()<p
for w in W:
    def s(k,v):
        for q in ([k] if k in ix else [k+'L',k+'R']):w[ix[q]]=max(0,v*(1+(u(-.25,.25) if q!=k else 0)))
    out=P(.5);op=u(0,.15) if P(.2) else u(.1,.6) if P(.6) else u(.5,1.15)
    if out:s('吐舌',u(.45,1.35));w[ix['舌偏']]=u(-1,1)*(P(.6));op=max(op,u(.12,.5))
    elif P(.5):s('吐舌',u(.05,.42))
    s('大张口',op)
    if P(.45):s('嘴角扬',u(.2,1.1))
    elif P(.25):s('嘴角撇',u(.2,1.))
    if P(.2):s('收圆',u(.2,1.))
    if P(.2) and not out:s('噘嘴',u(.2,1.1))
    if P(.25):s('扯嘴',u(.2,1.))
    if P(.15):w[ix['歪嘴']]=u(-.8,.8)
    if P(.15):s('皱鼻',u(.2,.9))
    if P(.12) and op<.2:s('抿嘴',u(.2,1.))
    if P(.15):s('翘下巴',u(.2,1.))
X=scene.finish(W,ix,K);person=dict(id=seed,seed=1000+seed,amp=1.2);mesh,a,d=render.mesh_for(person,A,base);mesh['tint']=[1,1,1];coef=a+X@d
m=np.load(WEIGHT/'gnm_head.npz');V=m['template_vertex_positions'].astype(float)*1000;F=np.asarray(m['triangles']);F=F[(V[F][:,:,2].min(1)>-60)&(V[F][:,:,1].min(1)>105)];g=m['vertex_groups'][[str(x) for x in m['vertex_group_names']].index('eye_exteriors')];F=F[~(g>.5)[F].any(1)];ids=np.unique(F)
REST=GP.load_basis()[0]*[1,-1,1];VG=[str(x) for x in m['vertex_group_names']];lipw=lambda k:m['vertex_groups'][VG.index(k)][ids];mesh['paint']=base64.b64encode(np.concatenate([V[ids]*[-1,1,1],np.where(lipw('lower_lip')>lipw('upper_lip'),-lipw('lower_lip'),lipw('upper_lip'))[:,None]],1).astype('<f4').tobytes()).decode();near=[int(np.linalg.norm(V[ids]-REST[k],axis=1).argmin()) for k in(33,36,45,8,62,66)];print('最近点误差',[round(float(np.linalg.norm(V[ids][v]-REST[k])),1) for v,k in zip(near,(33,36,45,8,62,66))])
s=render.head_js(False)
def rep(a,b):
    global s;assert s.count(a)==1,(a,s.count(a));s=s.replace(a,b)
rep('uniform vec3 tint;','uniform vec3 tint,Lu;uniform int mode;');rep('vec3 L=normalize(vec3(-.42,.52,.74));','vec3 L=normalize(Lu);')
rep('K=int(k+.5);q.z-=','K=int(k+.5);if(K==6)q.z+=push*smoothstep(66.,84.,p.z);q.z-=');rep('uniform mat3 r;out vec4 U;','uniform mat3 r;uniform float push;out vec4 U;')
rep('o=vec4(c,1.);}','''
  float pk=0.;if(K==4||K==5){float x=abs(I.x),up=239.6-.9*smoothstep(8.,24.,x)+.35*cos(I.x*.78),lo=223.6+.9*smoothstep(8.,24.,x),w=fwidth(I.y)+.12;pk=I.y>231.?smoothstep(up-w,up+w,I.y):1.-smoothstep(lo-w,lo+w,I.y);}
  float inn=K==0?smoothstep(.15,.95,Q):K==7?1.:0.,lp=K==0?smoothstep(.35,.75,abs(U.w))*(1.-inn):0.,lo=U.w<0.?lp:0.,tt=K==4||K==5?1.-pk:0.,dk=K==0||K==7?mix(1.,mix(.1,1.,smoothstep(28.,102.,D)),inn):K>=4?mix(.1,1.,K==4?smoothstep(12.,74.,D):smoothstep(28.,102.,D)):1.;
  if(mode==1)o=vec4(lp,tt,K==6?1.:0.,1.);else if(mode==2)o=vec4(max(inn,pk),1.,lo,1.);else o=vec4(f,s,dk,1.);}''')
rep('g.clearColor(.957,.929,.902,1);','g.clearColor(0,0,0,1);');rep("const loc=g.getUniformLocation(prog,'r');","const loc=g.getUniformLocation(prog,'r'),uM=g.getUniformLocation(prog,'mode'),uL=g.getUniformLocation(prog,'Lu'),uP=g.getUniformLocation(prog,'push');")
rep('g.uniformMatrix3fv(loc,true,mul(Z,mul(X,Y)));',"const Rm=mul(Z,mul(X,Y));g.uniformMatrix3fv(loc,true,Rm);g.uniform3fv(uL,window.LIGHT);g.uniform1f(uP,window.PUSH);")
rep('g.viewport(0,0,960,960);g.clear(g.COLOR_BUFFER_BIT|g.DEPTH_BUFFER_BIT);g.drawElements(g.TRIANGLES,tri.length,g.UNSIGNED_INT,0);\n    return canvas;','''
    const pj=v=>{const q=[0,1,2].map(i=>Rm[3*i]*v[0]+Rm[3*i+1]*v[1]+Rm[3*i+2]*v[2]),w=1-q[2]/760;return [480+480*q[0]/104/w,480-480*(q[1]+8)/104/w]},at=i=>[pos[3*i],pos[3*i+1],pos[3*i+2]];
    const [o,l,r]=NEAR.map(at),mm=Math.hypot(l[0]-r[0],l[1]-r[1],l[2]-r[2])/90*JIT[2],O0=pj(o),X1=pj([o[0]+10*mm,o[1],o[2]]),Y1=pj([o[0],o[1]-10*mm,o[2]]),ax=(X1[0]-O0[0])/10,ay=(X1[1]-O0[1])/10,bx=(Y1[0]-O0[0])/10,by=(Y1[1]-O0[1])/10,det=ax*by-ay*bx;
    const k=document.getElementById('c'),x=k.getContext('2d',{willReadFrequently:true});let out='';
    const A_=by/det,B_=-ay/det,C_=-bx/det,D_=ax/det,cr=Math.cos(JIT[3]),sr=Math.sin(JIT[3]);
    for(const md of [1,2,3]){g.uniform1i(uM,md);g.viewport(0,0,960,960);g.clear(g.COLOR_BUFFER_BIT|g.DEPTH_BUFFER_BIT);g.drawElements(g.TRIANGLES,tri.length,g.UNSIGNED_INT,0);
      x.setTransform(1,0,0,1,0,0);x.fillStyle='#000';x.fillRect(0,0,92,116);x.imageSmoothingEnabled=true;x.imageSmoothingQuality='high';x.setTransform(cr,sr,-sr,cr,46+JIT[0],8+JIT[1]);x.transform(A_,B_,C_,D_,-(A_*O0[0]+C_*O0[1]),-(B_*O0[0]+D_*O0[1]));x.drawImage(canvas,0,0);window.SEAM=[4,5].map(i=>{const q=pj(at(NEAR[i])),M=x.getTransform();return [M.a*q[0]+M.c*q[1]+M.e,M.b*q[0]+M.d*q[1]+M.f]}).flat();
      const q=x.getImageData(0,0,92,116).data;for(let i=0;i<q.length;i+=4)out+=String.fromCharCode(q[i],q[i+1],q[i+2]);}
    return btoa(out);''')
html='<canvas id=c width=92 height=116></canvas><script>'+Path('工程/live.js').read_text()+'\n'+s+'</script>'
H=np.c_[r.normal(0,17,n).clip(-38,38),r.normal(0,8,n).clip(-20,20),r.normal(0,6,n)];LT=np.c_[r.uniform(-1.1,1.1,n),r.uniform(-.35,1.,n),r.uniform(.35,1.,n)];JT=np.c_[r.normal(0,1.6,n),r.normal(0,1.8,n),np.exp(r.normal(0,.05,n)),r.normal(0,.05,n)];wd=np.exp(r.normal(.06,.22,n));B=np.zeros((n,9,116,92),np.uint8);lab=np.zeros((n,7),np.float32)
with sample.sync_playwright() as pw:
    b=pw.chromium.launch(args=['--use-angle=metal','--disable-gpu-shader-disk-cache']);p=b.new_page(offline=True);p.on('pageerror',lambda e:print('错',str(e)[:300]));p.set_content(html)
    p.evaluate("([model,mesh,near])=>{window.NEAR=near;window.JIT=[0,0,1,0];window.LIGHT=[0,0,1];window.L=makeLiveFace(model);window.G=gnmHead(mesh)}",[json.loads(Path('_运行/live_model.json').read_text())['model'],mesh,near])
    for i in range(0,n,25):
        J=list(range(i,min(n,i+25)));R=p.evaluate("""A=>A.map(([c,h,w,l,j,f])=>{window.LIGHT=l;window.JIT=j;const o=L.oral(w);window.PUSH=o.out>.1?11:0;const k=o.pack.slice();for(let q=45;q<56;q++)k[q]*=f;const s=G(c,h,[0,0,0,0],k);return [o.out,s,window.SEAM]})""",[[np.round(coef[j],3).tolist(),H[j].tolist(),np.round(X[j,:30],4).tolist(),LT[j].tolist(),JT[j].tolist(),float(wd[j])] for j in J])
        for j,(o,s_,sm) in zip(J,R):
            q=np.frombuffer(base64.b64decode(s_),np.uint8).reshape(3,116,92,3).transpose(0,3,1,2).reshape(9,116,92);B[j]=q;t=q[2]/255.;row=t.sum(1);e=np.flatnonzero(row>3);sd=0
            lx=np.flatnonzero((q[0]>128).any(0));mc=(lx[0]+lx[-1])/2 if len(lx) else 46
            if len(e):ys=e[-6:];sd=float((t[ys]*(np.arange(92)-mc)).sum()/t[ys].sum()/14)
            lab[j]=o,sd,t.sum(),*sm
    b.close()
np.savez(T/f'set/s{seed}.npz',B=B,y=lab);print(seed,n,'张',round(time.time()-t0),'秒','伸出',int((lab[:,0]>.15).sum()))
