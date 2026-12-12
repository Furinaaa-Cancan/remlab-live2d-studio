// Private to the generated Studio copy, in the same scope as dance.js.
let beforeHands;
const origins=new Map();
let pane=0;
function paneRect(){
 const {left,top,width,height}=canvas.getBoundingClientRect();
 return {left:left+pane*width/2,top,width:width/2,height};
}
// Keep a captured drag in its initial coordinate system across the divider.
for(const type of ['pointerdown','pointermove','pointerup','pointercancel','lostpointercapture']){
 canvas.addEventListener(type,e=>{
   const r=canvas.getBoundingClientRect();
   pane=origins.get(e.pointerId)??Number(e.clientX>=r.left+r.width/2);
   if(type==='pointerdown')origins.set(e.pointerId,pane);
   else if(type!=='pointermove')origins.delete(e.pointerId);
 },true);
}
function compareCrop(n,ratio){
 const side=stage.dataset.hand;
 if(!side){
   const h=Math.max(1390,1320/ratio);
   return [465-h*ratio/2,-65,h*ratio,h];
 }
 // One fixed magnification and one reference point for both gloves.
 const [,,wx,wy,k]=model.arms[n][side],m=model.root[n];
 const [u,v]=comparison.centres[side][n],x=wx+k*u,y=wy+k*v;
 const h=Math.max(405,405/ratio);
 return [m[0]*x+m[3]*y+m[6]-h*ratio/2,m[1]*x+m[4]*y+m[7]-h/2,h*ratio,h];
}
stage.compareChanges=comparison.changes;
