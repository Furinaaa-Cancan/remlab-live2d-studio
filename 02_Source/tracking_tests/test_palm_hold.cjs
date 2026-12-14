const test=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs"),path=require("node:path"),vm=require("node:vm");
const read=f=>fs.readFileSync(path.resolve(__dirname,f),'utf8');
const Mapping=require('../hand_capture.js'),PalmContact=require('../palm_contact.js');
const Skin=vm.runInNewContext(read('../glove_skin.js')+';GloveSkin');
const model=JSON.parse(read('../../01_Player/Handcap.html').split('<script id="model" type="application/json">')[1].split('</script>')[0]);
const rigs=model.gloveRig;
const rest=rigs.map(r=>r.joints);
const skins=rigs.map(r=>Skin.create(r));
function sample({gap=.032,roll=90,shift=0,tilt=0,aspect=16/9,scale=1,deltaZ=0}={}){
  const poses=rest.map((q,i)=>q.map(([x,y,z],j)=>{
   if(j>1&&j<5){z=-18;x=(i?1:-1)*(30+(j-1)*4);y=-36-27*(j-1)}
   if(j>5&&j%4!==1){z=-9; x=q[Math.floor((j-1)/4)*4+1][0]}

    const a=(i?-1:1)*roll*Math.PI/180,b=tilt*Math.PI/180;
    const h=x*Math.cos(a)+z*Math.sin(a),d=-x*Math.sin(a)+z*Math.cos(a);
    return [h*Math.cos(b)-y*Math.sin(b),h*Math.sin(b)+y*Math.cos(b),d];
  }));
  const body=[];
  const hands=poses.map((q,i)=>{
    const world=q.map(([x,y,z])=>({x:-x/1000,y:y/1000,z:z/1000}));
    const cx=.5+(i?1:-1)*gap/2,cy=.65+(i?shift*aspect:0);
    const points=world.map(({x,y,z})=>({x:cx+x,y:cy+y*aspect,z}));
    body[5-i]={x:cx,y:cy,visibility:.98,world:{z:i?deltaZ:0}};
    return {side:i?'Left':'Right',trackId:i+1,points,raw:points,world,body,bodyAge:0,
       fingers:Array.from({length:5},()=>({reliable:true,curl:.05})),palmPx:95};
  });
  const goals=hands.map((h,i)=>({x:483+(.5-h.points[0].x)*1680*scale,y:670+(h.points[0].y-.65)*1680*scale/aspect,
     trackId:i+1,joints:Mapping.skeleton(rest[i])(h,0,aspect).joints}));
  return {goals,hands,aspect};
}

function tracker(){
  const pair=PalmContact.create(rigs,Skin),map=Mapping.create(rest,null,pair);
  const face=[];
  face[234]={x:.4275,y:.375,z:0};face[454]={x:.5725,y:.375,z:0};
  let time=0;
  return options=>{
    const {hands,aspect}=sample(options);
    if(options.edit)options.edit({hands});
    if(options.drop)for(const s of options.drop)hands.splice(hands.findIndex(h=>h.side===s),1);
    map.observe(face,time,aspect);
    const row=map.update((time/16)%2?hands.reverse():hands,time,aspect,options.scale??1,undefined,options.pose?.(time));
    time+=16;
    return {row,time:time-16};
  };
}


const Drag=vm.runInNewContext(read('../hands_drag.js')+';HandDrag',{performance});
const n=634,view=[0,0,1280,720];

// Run the mapping, PalmContact and the arm solver together, frame by
// frame, and report which gloves still follow the camera.
function scene(){
  const tick=tracker(),drag=Drag.create({model,hit:()=>false,liveHit:()=>false});
  return options=>{
    const {row,time}=tick(options);
    drag.track(row,time);
    drag.frame(n,view,model.root[n],time);
    return {row,live:[0,1].map(s=>!!drag.cameraGoal(s)),wrists:[0,1].map(s=>drag.joints(s))};
  };
}

