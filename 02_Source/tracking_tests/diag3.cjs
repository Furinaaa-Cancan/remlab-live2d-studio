const fs=require('fs'),vm=require('vm');
const [,,rawFile,file]=process.argv;const raw=JSON.parse(fs.readFileSync(rawFile));
const res=f=>{if(!f.lm)return{faceLandmarks:[]};const L=[];for(let i=0;i<f.lm.length;i+=3)L.push({x:f.lm[i],y:f.lm[i+1],z:f.lm[i+2]});
 return{faceLandmarks:[L],faceBlendshapes:[{categories:f.bs.map(([n,s])=>({categoryName:n,score:s}))}],facialTransformationMatrixes:[{data:f.m}]}};
const c={Math,Number,Object,Array,JSON};vm.createContext(c);vm.runInContext(fs.readFileSync(file,'utf8')+';this.T=Tracking',c);
const tr=c.T.create({aspect:raw.w/raw.h});const o=[];
for(const f of raw.frames){const r=tr.update(res(f),f.t);if(r&&f.lm){const b=Object.fromEntries(f.bs);const D=tr.debug();
 o.push({t:f.t/1000,bl:r.face.blink,laugh:D.target.laugh,smile:(b.mouthSmileLeft+b.mouthSmileRight)/2,sq:(b.eyeSquintLeft+b.eyeSquintRight)/2,p:r.pitch,
 bs:(b.eyeBlinkLeft+b.eyeBlinkRight)/2,ear:(D.raw.earL/D.off.earL+D.raw.earR/D.off.earR)/2})}}
let n=0;
for(let i=3;i<o.length-3;i++){const x=o[i];if(!(x.bl>.25&&x.bl<.75))continue;
 const near=o.slice(i-4,i+5).some(y=>y.bl>.9);if(near)continue;n++;
 console.log(x.t.toFixed(2),'bl',x.bl.toFixed(2),'bs',x.bs.toFixed(2),'ear',x.ear.toFixed(2),'smile',x.smile.toFixed(2),'sq',x.sq.toFixed(2),'laugh',x.laugh.toFixed(2),'pitch',x.p.toFixed(1))}
console.log('lingering',n);
