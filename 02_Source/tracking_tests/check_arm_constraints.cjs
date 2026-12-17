// node 02_Source/tracking_tests/check_arm_constraints.cjs /path/to/Pages/dist
// Exercise the actual published solvers and drawing coordinates without a camera.
const assert=require('node:assert/strict'),test=require('node:test');
const fs=require('node:fs'),path=require('node:path'),zlib=require('node:zlib');
const read=name=>fs.readFileSync(path.join(process.argv[2],name));
const html=read('index.html').toString(),other=read('columbina/index.html').toString();
const raw=zlib.gunzipSync(read(html.match(/scene-[a-f0-9]+\.bin/)[0]));
const model=JSON.parse(raw.subarray(4+raw.readUInt32LE()).toString());
const block=(text,start,end)=>{
  const i=text.indexOf(start),j=text.indexOf(end,i+1);
  assert.ok(i>=0&&j>i,start);
  return text.slice(i,j);
};
const code=block(html,'const HandDrag=(()=>{','\n})();')+'\n})();';
const drag=new Function('performance',code+';return HandDrag')({now:()=>0});
const box=[0,0,1600,1240],unit=[1,0,0,0,1,0,0,0,1];
const canvas={getBoundingClientRect:()=>({left:0,top:0,width:box[2],height:box[3]})};
const point=(clientX,clientY)=>({clientX,clientY,pointerId:1,button:0});
const {cos,sin,PI,hypot}=Math;

test('both players share the same depth and hinge geometry',()=>{
  assert.ok(code.includes(block(other,'  const foldLimit=', '  function solve(')));
  assert.ok(code.includes(block(other,'  function restore(', '  // Roll of the hand')));
});

for(const side of [0,1])test('Sandrone drag, pin and return for arm '+side,()=>{
  const arm=drag.create({canvas,model,hit:s=>s===side});
  const [ax,ay]=model.anchors[side][0],rest=model.arms[0][side];
  const palm=model.palmAngles[0][side];
  const sample=t=>arm.frame(0,box,unit,t)[side];
  let minUpper=Infinity,minLower=Infinity;
  function check(p){
    const [x,y,wx,wy]=p,{flexion,elbowDepth,wristDepth}=arm.space(side,p);
    const upper=hypot(x-ax,y-ay),lower=hypot(wx-x,wy-y);
    assert.ok(flexion<=150+1e-6&&wristDepth>=elbowDepth,'invalid fold or wrist depth');
    assert.ok(upper>=85&&lower>=96-1e-6,'collapsed sleeve');
    minUpper=Math.min(minUpper,upper);minLower=Math.min(minLower,lower);
  }
  for(const grip of [0,48,250]){
    const x=rest[2]+grip*cos(palm),y=rest[3]+grip*sin(palm);
    for(let j=0;j<36;j++){
      const dx=ax+625*cos(j*PI/18)-x,dy=ay+625*sin(j*PI/18)-y;
      function run(steps){
        arm.reset();sample(0);
        assert.ok(arm.down(point(x,y)));
        let pose=sample(0);
        for(let i=1;i<=steps;i++){
          const prev=pose;
          arm.move(point(x+dx*i/steps,y+dy*i/steps));
          pose=sample(0);
          check(pose);
          if(steps>1)assert.ok(hypot(pose[0]-prev[0],pose[1]-prev[1])<24,'elbow jump');
        }
        return pose;
      }
      const sparse=run(1),dense=run(Math.ceil(hypot(dx,dy)/3));
      assert.ok(hypot(...dense.slice(0,4).map((x,i)=>x-sparse[i]))<.01,'event-rate dependence');
      arm.up(point(x+dx,y+dy),true);
      assert.ok(arm.fixed);
      arm.unpin();
      for(let t=10;t<300;t+=10)check(sample(t));
      assert.deepEqual(sample(300),rest);
    }
  }
  assert.ok(minUpper<180&&minLower<100,'missing foreshortening');
});

