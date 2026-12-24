// Shipped inside the head3d download, after 09_Face's gnmHead. Rebuilds the
// mesh written by 09_Face/工程/site_data.py: differences between neighbouring
// vertices, low bytes before high bytes.
export function openHead(data,info,canvas){
  const n=info.n;let at=0;
  function column(count,into){
    const lo=data.subarray(at,at+count),hi=data.subarray(at+count,at+2*count);at+=2*count;
    return into(i=>(lo[i]|hi[i]<<8)<<16>>16);
  }
  const layer=()=>column(3*n,read=>{
    const out=new Int16Array(3*n);
    for(let axis=0,i=0;axis<3;axis++)for(let k=0,v=0;k<n;k++,i++)out[3*k+axis]=v+=read(i);
    return out.buffer;
  });
  const sets=info.scale.map(s=>[s,layer()]);
  const tri=column(3*info.triangles,read=>{
    const out=new Uint32Array(3*info.triangles);
    for(let i=0,v=0;i<out.length;i++)out[i]=v+=read(i);
    return out.buffer;
  });
  const mesh={...info,rest:sets[0],basis:sets.slice(1),tri,col:data.slice(at,at+n).buffer};
  const paint=gnmHead(mesh,{canvas,scale:.77,lift:-.09});
  if(!paint)throw Error('没有可用的 WebGL 2');
  const coef=new Float64Array(info.a.length);
  return ({actions,head,eye,oral})=>{
    coef.set(info.a);
    actions.forEach((x,j)=>{if(x)for(let k=0;k<coef.length;k++)coef[k]+=x*info.d[j][k]});
    paint(coef,head,eye,oral);
  };
}
