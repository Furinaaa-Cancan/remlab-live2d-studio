// 肩、手和头共用领口局部坐标，躯干按胸腰的投影决定弯曲。
const $=q=>document.querySelector(q);
const model=JSON.parse($('#model').textContent);
$('#model').remove();
const stage=$('#stage');
const canvas=stage?stage.querySelector('canvas'):$('canvas'),seek=$('#seek'),sound=$('#sound'),play=$('#play');
const gl=canvas.getContext('webgl2',{alpha:!!stage,premultipliedAlpha:true,depth:false,antialias:true});
const meshes=new Map(), byName=new Map();
const frames=model.poses.length, audio=model.sound?new Audio(model.sound):new Audio();
const stops=[['横扫',61],['抬臂',90],['比 V',132],['屈肘',153],['点指',239],['贴脸',317],['双拳',419],['张手',495],['收拳',598]];
let face,hands,program,loc,flow,playing=true,ready=false,index=0,mode=model.gloveRig?'neutral':'auto',zoom=false;
let speed=1,lastTime=0,pos=0,drag=null,release=null,live=true;
let pinned=false,audible=false;
const controls=[
 ['风动与衣料','wind','风力',0,150,100],
 ['风动与衣料','bounce','回弹',0,160,100],
 ['风动与衣料','hair','发丝摆幅',0,140,100],
 ['风动与衣料','ribbon','缎带摆幅',0,130,100],
 ['风动与衣料','cloth','衣料摆幅',0,140,100],
 ['头部姿态','yaw','左右转头',-30,30,0,'°'],
 ['头部姿态','pitch','抬头低头',-30,30,0,'°'],
 ['头部姿态','roll','歪头',-15,15,0,'°'],
 ['面部细节','gazeX','视线左右',-100,100,0],
 ['面部细节','gazeY','视线上下',-100,100,0],
 ['面部细节','blink','闭眼',0,100,0],
 ['面部细节','mouth','嘴巴开合',-100,100,0],
 ['面部细节','jelly','果冻眼',0,150,100]
].map(([group,key,label,min,max,initial,unit='%'])=>({group,key,label,min,max,default:initial,unit,step:1}));
const defaults=Object.freeze(Object.fromEntries(controls.map(c=>[c.key,c.default])));
let params=defaults;
function setParam(key,value){
 const c=controls.find(c=>c.key===key);
 if(!c||!Number.isFinite(+value))return;
 const v=Math.max(c.min,Math.min(c.max,Math.round(value)));
 if(v===params[key])return;
 params=Object.freeze({...params,[key]:v});
 breeze=params.wind/100;
}
function resetParams(){
 params=defaults;breeze=params.wind/100;
}
const clampAngle=a=>Math.max(-30,Math.min(30,a));
// A live face (camera tracking) replaces the frame's head angles. The
// sliders stay additive so the user can still trim an offset.
let tracked=null,trackClock=0,trackGaze=[0,0];
function faceAngles(x,y){
 if(tracked)return [clampAngle(tracked.yaw+params.yaw),clampAngle(tracked.pitch+params.pitch)];
 return [clampAngle(x+params.yaw),clampAngle(y+params.pitch)];
}

let crop,armDrag,liveGloves,skins,headPointer=null,wrists=[];
let surface,facePoints=null,faceGuide=null,wideArms=false;
const torso=typeof TorsoTracking==='undefined'?null:TorsoTracking.create();
let bodyFrame=null;
function resetBody(){
 torso?.reset();bodyFrame=null;
}
function followBody(n,now){
 if(!tracked||!torso?.calibrated)return null;
 const motion=torso.sample(now);
 if(!motion.confidence)return null;
 // Compose at the collar, not at the top left of the artwork. The head,
 // sockets, spring supports and gloves must all inherit this same root.
 const base=model.root[n],[a,b]=base,{x,y,roll,turn,scale,lean}=motion;
 const c=scale*Math.cos(roll),s=scale*Math.sin(roll),A=a*c-b*s,B=a*s+b*c;
 const root=[A,B,0,-B,A,0,
   base[6]+x+483*(a-A)-641*(b-B),base[7]+y+483*(b-B)+641*(a-A),1];
 const spine=model.spine[n].slice();
 spine[0]+=.45*lean;spine[2]+=lean;
 return {n,root,spine,turn:Math.max(-.39,Math.min(.39,model.turn[n]+turn)),
   pose:{...motion,rootRoll:Math.atan2(B,A)}};
}
let breeze=1,calm=false,world,substeps=0,previousDrive,interacting=false;
const speech=stage&&document.querySelector('#b-voice')
 ? voicePlayer(model.lines)
 : null;
