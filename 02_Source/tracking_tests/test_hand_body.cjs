// node --test 02_Source/tracking_tests/test_hand_body.cjs
const test=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const Mapping=require('../hand_capture.js'),Palms=require('../palm_contact.js');
const read=file=>fs.readFileSync(path.join(__dirname,file),'utf8');
const Skin=vm.runInNewContext(read('../glove_skin.js')+';GloveSkin');
const Surface=vm.runInNewContext(read('../face_surface.js')+';FaceSurface',{atob});
const model=JSON.parse(read('../../01_Player/Handcap.html')
  .split('<script id="model" type="application/json">')[1].split('</script>')[0]);
const rigs=model.gloveRig,rest=rigs.map(g=>g.joints),shoulders=model.anchors.map(a=>a[0]);
const close=(a,b,eps=1e-6)=>assert.ok(Math.abs(a-b)<eps,`${a} vs ${b}`);
const rotate=(x,y,r)=>[x*Math.cos(r)-y*Math.sin(r),x*Math.sin(r)+y*Math.cos(r)];
const centre=(q,k)=>q[0][k]/2+[5,9,13,17].reduce((sum,j)=>sum+q[j][k]/8,0);

// Rotate a known actor in square pixels, then reflect X back into raw
// camera space. Values here are in fractions of the original image width.
function camera(angle,aspect=16/9){
  const point=(x,y,z=0)=>{
    const [u,v]=rotate(x,y,angle);
    return {x:.5-u,y:.32+v*aspect,z,visibility:.99,world:{x:-u,y:v,z}};
  };
  const face=[];
  for(const [i,x,y] of [[234,.5,0],[454,-.5,0],[10,0,-.6],[1,0,.13],[152,0,.67],
    [33,.32,-.12],[263,-.32,-.12],[50,.24,.18],[280,-.24,.18]])
    face[i]=point(.145*x,.145*y);
  function hand(s,x,y,q=rest[s],body){
    const world=q.map(([u,v,z])=>point(u/1000,v/1000,z/1000).world);
    const points=q.map(([u,v,z])=>point(x+u/1000,y+v/1000,z/1000));
    return {side:s?'Left':'Right',trackId:s+1,points,raw:points,world,body,
      palmPx:90,fingers:Array.from({length:5},()=>({reliable:true,curl:1}))};
  }
  return {face,point,hand};
}

test('rotating the root leaves one wrist, all joints and both observed arm axes in camera alignment',()=>{
  for(const aspect of [.8,16/9])for(const s of [0,1]){
    const {face,point,hand}=camera(0,aspect),sign=s?-1:1;
    const body=[point(-.19,.175),point(.19,.175),point(-.2,.31,-.1),point(.2,.31,-.1),
      point(-.13,.12,-.25),point(.13,.12,-.25)];
    const h=hand(s,sign*.13,.12,rest[s],body),m=Mapping.create(rest);
    m.observe(face,0,aspect);
    const initial=m.update([h],0,aspect,1)[s],saved=structuredClone(initial);
    for(const [i,angle] of [.18,-.18,.08,0].entries()){
      const t=16*(i+1),origin=[499-i*9,413+i];
      const g=m.update([{...h,bodyAge:t}],t,aspect,1,null,null,angle,origin)[s];
      const check=(x,y,a,b)=>{
        const [u,v]=rotate(x,y,angle);
        close(u,a);close(v,b);
      };
      check(g.x-origin[0],g.y-origin[1],sign*.13*244/.145,.12*244/.145);
      close(g.direction+angle,initial.direction);
      for(const [j,[x,y,z]] of g.joints.entries()){
        check(x,y,...initial.joints[j]);close(z,initial.joints[j][2]);
      }
      const a=g.forearm,b=initial.forearm;
      check(a.dx,a.dy,b.dx,b.dy);
      check(a.upperAxis.x,a.upperAxis.y,b.upperAxis.x,b.upperAxis.y);
      assert.deepEqual(a.observation,b.observation);
    }
    assert.deepEqual(initial,saved,'a cached observation was mutated');
  }
});

