// node --test 02_Source/tracking_tests/test_palm_angles.cjs
const test=require('node:test');
const assert=require('node:assert/strict');
const path=require('node:path'),fs=require('node:fs');
const {skeleton}=require('../hand_capture.js');
const page=fs.readFileSync(path.join(__dirname,'../../01_Player/Handcap.html'),'utf8');
const rig=JSON.parse(page.split('<script id="model" type="application/json">')[1].split('</script>')[0]).gloveRig;
const aspect=16/9,deg=Math.PI/180;
const sub=(a,b)=>a.map((x,i)=>x-b[i]);
const norm=a=>Math.hypot(...a);
const dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0);
const cross=([x,y,z],[u,v,w])=>[y*w-z*v,z*u-x*w,x*v-y*u];
const normal=q=>cross(q[9],sub(q[5],q[17]));
const angle=(a,b)=>Math.acos(Math.min(1,Math.max(-1,dot(a,b)/norm(a)/norm(b))))/deg;

function rotate([x,y,z],a,b,c){
  const p=x*Math.cos(a)-z*Math.sin(a),q=x*Math.sin(a)+z*Math.cos(a);
  const r=y*Math.cos(b)-q*Math.sin(b),s=y*Math.sin(b)+q*Math.cos(b);
  return [p*Math.cos(c)-r*Math.sin(c),p*Math.sin(c)+r*Math.cos(c),s];
}

// Project an off-axis hand through a pinhole. Depth leaks into XY when the
// palm is edge-on. Add subpixel landmark noise and a separate image Z scale.
function sample(pose,t){
  const world=pose.map(([x,y,z])=>({x:-x/1000,y:y/1000,z:z/1000}));
  const raw=world.map(({x,y,z},j)=>({
    x:.5+(.17+x)/(1+z/.45)+.0007*Math.sin(t*47+j*1241),
    y:.55+aspect*(.07+y)/(1+z/.45)+.0012*Math.sin(t*127+j*3),
    z:z*1.4
  }));
  return {raw,world,fingers:Array.from({length:5},()=>({reliable:true}))};
}

test('palm up and down, tray turns continuously through the optical axis',()=>{
  for(const {joints:rest} of rig)for(const sign of [-1,1]){
    const solve=skeleton(rest);
    let last;
    for(let i=0;i<=180;i++){
      const pose=rest.map(v=>rotate(v,sign*Math.PI/2,i*deg,Math.PI/2));
      const out=solve(sample(pose,i),i*1000/60,aspect);
      const q=out.joints;
      assert.ok(angle(normal(q),normal(pose))<.1);
      assert.ok(norm(sub(q[12],pose[12]))<12);
      assert.ok(Math.abs(out.projection-Math.abs(Math.cos(i*deg)))<.05);
      if(last){
        const turn=out.direction-last.direction;
        assert.ok(Math.abs(Math.atan2(Math.sin(turn),Math.cos(turn)))<21*deg);
        for(const tip of [4,8,12,16,20])
          assert.ok(norm(sub(q[tip],last.joints[tip]))<6);
      }
      last=out;
    }
  }
});

test('broadside to horizontal, edge-on and back preserves the metacarpals and 15 bones',()=>{
  for(const {joints:rest} of rig){
    const solve=skeleton(rest);
    let last;
    for(let i=0;i<=360;i++){
      const pose=rest.map(v=>rotate(v,i*deg,0,Math.PI/2));
      const {joints:q}=solve(sample(pose,i),i*1000/60,aspect);
      assert.ok(angle(normal(q),normal(pose))<6);
      if(last)assert.ok(angle(normal(last),normal(q))<3);
      for(let j=1;j<=20;j++){
        const k=(j-1)%4===0?0:j-1;
        assert.ok(Math.abs(norm(sub(q[j],q[k]))-norm(sub(rest[j],rest[k])))<.0001);
      }
      last=q;
    }
  }
});

test('one-frame depth reversal on a horizontal palm cannot turn the glove over',()=>{
  for(const {joints:rest} of rig){
    const solve=skeleton(rest);
    const pose=rest.map(v=>rotate(v,Math.PI/2,0,Math.PI/2));
    for(let i=0;i<15;i++){
      const h=sample(pose,i);
      if(i===4)for(const p of h.world)p.z*=-1;
      const {joints:q}=solve(h,i*1000/60,aspect);
      assert.ok(angle(normal(q),normal(pose))<24);
      if(i===14)assert.ok(angle(normal(q),normal(pose))<1);
    }
  }
});