const vertex=`#version 300 es
in vec2 p00,p10,p01,p11,uv,offset;
uniform vec4 crop,head;
uniform vec2 factor;
uniform mat3 bone,root;
uniform vec4 spine;
uniform float garment,turn;
uniform float part,draft;
out vec2 tex,world;
${Elbow.shader}
void main(){
 vec2 xy=mix(mix(p00,p10,factor.x),mix(p01,p11,factor.x),factor.y)+offset;
 // Drift the loose front strands together. Fade to zero at the hairline,
 // outer clips and lower ends without amplifying their independent curls.
 if(draft!=0.){
   float loose=smoothstep(206.,394.,xy.y)*(1.-smoothstep(421.,514.,xy.y));
   xy.x+=draft*loose*(1.-smoothstep(73.,170.,abs(xy.x-482.)));
 }
 if(part>0.5){
   hem=vec3(0.);
   float follow=part>1.5?1.-smoothstep(454.,860.,xy.y):1.;
   vec2 v=xy-vec2(483.,531.);
   vec2 spin=mat2(head.x,head.y,-head.y,head.x)*v;
   xy+=follow*(spin-v+head.zw);
 }else xy=ElbowSkin(xy,bone);
 tex=uv;world=part>0.5?xy:hinge;
 vec2 scene=(root*vec3(xy,1.)).xy;
 if(garment>0.){
   // Interpolate camera-space bending along the spine. Keep the shoulders
   // and gold brooch rigid in the upper frame, and let the belt turn below.
   float waist=smoothstep(795.,1000.,xy.y);
   float mid=smoothstep(691.,805.,xy.y)*(1.-waist);
   float dx=xy.x-483.;
   float shape=clamp(1.-dx*dx/42000.,0.,1.);
   // Along the inside of the armpit use the exact same bend as the
   // garment; fade it to zero at the outer mobile shoulder and sleeve.
   float link=garment>1.5?smoothstep(270.,321.,min(xy.x,963.-xy.x)):garment;
   scene+=link*(mid*spine.xy+waist*spine.zw);
   scene.x+=link*(mid+.66*waist)*(turn*24.*shape-.42*turn*turn*dx);
   scene.y+=link*waist*clamp((spine.z-spine.x)*.0028,-.085,.085)*(-dx);
 }
 gl_Position=vec4(((scene-crop.xy)/crop.zw-.5)*vec2(2.,-2.),0.,1.);
}`;
const fragment=`#version 300 es
precision highp float;
out vec4 frag;
uniform sampler2D img;
in vec2 tex,world;
uniform int skin;
uniform vec3 sleevePlane;
uniform vec4 sockets[2];
${Elbow.lining}
void main(){
 vec4 base=SleeveLining(texture(img,tex));
 float depth=dot(sleevePlane,vec3(world,1.));
 float edge=max(.6,fwidth(depth)*.65);
 float cover=smoothstep(-edge,edge,depth);
 base*=cover;
 if(skin==0){frag=base;return;}
 float x=min(world.x,963.-world.x);
 if((skin==1 && x>382.)||world.y<544.)discard;
 vec4 a=(skin==3||(skin==1&&world.x<481.))?sockets[1]:sockets[0];
 vec2 ray=a.zw-a.xy;
 float t=clamp(dot(world-a.xy,ray)/dot(ray,ray),0.,1.);
 float width=mix(37.,43.,t);
 float arm=width-distance(world,a.xy+ray*t);
 float rest=(base.a*255.-128.)*.25;
 // Positive-inside SDFs. Their smooth maximum yields a single skin surface
 // along both sides of the root even when the sleeve swings past horizontal.
 float k=21.;
 float h=clamp(.5+.5*(arm-rest)/k,0.,1.);
 float d=mix(rest,arm,h)+k*h*(1.-h);
 if(skin>=2){d=arm;h=1.;}
 float aa=clamp(.6*fwidth(d),.56,1.9);
 float alpha=smoothstep(-aa,aa,d)*(1.-smoothstep(364.,381.,x))*smoothstep(544.,607.,world.y);
 if(skin>=2)alpha=smoothstep(-aa,aa,d)*smoothstep(.12,.35,t);
 vec3 tissue=base.rgb/max(.1,base.a);
 vec3 light=mix(vec3(1.,.925,.892),vec3(.99,.831,.789),t*t*.84);
 light-=vec3(.012,.064,.065)*(1.-smoothstep(2.,24.,arm));
 vec3 col=mix(tissue,light,h);
 vec3 ink=mix(vec3(.33,.137,.118),vec3(.48,.24,.21),t);
 col=mix(ink,col,smoothstep(2.-aa,2.+aa,d));
 frag=vec4(col*alpha,alpha)*cover;
}`;

