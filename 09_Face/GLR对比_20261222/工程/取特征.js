// 用改前的 live.js 跑一遍，把每帧 68 个点相对平静脸的位移、头的角度、52 个读数、动作存下来，给「左右差」学习用。node 取特征.js 输入 输出 [校准起 止]
const fs=require('fs'),path=require('path'),V=path.resolve(__dirname,'../..')+'/',M=JSON.parse(fs.readFileSync(V+'_运行/live_model.json')).model,{makeLiveFace}=require(V+'GLR对比_20261222/改前备份/live_改前.js');
const [,,inp,out,ca,cb]=process.argv,R=JSON.parse(fs.readFileSync(inp)),L=makeLiveFace(M);L.calibrate(1.4);if(ca!=null){const a=+ca,b=+cb;for(let k=0;k<150;k++)L.observe(R[a+k%(b-a)],-5+k/30)}
const o=[];let names=null;R.forEach((r,i)=>{L.observe(r,i/30);const f=L.frame(1/60),I=L.info,a=L.actions;if(r&&!names)names=Object.keys(r.bs);o.push(r&&I.D?{D:Array.from(I.D,v=>+v.toFixed(3)),h:f.head.map(v=>+v.toFixed(2)),a:I.angle?I.angle:null,b:names.map(n=>r.bs[n]),x:L.names.map(n=>+a[n].toFixed(3))}:null)});
fs.writeFileSync(out,JSON.stringify({names,act:L.names,rows:o}));
