// Work in the drawing's local coordinates before the torso transform.
const Elbow=(()=>{
 // The hem and its lining turn around the same two corners. The centre
 // remains on the tangent used by LiveGloves for clipping and picking.
 const rim=`
 vec2 sleeveRim(float across){
   float r=(across-12.5)/84.;
   return vec2(r,smoothstep(.48,1.04,abs(r)));
 }`;
 const shader=`
 ${rim}
 uniform vec4 elbowInfo;
 uniform vec3 clothWind;
 uniform vec4 sleeveFold;
 out vec3 hem;
 vec2 ElbowSkin(vec2 xy, mat3 transform){
   // Keep triangles crossing the elbow well outside the wrist material.
   hem=vec3(0.,-128.,0.);
   vec2 pos=(transform*vec3(xy,1.)).xy;
   if(elbowInfo.w==0.) return pos;
   vec2 axis=normalize(elbowInfo.zw);
   vec2 side=vec2(axis.y,-axis.x);
   vec2 delta=xy-elbowInfo.xy;
   float t=dot(delta,axis), q=dot(delta,side);
   vec2 v=mat2(transform)*axis, n=mat2(transform)*side;
   if(elbowInfo.w<0.){
     // Undo the bend drawn into the sleeve. Ease back to the original
     // cuff at the wrist. Both embroidery and cloth use the same field.
     float shift=21.3*smoothstep(0.,117.,-t)*(1.-smoothstep(105.,289.,-t))*sign(elbowInfo.z);
     pos+=n*shift;
     q+=shift;
   }
   // Bend the lip across the wind-displaced cloth. Otherwise a strong
   // lateral gust shears the edge back through the gold band.
   float dist=-t;
   bool upper=elbowInfo.w>0.;
   float loose=upper ? smoothstep(62.,125.,dist)*(1.-smoothstep(150.,206.,dist))
                     : smoothstep(68.,215.,dist)*(1.-smoothstep(262.,309.,dist));
   float edge=smoothstep(16.,80.,abs(q));
   vec2 normal=normalize(n);
   float air=dot(normal,clothWind.xy);
   float drift=loose*((.48+.52*edge)*air+edge*clothWind.z);
   pos+=normal*drift;
   // The positive half is the round end. Ease into the projected
   // length on the other half without folding a foreshortened mesh.
   if(sleeveFold.x>0. && t<0.){
     // Integrate a smooth change of scale over the whole painted sleeve.
     // The stitch line and the black fabric sample the very same field.
     float d=-t, rest=length(elbowInfo.zw), ratio=length(v);
     float blend=sleeveFold.x, shaft=sleeveFold.y, tip=sleeveFold.z;
     float u=clamp((d-rest+196.)/156.,0.,1.);
     float area=156.*u*u*u*(1.-.5*u)+max(0.,d-rest+40.);
     float cap=mix((1.-ratio)*d*exp(-d/32.),(1.-shaft)*6.*(1.-exp(-d/6.)),blend);
     float along=shaft*d+(tip-shaft)*area+cap;
     // The proximal rim stays on the glove's cut. Turn up the two
     // corners continuously with the silk, then unfold the back lip.
     float z=d-rest;
     float crosswise=-sign(elbowInfo.z)*(q+drift/length(n));
     float tuck=16.*sleeveRim(crosswise).y*smoothstep(-67.,-32.,z);
     float opening=sleeveFold.w;
     along+=opening*(tuck+57.*smoothstep(-19.,-2.,z));
     hem=vec3(crosswise,along-ratio*rest,opening);
     pos+=normalize(v)*(d*ratio-along);
   }else pos+=t*exp(min(t,0.)/32.)*(normalize(v)-v);
   pos+=q*(1.-smoothstep(0.,92.,-t))*(normalize(n)-n);
   return pos;
 }`;
 // In the original trim basis (arm_parts._finish_cuff), the front edge
 // is an 84-unit half-ellipse. Resolve its rolled lining on the deformed
 // silk in drawing units so opening it won't magnify the painted ink.
 const lining=`
 ${rim}
 in vec3 hem;
 uniform vec4 sleeveFold;
 vec4 SleeveLining(vec4 base){
   if(hem.z<=0.||hem.y< -38.)return base;
   vec2 edge=sleeveRim(hem.x);
   float r=edge.x,wing=edge.y;
   float arc=sqrt(max(0.,1.-r*r));
   float bend=16.*hem.z*wing;
   float front=bend-sleeveFold.z*(14.6+11.*arc+.021*hem.x);
   float bias=5.*(1.-smoothstep(-42.,0.,hem.x));
   float h=((21.5+bias)*sleeveFold.z+51.*hem.z*(1.-.39*wing))*arc;
   float d=hem.y-front, e=h-d;
   float aa=clamp(.60*fwidth(e),.68,2.);
   float nearAA=clamp(.60*fwidth(d),.68,2.);
   if(d< -3.)return base;
   float t=clamp(d/max(1.,h),0.,1.);
   float shadow=1.-smoothstep(.04,.73,t);
   vec3 wine=mix(vec3(123,72,77),vec3(76,42,53),shadow);
   vec3 silk=mix(vec3(243,232,237),vec3(190,165,189),.32*wing+.68*shadow);
   float lining=smoothstep(.93,1.04,1.76*r*r+1.29*t*t*t);
   vec3 rgb=mix(wine,silk,lining);
   rgb=mix(vec3(87,47,53),rgb,smoothstep(1.8-aa,1.8+aa,e));
   rgb=mix(vec3(123,78,87),rgb,smoothstep(.9-nearAA,.9+nearAA,d));
   float alpha=smoothstep(-aa,aa,e)*(1.-smoothstep(81.,84.,abs(hem.x-12.5)));
   float reveal=smoothstep(0.,.13,hem.z)*smoothstep(-.6-nearAA,-.6+nearAA,d);
   return mix(base,vec4(rgb/255.,1.)*alpha,reveal);
 }`;
 // Start easing before the diamond band. The 156-unit transition
 // contributes half its length to each slope (40 + 156/2 = 118).
 function profile(rest,span,facing){
   const ratio=span/rest;
   const t=Math.max(0,Math.min(1,(.76-ratio)/.56));
   const blend=t*t*(3-2*t);
   const tip=ratio+blend*(1-ratio)*(.217+.05*facing);
   const shaft=(span-118*tip-6*blend)/(rest-118-6*blend);
   // Open early enough for a partially extended arm. A receding arm
   // with the same projected length must not expose the interior.
   const open=facing*t*(2-t);
   return {open,breadth:.96+.15*(facing-blend),blend,tip,shaft};
 }
 // Isotropic mipmaps smear a narrow projected fold across the sleeve.
 // Bind only during live arm draws, never while compositing the hand.
 let sampler;
 function textile(gl,enabled,paint){
   if(!enabled)return paint();
   if(sampler===undefined){
     const ext=gl.getExtension('EXT_texture_filter_anisotropic');
     sampler=ext?gl.createSampler():null;
     if(sampler){
       gl.samplerParameteri(sampler,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);
       gl.samplerParameteri(sampler,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
       gl.samplerParameteri(sampler,gl.TEXTURE_MIN_FILTER,gl.LINEAR_MIPMAP_LINEAR);
       gl.samplerParameterf(sampler,ext.TEXTURE_MAX_ANISOTROPY_EXT,
                            Math.min(12,gl.getParameter(ext.MAX_TEXTURE_MAX_ANISOTROPY_EXT)));
     }
   }
   if(!sampler)return paint();
   const last=gl.getParameter(gl.SAMPLER_BINDING);
   gl.bindSampler(0,sampler);
   try{return paint()}finally{gl.bindSampler(0,last)}
 }
 let loc,wind,fold,previous;
 function bind(gl,program,name,air,gain,shape){
   if(previous!==program){
     previous=program;
     loc=gl.getUniformLocation(program,'elbowInfo');
     wind=gl.getUniformLocation(program,'clothWind');
     fold=gl.getUniformLocation(program,'sleeveFold');
   }
   const upper=name.startsWith('上臂');
   if(!upper&&!name.startsWith('宽袖')&&!name.startsWith('袖口')){
     gl.uniform4f(loc,0,0,0,0);
     return;
   }
   const [shoulder,,[x,y],,wrist]=model.anchors[name.endsWith('L')?1:0];
   gl.uniform4f(fold,shape?.blend??0,shape?.shaft??0,shape?.tip??0,shape?.open??0);
   const suffix=name.slice(-1),id=(upper?'frill':'cuff')+suffix;
   const load=upper?8:12;
   gl.uniform3f(wind,gain*(load*air[id]+3*air['sleeve'+suffix]),
                gain*load*air[id+'Y'],gain*5*air['flutter'+suffix]);
   const from=upper?shoulder:wrist;
   gl.uniform4f(loc,x,y,x-from[0],y-from[1]);
 }
 return {shader,lining,profile,bind,textile};
})();