function setup(){
 if(!gl)throw Error('需要开启 WebGL 2 才能预览手势舞');
 const p=gl.createProgram();
 for(const [type,src] of [[gl.VERTEX_SHADER,vertex],[gl.FRAGMENT_SHADER,fragment]]){
   const sh=gl.createShader(type);gl.shaderSource(sh,src);gl.compileShader(sh);
   if(!gl.getShaderParameter(sh,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(sh));
   gl.attachShader(p,sh);
 }
 ['p00','p10','p01','p11','uv','offset'].forEach((n,i)=>gl.bindAttribLocation(p,i,n));
 gl.linkProgram(p);
 if(!gl.getProgramParameter(p,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(p));
 gl.useProgram(p);
 gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL,true);
 gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE_MINUS_SRC_ALPHA);
 for(let j=0;j<5;j++) gl.enableVertexAttribArray(j);
 loc=Object.fromEntries(['img','crop','head','factor','bone','part','draft','skin','sockets[0]','root','spine','turn','garment','sleevePlane'].map(n=>[n,gl.getUniformLocation(p,n)]));
 gl.uniform1i(loc.img,0);
 gl.uniform3f(loc.sleevePlane,0,0,1);
 return p;
}
const identity=[1,0,0,0,1,0,0,0,1];
function bone(a,b,p,q,width){
 const x=b[0]-a[0],y=b[1]-a[1],u=q[0]-p[0],v=q[1]-p[1];
 const r=Math.hypot(x,y),l=Math.max(1,Math.hypot(u,v)),k=width*r/l;
 const A=(u*x+k*v*y)/(r*r), B=(v*x-k*u*y)/(r*r);
 const C=(u*y-k*v*x)/(r*r), D=(v*y+k*u*x)/(r*r);
 return [A,B,0,C,D,0,p[0]-A*a[0]-C*a[1],p[1]-B*a[0]-D*a[1],1];
}