test('a depth reversal repeated for a few images is held; a real fast turn is not',()=>{
  for(const {joints:rest} of rig){
    // A horizontal palm read reversed in three of four images at 30 Hz.
    let solve=skeleton(rest);
    const pose=rest.map(v=>rotate(v,Math.PI/2,0,Math.PI/2));
    for(let i=0;i<20;i++){
      const h=sample(pose,i);
      if(i>=6&&i<10&&i!==8)for(const p of h.world)p.z*=-1;
      const {joints:q}=solve(h,i*1000/30,aspect);
      assert.ok(angle(normal(q),normal(pose))<12);
    }
    // Half a turn about the forearm in 0.3 s at 30 Hz is followed at once.
    solve=skeleton(rest);
    for(let i=0;i<=20;i++){
      const a=Math.PI*(1-Math.cos(Math.PI*Math.min(i/9,1)))/2;
      const pose=rest.map(v=>rotate(v,a,0,Math.PI/2));
      const {joints:q}=solve(sample(pose,i),i*1000/30,aspect);
      assert.ok(angle(normal(q),normal(pose))<15);
    }
  }
});

test('exactly centred optical crossing has no half-turn in one frame',()=>{
  for(const {joints:rest} of rig){
    const solve=skeleton(rest);
    let last,lowest=1;
    for(let i=0;i<=80;i++){
      const pose=rest.map(v=>rotate(v,Math.PI/2,(50+i)*deg,Math.PI/2));
      const h=sample(pose,i);
      h.raw=h.world.map(({x,y,z})=>({x:.5+x,y:.5+aspect*y,z}));
      const out=solve(h,i*1000/60,aspect);
      if(last)assert.ok(Math.abs(out.direction-last.direction)<21*deg);
      lowest=Math.min(lowest,out.projection);
      last=out;
    }
    assert.ok(lowest<.01);
    assert.ok(Math.cos(last.direction)<-.99);
  }
});

// A captured wrist and the projected image can agree while the independently
// regressed world skeleton is rotated. The preview is the direction reference.
function observed(rest,heading,roll,drift,aspect){
  const screen=rest.map(v=>rotate(v,roll,0,heading));
  const world=rest.map(v=>rotate(v,roll,0,heading+drift))
    .map(([x,y,z])=>({x:-x/1000,y:y/1000,z:z/1000}));
  const points=screen.map(([x,y,z])=>({x:.5-x/1000,y:.5+y*aspect/1000,z:z/1000}));
  return {points,raw:points,world,fingers:Array.from({length:5},()=>({reliable:true}))};
}
test('horizontal camera directions survive a biased world estimate on either hand',()=>{
  for(const {joints:rest} of rig)for(const ratio of [4/3,16/9])for(const sign of [-1,1]){
    const solve=skeleton(rest);
    for(let i=0;i<=60;i++){
      const h=observed(rest,sign*Math.PI/2,Math.sin(i*.1)*1.52,sign*18*deg,ratio);
      const {joints:q}=solve(h,i*1000/30,ratio);
      for(const j of [4,8,9,12,16,20]){
        const p=h.points[j],projected=[.5-p.x,(p.y-.5)/ratio,0];
        assert.ok(angle([q[j][0],q[j][1],0],projected)<1,'joint '+j);
      }
      for(let j=1;j<=20;j++){
        const parent=j%4===1?0:j-1;
        assert.ok(Math.abs(norm(sub(q[j],q[parent]))-norm(sub(rest[j],rest[parent])))<1e-4);
      }
    }
  }
});
test('preview direction is taken from filtered points with a noisy, divergent raw finger',()=>{
  for(const {joints:rest} of rig){
    const h=observed(rest,-Math.PI/2,.5,0,aspect);
    h.raw=structuredClone(h.points);
    for(let i=6;i<=8;i++)h.raw[i].y+=(i-5)*.014;
    const q=skeleton(rest)(h,0,aspect).joints,p=h.points[8];
    assert.ok(angle([q[8][0],q[8][1],0],[.5-p.x,(p.y-.5)/aspect,0])<1);
    assert.ok(q.every(v=>v.every(Number.isFinite)));
  }
});
