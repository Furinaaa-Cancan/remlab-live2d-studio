const fs=require('fs'),vm=require('vm');
const [,,rawFile,...files]=process.argv;const raw=JSON.parse(fs.readFileSync(rawFile));
const res=f=>{if(!f.lm)return{faceLandmarks:[]};const L=[];for(let i=0;i<f.lm.length;i+=3)L.push({x:f.lm[i],y:f.lm[i+1],z:f.lm[i+2]});
 return{faceLandmarks:[L],faceBlendshapes:[{categories:f.bs.map(([n,s])=>({categoryName:n,score:s}))}],facialTransformationMatrixes:[{data:f.m}]}};
const q=(a,p)=>{a=a.slice().sort((x,y)=>x-y);return a[Math.floor(p*(a.length-1))]};
for(const file of files){
 const c={Math,Number,Object,Array,JSON};vm.createContext(c);vm.runInContext(fs.readFileSync(file,'utf8')+';this.T=Tracking',c);
 const tr=c.T.create({aspect:raw.w/raw.h});const o=[];
 for(const f of raw.frames){const r=tr.update(res(f),f.t);if(r)o.push({t:f.t/1000,...r.face})}
 const r=o.slice(50),m=r.map(x=>x.mouth);
 let wk=[],on=false,st=0;for(const x of r){if(!on&&x.wink>.5){on=true;st=x.t}else if(on&&x.wink<.2){on=false;wk.push(`${st.toFixed(2)}(${Math.round((x.t-st)*1000)}ms)`)}}
 const half=r.filter(x=>x.blink>.25&&x.blink<.75).length;
 const dm=m.slice(1).map((x,i)=>Math.abs(x-m[i]));
 console.log(file.padEnd(16),'mouth p50/75/90',[.5,.75,.9].map(p=>q(m,p).toFixed(2)).join('/'),' mouth step mean',(dm.reduce((a,b)=>a+b)/dm.length).toFixed(3),' half-closed frames',half,' winks',wk.join(' ')||'-');
}