test('a counter-rotating head retains the contact point on its local cheek',()=>{
  const surface=Surface.create(model.layers);
  for(const roll of [-.18,.18])for(const s of [0,1]){
    const head=-roll*1.6,origin=[483+121*Math.sin(head),531-121*Math.cos(head)];
    const {face,hand}=camera(head+roll),id=s?280:50;
    const tip=8,p=face[id];
    const h=hand(s,0,0);
    for(const v of h.points){
      v.x+=p.x-(.5+h.world[tip].x);
      v.y+=p.y-(.32+h.world[tip].y*16/9);
    }
    h.fingers[1].curl=0;
    const m=Mapping.create(rest),mesh=surface.project(0,0,head);
    m.observe(face,0,16/9);
    const g=m.update([h],0,16/9,1.3,mesh,null,roll,origin)[s];
    assert.equal(g.contact.tip,tip);
    close(g.x+g.joints[tip][0],mesh[id][0],.1);
    close(g.y+g.joints[tip][1],mesh[id][1],.1);
  }
});

test('chest and paired elbows use shoulder coordinates exactly once',()=>{
  for(const aspect of [4/3,16/9])for(const angle of [-.17,.17]){
    const {face,point,hand}=camera(angle,aspect),m=Mapping.create(rest,shoulders);
    const b=[point(-.19,.175),point(.19,.175),point(-.03,.265,-.1),point(.03,.265,-.1)];
    const hands=rest.map((q,s)=>{
      const sign=s?-1:1,pose=q.map(([x,y,z])=>[sign*y,sign*x,-z]);
      const x=.1*sign-centre(pose,0)/1000,y=.29-centre(pose,1)/1000;
      b[5-s]=point(x,y,-.11);
      const h=hand(s,x,y,pose,b);
      h.fingers.forEach(f=>f.curl=0);
      return h;
    });
    m.observe(face,0,aspect);
    const goals=m.update(hands,0,aspect,1,null,null,angle,[503,418]);
    for(const [s,g] of goals.entries()){
      const sign=s?-1:1;
      assert.ok(g.chest.weight>.99&&g.elbow.blend>.99);
      close(g.x+centre(g.joints,0),481.5+sign*.1*359/.38);
      close(g.y+centre(g.joints,1),679+.115*359/.38);
      close(g.elbow.x,sign*.03/.38);close(g.elbow.y,.09/.38);
    }
  }
});

test('palms held together retain the same gap under opposite body rolls',()=>{
  function measure(angle){
    const {face,hand}=camera(angle),m=Mapping.create(rest,null,Palms.create(rigs,Skin));
    const hands=rest.map((q,s)=>{
      const sign=s?-1:1;
      const h=hand(s,.016*sign,.17,q.map(([x,y,z])=>[sign*z,y,-sign*x]));
      h.fingers.forEach(f=>f.curl=.05);
      return h;
    });
    const before=structuredClone(hands);
    let out;
    for(let t=0;t<=250;t+=20){
      m.observe(face,t,16/9);
      out=m.update(hands,t,16/9,1,null,null,angle);
    }
    assert.deepEqual(hands,before);
    assert.ok(out[0].palmContact.weight>.98);
    return out;
  }
  const ref=measure(0);
  for(const angle of [-.18,.18])for(const [s,g] of measure(angle).entries()){
    close(g.palmContact.gap,ref[s].palmContact.gap,.001);
    close(g.x,ref[s].x,.001);close(g.y,ref[s].y,.001);
  }
});

test('a hidden wrist is reprojected from its last measured pose as the body turns',()=>{
  const {point,hand,face}=camera(0),m=Mapping.create(rest);
  const body=[point(-.19,.175),point(.19,.175),point(-.28,.10),point(.28,.08),
    point(-.22,.22),point(.1,-.01,.02)];
  const h=hand(0,.1,-.01,rest[0],body);
  const pose={body,head:{rightEar:point(.07,0,-.08),nose:point(0,0,-.18)}};
  m.observe(face,0,16/9);
  const seen=m.update([h],0,16/9,1,null,pose)[0];
  assert.ok(seen.behindHead);
  for(const [i,angle] of [.18,-.18,0].entries()){
    const t=25*(i+1),g=m.update([],t,16/9,1,null,{...pose,bodyAge:t},angle,[501,413])[0];
    assert.ok(g.inferred);
    const [x,y]=rotate(g.x-501,g.y-413,angle);
    close(x,seen.x-483);close(y,seen.y-410);
    const [a,b]=rotate(g.joints[8][0],g.joints[8][1],angle);
    close(a,seen.joints[8][0]);close(b,seen.joints[8][1]);
  }
});
