function bytes64(s){
 if(Uint8Array.fromBase64)return Uint8Array.fromBase64(s);
 const r=atob(s),b=new Uint8Array(r.length);
 for(let i=0;i<b.length;i++)b[i]=r.charCodeAt(i);
 return b;
}
function unplane(b,Type){
 const a=new Type(b.length/Type.BYTES_PER_ELEMENT),n=a.length;
 for(let p=0;p<Type.BYTES_PER_ELEMENT;p++)
  for(let i=0;i<n;i++)a[i]|=b[p*n+i]<<(p*8);
 return a;
}
function unpackGrid(layer,key){
 const poses=key==='poses',b=bytes64(layer[key]),w=layer.nx,n=w*layer.ny;
 const a=poses?unplane(b,Int32Array):new Int16Array(b.buffer);
 const m=poses?9:layer.modes.length,out=new a.constructor(2*m*n);
 for(let base=0;base<a.length;base+=n){
   for(let k=base;k<base+n;k++)if((k-base)%w)a[k]+=a[k-1];
   for(let k=base+w;k<base+n;k++)a[k]+=a[k-w];
 }
 for(let p=0;p<m;p++){
   const src=(poses?layer.poseOrder[p]:p)*2*n;
   for(let k=0,j=p*2*n;k<n;k++){out[j++]=a[src+k];out[j++]=a[src+n+k]}
 }
 return poses?new Float32Array(out.buffer):out;
}
function unpackGlove(pack){
 const a=unplane(bytes64(pack.xy),Int16Array);
 for(let i=2;i<a.length;i++)a[i]+=a[i-2];
 return a;
}

// Reconstruct the exact data layout used by the standalone player.
function encode(a){
 const b=new Uint8Array(a.buffer);
 if(b.toBase64)return b.toBase64();
 let s='';
 for(let i=0;i<b.length;i+=16384)s+=String.fromCharCode(...b.subarray(i,i+16384));
 return btoa(s);
}
async function loadScene(url,size){
 const response=await fetch(url,{cache:'force-cache'});
 if(!response.ok)throw Error('HTTP '+response.status);
 const state=document.querySelector('#b-loading');
 let bytes=0;
 const meter=new TransformStream({
   transform(chunk,controller){
     bytes+=chunk.byteLength;
     state.textContent='正在载入模型  '+Math.min(99,Math.floor(bytes*100/size))+'%';
     controller.enqueue(chunk);
   }
 });
 const raw=response.body.pipeThrough(meter).pipeThrough(new DecompressionStream('gzip'));
 const model=await new Response(raw).json();
 state.textContent='正在准备动作…';
 for(const l of model.layers){
   l.poses=encode(unpackGrid(l,'poses'));
   if(l.field)l.field=encode(unpackGrid(l,'field'));
 }
 for(const g of model.gloves)for(const p of [g,g.cuff])p.xy=encode(unpackGlove(p));
 // Studio has an initial pose. Its always-live spring state takes over at
 // startup. Music and dialogue load only when requested by the visitor.
 return model;
}
function loadFailed(error){
 console.error(error);
 const box=document.querySelector('#b-loading');
 if(!box)return;
 box.textContent='载入失败 · ';
 const again=document.createElement('button');
 again.textContent='重新载入';again.onclick=()=>location.reload();
 box.append(again);
}
