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

// Compute the complete glove silhouettes along horizontal rows. Include
// thumbs and all materials independently of the solver's palm-edge band.
function visualGaps(goals,first=33){
  const edges=goals.map((g,i)=>{
    const points=skins[i].deform(g.joints),tri=rigs[i].triangles;
    const out=Array(13).fill(-Infinity);
    for(let j=0;j<tri.length;j++){
      const a=3*tri[j],b=3*tri[j%3===2?j-2:j+1];
      const ay=-points[a+1],by=-points[b+1];
      if(ay===by||Math.max(ay,by)<first||Math.min(ay,by)>first+36)continue;
      for(let k=0;k<out.length;k++){
        const u=(first+3*k-ay)/(by-ay);
        if(u>=0&&u<=1)out[k]=Math.max(out[k],(i?1:-1)*(points[a]+u*(points[b]-points[a])));
      }
    }
    return out;
  });
  return edges[0].map((x,i)=>goals[0].x-goals[1].x-x-edges[1][i]);
}

function tracker(){
  const pair=PalmContact.create(rigs,Skin),map=Mapping.create(rest,null,pair);
  const face=[];
  face[234]={x:.4275,y:.375,z:0};face[454]={x:.5725,y:.375,z:0};
  let time=0;
  return options=>{
    const {hands,aspect}=sample(options);
    map.observe(face,time,aspect);
    const row=map.update((time/16)%2?hands.reverse():hands,time,aspect,options.scale??1);
    time+=16;
    return row;
  };
}

test('opposed and side-by-side palms touch on the two actual glove meshes',()=>{
  for(const [roll,gap] of [[90,.032],[85,.037],[0,.086],[180,.086]]){
    for(const [aspect,scale] of [[16/9,1],[4/3,.82],[.85,1.23]]){
      const tick=tracker();
      let row;
      for(let i=0;i<18;i++)row=tick({roll,gap,aspect,scale});
      assert.ok(row[0].palmContact?.weight>.98);
      assert.ok(Math.abs(row[0].x+row[1].x-966)<1e-6);
      const gaps=visualGaps(row);
      assert.ok(gaps.filter(x=>Math.abs(x)<5).length>=4,[roll,gaps]);
      assert.ok(Math.min(...gaps)<2&&Math.min(...gaps)>-11,[roll,gaps]);
    }
  }
});

test('continuous horizontal approach, hold and release leave both wrists independent',()=>{
  for(const [roll,end] of [[90,.032],[0,.086],[180,.086]]){
    const tick=tracker();
    let prior,peak=0;
    for(let i=0;i<=160;i++){
      const f=Math.max(0,(Math.abs(i-80)-20)/60);
      const gap=end+(.18-end)*(.5-.5*Math.cos(Math.PI*f));
      const row=tick({gap,roll});
      if(prior)peak=Math.max(peak,Math.abs(prior[0].x-row[0].x));
      assert.ok(Math.abs(row[0].x+row[1].x-966)<.001);
      if(i===80)assert.ok(row[0].palmContact?.weight>.98);
      if(!i||i===160){
        assert.equal(row[0].palmContact,undefined);
        assert.ok(Math.abs(row[0].x-(483+.09*244/.145))<.001);
      }
      prior=row;
    }
    assert.ok(peak<14,'one wrist jumped '+peak);
  }
});

test('separate, outward, crossed, vertical offset, different depth or fast crossing stay free',()=>{
  for(const o of [{gap:.15},{roll:-90},{gap:-.06},{shift:.058},{deltaZ:.22},{roll:0,gap:.035}]){
    const tick=tracker();
    for(let i=0;i<24;i++)assert.equal(tick(o)[0].palmContact,undefined);
  }
  const tick=tracker();
  for(let i=0;i<15;i++)assert.equal(tick({roll:0,gap:.17-.018*i})[0].palmContact,undefined);
});

test('one hand, inferred samples, gestures near the face and other active contacts have priority',()=>{
  for(const change of [
    ({hands,goals})=>{hands.pop();goals[1]=null},
    ({goals})=>{goals[0].behindHead=true},
    ({goals})=>{goals[1].inferred=true},
    ({goals})=>{goals[0].contact={weight:.95}},
    ({goals})=>{goals[1].chest={weight:.85}},
    ({hands})=>{hands[0].held=true},
    // A fist: the estimated fingertips fold back to the knuckles.
    ({goals})=>{for(let r=5;r<=17;r+=4){const q=goals[1].joints;q[r+2]=q[r+1].map((v,k)=>(v+q[r][k])/2);q[r+3]=q[r].slice()}}
  ]){
    const pair=PalmContact.create(rigs,Skin);
    for(let i=0;i<14;i++){
      const row=sample();change(row);
      const before=structuredClone(row.goals);
      pair(row.hands,row.goals,16*i,row.aspect);
      assert.deepEqual(row.goals,before);
    }
  }
});

test('prayer follows the fingertip gap by turning wrists without deforming fingers',()=>{
  const pair=PalmContact.create(rigs,Skin);
  let row,initial;
  for(let i=0;i<18;i++){
    row=sample({roll:90,gap:.032});
    initial=structuredClone(row.goals);
    pair(row.hands,row.goals,i*16,row.aspect);
  }
  assert.ok(Math.min(...visualGaps(initial,136))>15);
  const tip=visualGaps(row.goals,136);
  assert.ok(Math.min(...tip)<3&&Math.min(...tip)>-5,tip);
  for(const [s,g] of row.goals.entries()){
    const dist=(q,i,j)=>Math.hypot(...q[i].map((v,k)=>v-q[j][k]));
    for(let i=1;i<21;i++)for(let j=0;j<i;j++)
      assert.ok(Math.abs(dist(g.joints,i,j)-dist(initial[s].joints,i,j))<1e-5);
  }
});

test('two adjacent palms on the torso preserve their shared midpoint',()=>{
  const pair=PalmContact.create(rigs,Skin);
  let row;
  for(let i=0;i<22;i++){
    row=sample({roll:180,gap:.086});
    row.goals.forEach(g=>{g.chest={weight:.95};g.x+=32});
    pair(row.hands,row.goals,i*16,row.aspect);
  }
  assert.ok(row.goals.every(g=>g.palmContact?.weight>.98));
  assert.ok(Math.abs(row.goals[0].x+row.goals[1].x-1030)<1e-6);
});
