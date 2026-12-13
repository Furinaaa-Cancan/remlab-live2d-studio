// Exercise the live camera path without opening a camera or starting the player.
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const read=p=>fs.readFileSync(path.resolve(__dirname,p),'utf8');
const Drag=vm.runInNewContext(read('../hands_drag.js')+';HandDrag',{performance});
const model=JSON.parse(read('../../01_Player/Handcap.html')
  .split('<script id="model" type="application/json">')[1].split('</script>')[0]);
const frame=634,view=[0,0,1280,720];
const distance=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
const wrist=a=>a.slice(2,4);
const cue=(dx,dy,weight=1)=>({dx,dy,weight,facing:.6});

function driver(s,fps=60){
  const rig=Drag.create({model,hit:()=>false});
  const [ax,ay]=model.anchors[s][0],sign=s?-1:1;
  let time=0;
  const draw=()=>rig.frame(frame,view,model.root[frame],time)[s];
  draw();
  // Mirror the same local shoulder-space trajectory for both arms.
  return (x,y,forearm,direction=0,projection=1)=>{
    const goals=[null,null];
    if(x!=null)goals[s]={x:ax+sign*x,y:ay+y,direction,projection,
      joints:model.gloveRig[s].joints,size:90,trackId:s,
      forearm:forearm&&{...forearm,dx:sign*forearm.dx}};
    rig.track(goals,time);time+=1000/fps;
    const [ex,ey,wx,wy]=draw();
    const pose=[sign*(ex-ax),ey-ay,sign*(wx-ax),wy-ay];
    assert.ok(pose.every(Number.isFinite));
    const u=distance(pose,[0,0]),f=distance(pose,wrist(pose));
    assert.ok(u>=84.99&&u<=350.01,'upper arm '+u);
    assert.ok(f>=67.99&&f<=425.01,'forearm '+f);
    assert.ok(distance(wrist(pose),[0,0])<=773.01);
    return pose;
  };
}
function hold(tick,args,n=60){
  let pose;
  while(n--)pose=tick(...args);
  return pose;
}

test('same wrist, different observed elbow positions at three rendering rates',()=>{
  for(const s of [0,1])for(const fps of [30,60,120]){
    const tick=driver(s,fps),target=[0,-60];
    const a=hold(tick,[...target,cue(-120,260)],fps);
    const b=hold(tick,[...target,cue(120,260)],fps);
    assert.ok(distance(a,[-120,200])<1&&distance(b,[120,200])<1);
    assert.ok(distance(a,b)>239);
    assert.ok(distance(wrist(a),target)<.01&&distance(wrist(b),target)<.01);
  }
});

test('horizontal hand reversals or loss of projected palm direction cannot steer the sleeve',()=>{
  for(const s of [0,1])for(const target of [[-211,-167],[119,61],[216,-55],[-290,33]]){
    const tick=driver(s);
    const fixed=hold(tick,target,120);
    for(let i=0;i<120;i++){
      const p=tick(...target,null,i%2?Math.PI:0,i%3?1:0);
      assert.ok(distance(p,fixed)<.02);
      assert.ok(distance(wrist(p),target)<.01);
    }
  }
});

test('cross-body sweeps keep a continuous branch and return to bent cheek contact',()=>{
  for(const s of [0,1]){
    const tick=driver(s);
    let last=hold(tick,[144,-169]);
    for(let i=0;i<320;i++){
      const target=[144-175*(1-Math.cos(i*.045)),-169];
      const q=tick(...target);
      assert.ok(distance(last,q)<22);
      assert.ok(distance(wrist(q),target)<26);
      last=q;
    }
    const target=[-80,-103];
    const p=hold(tick,[...target,cue(130,224)]);
    assert.ok(distance(wrist(p),target)<.01);
    assert.ok(p[1]>100&&p[1]-target[1]>200);
    // A cheek touch folds the two segments back towards one another.
    assert.ok(p[0]*(p[2]-p[0])+p[1]*(p[3]-p[1])<0);
  }
});