// Both live views use this same rest pose (frame 635 in the longer clip).
// Grab a tracked wrist while most of the upper arm points into the camera.
for(const [name,player] of [['Sandrone',html],['Columbina',other]]){
  test(name+' restores the full bone after taking over a foreshortened pose',()=>{
    const solver=block(player,'const HandDrag=(()=>{','\n})();')+'\n})();';
    const api=new Function('performance',solver+';return HandDrag')({now:()=>2000});
    const arm=api.create({canvas,model,hit:()=>false,liveHit:s=>s===0});
    const [ax,ay]=model.anchors[0][0],u=86,q=150,angle=1.4*PI;
    const x=ax+q*cos(angle),y=ay+u+q*sin(angle);
    const g={x,y,joints:model.gloveRig[0].joints,direction:-PI/2,size:99,trackId:1,
      projection:1,forearm:{dx:(ax-x)*340/346,dy:(ay+u-y)*340/346,
        weight:1,upper:u/288,lower:q/346,facing:Math.sqrt(1-(q/346)**2)}};
    const sample=t=>arm.frame(0,box,unit,t)[0];
    let pose=sample(0);
    for(let i=0;i<40;i++){
      arm.track([g,null],i*40);
      pose=sample(i*40);
    }
    assert.ok(hypot(pose[0]-ax,pose[1]-ay)<100);
    const [,,wx,wy]=pose;
    assert.ok(arm.down(point(wx,wy)));
    const target=point(wx+81,wy-92);
    arm.move(target);arm.up(target);
    for(let t=2010;t<2300;t+=10){
      pose=sample(t);
      assert.ok(arm.space(0,pose).flexion<=150+1e-6,'overfold on release');
    }
    const rest=sample(2300);
    assert.ok(hypot(...pose.slice(0,4).map((v,i)=>v-rest[i]))<8,'snap on final frame');
  });
}

// Columbina's pointer solver is her own. Sweep each hand sideways past her
// mouth one unit at a time: the elbow once jumped 100 units round the
// shoulder there for a single unit of pointer travel.
test('Columbina drag keeps the elbow continuous past the face',()=>{
  const raw=zlib.gunzipSync(read(other.match(/columbina-[a-f0-9]+\.bin/)[0]));
  const scene=JSON.parse(raw.subarray(4+raw.readUInt32LE()).toString());
  const ref={...scene.sand,gloveRig:scene.gloveRig};
  const solver=block(other,'const HandDrag=(()=>{','\n})();')+'\n})();';
  const api=new Function('performance',solver+';return HandDrag')({now:()=>0});
  for(const n of [635,496,399,0,300,421])for(const side of [0,1]){
    const arm=api.create({canvas,model:ref,hit:s=>s===side});
    const sample=()=>arm.frame(n,box,unit,0)[side];
    const [ax,ay]=ref.anchors[side][0],rest=ref.arms[n][side],k=ax<480?-1:1;
    for(const deg of [-125,-120,-117,-114,-110])for(const r of [200,240,280,320]){
      const x=ax+k*(r*cos(deg*PI/180)-40),y=ay+r*sin(deg*PI/180);
      arm.reset();sample();
      assert.ok(arm.down(point(rest[2],rest[3])));
      const steps=Math.ceil(hypot(x-rest[2],y-rest[3])/2);
      for(let i=1;i<=steps;i++)arm.move(point(rest[2]+(x-rest[2])*i/steps,rest[3]+(y-rest[3])*i/steps));
      let pose=sample();
      for(let i=1;i<=80;i++){
        const prev=pose;
        arm.move(point(x+k*i,y));
        pose=sample();
        assert.ok(hypot(pose[0]-prev[0],pose[1]-prev[1])<24,`elbow jump near the face (frame ${n}, arm ${side})`);
      }
      arm.up(point(x+k*80,y));
    }
  }
});