test('pressed palms whose fingers the tracker distrusts still pair',()=>{
  const tick=tracker();
  const distrust=o=>{const {hands}=o;for(const h of hands)h.fingers.forEach(f=>{f.reliable=false})};
  let row;
  for(let i=0;i<18;i++){
    // Same pose; every finger flagged unreliable, as when palms hide them.
    row=tick({roll:90,gap:.032,edit:distrust});
  }
  assert.ok(row.row[0].palmContact?.weight>.98);
});

test('gloves in palm contact stay together while the tracker loses both hands',()=>{
  const run=scene();
  let r;
  for(let i=0;i<30;i++)r=run({roll:90,gap:.032});
  assert.ok(r.row[0].palmContact?.weight>.98);
  // 0.8 s with no hands: still held. Two seconds: released.
  for(let i=0;i<50;i++)r=run({roll:90,gap:.032,drop:['Left','Right']});
  assert.deepEqual(r.live,[true,true]);
  for(let i=0;i<75;i++)r=run({roll:90,gap:.032,drop:['Left','Right']});
  assert.deepEqual(r.live,[false,false]);
});

test('separate hands are released at the usual 170 ms',()=>{
  const run=scene();
  let r;
  for(let i=0;i<30;i++)r=run({roll:90,gap:.15});
  assert.equal(r.row[0].palmContact,undefined);
  for(let i=0;i<14;i++)r=run({roll:90,gap:.15,drop:['Left','Right']});
  assert.deepEqual(r.live,[false,false]);
});

test('a lost hand is released when the visible hand moves away from it',()=>{
  const run=scene();
  let r;
  for(let i=0;i<30;i++)r=run({roll:90,gap:.032});
  // The left hand stays in place: the right one is held.
  for(let i=0;i<30;i++)r=run({roll:90,gap:.032,drop:['Right']});
  assert.equal(r.live[0],true);
  // The left hand moves well away: the right one is released.
  for(let i=0;i<40;i++)r=run({roll:90,gap:.032+.006*i,drop:['Right']});
  assert.equal(r.live[0],false);
});

// Body-model wrists, as the capture page passes them: right then left.
const wrists=(gap,dy=0)=>t=>({wrists:{t,right:{x:.5-gap/2,y:.65+dy,visibility:.9},left:{x:.5+gap/2,y:.65+dy,visibility:.9}}});

test('pressed palms stay together and move with the body wrists while both hands are lost',()=>{
  const run=scene();
  let r;
  for(let i=0;i<30;i++)r=run({roll:90,gap:.032,pose:wrists(.04)});
  const before=r.row.map(g=>[g.x,g.y]);
  // Two seconds with no hands; the wrists move down together.
  for(let i=0;i<125;i++)r=run({roll:90,gap:.032,drop:['Left','Right'],pose:wrists(.04,.03*Math.min(1,i/60))});
  assert.deepEqual(r.live,[true,true]);
  assert.ok(r.row.every(g=>g?.pressed));
  const shift=r.row.map((g,s)=>[g.x-before[s][0],g.y-before[s][1]]);
  for(const [dx,dy] of shift)assert.ok(Math.abs(dx)<1e-6&&dy>20,JSON.stringify(shift));
  assert.ok(Math.abs(shift[0][1]-shift[1][1])<1e-6);
});

test('separating body wrists end the pressed pose',()=>{
  const run=scene();
  let r;
  for(let i=0;i<30;i++)r=run({roll:90,gap:.032,pose:wrists(.04)});
  for(let i=0;i<20;i++)r=run({roll:90,gap:.032,drop:['Left','Right'],pose:wrists(.04)});
  assert.ok(r.row.every(g=>g?.pressed));
  for(let i=0;i<10;i++)r=run({roll:90,gap:.032,drop:['Left','Right'],pose:wrists(.04+.04*i)});
  assert.ok(r.row.every(g=>!g));
});

test('without body wrists the pressed pose is not extended',()=>{
  const run=scene();
  let r;
  for(let i=0;i<30;i++)r=run({roll:90,gap:.032});
  for(let i=0;i<125;i++)r=run({roll:90,gap:.032,drop:['Left','Right']});
  assert.deepEqual(r.live,[false,false]);
});
