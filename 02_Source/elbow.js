// Work in the drawing's local coordinates before the torso transform.
const Elbow=(()=>{
 const shader=`
 uniform vec4 elbowInfo;
 uniform vec3 clothWind;
 vec2 ElbowSkin(vec2 xy, mat3 transform){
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
   // The positive half is the round end. Ease into the projected
   // length on the other half without folding a foreshortened mesh.
   pos+=t*exp(min(t,0.)/32.)*(normalize(v)-v);
   pos+=q*(1.-smoothstep(0.,92.,-t))*(normalize(n)-n);
   // Free edges catch the gust. The sleeve and its piping share this
   // field, with a zero envelope at shoulder, elbow and wrist seams.
   float dist=-t;
   bool upper=elbowInfo.w>0.;
   float loose=upper ? smoothstep(62.,125.,dist)*(1.-smoothstep(150.,206.,dist))
                     : smoothstep(68.,215.,dist)*(1.-smoothstep(262.,309.,dist));
   float edge=smoothstep(16.,80.,abs(q));
   vec2 normal=normalize(n);
   float air=dot(normal,clothWind.xy);
   pos+=normal*loose*((.48+.52*edge)*air+edge*clothWind.z);
   return pos;
 }`;
 let loc,wind,previous;
 function bind(gl,program,name,air,gain){
   if(previous!==program){
     previous=program;
     loc=gl.getUniformLocation(program,'elbowInfo');
     wind=gl.getUniformLocation(program,'clothWind');
   }
   const upper=name.startsWith('上臂');
   if(!upper&&!name.startsWith('宽袖')&&!name.startsWith('袖口')){
     gl.uniform4f(loc,0,0,0,0);
     return;
   }
   const [shoulder,,[x,y],,wrist]=model.anchors[name.endsWith('L')?1:0];
   const suffix=name.slice(-1),id=(upper?'frill':'cuff')+suffix;
   const load=upper?8:12;
   gl.uniform3f(wind,gain*(load*air[id]+3*air['sleeve'+suffix]),
                gain*load*air[id+'Y'],gain*5*air['flutter'+suffix]);
   const from=upper?shoulder:wrist;
   gl.uniform4f(loc,x,y,x-from[0],y-from[1]);
 }
 return {shader,bind};
})();
