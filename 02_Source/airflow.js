function motionField(layer){
  const str=atob(layer.field),bytes=new Uint8Array(str.length);
  for(let i=0;i<str.length;i++)bytes[i]=str.charCodeAt(i);
  const raw=new Int16Array(bytes.buffer);
  const z=new Float32Array(layer.nx*layer.ny*2);
  if(raw.length!==layer.modes.length*z.length)throw Error('动态顶点数量不匹配');
  const gpu=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,gpu);
  gl.bufferData(gl.ARRAY_BUFFER,z.byteLength,gl.DYNAMIC_DRAW);
  const rigid=layer.modes.map(key=>['breath','turn','rise','sway'].includes(key));
  return (values,gain=1,contact)=>{
    z.fill(0);
    for(let k=0,base=0;k<layer.modes.length;k++,base+=z.length){
      const c=values[layer.modes[k]]*(rigid[k]?1:gain)/512;
      if(!Number.isFinite(c))throw Error('缺失动态参数 '+layer.modes[k]);
      if(!c)continue;
      for(let j=0;j<z.length;j++)z[j]+=c*raw[base+j];
    }
    contact?.(z);
    gl.bindBuffer(gl.ARRAY_BUFFER,gpu);
    gl.bufferSubData(gl.ARRAY_BUFFER,0,z);
    gl.enableVertexAttribArray(5);gl.vertexAttribPointer(5,2,gl.FLOAT,false,0,0);
  };
}
