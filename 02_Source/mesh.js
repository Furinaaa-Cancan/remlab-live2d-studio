function buffer(data,type=gl.ARRAY_BUFFER){
 const b=gl.createBuffer();gl.bindBuffer(type,b);gl.bufferData(type,data,gl.STATIC_DRAW);return b;
}
function grid(w,h,tw,th){
 const key=[w,h,tw,th].join('x');if(meshes.has(key))return meshes.get(key);
 const large=w*h>65535;
 if(large&&!gl.texStorage2D&&!gl.getExtension('OES_element_index_uint'))throw Error('浏览器不支持大网格');
 const uv=new Float32Array(w*h*2),faces=new (large?Uint32Array:Uint16Array)((w-1)*(h-1)*6);
 for(let j=0,k=0;j<h;j++)for(let i=0;i<w;i++){
  const a=j*w+i;
  uv[a*2]=(.5+(tw-1)*i/(w-1))/tw;
  uv[a*2+1]=(.5+(th-1)*j/(h-1))/th;
  if(i<w-1&&j<h-1){faces[k++]=a;faces[k++]=a+1;faces[k++]=a+w+1;faces[k++]=a;faces[k++]=a+w+1;faces[k++]=a+w}
 }
 const mesh={uv:buffer(uv),idx:buffer(faces,gl.ELEMENT_ARRAY_BUFFER),count:faces.length,type:large?gl.UNSIGNED_INT:gl.UNSIGNED_SHORT};
 meshes.set(key,mesh);return mesh;
}
// Poses 0–8 are the original nine views. Axial sums need four extra corners only.
// The two modes share the exact same center and four axis poses.
const axesPoses=[9,1,10,3,4,5,11,7,12];
function withAxes(vertices,stride){
 const all=new Float32Array(stride*13);all.set(vertices);
 for(let c=0;c<4;c++){
  const horizontal=(c&1?5:3)*stride,vertical=(c&2?7:1)*stride,dst=(9+c)*stride;
  for(let k=0;k<stride;k++)all[dst+k]=vertices[horizontal+k]+vertices[vertical+k]-vertices[4*stride+k];
 }
 return all;
}
async function loadTexture(src){
 const image=new Image();image.src=src;await image.decode();
 const texture=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,texture);
 gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);
 gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
 gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);
 gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.texStorage2D?gl.LINEAR_MIPMAP_LINEAR:gl.LINEAR);
 gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,image);
 if(gl.texStorage2D)gl.generateMipmap(gl.TEXTURE_2D);
 return {texture,width:image.naturalWidth,height:image.naturalHeight,image};
}
async function loadLayer(layer,shared){
 const raster=shared||await loadTexture(layer.image);
 const {texture,width,height}=raster;
 const blink=[];
 for(const src of layer.blinkImages||[])blink.push((await loadTexture(src)).texture);
 const str=atob(layer.poses),data=new Uint8Array(str.length);
 for(let i=0;i<data.length;i++)data[i]=str.charCodeAt(i);
 const {nx,ny,scope}=layer;
 const vertices=data instanceof Float32Array?data:new Float32Array(data.buffer);
 const res={name:layer.name,texture,blink,blinkFrames:layer.blinkFrames,points:buffer(withAxes(vertices,nx*ny*2)),scope,step:nx*ny*8,mesh:grid(nx,ny,width,height)};
 if(layer.name==='长发')res.bend=HairContact.bind(layer,vertices,raster.image);
 res.introduced=!!layer.introduced;
 if(layer.field)res.flow=motionField(layer);
 if(layer.before)res.before=await loadLayer(layer.before,layer.before.image?null:raster);
 if(gl.getError()!==gl.NO_ERROR)throw Error('载入图层失败 · '+layer.name);
 return res;
}
