const fs=require('fs'),vm=require('vm');
const raw=JSON.parse(fs.readFileSync(process.argv[2]));
function load(f){const c={Math,Number,Object,Array,JSON};vm.createContext(c);vm.runInContext(fs.readFileSync(f,'utf8')+';this.T=Tracking',c);return c.T}
function result(f){if(!f.lm)return {faceLandmarks:[]};const L=[];for(let i=0;i<f.lm.length;i+=3)L.push({x:f.lm[i],y:f.lm[i+1],z:f.lm[i+2]});
 return {faceLandmarks:[L],faceBlendshapes:[{categories:f.bs.map(([n,s])=>({categoryName:n,score:s}))}],facialTransformationMatrixes:[{data:f.m}]}}
for(const v of process.argv.slice(3)){const tr=load(v).create({aspect:raw.w/raw.h});let on=false,ev=[];
 for(const f of raw.frames){const r=tr.update(result(f),f.t);const b=r?r.face.blink:0;if(!on&&b>.6){on=true;ev.push((f.t/1000).toFixed(2))}else if(on&&b<.3)on=false}
 console.log(v,ev.join(' '))}