test('noisy tray, intermittent Pose confidence and short missing-hand gaps',()=>{
  for(const s of [0,1]){
    const tick=driver(s);
    let prev=hold(tick,[-211,-167,cue(130,240)]),delta=[0,0];
    for(let i=0;i<300;i++){
      const x=-211+2*Math.sin(1.3*i),y=-167+2*Math.cos(.83*i);
      const arm=cue(130+18*Math.cos(.61*i),240+16*Math.sin(.93*i),i%48<27?1:0);
      const p=i%69<5?tick(null):tick(x,y,arm,i%2?0:Math.PI);
      const velocity=[p[0]-prev[0],p[1]-prev[1]];
      assert.ok(distance(p,prev)<13);
      assert.ok(distance(velocity,delta)<12);
      assert.ok(distance(wrist(p),[x,y])<5);
      prev=p;delta=velocity;
    }
  }
});

test('near or beyond maximum reach and directly over the shoulder remain finite',()=>{
  for(const s of [0,1]){
    const tick=driver(s);
    for(const a of [0,.65,1.4,2.7,3.5,4.2,5.1]){
      const x=Math.cos(a),y=Math.sin(a);
      const p=hold(tick,[850*x,850*y]);
      assert.ok(distance(wrist(p),[773*x,773*y])<.05);
      const folded=hold(tick,[0,0,cue(0,0)]);
      assert.ok(distance(wrist(folded),[0,0])<.05);
    }
  }
});

// Project two known 3D segment lengths into drawing coordinates. The
// extractor encodes direction on a 340-unit forearm, the drawing uses 346.
function projected(u,f,shoulderAngle,foreAngle){
  const elbow=[u*Math.cos(shoulderAngle),u*Math.sin(shoulderAngle)];
  const dx=Math.cos(foreAngle),dy=Math.sin(foreAngle);
  const lower=f/346,upper=u/288;
  const arm={...cue(dx*340*lower,dy*340*lower),upper,lower,
    facing:Math.sqrt(Math.max(0,1-lower*lower))};
  return {elbow,args:[elbow[0]-dx*f,elbow[1]-dy*f,arm]};
}

test('approaching the lens can shorten either 3D projection independently',()=>{
  for(const s of [0,1]){
    const tick=driver(s);
    for(const [u,f] of [[248,320],[248,80],[90,80],[90,275],[280,275],[85,68]]){
      const {elbow,args}=projected(u,f,1.1,1.92);
      const p=hold(tick,args,80);
      assert.ok(distance(p,elbow)<.05);
      assert.ok(distance(wrist(p),args)<.05);
      assert.ok(Math.abs(distance(p,wrist(p))-f)<.05);
    }
    // A zero projection is a real observation. Protect just the cuff.
    const p=hold(tick,[120,160,{...cue(0,0),upper:.8,lower:0,facing:1}]);
    assert.ok(Math.abs(distance(p,wrist(p))-68)<.1);
    assert.ok(distance(wrist(p),[120,160])<.05);
  }
});

test('a folded elbow can pass around the shoulder and around the cuff in either direction',()=>{
  for(const s of [0,1])for(const [y,r] of [[0,160],[175,92]]){
    const tick=driver(s);
    let last=hold(tick,[0,y,cue(r,0)],75);
    for(const target of [-r,r]){
      for(let i=0;i<80;i++){
        const p=tick(0,y,cue(target,0));
        assert.ok(distance(last,p)<15);
        assert.ok(distance(wrist(p),[0,y])<.01);
        last=p;
      }
      assert.ok(distance(last,[target,y])<.05);
    }
  }
});

test('reach across the far edge, extend overhead and lower the hand again',()=>{
  for(const s of [0,1]){
    const tick=driver(s);
    let last=hold(tick,[125,480]);
    for(const target of [[-530,90],[-650,-304],[-618,-419],[198,-568],[125,480]]){
      for(let i=0;i<85;i++){
        const p=tick(...target);
        assert.ok(distance(p,last)<31);
        last=p;
      }
      assert.ok(distance(wrist(last),target)<.05);
      if(distance(target,[0,0])<632){
        assert.ok(distance(last,[0,0])<=288.01);
        assert.ok(distance(last,wrist(last))<=346.01);
      }
    }
  }
});

test('continuous 3D flexion follows the elbow and wrist through both depth ranges',()=>{
  for(const s of [0,1]){
    const tick=driver(s);
    let last;
    for(let i=0;i<=420;i++){
      const a=i*Math.PI/210;
      const {args}=projected(187+94*Math.cos(a),208+133*Math.cos(2*a),
        1.1+.65*Math.sin(a),2.1+.8*Math.sin(1.5*a));
      const p=last?tick(...args):hold(tick,args,90);
      if(last)assert.ok(distance(p,last)<10);
      assert.ok(distance(wrist(p),args)<25);
      last=p;
    }
  }
});
