const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const read=p=>fs.readFileSync(path.join(__dirname,p),'utf8');
const FaceSurface=vm.runInNewContext(read('../face_surface.js')+';FaceSurface',{atob});
const {layers}=JSON.parse(read('../../01_Player/Handcap.html')
  .split('<script id="model" type="application/json">')[1].split('</script>')[0]);
const surface=FaceSurface.create(layers);

// Landmarks measured on the neutral layers, including the white corners of
// the eyes (the eyelashes extend appreciably farther out).
const reference=[
  [1,'鼻尖',485,463],[10,'脸部轮廓',483,230],[152,'脸部轮廓',486,563],
  [33,'眼L',602,416],[133,'眼L',526,420],[263,'眼R',364,422],[362,'眼R',441,423],
  [70,'眉L',602,349],[300,'眉R',358,354],[50,'腮红',568,464],[280,'腮红',400,469],
  [61,'微笑',507,498],[291,'微笑',466,499],[13,'微笑',487,500],[14,'微笑',487,504]
];
const distance=([x,y],[u,v])=>Math.hypot(x-u,y-v);
test('unmirrored camera indices land on the mirrored neutral drawing',()=>{
  const p=surface.project(0,0);
  assert.equal(Object.keys(p).length,70);
  for(const [id,,x,y] of reference)assert.ok(distance(p[id],[x,y])<.001,id);
  for(const [r,l] of [[33,263],[133,362],[468,473],[70,300],[234,454],[50,280],[61,291]])
    assert.ok(p[r][0]>p[1][0]&&p[l][0]<p[1][0]);
});

// Read the real WebGL index buffers before upload. Locate each sample by
// searching triangles in the packed neutral pose, independent of bind().
const grid=vm.runInNewContext(read('../mesh.js')+';buffer=data=>data;grid',{
  gl:{},meshes:new Map()
});
function sample(name,x,y){
  const {poses,nx,ny}=layers.find(l=>l.name===name);
  const data=Buffer.from(poses,'base64');
  const point=(k,i,axis)=>data.readFloatLE(4*((k*nx*ny+i)*2+axis));
  const {idx}=grid(nx,ny,nx,ny);
  for(let t=0;t<idx.length;t+=3){
    const a=idx[t],b=idx[t+1],c=idx[t+2];
    const ax=point(4,a,0),ay=point(4,a,1);
    const bx=point(4,b,0)-ax,by=point(4,b,1)-ay;
    const cx=point(4,c,0)-ax,cy=point(4,c,1)-ay;
    const det=bx*cy-by*cx;
    const u=((x-ax)*cy-(y-ay)*cx)/det,v=((y-ay)*bx-(x-ax)*by)/det;
    if(u<-1e-6||v<-1e-6||u+v>1.000001)continue;
    return Array.from({length:9},(_,k)=>[0,1].map(axis=>
      (1-u-v)*point(k,a,axis)+u*point(k,b,axis)+v*point(k,c,axis)));
  }
  assert.fail('Outside '+name);
}

test('packed triangle poses, fractional camera angles and head transform before root',()=>{
  const poses=reference.map(([id,name,x,y])=>[id,sample(name,x,y)]);
  const roll=.318,tx=-13.25,ty=8.125,c=Math.cos(roll),s=Math.sin(roll);
  let worst=0;
  for(const yaw of [-30,-13,0,17,30])for(const pitch of [-30,-21,0,8,30]){
    const actual=surface.project(yaw,pitch,roll,tx,ty);
    for(const [id,values] of poses){
      let x=0,y=0;
      values.forEach(([u,v],k)=>{
        const wx=Math.max(0,1-Math.abs(k%3-1-yaw/30));
        const wy=Math.max(0,1-Math.abs(Math.floor(k/3)-1+pitch/30));
        x+=wx*wy*(u-483);y+=wx*wy*(v-531);
      });
      worst=Math.max(worst,distance(actual[id],[483+tx+x*c-y*s,531+ty+x*s+y*c]));
    }
  }
  assert.ok(worst<.0001,'max projection error '+worst);
});

test('all contacts remain finite and continuous across the centre axes',()=>{
  for(const angle of [-30,0,30])for(const vertical of [false,true]){
    const at=t=>vertical?surface.project(angle,t):surface.project(t,angle);
    const a=at(-1e-5),b=at(1e-5);
    for(const id of Object.keys(a))assert.ok(distance(a[id],b[id])<.001,id);
  }
});

test('custom profiles use their own pivot and rebind a moving texel across triangles',()=>{
  const layer=layers.find(l=>l.name==='眼L');
  const custom=FaceSurface.create([{...layer,name:'eye'}],{
    pivot:[570,409],marks:{eye:[[21,557,415,'pupil'],[22,602,416]]}
  });
  const raw=custom.project(0,0),paint={eye(role,x,y){
    assert.equal(role,'pupil');
    assert.deepEqual([x,y],[50,45]);
    return [x+10.27,y-5.6];
  }};
  const values=sample('眼L',567.27,409.4);
  for(const yaw of [-30,-11,0,17,30])for(const pitch of [-30,0,12,30]){
    const fixed=custom.project(yaw,pitch,Math.PI/2,4,-3);
    const live=custom.project(yaw,pitch,Math.PI/2,4,-3,paint);
    let x=0,y=0;
    values.forEach(([u,v],k)=>{
      const w=Math.max(0,1-Math.abs(k%3-1-yaw/30))*
        Math.max(0,1-Math.abs(Math.floor(k/3)-1+pitch/30));
      x+=w*u;y+=w*v;
    });
    assert.ok(distance(live[21],[574-(y-409),406+(x-570)])<.0001);
    assert.deepEqual(live[22],fixed[22]);
  }
  assert.deepEqual(custom.project(0,0),raw);
});
