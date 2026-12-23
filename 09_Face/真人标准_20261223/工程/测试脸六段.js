// 三维测试脸的一段表演（海报图 20 用的那段）整条走一遍：六个表情的符号有没有出、多久后出。node 测试脸六段.js   环境变量 ALG=目录/ 用另一份算法；BARE=1 和公开网页一样，没有情绪模型和细看
const fs=require('fs'),vm=require('vm'),V=require('path').resolve(__dirname,'../..')+'/',R0=process.env.ALG||V+'工程/',MMF=V+'_运行/live_model.json',J=p=>JSON.parse(fs.readFileSync(p));
const MM=J(MMF),REC=J(process.env.RECF||'_tmp/miss/测试脸.json'),NAMES=['anger','contempt','disgust','fear','happy','neutral','sad','surprise'],soft=y=>{const m=Math.max(...y),e=y.map(v=>Math.exp(v-m)),z=e.reduce((a,b)=>a+b);return e.map(v=>v/z)};
const need=(f,n)=>require(R0+f)[n];
function start({live=need('live.js','makeLiveFace'),fuse=need('emotion_fuse.js','makeEmotionFuse'),real=need('real_read.js','makeRealRead'),delay=.09,tweak,opt={}}={}){
 const L=live(MM.model),E=fuse({names:L.names,order:NAMES});L.tongue=need('tongue_read.js','makeTongueRead')(J(R0+'tongue_net.json'));L.puff=need('puff_read.js','makePuffRead')(J(R0+'puff_net.json'));L.whole=need('face_read.js','makeFaceRead')(J(R0+'face_net.json'));L.real=real(J(R0+'real_net.json'));L.emotion=E;tweak&&tweak(L);
 let line=[],n=0;const feed=(i,t,each)=>{if(n++%3===0)line.push({m:REC[i-i%3].m,at:t});let more={};if(!process.env.BARE&&line.length&&line[0].at<=t-delay+1e-6){const {m,at}=line.shift();more={emo:{p:soft(m.y.slice(0,8)),va:m.y.slice(8,10)},emb:opt.fast?null:m.emb,glr:opt.noglr||opt.fast?null:m.glr,embAt:at}}
  const r=REC[i];L.observe({pts:r.pts,bs:r.bs,mat:r.mat,px:r.px,w:r.w,h:r.h,mouth:r.mouth},t,more);for(let j=0;j<2;j++){const F=L.frame(1/60);each&&each(F,L.feeling,j)}};
 L.reset();L.calibrate();E.calibrate();for(let k=0;k<150;k++)feed(k%12,-5+k/30);return {L,E,feed};
}
const {L,feed}=start(),O=[];for(let i=0;i<640;i++)feed(i,i/30,F=>O.push({...F.face.fx}));
for(const [k,n,a,b] of [['皱眉→怒筋','vein',0,140],['大哭→眼泪','tear',135,195],['震惊→吓青','blue',185,240],['挤眼→><','gtL',590,640],['单眼吐舌→舌','tg',290,335],['大笑→弯眼','joyL',540,590]]){let s=-1,e=-1;for(let i=2*a;i<2*b;i++)if(O[i][n]>.3){if(s<0)s=i;e=i}console.log(k,s<0?'没有':`${(s/2)|0}–${(e/2)|0} 帧（${((s/2-a)/30).toFixed(2)} 秒后）`)}
