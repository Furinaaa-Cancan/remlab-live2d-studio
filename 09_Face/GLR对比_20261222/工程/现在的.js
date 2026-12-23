// 现在的识别：把录好的 MediaPipe 结果按实时顺序喂给 live.js，记下每帧 26 个动作。node 现在的.js 名 输入.json 输出.json
const fs=require('fs'),path=require('path'),V=path.resolve(__dirname,'../..')+'/',M=JSON.parse(fs.readFileSync(V+'_运行/live_model.json')).model,{makeLiveFace}=require(process.env.LIVE||V+'工程/live.js'),{makeTongueRead}=require(V+'工程/tongue_read.js'),NET=JSON.parse(fs.readFileSync(V+'工程/tongue_net.json'));
const [,,inp,out]=process.argv,R=JSON.parse(fs.readFileSync(inp)),L=makeLiveFace(M);if(R.find(r=>r&&r.mouth))L.tongue=makeTongueRead(NET);L.calibrate(1.4);const o=[];
R.forEach((r,i)=>{if(r&&r.mouth&&r.mouth.b)r.mouth.rgba=Buffer.from(r.mouth.b,'base64');L.observe(r,i/30);const a=L.actions;o.push({a:L.names.map(k=>+a[k].toFixed(4)),t:L.info.tongue?+L.info.tongue.out.toFixed(3):0})});
fs.writeFileSync(out,JSON.stringify({names:L.names,rows:o}));console.log(out.split('/').pop(),o.length);
