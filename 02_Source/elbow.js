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
 uniform float sleeveTwist;
 // Forearm roll on a painted sleeve, as on a cylinder turned by sleeveTwist
 // radians at the cuff. The mesh slides round the cross-section, so the gold
 // band, its diamond and the folds move towards one edge and narrow there,
 // like a turned cuff, while both edges stay in place. The roll builds up
 // from the elbow and fades before the opening: the opening and the glove's
 // clipping arc never move.
 vec2 SleeveRoll(vec2 xy){
   if(sleeveTwist==0.||elbowInfo.w>=0.)return xy;
   vec2 axis=normalize(elbowInfo.zw), side=vec2(axis.y,-axis.x);
   vec2 rel=xy-elbowInfo.xy;
   float along=-dot(rel,axis), q=dot(rel,side);
   float ramp=smoothstep(95.,235.,along)*(1.-smoothstep(300.,342.,along));
   // Painted cross-section, measured on both parts: the forearm sleeve
   // widens into the flared silk below the gold band, its centre 19 units
   // to the inside of the elbow-wrist line.
   float radius=50.+30.*smoothstep(170.,330.,along);
   float x=(q+sign(elbowInfo.z)*19.)/radius;
   if(ramp<=0.||abs(x)>=1.)return xy;
   // The angular slide falls off as cos^2 towards both edges, so the
   // outline and the painted pieces at either side keep their own width.
   float phi=asin(x), c=cos(phi);
   return xy+side*(sin(phi+sleeveTwist*ramp*c*c)-x)*radius;
 }
 // The straight-bone position. Depth cuts against the hair are attached to
 // the cloth, so they are evaluated before the elbow curve moves it.
 vec2 hinge;
 uniform vec4 bendJoint;
 uniform vec4 bendAxes;
 uniform vec4 bendCurve;
 // Unit-speed integral of the tangent over [0,x]. Its angle rises as
 // turn*(3t^2-2t^3): zero curvature at the tangent point, most at the joint.
 vec2 bendIntegral(float x,float turn){
   vec2 sum=vec2(0.);
   for(int i=0;i<=12;i++){
     float t=x*float(i)/12., a=turn*t*t*(3.-2.*t);
     sum+=(i==0||i==12?1.:i%2==1?4.:2.)*vec2(cos(a),sin(a));
   }
   return sum*x/36.;
 }
 // Turn the posed elbow along two smooth half curves, one per bone. They
 // meet at the joint where the painted caps, two discs of the same radius,
 // still overlap as a ball joint: if a short bone cannot hold a curve wide
 // enough for the whole turn, that joint keeps the rest. Each sleeve is
 // placed by its own centre line distance and lateral offset. Beyond its
 // tangent point a part keeps its straight bone: shoulder, cuff and glove
 // edge never move.
 vec2 ElbowBend(vec2 pos,bool upper){
   float d=bendJoint.z, curl=bendCurve.y;
   if(d<=0.)return pos;
   vec2 dir=upper?bendAxes.xy:bendAxes.zw, side=vec2(-dir.y,dir.x);
   vec2 rel=pos-bendJoint.xy;
   float s=dot(rel,dir), l=dot(rel,side);
   if(upper?s<=-d:s>=d)return pos;
   // Upper arm forward from its tangent point, forearm backward from its.
   float sense=upper?1.:-1., tau=(d+sense*s)/(2.*d), near=min(tau,.5);
   // The tightest radius equals the cap, but the painted sleeves are a few
   // units wider. Ease those inner fibres short of the local centre of
   // curvature so they bunch into the crease instead of folding over. The
   // cap shares the joint's value and lets it go within 40 units.
   float rate=6.*abs(curl)*near*(1.-near)/bendCurve.x;
   float inner=l*sign(curl), m=.985/max(rate,1e-6), b=.93*m;
   if(inner>b){
     float squeezed=b+(m-b)*(1.-exp(-(inner-b)/(m-b)));
     l=mix(inner,squeezed,tau<.5?1.:1.-smoothstep(0.,40.,abs(s)))*sign(curl);
   }
   if(tau>=.5){
     // The cap: a rigid disc about the joint, aligned with the curve end.
     float a=.5*curl*sense;
     vec2 t=cos(a)*dir+sin(a)*side;
     return bendCurve.zw+s*t+l*vec2(-t.y,t.x);
   }
   vec2 arc=bendCurve.x*bendIntegral(tau,curl);
   float a=curl*tau*tau*(3.-2.*tau)*sense;
   vec2 t=cos(a)*dir+sin(a)*side;
   return bendJoint.xy-sense*d*dir+sense*(arc.x*dir+sense*arc.y*side)+l*vec2(-t.y,t.x);
 }

 vec2 ElbowSkin(vec2 xy, mat3 transform){
   // Keep triangles crossing the elbow well outside the wrist material.
   hem=vec3(0.,-128.,0.);
   xy=SleeveRoll(xy);
   vec2 pos=(transform*vec3(xy,1.)).xy;
   hinge=pos;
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
   hinge=pos;
   return ElbowBend(pos,upper);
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
 // The curve's tightest radius matches the painted cap (56 units), so the
 // inner edge just closes into a crease instead of folding over itself.
 const capRadius=56,roundness=1.04;
 // Tangent integral over the first half of the profile, as in the shader.
 function half(curl){
   let x=0,y=0;
   for(let i=0;i<64;i++){
     const t=(i+.5)/128,a=curl*t*t*(3-2*t);
     x+=Math.cos(a);y+=Math.sin(a);
   }
   return [x/128,y/128];
 }
 const angle=(ux,uy,fx,fy)=>Math.atan2(ux*fy-uy*fx,ux*fx+uy*fy);
 // The painted sleeves already meet at about 30 degrees around one round
 // cap. Only bending beyond that drawing is spread along the bones, so the
 // rest pose and straighter arms keep the original joint exactly.
 function curve([shoulder,,E,,W],[ex,ey],[wx,wy]){
   const ux=ex-shoulder[0],uy=ey-shoulder[1],fx=wx-ex,fy=wy-ey;
   const ul=Math.hypot(ux,uy),fl=Math.hypot(fx,fy);
   if(ul<1||fl<1)return null;
   const turn=angle(ux,uy,fx,fy),a=Math.abs(turn);
   const painted=angle(E[0]-shoulder[0],E[1]-shoulder[1],W[0]-E[0],W[1]-E[1]);
   const want=turn*painted>0?a-Math.abs(painted):a;
   if(!(want>1e-3))return null;
   const radius=capRadius*roundness,c=Math.cos(a/2),s=Math.sin(a/2);
   // Arc length so both half curves meet on the bisector of the corner.
   const length=(d,curl)=>{const [x,y]=half(curl);return d*c/(x*c+y*s)};
   // A folded arm ends in the painted ball joint at the tracked elbow. Pair
   // contact and the sleeve's crossing order assume that round end, so the
   // curve shrinks away from 120 to 165 degrees instead of rounding it off.
   const fold=Math.min(1,Math.max(0,(a-2.09)/.785)),keep=1-fold*fold*(3-2*fold);
   const cap=Math.min(.42*ul,.42*fl,170)*keep;
   let curl=want,d=1.5*want*radius/length(1,want);
   if(!(d<=cap)){
     // Bend only as much as the short bone allows, keep the rest at the joint.
     d=cap;
     let lo=0,hi=want;
     for(let i=0;i<30;i++){
       const mid=(lo+hi)/2;
       if(length(d,mid)>1.5*mid*radius)lo=mid;else hi=mid;
     }
     curl=lo;
   }
   if(!(d>.5))return null;
   const lambda=length(d,curl),[hx,hy]=half(curl),sign=Math.sign(turn);
   const k=Math.hypot(ux,uy),u=[ux/k,uy/k],n=[-u[1],u[0]];
   const mx=ex-d*u[0]+lambda*(hx*u[0]+sign*hy*n[0]);
   const my=ey-d*u[1]+lambda*(hx*u[1]+sign*hy*n[1]);
   return [ex,ey,d,turn,u[0],u[1],fx/fl,fy/fl,lambda,curl*sign,mx,my];
 }
 let loc,wind,fold,joint,axes,arc,roll,previous;
 // Visible roll at the cuff for a twist of -1..1 (sine of the forearm roll).
 const twistGain=.3;
 function bind(gl,program,name,air,gain,shape,bend=null,twist=0){
   if(previous!==program){
     previous=program;
     loc=gl.getUniformLocation(program,'elbowInfo');
     wind=gl.getUniformLocation(program,'clothWind');
     fold=gl.getUniformLocation(program,'sleeveFold');
     joint=gl.getUniformLocation(program,'bendJoint');
     axes=gl.getUniformLocation(program,'bendAxes');
     arc=gl.getUniformLocation(program,'bendCurve');
     roll=gl.getUniformLocation(program,'sleeveTwist');
   }
   gl.uniform1f(roll,twistGain*twist);
   gl.uniform4f(joint,bend?.[0]??0,bend?.[1]??0,bend?.[2]??0,bend?.[3]??0);
   if(bend){
     gl.uniform4f(axes,bend[4],bend[5],bend[6],bend[7]);
     gl.uniform4f(arc,bend[8],bend[9],bend[10],bend[11]);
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
 return {shader,lining,profile,bind,textile,curve};
})();
