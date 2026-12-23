"""python3 -B weak/render.py 人号 [plain]   -> p{人}.mp4 + truth_p{人}.npz + labels_p{人}.json"""
import sys;sys.path.insert(0,'工程');sys.path.insert(0,'工程/舌头识别')
import shared,json,base64,subprocess as sp,time
import numpy as np
import sample,head3d
from geometry import W as WEIGHT
from scene import *
from pathlib import Path
D=Path(D)
def mesh_for(person,A,base):
    head3d.R=60;mesh,read,_=head3d.payload([np.concatenate([base[None],base+A])]);r=np.array(read[0])
    m=np.load(WEIGHT/'gnm_head.npz');T=m['template_vertex_positions'].astype(float)*1000;F=np.asarray(m['triangles']);F=F[(T[F][:,:,2].min(1)>-60)&(T[F][:,:,1].min(1)>105)]
    names=[str(x) for x in m['vertex_group_names']];grp=lambda k:m['vertex_groups'][names.index(k)]
    clear=grp('eye_exteriors')>.5;F=F[~clear[F].any(1)];ids=np.unique(F);assert len(ids)==mesh['n']
    c=np.zeros(253)
    if person['amp']:
        g=np.random.default_rng(person['seed']);c[:60]=g.normal(0,person['amp'],60)*.9;c[:2]*=.5
    dv=np.einsum('i,ijk->jk',c,m['vertex_identity_basis'][:,ids].astype(float))*1000;dj=np.einsum('i,ijk->jk',c,m['joint_identity_basis'].astype(float))*1000
    un=lambda q:np.frombuffer(base64.b64decode(q[1]),'<i2')*q[0]
    pack=lambda a:(lambda s:[s,base64.b64encode(np.round(a/s).astype('<i2').tobytes()).decode()])(float(np.abs(a).max())/32000)
    eyeball=dj[2:4].mean(0)*[0,1,0];flip=np.array([-1,1,1.])
    rest=un(mesh['rest']).reshape(-1,3)+(dv-eyeball)*flip;mesh['rest']=pack(rest.ravel())
    J=m['template_joint_positions']*1000+dj;P=T[ids]+dv;mesh['local']=[[round(float(x),2) for x in (P[v]-J[i])*flip] for l,i in zip(mesh['eyes'],(2,3)) for v in l]
    mesh['center']=[((J[i]-eyeball-[0,262,40])*flip).round(3).tolist() for i in(2,3)]
    paint=np.concatenate([(T[ids]*flip),np.maximum(grp('upper_lip'),grp('lower_lip'))[ids][:,None]],1).astype('<f4');mesh['paint']=base64.b64encode(paint.tobytes()).decode()
    print('身份',person['id'],'脸上最大位移',np.linalg.norm(dv,axis=1).max().round(1),'毫米');return mesh,r[0],(r[1:]-r[0])
def head_js(plain):
    s=Path('工程/head3d.js').read_text()
    if plain:return s.replace('uniform mat3 r;','uniform mat3 r;',1)
    def rep(a,b):
        nonlocal s;assert s.count(a)==1,(a,s.count(a));s=s.replace(a,b)
    rep('in float k;uniform mat3 r;out vec3 N,P,I;','in float k;in vec4 u;uniform mat3 r;out vec4 U;out vec3 N,P,I;');rep('vec3 q=r*p;N=r*n;','vec3 q=r*p;U=u;N=r*n;')
    rep('in vec3 N,P,I;in float D,Q;flat in int K;out vec4 o;','in vec4 U;uniform vec3 tint;in vec3 N,P,I;in float D,Q;flat in int K;out vec4 o;')
    # 眉毛：沿 GNM 眉毛关键点的一条弧，里粗外细；嘴唇比皮肤红一点、深一点
    rep('c+=vec3(.16,.14,.13)*s;','''if(K==0){c*=tint;float x=abs(U.x),t=clamp((x-7.)/50.,0.,1.),y=x<18.4?mix(316.2,320.3,clamp((x-7.)/11.4,0.,1.)):x<31.3?mix(320.3,321.8,(x-18.4)/12.9):x<45.7?mix(321.8,318.6,(x-31.3)/14.4):mix(318.6,311.6,(x-45.7)/10.);
        float hw=mix(4.4,1.7,t),hair=.86+.14*sin(U.x*5.1+U.y*2.3)*sin(U.x*2.7-U.y*3.9),b=(1.-smoothstep(hw-1.3,hw+1.,abs(U.y-y)))*smoothstep(6.,14.,x)*(1.-smoothstep(52.,58.,x))*step(60.,U.z);
        c=mix(c,vec3(.20,.15,.13)*(.6+.6*d),.80*b*hair);c*=mix(vec3(1.),vec3(.90,.62,.62),smoothstep(.35,.75,U.w));}
      c+=vec3(.16,.14,.13)*s*(K==0?.35:1.);''')
    rep('const loc=g.getUniformLocation(prog,\'r\');','''const loc=g.getUniformLocation(prog,'r');g.uniform3fv(g.getUniformLocation(prog,'tint'),M.tint);
  {const l=g.getAttribLocation(prog,'u');g.bindBuffer(g.ARRAY_BUFFER,g.createBuffer());g.bufferData(g.ARRAY_BUFFER,new Float32Array(bytes(M.paint)),g.STATIC_DRAW);g.enableVertexAttribArray(l);g.vertexAttribPointer(l,4,g.FLOAT,false,0,0)}''')
    return s
