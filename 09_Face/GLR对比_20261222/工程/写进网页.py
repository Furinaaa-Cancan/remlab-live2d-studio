"""把学好的判断式写进 工程/live.js，并核对网页算出来的和这边一致。python3 -B 写进网页.py 约束 门槛 比例"""
import sys,base64;from 定门槛2 import *
lam,thr,ratio=float(sys.argv[1]),float(sys.argv[2]),float(sys.argv[3]);OUT=Path(sys.argv[4]) if len(sys.argv)>4 else V/'工程/live.js'
syn,S,G,R=prep();tr=[k for k in syn if k!='emo'];w=fit([S[j] for j in tr],lam);L_,Rr,M_=pairs(None);s=np.abs(w).max()/32000
B=[b for b in BS if b not in('mouthRoll',)]
side=json.dumps(dict(l=L_.tolist(),r=Rr.tolist(),m=M_.tolist(),b=B,w=dict(s=float('%.6g'%s),b=base64.b64encode(np.round(w/s).astype('<i2').tobytes()).decode()),on=thr,more=ratio),separators=(',',':'))
src=(V/'GLR对比_20261222/改前备份/live_改前.js').read_text()
def rep(a,b):
    global src;assert src.count(a)==1,(src.count(a),a[:70]);src=src.replace(a,b)
rep("MP68.forEach((i,n)=>{for(let b=0;b<3;b++){let v=cb[b];","info.fit=[q,s,ca,cb];MP68.forEach((i,n)=>{for(let b=0;b<3;b++){let v=cb[b];")
rep("  // 嘴部动作：非负最小二乘。","""  // 两边嘴角差多少毫米（正数＝左边低）。识别模型的「微笑」读数几乎总是左右一样，光看两个嘴角点又会把对称的笑看歪，
  // 所以把整个下半张脸左右成对地比，再扣掉头的角度带来的假差。权重是用二十几张三维脸学的，见 GLR对比_20261222/00_说明.md。
  // 用到的全是左右相反的量，两边完全一样的脸一定得 0。
  const UNEVEN=/*左右差*/"""+side+"""/*左右差*/,unevenW=un(UNEVEN.w);
  function lopsided(Q,N,b,a){
    const [q,s,ca,cb]=info.fit,at=i=>[0,1,2].map(k=>{let v=cb[k];for(let j=0;j<3;j++)v+=s*(Q[3*i+j]-ca[j])*q[3*j+k];return v-N[3*i+k]}),l=UNEVEN.l.map(at),r=UNEVEN.r.map(at),d=n=>(b[n]||0)-(B0[n]||0),y=i=>at(i)[1];let k=0,o=0;const add=v=>o+=v*unevenW[k++];
    r.forEach((p,i)=>add(p[1]-l[i][1]));r.forEach((p,i)=>add(p[0]+l[i][0]));r.forEach((p,i)=>add(p[2]-l[i][2]));UNEVEN.m.forEach(i=>add(at(i)[0]));UNEVEN.b.forEach(n=>add(5*(d(n+'Left')-d(n+'Right'))));add(5*(d('mouthLeft')-d('mouthRight')));
    const L=at(61),R=at(291),lift=(L[1]+R[1])/2,wide=(R[0]-L[0])/2,open=y(13)-y(14);for(const h of [-a[0],a[2]])for(const v of [1,lift,wide,open/3,a[1]/10])add(h/10*v);
    return [o,lift];
  }
  // 嘴部动作：非负最小二乘。""")
rep("const q0=actions(D,r,","""{
      // 脸正对镜头才算；舌头伸出来时识别模型会把舌头当成下嘴唇、嘴角点跟着跑偏，也不算；笑得越开，要差得越多才算歪；要朝同一边持续 0.2 秒，再慢慢跟过去。一两帧的抖动不会闪出歪嘴
      const [mm,lift]=lopsided(Q,N,r.bs,a),face=clip((14-hyp(angle[0],.8*a[1]))/7)*(1-step(.04,.2,info.tongue?.out||0)),v=mm*face,bar=UNEVEN.on+UNEVEN.more*Math.max(0,Math.abs(lift)-3);
      info.mm=mm;const e=1.05*th(2.2*v*step(bar,1.5*bar,Math.abs(v))/3/1.05);info.side=ema('歪',Math.max(0,hold('歪+',e,.2))-Math.max(0,hold('歪-',-e,.2)),.13)}
    const q0=actions(D,r,""")
rep("d=x[a]-x[c],e=d*step(n*doubt,2*n*doubt,Math.abs(d));x[a]=Math.max(0,m+e/2);x[c]=Math.max(0,m-e/2)}","""d=x[a]-x[c],e=k[0]==='嘴'?0:d*step(n*doubt,2*n*doubt,Math.abs(d));x[a]=Math.max(0,m+e/2);x[c]=Math.max(0,m-e/2)}
    // 嘴角：两边一共动多少照上面解的，左右差听 lopsided。在笑就记在「扬」上，在撇就记在「撇」上
    {const s=info.side||0,A=id['嘴角扬L'],B=id['嘴角扬R'],C=id['嘴角撇L'],E_=id['嘴角撇R'],u=step(-.12,.12,x[A]-x[C]);x[A]=clip(x[A]-s*u/2,0,1.25);x[B]=clip(x[B]+s*u/2,0,1.25);x[C]=clip(x[C]+s*(1-u)/2,0,1.25);x[E_]=clip(x[E_]-s*(1-u)/2,0,1.25)}""")
OUT.write_text(src);print('写好',OUT.name,'多了',round(len(side)/1024,1),'KB')
# 核对：网页算的毫米数和这边是不是一样
import subprocess
js="""const fs=require('fs'),M=JSON.parse(fs.readFileSync(process.argv[1]+'/_运行/live_model.json')).model,L=require(process.argv[2]).makeLiveFace(M);const R=JSON.parse(fs.readFileSync(process.argv[3]));L.calibrate(1.4);const o=[];let ms=0;R.forEach((r,i)=>{const t=process.hrtime.bigint();L.observe(r,i/30);ms+=Number(process.hrtime.bigint()-t)/1e6;o.push(L.info.mm??0)});console.log(JSON.stringify([o,ms/R.length]))"""
for k in('d1','s1'):
    o,ms=json.loads(subprocess.run(['node','-e',js,str(V),str(OUT),str(SRC(k))],capture_output=True,text=True,check=True).stdout);o=np.array(o)[50:];p=(S[k][0]@w)[50:];n=min(len(o),len(p));print(k,'网页和这边的相关 %.3f 平均差 %.3f 毫米'%(np.corrcoef(o[:n],p[:n])[0,1],abs(o[:n]-p[:n]).mean()),'每帧 %.2f 毫秒'%ms)