// Lifting a hand from beside her face to above her shoulder turns the elbow
// about 95 degrees. It turned within a short span of reach, so the elbow ran
// about five times as far as the hand and a quick lift threw it from her side
// to overhead in a few frames. It now moves at most about 2.5 times as far.
test('Columbina drag lifts the elbow no faster than about three times the hand',()=>{
  const raw=zlib.gunzipSync(read(other.match(/columbina-[a-f0-9]+\.bin/)[0]));
  const scene=JSON.parse(raw.subarray(4+raw.readUInt32LE()).toString());
  const ref={...scene.sand,gloveRig:scene.gloveRig};
  const solver=block(other,'const HandDrag=(()=>{','\n})();')+'\n})();';
  const api=new Function('performance',solver+';return HandDrag')({now:()=>0});
  for(const n of [496,635,0])for(const side of [0,1]){
    const arm=api.create({canvas,model:ref,hit:s=>s===side});
    const sample=()=>arm.frame(n,box,unit,0)[side];
    const [ax,ay]=ref.anchors[side][0],rest=ref.arms[n][side],k=ax<480?-1:1;
    for(const [sx,sy] of [[-20,-60],[-40,-20],[10,-80],[-60,40],[30,60]])
    for(const [ex,ey] of [[60,-230],[120,-200],[160,-120],[100,-260]]){
      arm.reset();sample();
      assert.ok(arm.down(point(rest[2],rest[3])));
      let px=rest[2],py=rest[3];
      const go=(x,y,check)=>{
        const steps=Math.ceil(hypot(x-px,y-py)/2),ox=px,oy=py,step=hypot(x-ox,y-oy)/steps;
        let pose=sample();
        for(let i=1;i<=steps;i++){
          const prev=pose;
          px=ox+(x-ox)*i/steps;py=oy+(y-oy)*i/steps;
          arm.move(point(px,py));pose=sample();
          if(check)assert.ok(hypot(pose[0]-prev[0],pose[1]-prev[1])<3.2*step,
            `elbow outruns the hand (frame ${n}, arm ${side}, from ${sx},${sy} to ${ex},${ey})`);
        }
      };
      go(ax+k*sx,ay+sy,false);go(ax+k*ex,ay+ey,true);
      arm.up(point(px,py));
    }
  }
});

// A person lifting a hand to the head brings the elbow forward, so from the
// front the upper arm looks shorter. Swung at full length in the picture plane
// the elbow ran out past her side like a windmill and left the frame.
test('Columbina drag brings a raised elbow forward',()=>{
  const raw=zlib.gunzipSync(read(other.match(/columbina-[a-f0-9]+\.bin/)[0]));
  const scene=JSON.parse(raw.subarray(4+raw.readUInt32LE()).toString());
  const ref={...scene.sand,gloveRig:scene.gloveRig};
  const solver=block(other,'const HandDrag=(()=>{','\n})();')+'\n})();';
  const api=new Function('performance',solver+';return HandDrag')({now:()=>0});
  let raised=0;
  for(const n of [496,635,0])for(const side of [0,1]){
    const arm=api.create({canvas,model:ref,hit:s=>s===side});
    const sample=()=>arm.frame(n,box,unit,0)[side];
    const [ax,ay]=ref.anchors[side][0],rest=ref.arms[n][side],k=ax<480?-1:1;
    const upper=hypot(rest[0]-ax,rest[1]-ay);
    for(const [ex,ey] of [[60,-230],[120,-200],[160,-120],[100,-260],[200,-60]]){
      arm.reset();sample();
      assert.ok(arm.down(point(rest[2],rest[3])));
      const tx=ax+k*ex,ty=ay+ey,steps=60;
      for(let i=1;i<=steps;i++)arm.move(point(rest[2]+(tx-rest[2])*i/steps,rest[3]+(ty-rest[3])*i/steps));
      const pose=sample(),r=hypot(pose[0]-ax,pose[1]-ay);
      if(pose[1]<ay+20){
        raised++;
        assert.ok(r<.86*upper,`raised elbow at full length (frame ${n}, arm ${side}, to ${ex},${ey}): ${(r/upper).toFixed(2)}`);
        assert.ok(r>.55*upper,`raised elbow folded into the shoulder (frame ${n}, arm ${side}, to ${ex},${ey})`);
      }
      arm.up(point(tx,ty));
    }
  }
  assert.ok(raised>=12,`only ${raised} raised poses checked`);
});