TINT=[[1.,1.,1.],[.95,.87,.80],[.80,.69,.60]]
def main(pid,plain=False,only=None,out=None,still=None):
    person=PEOPLE[pid];base,names,ext,A=library();K,ix,W,truth,E,H,ev=build(person,100+pid)
    if only is not None:
        keep=[e for e in ev if only(e)];sel=np.concatenate([np.arange(e['start'],e['end']) for e in keep]);n0=0
        for e in keep:n=e['end']-e['start'];d=n0-e['start'];e['start'],e['end']=n0,n0+n;e.get('apex') and e.update(apex=[a+d for a in e['apex']]);n0+=n
        W,truth,E,H,ev=W[sel],truth[sel],E[sel],H[sel],keep
    X=finish(W,ix,K);mesh,a,d=mesh_for(person,A,base);mesh['tint']=TINT[pid];coef=a+X@d;out=out or f'p{pid}';t0=time.time()
    html='<canvas id=c width=640 height=480></canvas><script>'+(D/'snap/live.js').read_text()+'\n'+head_js(plain)+'</script>'
    with sample.sync_playwright() as pw:
        b=pw.chromium.launch(args=['--use-angle=metal','--disable-gpu-shader-disk-cache']);p=b.new_page(offline=True);p.on('pageerror',lambda e:print('错',str(e)[:300]));p.set_content(html)
        p.evaluate("([model,mesh])=>{window.L=makeLiveFace(model);window.G=gnmHead(mesh)}",[json.loads((D/'snap/live_model.json').read_text())['model'],mesh])
        r=np.random.default_rng(5);gain=1+.015*np.sin(2*np.pi*.2*np.arange(len(X))/30)
        p.evaluate("([c,h,e,w])=>{window.S={c,h,e,w}}",[np.round(coef,3).tolist(),np.round(H,3).tolist(),np.round(E.reshape(len(E),4),3).tolist(),np.round(X[:,:30],4).tolist()])
        js="""i=>{const k=document.getElementById('c'),x=k.getContext('2d'),g=x.createLinearGradient(0,0,640,480);g.addColorStop(0,'#b9b3a8');g.addColorStop(1,'#8f8a86');x.fillStyle=g;x.fillRect(0,0,640,480);
          x.drawImage(G(S.c[i],S.h[i],S.e[i],L.oral(S.w[i]).pack),120,40,400,400);return k.toDataURL('image/jpeg',.95).split(',')[1]}"""
        # 画布底色是不透明的，换成和背景接近的灰
        if still:
            for i in still:(D/f'still_{out}_{i}.jpg').write_bytes(base64.b64decode(p.evaluate(js,i)))
            b.close();return ev
        e=sp.Popen(['nice','-n','15','ffmpeg','-v','error','-y','-threads','2','-f','image2pipe','-vcodec','mjpeg','-framerate','30','-i','-','-vf','hflip,gblur=sigma=.45,noise=alls=5:allf=t,format=yuv420p','-c:v','libx264','-crf','17','-threads','2',str(D/f'{out}.mp4')],stdin=sp.PIPE)
        for i in range(len(X)):e.stdin.write(base64.b64decode(p.evaluate(js,i)))
        e.stdin.close();assert e.wait()==0;b.close()
    np.savez_compressed(D/f'truth_{out}.npz',names=np.array(K),shares=truth.astype(np.float32),rendered=X.astype(np.float32),gaze=E.astype(np.float32),head=H.astype(np.float32));(D/f'labels_{out}.json').write_text(json.dumps(ev,ensure_ascii=False))
    print(out,len(X),'帧',round(time.time()-t0),'秒')
if __name__=='__main__':
    pid=int(sys.argv[1])
    if len(sys.argv)>2 and sys.argv[2]=='still':
        import collections
        ev=build(PEOPLE[pid],100+pid)[-1];mid=[(e['start']+e['end'])//2 for e in ev if e['emotion'] not in('sweep','talking')];main(pid,still=mid[:int(sys.argv[3]) if len(sys.argv)>3 else 99]);print([(e['emotion'],e['intensity']) for e in ev if e['emotion'] not in('sweep','talking')],mid)
    else:main(pid)
