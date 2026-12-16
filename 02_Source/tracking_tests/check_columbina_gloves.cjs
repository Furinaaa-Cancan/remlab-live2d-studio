// node 02_Source/tracking_tests/check_columbina_gloves.cjs /path/to/Pages/dist
const fs=require('node:fs'),path=require('node:path'),zlib=require('node:zlib');
const test=require('node:test'),assert=require('node:assert/strict');
const read=file=>fs.readFileSync(path.join(process.argv[2],file));
const page=read('columbina/index.html').toString();
const raw=zlib.gunzipSync(read(page.match(/columbina-[a-f0-9]+\.bin/)[0]));
const {gloveRig,sand}=JSON.parse(raw.subarray(4+raw.readUInt32LE()).toString());
function load(name){
  const i=page.indexOf('const '+name+'=(()=>{'),j=page.indexOf('\n})();',i);
  assert.ok(i>=0&&j>i,name);
  return new Function(page.slice(i,j)+'\n})();return '+name)();
}

test('each hand updates once per local pose and composites on both sides of the hair',()=>{
  // Record which finished texture and cut plane each stage pass uses.
  let textures=0,bound,cut,uploads=0,mips=0;
  const passes=[];
  const gl=new Proxy({
    TEXTURE0:0,getParameter:k=>k==='VIEWPORT'||k==='COLOR_WRITEMASK'?[0,0,1,1]:0,
    getProgramParameter:()=>true,getShaderParameter:()=>true,
    checkFramebufferStatus:()=>'FRAMEBUFFER_COMPLETE',getUniformLocation:(_,name)=>name,
    createTexture:()=>++textures,bindTexture:(_,id)=>{bound=id},
    bufferSubData:()=>uploads++,generateMipmap:()=>mips++,
    uniform4fv:(name,v)=>{if(name==='cut')cut=v[3]},
    drawArrays(){if(cut!=null){passes.push([bound,cut]);cut=null}}
  },{get:(gl,key)=>gl[key]??(key===key.toUpperCase()?key:()=>{})});
  const live=load('LiveGloves').create(gl,gloveRig,sand.anchors);
  const skin=gloveRig.map(load('GloveSkin').create);
  const joints=gloveRig.map(g=>g.joints.map(p=>p.slice()));
  const bones=gloveRig.map(()=>[1,0,0,0,1,0,0,0,1]);
  function frame(x){
    passes.length=0;
    for(const s of [0,1]){
      bones[s][6]=x;
      const edge=live.prepare(s,skin[s],joints[s],bones[s]);
      assert.ok(edge.length===4&&edge.every(Number.isFinite));
    }
    for(const side of [-1,1])for(const s of [0,1])
      live.draw(s,x,0,[0,0,800,1000],bones[s],[1,0,-x,side]);
    const [[a],[b]]=passes;
    assert.notEqual(a,b);
    assert.deepEqual(passes,[[a,-1],[b,-1],[a,1],[b,1]]);
  }
  for(let x=0;x<100;x++)frame(x);
  assert.deepEqual([uploads,mips],[2,2]);
  joints[0][20][2]+=.001; // In-place tracker update, including depth.
  frame(100);
  assert.deepEqual([uploads,mips],[3,3]);
  bones[1][3]+=.01;
  frame(101);
  assert.deepEqual([uploads,mips,textures],[4,4,3]);
});
