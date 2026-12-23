// 看鼓腮：识别模型自带的「鼓腮」读数永远是 0，但它给的 478 个点里有。腮帮一鼓，下颌轮廓和脸颊会往外走一两毫米。
// 这里把整个下半张脸的走法合成「这一侧鼓了几成」。左右共用一套权重：看另一边时把脸照镜子，所以两边一样准。
// 权重用 10 个真人（Multiface，CC BY-NC 4.0，只能非商用）加三十几张三维脸一起学，见 GLR对比_20261222/工程/真人_学.py。只用三维脸学的那版，在真人脸上读出来方向是反的。
function makePuffRead(NET){
  const clip=(v,a=0,b=1)=>Math.min(b,Math.max(a,v)),step=(a,b,x)=>{x=clip((x-a)/(b-a));return x*x*(3-2*x)},med=a=>{const s=[...a].sort((p,q)=>p-q),n=s.length;return n?n%2?s[n>>1]:(s[n/2-1]+s[n/2])/2:0};
  const un=q=>{const b=typeof atob==='function'?Uint8Array.from(atob(q.b),c=>c.charCodeAt(0)):new Uint8Array(Buffer.from(q.b,'base64')),v=new Int16Array(b.buffer,b.byteOffset,b.length>>1),o=new Float64Array(v.length);for(let i=0;i<o.length;i++)o[i]=v[i]*q.s;return o};
  const {l,r,m,pair,one}=NET,W=un(NET.w),LIMIT=2.6,AIR={k:1.5,div:1.42,side:1,mm:.33,wide:1.2,turn:.015,more:.3,far:.1};
  // 一侧鼓了几成。at(i)＝第 i 个点离平静位置几毫米，d(名)＝读数比平时多多少，h＝转头、抬头、歪头（十度为一）
  function look(at,d,h,s){
    let k=0,o=0;const add=v=>o+=v*W[k++],sg=s?-1:1,[a,b]=(s?[r,l]:[l,r]).map(q=>q.map(at)),c=m.map(at),[A,B]=s?['Left','Right']:['Right','Left'];
    for(const u of a)add(-sg*u[0]);for(const u of a)add(u[1]);for(const u of a)add(u[2]);for(const u of b)add(sg*u[0]);for(const u of b)add(u[1]);for(const u of b)add(u[2]);
    for(const u of c)add(sg*u[0]);for(const u of c)add(u[1]);for(const u of c)add(u[2]);
    for(const e of pair)add(5*d(e+A));for(const e of pair)add(5*d(e+B));for(const e of one)add(5*d(e));
    const Y=h[0]*sg,p=h[1],R=h[2]*sg;for(const v of [Y,p,R,Y*Y,p*p,R*R,Y*p,Math.abs(Y)])add(v);return o;
  }
  let mine=null,busy=null,lesson=null,rest=[],T=0,past=[],turn0=null,speed=0,p=[0,0],tick=0,on=false,lean=0,show=0;
  function calibrate(){past=[];rest=[];p=[0,0];turn0=null;speed=0;on=false;lean=0;show=0}
  // 每认一帧来一次。angle 转头、抬头、歪头（度，减过平时的）；yaw 是没减过的转头；tongue 舌头伸了多少；face 整张脸的看法（face_read.js），没有就只靠点位
  function read(at,d,angle,yaw,dt,{sense=.4,tongue=0,face=null,air=null}={}){
    const h=[yaw/10,angle[1]/10,angle[2]/10],g=[look(at,d,h,0),look(at,d,h,1)],gap=at(13)[1]-at(14)[1],soft=t=>1-Math.exp(-dt/t);
    // 鼓没鼓：整张脸说了算，点位帮腔。抿嘴也会带动脸颊，整张脸认出是抿嘴就往下压
    const e=face?[face.R,face.L]:g,most=Math.max(...g),own=face?(.4*most+(e[0]+e[1])/2)*(1-.6*step(.35,.7,face.press)):.8*most,
      // 细看那路（real_read.js）也看得出「含着一口气」，两侧加起来最灵，两边一起鼓时尤其管用。air：[右, 左, 右腮毫米, 左腮毫米, 有没有谷歌的点（没有时左右差不准，只听点位和整张脸）]
      first=air?(own+AIR.k*(air[0]+air[1]))/AIR.div:own,full=mine?Math.max(0,first-mine.zero)*mine.gain:first;
    // 哪一边：头一偏，近的那边看着就像鼓得多，先按转了多少度扣掉；转得越多，左右差要越明显才算只鼓一边，不然就当两边一起鼓
    const tilt=g[0]-g[1]-AIR.turn*angle[0],loose=1+AIR.more*step(6,20,Math.abs(angle[0]));
    const diff=(air?.[4]?(tilt+AIR.side*(air[0]-air[1])+AIR.mm*(air[2]-air[3]))/AIR.wide:tilt+(face?.5*(e[0]-e[1]):0))/loose/Math.max(.5,own);lean+=soft(.08)*(diff-lean);const one=step(.32,.55,Math.abs(lean)),raw=[lean<0?full*(1-one):full,lean>0?full*(1-one):full];
    speed+=soft(.1)*((turn0?Math.hypot(...angle.map((v,i)=>v-turn0[i]))/Math.max(dt,.01):0)-speed);turn0=angle.slice();
    // 鼓着气嘴一定闭着。咧嘴笑也不算，除非整张脸很像在鼓腮——有人一鼓腮，识别模型就报「在笑」。头转得多、晃得快、舌头伸着的时候都不可信。没有整张脸作证时门槛高一些
    const ok=(1-step(1.6,3.2,gap))*(1-step(.4,.7,Math.min(d('mouthSmileLeft'),d('mouthSmileRight')))*(face?1-step(.35,.55,(e[0]+e[1])/2):1))*(1-step(16,27,Math.hypot(yaw,.8*angle[1])))*(1-step(35,80,speed))*(1-step(.05,.25,tongue)),lo=(on?.75:1)*(face?.38:.42)+.4*(.4-sense)+(air?AIR.far*step(8,20,Math.abs(angle[0])):0),hi=lo+.17;
    // 要鼓住一小会儿才算（整张脸也说在鼓时短一些），刚冒头又缩回去的不算，免得腮帮一闪一闪
    const hold=face?.15:.25;T+=dt;past.push([T,...raw.map(v=>step(lo,hi,v)*ok)]);while(past.length>1&&T-past[0][0]>hold)past.shift();
    const long=T-past[0][0]>hold-.08;p=p.map((v,s)=>v+soft(.1)*((long?Math.min(...past.map(q=>q[1+s])):0)-v));const top=Math.max(...p);on=top>(on?.22:.42);show+=soft(.07)*((on?1:0)-show);
    if(!busy&&top<.05&&gap<2&&ok>.7&&++tick%6===0){rest.push(first);if(rest.length>40)rest.shift()}
    if(busy){busy.t+=dt;if(busy.t>.35)busy.a.push([first,gap,ok]);if(busy.t>=busy.need)learn()}
    const [R,L]=p.map((v,s)=>show*v*clip(.62+.4*Math.max(0,raw[s]),.62,1.05));return {R,L,raw,ok,gap,geo:g,lean:diff,e,air,yaw:angle[0]};
  }
  // 教一次：记住你平时的读数和鼓起来的读数，以后按这个放大
  function learn(){
    const a=busy.a;busy=null;const no=why=>void(lesson={ok:false,why});if(a.length<8)return no('没看清，请正对镜头再试一次');
    if(med(a.map(o=>o[1]))>2.6)return no('嘴要闭着，把气含在嘴里');if(med(a.map(o=>o[2]))<.3)return no('请正对镜头、别笑，再试一次');
    const zero=rest.length>4?clip(med(rest),-.1,.15):0,top=med(a.map(o=>o[0]))-zero;
    // 和平时几乎没差别，就是没鼓起来
    if(top<.16)return no('没看出腮帮鼓起来，鼓大一点再试');
    mine={gain:clip(.95/top,1,LIMIT),zero};lesson={ok:true,why:'记住了'};
  }
  return {read,look,calibrate,teach(sec=2){busy={t:0,need:sec+.35,a:[]}},forget(){mine=null},get lesson(){return lesson},get teaching(){return busy&&{progress:clip(busy.t/busy.need)}},get taught(){return !!mine},
    save:()=>mine&&JSON.stringify({v:NET.id,...mine}),load(s){try{const o=JSON.parse(s);if(o.v===NET.id&&+o.gain)mine={gain:clip(+o.gain,1,LIMIT),zero:clip(+o.zero||0,-.1,.15)}}catch{}}};
}
if(typeof module!=='undefined')module.exports={makePuffRead};