function drive(n,shift,arms=model.arms[n],root=model.root[n]){
 const base=shift||model.poses[n];
 const [x,y]=faceAngles(base[0],base[1]);
 const dx=root[0]*483+root[3]*641+root[6]-483;
 const dy=root[1]*483+root[4]*641+root[7]-641;
 // A point on each broad sleeve, in the moving torso's frame. This
 // includes live IK while ignoring pure camera or body translation.
 const source=[(x+dx*.109)/30,(y-dy*.13)/30];
 for(const [ex,ey,wx,wy] of arms)source.push(.22*ex+.78*wx,.22*ey+.78*wy);
 // Convert the physical support motion (in drawing pixels) separately
 // from the face angles. A body lean moves the hair even on a frontal pose.
 source.push(dx-198*root[3]+x*1.12,dy+153*root[1]);
 return source;
}
// Offline export can seek to any frame. In the player the wind clock keeps
// running independently of the music, even while both hands are held.
// Solve the two endpoints on the same clock. Mixing the displacement after
// the spring limits keeps the wind slider responsive during fast turns.
// The still endpoint retains inertia from the very same head and arm motion.
const fullWind=controls.find(c=>c.key==='wind').max/100;
function airPair(){
 const still=new Silks.World(),gust=new Silks.World();
 still.breeze=0;gust.breeze=fullWind;
 return {still,gust};
}
function sampleAir(system,force){
 const still=system.still.values,gust=system.gust.values;
 const t=force/fullWind;
 const blend=t*(1+.30*(1-t));
 const out={};
 for(const key in gust)out[key]=still[key]+blend*(gust[key]-still[key]);
 // Shared sweep of fringe and its cast shadow. The hairline stays pinned.
 out.draft=8*force*out.fringe;
 return out;
}
function stepAir(system,a,b,count){
 // Sample the air swept by each sleeve near the left and right loose strands.
 // Integrate displacement over actual elapsed time, not a count of events.
 const wake=[0,0,0,0];
 for(let i=2;i<=4;i+=2){
   const x=.5*(b[i]+a[i]),y=.5*(b[i+1]+a[i+1]);
   const dx=b[i]-a[i],dy=b[i+1]-a[i+1];
   const vx=Math.tanh(dx*120/(count*620)),vy=Math.tanh(dy*120/(count*720));
   for(let j=0;j<4;j+=2){
     const d=(x-(j?720:242))/306;
     const falloff=Math.exp(-d*d-((y-716)/414)**2);
     wake[j]+=falloff*(vx+(j?1:-1)*.22*Math.abs(vy));
     wake[j+1]+=falloff*vy;
   }
 }
 const dx=(b[6]-a[6])/count,dy=(b[7]-a[7])/count;
 for(let k=1;k<=count;k++){
   const f=k/count;
   const x=a[0]+(b[0]-a[0])*f,y=a[1]+(b[1]-a[1])*f;
   system.still.step(x,y,0,1,wake,dx,dy,params.bounce/100);
   system.gust.step(x,y,fullWind,1,wake,dx,dy,params.bounce/100);
 }
}
function preRoll(){
 const system=airPair(),p=drive(0);
 stepAir(system,p,p,200);
 return system;
}
function dynamics(){
 const system=preRoll();
 return model.poses.map((_,n)=>{
   stepAir(system,drive(Math.max(0,n-1)),drive(n),2);
   return sampleAir(system,breeze);
 });
}
function setPoseDrive(n){
 // Keep the gust phase and spring velocities through scrubbing. Switching
 // poses is a cut, so it must not produce a spike in the sleeve velocity.
 previousDrive=drive(n);
 if(!world){
   world=airPair();
   stepAir(world,previousDrive,previousDrive,200);
 }
}
function floatAir(n,shift,dt){
 substeps+=dt*120;
 const count=Math.floor(substeps);
 if(!count)return false;
 const root=bodyFrame?.root??model.root[n];
 const arms=armDrag.active?armDrag.frame(n,crop,root):model.arms[n];
 const next=drive(n,shift,arms,root);
 stepAir(world,previousDrive,next,count);
 previousDrive=next;substeps-=count;
 return true;
}
function render(n,expr=mode,near=zoom,shift=null,thumbnail=null){
 if(!ready)return;
 const [ax,ay,spin,tx,ty]=model.poses[n];
 const current=thumbnail?defaults:params;
 // A tracked angle is in screen space. Cancel the body's rotation and
 // discard the dance frame's local head tilt and sway while tracking.
 const capture=tracked&&!thumbnail,body=capture&&bodyFrame?.n===n?bodyFrame:null;
 const root=body?.root??model.root[n];
 const roll=capture?(tracked.roll+current.roll)*Math.PI/180-Math.atan2(root[1],root[0])
                   :spin+current.roll*Math.PI/180;
 if(body)body.pose.faceCenter=[483+121*Math.sin(roll),531-121*Math.cos(roll)];
 const [x,y]=thumbnail?[ax,ay]:faceAngles(shift?shift[0]:ax,shift?shift[1]:ay);
 // Contact uses an expression-independent projection. A blink in response
 // to a touch must not move its own trigger zone.
 const contactPoints=capture&&liveGloves?surface.project(x,y,roll):null;
 const u=1+x/30,v=1-y/30,col=Math.min(1,Math.floor(u)),row=Math.min(1,Math.floor(v)),a=row*3+col;
 const ids=[a,a+1,a+3,a+4], ratio=thumbnail?1.25:canvas.width/canvas.height;
 // A fixed wide shot accommodates the full arm span without changing
 // camera scale mid-gesture. Keep the lower crop at the artwork hem.
 const wide=wideArms&&surface&&!near&&!thumbnail;
 const h=near?697:wide?Math.max(1510,2490/ratio):1240;
 const faceX=root[0]*483+root[3]*410+root[6];
 const faceY=root[1]*483+root[4]*410+root[7];
 crop=[(near?faceX:481)-ratio*h/2,near?faceY-344:1130-h,ratio*h,h];
 const arms=thumbnail?model.arms[n]:armDrag.frame(n,crop,root);
 if(stage&&!thumbnail){
   wrists=arms.map(([,,x,y])=>[(root[0]*x+root[3]*y+root[6]-crop[0])/crop[2],
                                (root[1]*x+root[4]*y+root[7]-crop[1])/crop[3]]);
 }
 const air=live&&!thumbnail?sampleAir(world,calm?0:breeze):flow[n];
 // Keep fine curls linear and put the extra high-end travel in the shared
 // sweep. Increasing each curl separately would fold the narrow tips.
 const draft=air.draft*(current.hair/100)**2;
 const [r,g,b]=[251,246,239];
 gl.viewport(0,0,thumbnail?.w||canvas.width,thumbnail?.h||canvas.height);
 if(stage)gl.clearColor(0,0,0,0);else gl.clearColor(r/255,g/255,b/255,1);
 gl.clear(gl.COLOR_BUFFER_BIT);
 gl.useProgram(program);
 gl.uniform4fv(loc.crop,crop);
 gl.uniformMatrix3fv(loc.root,false,root);
 gl.uniform4fv(loc.spine,body?.spine??model.spine[n]);
 gl.uniform1f(loc.turn,body?.turn??model.turn[n]);
 gl.uniform2f(loc.factor,u-col,v-row);
 const head=[Math.cos(roll),Math.sin(roll),capture?0:tx,capture?0:ty];
 gl.uniform4fv(loc.head,head);
 if(stage&&!thumbnail){
   if(tracked){
     // Gaze rides on the tuning sliders; the lagged copy drives the
     // jelly-eye highlight so a quick glance still leaves an overshoot.
     const live={...tracked.face,clock:trackClock,
       touch:contactPoints&&surface.touch.sample(contactPoints,arms,armDrag.cameraGoal,performance.now()),
       lagX:(trackGaze[0]-tracked.gazeX)*.095,lagY:(trackGaze[1]-tracked.gazeY)*.057};
     const tune={...current,gazeX:current.gazeX+tracked.gazeX,gazeY:current.gazeY+tracked.gazeY};
     face.update(n,'live',x,y,null,tune,null,live);
   }else{
     const talking=speech?.sample();
     face.update(n,talking&&expr==='auto'?'neutral':expr,x,y,attention.sample,current,talking);
   }
 }
 else face.update(n,expr,x,y);
 if(surface&&!thumbnail){
   facePoints=surface.project(x,y,roll,capture?0:tx,capture?0:ty,face.landmarks);
   faceGuide?.(facePoints,root,crop);
 }
 function paint(name,matrix=identity,front=0,shape=null,bend=null,twist=0){
   Elbow.bind(gl,program,name,air,current.cloth/100,shape,bend,twist);
   gl.uniform1i(loc.skin,front?1+front:name==="肩部"?1:0);
   const layer=byName.get(name);
   const {texture,points,step,mesh,scope}=layer;
   const headPart=scope==='outfit'?0:((name==='长发'||name==='缎带')?2:1);
   gl.uniform1f(loc.garment,name==='上身'?1:name==='肩部'&&!front?2:headPart===2?.32:0);
   gl.uniform1f(loc.draft,scope==='hair'&&headPart===1&&name!=='头饰'?draft:0);
   gl.uniform1f(loc.part,headPart);gl.uniformMatrix3fv(loc.bone,false,matrix);
   if(layer.flow){
     const gain=(name==='上身'?current.cloth:name==='缎带'?current.ribbon:current.hair)/100;
     layer.flow(air,gain,layer.bend&&(
       offsets=>layer.bend(offsets,ids,u-col,v-row,head,arms,model.anchors,depths)));
   }
   else {gl.disableVertexAttribArray(5);gl.vertexAttrib2f(5,0,0)}
   gl.bindTexture(gl.TEXTURE_2D,face.get(name)||texture);
   gl.bindBuffer(gl.ARRAY_BUFFER,points);
   for(let i=0;i<4;i++)gl.vertexAttribPointer(i,2,gl.FLOAT,false,0,step*ids[i]);
   gl.bindBuffer(gl.ARRAY_BUFFER,mesh.uv);gl.vertexAttribPointer(4,2,gl.FLOAT,false,0,0);
   gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,mesh.idx);gl.drawElements(gl.TRIANGLES,mesh.count,mesh.type,0);
 }
 // Bind the same two anchors to both the moving sleeve and its skin.
 const joints=arms.map(([ex,ey],s)=>{
   const [A,,E]=model.anchors[s];
   const m=bone(A,E,A,[ex,ey],1), x=s?294:669;
   return [...A, m[0]*x+m[3]*759+m[6],m[1]*x+m[4]*759+m[7]];
 });
 gl.uniform4fv(loc['sockets[0]'],joints.flat());
 const across=[arms[0][0]<model.anchors[0][0][0],arms[1][0]>model.anchors[1][0][0]];
 const top=thumbnail||armDrag.front<0?Number(arms[0][5]>=arms[1][5]):armDrag.front;
 const order=[1-top,top];
 const behind=s=>!thumbnail&&armDrag.behindHead(s);
 const depths=arms.map((arm,s)=>behind(s)?{upper:0,lower:0}:
   HairContact.depth(arm,model.anchors[s][0],s?-1:1));
 function limb(s,upper,cloth=true,glove=false){
   const suffix=s?'L':'R';
   const [A,,E,,W]=model.anchors[s];
   const [ex,ey,wx,wy,scale,z]=arms[s];
   const elbow=[ex,ey],wrist=[wx,wy];
   const joints=!thumbnail&&liveGloves&&armDrag.joints(s);
   const bend=Elbow.curve(model.anchors[s],elbow,wrist);
   if(upper){
     Elbow.textile(gl,joints,()=>paint(upper+suffix,bone(A,E,A,elbow,1),0,null,bend));
     return;
   }
   const span=Math.max(1,Math.hypot(wx-ex,wy-ey)),rest=Math.hypot(W[0]-E[0],W[1]-E[1]);
   const facing=joints?(armDrag.facing(s)??Math.sqrt(Math.max(0,1-(span/rest)**2))):0;
   const shape=joints?Elbow.profile(rest,span,facing):null;
   const breadth=shape?.breadth??(.96+Math.max(-.04,Math.min(.13,(.69-z)*.45)));
   const mat=bone(E,W,elbow,wrist,breadth);
   if(cloth){
     Elbow.textile(gl,joints,()=>{
       const twist=thumbnail?0:armDrag.twist(s);
       paint('宽袖'+suffix,mat,0,shape,bend,twist);
       paint('袖口'+suffix,mat,0,shape,bend,twist);
     });
   }
   if(!glove)return;
   if(joints){
     // The glove clips against the painted edge using its local tangent.
     const k=rest*shape.tip/span;
     const edge=shape.blend?bone(E,W,[wx+(ex-wx)*k,wy+(ey-wy)*k],wrist,breadth):mat;
     liveGloves.draw(s,skins[s].deform(joints),wx,wy,crop,root,edge);
   }else{
     hands.draw(s,n,wx,wy,scale,crop,thumbnail?root:armDrag.gloveRoot(s),mat,thumbnail?0:armDrag.turn(s));
   }
 }
 function upperSleeve(s){
   // Keep lining, skin and folded lip together on whichever side of
   // the hair the arm occupies. The red lining belongs behind the skin.
   limb(s,'上臂内衬');
   paint('肩部',identity,s+1);
   limb(s,'上臂');
 }
 for(const [name] of byName){
   if(name==='肩部')continue;
   if(name==='上身'){
     // The rear lip wraps behind the skin, the folded front lip over it.
     for(const s of order)if(!across[s]&&depths[s].upper<1)limb(s,'上臂内衬');
     paint('肩部');
     for(const s of order)if(!across[s]&&depths[s].upper<1)limb(s,'上臂');
   }
   if(name==='长发')for(const s of order){
     // The shoulder seam only selects the bodice underlay. It must
     // never flip a whole lock behind the upper arm in a single frame.
     if(across[s]&&depths[s].upper<1)upperSleeve(s);
     if(depths[s].lower<1)limb(s,false,true,behind(s));
   }
   if(!/^(上臂|宽袖|袖口)/.test(name))paint(name);
 }
 // Transitioning cloth already has an opaque backing below the hair.
 // Draw the glove exactly once, keeping raised hands in front of the face.
 for(const s of order)if(!behind(s)){
   const {upper,lower}=depths[s];
   const [ex,ey,wx,wy]=arms[s],sign=s?-1:1;
   if(upper>0){
     if(upper<1)gl.uniform3fv(loc.sleevePlane,HairContact.plane(model.anchors[s][0],[ex,ey],upper,sign));
     upperSleeve(s);
     if(upper<1)gl.uniform3f(loc.sleevePlane,0,0,1);
   }
   if(lower>0&&lower<1)gl.uniform3fv(loc.sleevePlane,HairContact.plane([ex,ey],[wx,wy],lower,sign));
   limb(s,false,lower>0,true);
   if(lower>0&&lower<1)gl.uniform3f(loc.sleevePlane,0,0,1);
 }
}
function label(n){
 if(n<50)return '起手';
 if(n<116)return '挥臂';
 if(n<153||n>=339&&n<373)return '双手比 V';
 if(n<263)return '胸前点指';
 if(n<339)return '抬袖贴脸';
 if(n<480)return '双拳托腮';
 if(n<576)return '张开手掌';
 return '收拳';
}
function show(n,adjust){
 index=n;
 if(stage){render(n,mode,zoom,adjust);return}
 seek.value=n;
 $('#time').textContent=(n/60).toFixed(2)+' / 10.58 s';
 $('#beat').textContent=label(n);
 for(const b of $('#beats').children)b.setAttribute('aria-pressed',String(+b.value===n));
 render(n,mode,zoom,adjust);
}
function setPlaying(on){
 if(on)speech?.stop();
 if(on)armDrag.unpin();
 playing=on; lastTime=performance.now();
 if(!stage)play.textContent=on?'暂停':'播放';
 if(on&&audible)music(true);
 else audio.pause();
}
function music(on){
 audible=on;
 if(!stage){sound.setAttribute('aria-pressed',String(on));sound.textContent=on?'关声音':'开声音'}
 if(on&&playing&&!armDrag.active){
   audio.currentTime=pos/60;audio.playbackRate=speed;
   audio.play().catch(e=>{if(e.name!=='AbortError')music(false)});
 }else audio.pause();
}
function jump(n){
 canvas.classList.remove("holding","target");
 armDrag.reset();drag=null;headPointer=null;release=null;interacting=false;
 setPlaying(false);pos=n;setPoseDrive(n);show(n);
}
// In the gallery, follow the pointer with the eyes only. The full head turn
// remains an explicit gesture and playback keeps the recorded eye performance.
const attention={x:0,y:0,gx:0,gy:0,expires:0,at:-1,sample:null,time:0};
function lookAt(e){
 if(!stage||!ready)return;
 const r=canvas.getBoundingClientRect(),m=model.root[index];
 const x=(e.clientX-r.left)/r.width*crop[2]+crop[0]-(483*m[0]+415*m[3]+m[6]);
 const y=(e.clientY-r.top)/r.height*crop[3]+crop[1]-(483*m[1]+415*m[4]+m[7]);
 attention.gx=3.35*Math.tanh(x/295);
 attention.gy=1.90*Math.tanh(y/238);
 attention.expires=performance.now()+1250;
}
function idleLook(now,dt){
 const a=attention;
 if(playing&&!armDrag.active||matchMedia('(prefers-reduced-motion: reduce)').matches){
   a.sample=null;a.at=-1;a.time=0;return;
 }
 const k=1-Math.exp(-dt*12),recent=now<a.expires;
 a.x+=((recent?a.gx:0)-a.x)*k;
 a.y+=((recent?a.gy:0)-a.y)*k;
 a.time+=dt;
 // Two slightly irregular blinks with a faster downstroke than upstroke.
 const phase=a.time%10.8;
 const t=phase<5?phase-3.58:phase-8.93;
 const blink=Math.max(0,1-Math.abs(t)/(t<0?.084:.154));
 const at=Math.floor(a.time*(blink?60:24));
 if(at!==a.at){
   a.at=at;a.sample={dx:a.x,dy:a.y,blink:blink*blink*(3-2*blink),phase:a.time};
 }
}
let renderedSample=null;
function tick(now){
 if(!live)return;
 requestAnimationFrame(tick);
 if(document.hidden){lastTime=now;return}
 // Facecap receives one new pose per camera frame. Skip duplicate draws
 // and texture uploads, keeping wind and cloth moving through camera gaps.
 // Playback and pointer interaction keep the display's full refresh rate.
 if(!playing&&!drag&&!release&&!armDrag.active&&!interacting&&document.getElementById('cam')){
   if(!bodyFrame&&tracked===renderedSample&&now-lastTime<(tracked?50:32))return;
 }
 renderedSample=tracked;
 const dt=Math.min(.25,Math.max(0,now-lastTime)/1000);lastTime=now;
 if(interacting&&!armDrag.active){
   interacting=false;
   if(playing&&audible)music(true);
 }else if(playing&&!armDrag.active){
   if(!audio.paused&&audio.readyState>=2)pos=(audio.currentTime*60)%frames;
   else pos=(pos+dt*60*speed)%frames;
 }
 const n=Math.min(frames-1,Math.floor(pos));
 let h=drag;
 if(release){
   const f=Math.min(1,(now-release.time)/290),k=f*f*(3-2*f);
   h=release.from.map((a,i)=>a+(model.poses[n][i]-a)*k);
   if(f===1)release=null;
 }
 if(stage&&!tracked)idleLook(now,dt);
 if(tracked){
   trackClock+=dt;
   const k=1-Math.exp(-dt/.09);
   trackGaze[0]+=(tracked.gazeX-trackGaze[0])*k;trackGaze[1]+=(tracked.gazeY-trackGaze[1])*k;
 }
 bodyFrame=followBody(n,now);
 const drift=floatAir(n,h,dt);
 if(n!==index)show(n,h);
 else if(drift||h||interacting||tracked)render(n,mode,zoom,h);
 if(stage)notifyState();
}
function button(container,label,id,click){
 const b=document.createElement('button');b.type='button';
 b.value=id;b.textContent=label;b.onclick=click;container.append(b);
}
function ui(){
 for(const {id,label} of Expressions.modes){
   button($('#faces'),label,id,()=>{
     mode=id;for(const b of $('#faces').children)b.setAttribute('aria-pressed',String(b.value===mode));
     show(index);
   });
 }
 $('#faces button').setAttribute('aria-pressed','true');
 for(const [title,n] of stops)button($('#beats'),title,n,()=>jump(n));
 seek.oninput=()=>jump(+seek.value);
 $('#wind').oninput=e=>{
   setParam('wind',+e.target.value);
   $('#amount').textContent=breeze?e.target.value+'%':'无风';
 };
 $('#pin').onchange=e=>setPin(e.target.checked);
 $('#reset').onclick=()=>armDrag.unpin();
 play.onclick=()=>setPlaying(!playing);
 $('#start').onclick=()=>{jump(0);setPlaying(true)};
 $('#rate').onclick=()=>{
   speed=speed===1?.5:speed===.5?.25:1;
   $('#rate').textContent=speed+'×'; audio.playbackRate=speed;
 };
 sound.onclick=()=>music(sound.getAttribute('aria-pressed')!=='true');
 $('#close').onclick=()=>{zoom=!zoom;show(index);$('#close').textContent=zoom?'看完整动作':'看脸部特写'};
 document.addEventListener('keydown',e=>{
   if(e.target.matches('input,button'))return;
   if(e.code==='Space'){e.preventDefault();setPlaying(!playing)}
   if(/^Arrow(Left|Right)$/.test(e.key))jump(Math.max(0,Math.min(frames-1,index+(e.key==='ArrowLeft'?-1:1))));
 });
 setTimeout(()=>$('#cue').classList.add('away'),3700);
}
function setPin(value){
 pinned=value;
 if(!value)armDrag.unpin();
}
function pointerControl(){
 function point(e){
   const r=canvas.getBoundingClientRect();
   const clip=t=>Math.max(-30,Math.min(30,t));
   return [clip(((e.clientX-r.left)/r.width-.5)*105),clip((.5-(e.clientY-r.top)/r.height)*100)];
 }
 canvas.onpointerdown=e=>{
   if(e.button>0)return;
   lookAt(e);canvas.setPointerCapture(e.pointerId);
   if(armDrag.down(e)){
     interacting=true;audio.pause();
     canvas.classList.add('holding');
     render(index,mode,zoom,drag);
   }else if(headPointer===null){
     headPointer=e.pointerId;release=null;drag=point(e);
   }
 };
 canvas.onpointermove=e=>{
   lookAt(e);
   if(armDrag.move(e))return;
   if(e.pointerId===headPointer)drag=point(e);
   else if(!e.buttons)canvas.classList.toggle('target',armDrag.hover(e)>=0);
 };
 function lift(e){
   const pin=e.type==='pointerup'&&pinned;
   if(armDrag.up(e,pin)){
     if(pin)setPlaying(false);
     canvas.classList.toggle('holding',armDrag.held);
   }
   if(e.pointerId===headPointer){
     release={from:drag,time:performance.now()};drag=null;headPointer=null;
   }
 }
 canvas.onpointerup=canvas.onpointercancel=canvas.onlostpointercapture=lift;
 canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();setPlaying(false);live=false});
 canvas.addEventListener('webglcontextrestored',()=>location.reload());
}
async function init(){
 program=setup();flow=dynamics();
 const layers=await Promise.all(model.layers.map(data=>loadLayer(data)));
 for(const l of layers)byName.set(l.name,l);
 face=await Expressions.create(gl,model.layers,model.reference);
 hands=Gloves.create(gl,model.gloves);
 await hands.ready;
 if(stage&&typeof FaceSurface!=='undefined')surface=FaceSurface.create(model.layers);
 if(model.gloveRig){
   skins=model.gloveRig.map(side=>GloveSkin.create(side));
   liveGloves=LiveGloves.create(gl,model.gloveRig,model.anchors);
 }
 armDrag=HandDrag.create({canvas,model,hit:hands.hit,liveHit:liveGloves?.hit});
 audio.loop=true;
 if(stage)sizeStage();else ui();
 pointerControl();ready=true;jump(Math.min(132,frames-1));lastTime=performance.now();
 if(!stage)$('#failure').hidden=true;
 requestAnimationFrame(tick);
}
function sizeStage(){
 const fit=()=>{
   const rect=canvas.getBoundingClientRect();
   if(!rect.width||!rect.height)return;
   const scale=Math.min(2.5,Math.max(1.5,devicePixelRatio),1750/rect.height,2560/rect.width);
   canvas.width=Math.round(rect.width*scale);
   canvas.height=Math.round(rect.height*scale);
   if(ready)render(index,mode,zoom,drag);
 };
 fit();
 new ResizeObserver(fit).observe(stage);
}
const listeners=new Set();
function state(){
 return {params,playing,calm,sound:audible,pin:pinned,frame:index,face:mode,wind:Math.round(breeze*100),
         voice:!!speech?.text,subtitle:speech?.text??'',
         close:zoom,rate:speed,held:!!armDrag?.held,fixed:!!armDrag?.fixed,tracking:!!tracked};
}
let prev=null;
function notifyState(){
 const v=state();
 if(prev&&Object.keys(v).every(k=>v[k]===prev[k]))return;
 prev=v;
 for(const cb of listeners)cb(v);
}
// Draw a separate pose into a small viewport without replacing the drag rig,
// advancing the clock or resizing the visible drawing buffer.
const thumbnails=new Map();
function preview(n,expr='auto'){
 n=Math.min(n,frames-1);
 const key=n+'-'+expr;
 if(thumbnails.has(key))return thumbnails.get(key);
 const target=document.createElement('canvas');
 target.width=320;target.height=256;
 const ctx=target.getContext('2d');
 const unit=Math.min(128,Math.floor(canvas.width/5),Math.floor(canvas.height/4));
 const w=5*unit,h=4*unit;
 try{
   render(n,expr,false,null,{w,h});
   ctx.drawImage(canvas,0,canvas.height-h,w,h,0,0,320,256);
 }finally{
   render(index,mode,zoom,drag);
 }
 const src=target.toDataURL('image/png');
 if(thumbnails.size>=32)thumbnails.delete(thumbnails.keys().next().value);
 thumbnails.set(key,src);
 return src;
}
const started=init();
if(stage){
 window.Sand={
   ready:started,controls,set:setParam,resetParams,state,preview,wrists:()=>wrists,play:setPlaying,sound:music,pin:setPin,
   reset(){armDrag.unpin()},
   handRest:()=>model.gloveRig.map(side=>side.joints),
   shoulders:()=>model.anchors.map(([point])=>point.slice()),
   pairPalms:()=>PalmContact.create(model.gloveRig,GloveSkin),
   faceSurface:()=>facePoints,
   observeBody(pose,t,aspect){return tracked?torso?.observe(pose,t,aspect):undefined},
   bodyPose:()=>bodyFrame?.pose??null,
   resetBody,
   faceGuide(fn){faceGuide=fn;if(ready&&fn)render(index,mode,zoom,drag)},
   handJoints:s=>armDrag.joints(s),
   trackHands(goals){if(!goals)surface?.touch.reset();armDrag.track(goals)},
   pose(n){jump(Math.min(frames-1,Math.max(0,Math.round(n))))},
   face(id){if(Expressions.modes.some(x=>x.id===id)){mode=id;show(index)}},
   wind(value){setParam('wind',value)},
   voice(on){
     if(on&&speech){setPlaying(false);speech.playOne()}
     else speech?.stop();
     notifyState();
   },
   calm(on){calm=!!on;notifyState()},
   // Feed one tracking sample: {yaw,pitch,roll,gazeX,gazeY,face:{...}},
   // or null to hand the head back to the dance frame.
   track(sample){
     if(!sample){surface?.touch.reset();resetBody()}
     if(sample&&!tracked){setPlaying(false);drag=null;headPointer=null;release=null;speech?.stop();trackGaze=[sample.gazeX,sample.gazeY]}
     const was=!!tracked;tracked=sample||null;
     if(was&&!tracked)show(index);
     if(was!==!!tracked)notifyState();
   },
   wideArms(on){wideArms=!!on;if(on)zoom=false;show(index);notifyState()},
   close(on){zoom=on;if(on)wideArms=false;show(index);notifyState()},
   rate(value){speed=value;audio.playbackRate=speed},
   onchange(cb){listeners.add(cb);if(ready)cb(state());return ()=>listeners.delete(cb)}
 };
}
started.catch(e=>{
 if(stage)stage.textContent=e.message;
 else $('#failure').textContent=e.message;
 console.error(e);
});
