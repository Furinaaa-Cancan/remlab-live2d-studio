// node --test 02_Source/tracking_tests/test_forearm_twist.cjs
// Forearm roll (pronation/supination) read from the tracked knuckle line.
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const read=p=>fs.readFileSync(path.resolve(__dirname,p),'utf8');
const Drag=vm.runInNewContext(read('../hands_drag.js')+';HandDrag',{performance});
const model=JSON.parse(read('../../01_Player/Handcap.html')
  .split('<script id="model" type="application/json">')[1].split('</script>')[0]);
const frame=634,view=[0,0,1280,720];

// Rotate 3D points about a unit axis (Rodrigues).
function turn(points,[ax,ay,az],angle){
  const c=Math.cos(angle),s=Math.sin(angle);
  return points.map(([x,y,z])=>{
    const d=ax*x+ay*y+az*z;
    return [x*c+(ay*z-az*y)*s+ax*d*(1-c),y*c+(az*x-ax*z)*s+ay*d*(1-c),z*c+(ax*y-ay*x)*s+az*d*(1-c)];
  });
}

function driver(s,fps=60){
  const rig=Drag.create({model,hit:()=>false});
  const [ax,ay]=model.anchors[s][0],sign=s?-1:1;
  let time=0;
  const draw=()=>rig.frame(frame,view,model.root[frame],time)[s];
  draw();
  const tick=(x,y,joints,facing=0)=>{
    const goals=[null,null];
    // A forearm towards the lens is observed short in the image.
    const k=facing?.2:1;
    goals[s]={x:ax+sign*x,y:ay+y,direction:0,projection:1,joints,size:90,trackId:s,
      forearm:{dx:sign*-40*k,dy:-300*k,weight:1,facing,lower:facing?.2:undefined}};
    rig.track(goals,time);time+=1000/fps;
    return draw();
  };
  return {tick,twist:()=>rig.twist(s,time)};
}

const rest=s=>model.gloveRig[s].joints;

test('rest knuckles give no roll; a quarter turn either way gives opposite rolls',()=>{
  for(const s of [0,1]){
    const {tick,twist}=driver(s);
    let pose;
    for(let i=0;i<90;i++)pose=tick(60,300,rest(s));
    assert.ok(Math.abs(twist())<.2,'rest '+twist());
    const [ex,ey,wx,wy]=pose,len=Math.hypot(wx-ex,wy-ey);
    const axis=[(wx-ex)/len,(wy-ey)/len,0];
    const result={};
    for(const r of [-90,90]){
      const joints=turn(rest(s),axis,r*Math.PI/180);
      for(let i=0;i<90;i++)tick(60,300,joints);
      result[r]=twist();
    }
    // Turning the cuff's front about the forearm by +90 degrees moves it
    // towards the forearm's left normal (-dy,dx): a positive roll.
    assert.ok(result[90]>.75&&result[-90]<-.75,JSON.stringify(result));
  }
});

test('a depth sign error at an edge-on palm cannot snap the sleeve across',()=>{
  for(const s of [0,1]){
    const {tick,twist}=driver(s);
    let pose;
    for(let i=0;i<60;i++)pose=tick(60,300,rest(s));
    const [ex,ey,wx,wy]=pose,len=Math.hypot(wx-ex,wy-ey);
    const axis=[(wx-ex)/len,(wy-ey)/len,0];
    const up=turn(rest(s),axis,Math.PI/2),down=turn(rest(s),axis,-Math.PI/2);
    for(let i=0;i<60;i++)tick(60,300,up);
    let last=twist(),largest=0;
    // Every third frame reports the knuckle line through the other depth.
    for(let i=0;i<120;i++){
      tick(60,300,i%3===2?down:up);
      const t=twist();
      largest=Math.max(largest,Math.abs(t-last));
      last=t;
    }
    assert.ok(largest<.2,'per-frame change '+largest);
    assert.ok(last>.25,'majority evidence lost '+last);
  }
});

test('a forearm pointing into the lens holds the roll instead of guessing',()=>{
  for(const s of [0,1]){
    const {tick,twist}=driver(s);
    for(let i=0;i<60;i++)tick(60,300,rest(s),1);
    const before=twist();
    // Spin the hand about the line of sight: no forearm roll is observable.
    for(let i=0;i<120;i++)tick(60,300,turn(rest(s),[0,0,1],i*.2),1);
    assert.ok(Math.abs(twist()-before)<.35,`${before} → ${twist()}`);
    assert.ok([...Array(5)].every(()=>Number.isFinite(twist())));
  }
});

test('a released hand fades the roll back to the painted cuff',()=>{
  const s=0,rig=Drag.create({model,hit:()=>false});
  let time=0;
  rig.frame(frame,view,model.root[frame],time);
  const [ax,ay]=model.anchors[s][0];
  const axis=[0,1,0];
  for(let i=0;i<60;i++){
    rig.track([{x:ax+60,y:ay+300,direction:0,projection:1,joints:turn(rest(s),axis,1.2),
      size:90,trackId:0},null],time);
    time+=16;rig.frame(frame,view,model.root[frame],time);
  }
  assert.ok(Math.abs(rig.twist(s,time))>.3);
  rig.track([null,null],time);
  rig.track([],time);
  // No more observations: after the hold and the 300 ms return it is gone.
  for(let i=0;i<60;i++){time+=16;rig.frame(frame,view,model.root[frame],time)}
  assert.equal(rig.twist(s,time),0);
});
