// Whole chain from two shoulder landmarks and hand landmarks to rendered joints.
const test=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const read=file=>fs.readFileSync(path.join(__dirname,file),'utf8');
const mapModule=require('../hand_capture.js');
const Drag=vm.runInNewContext(read('../hands_drag.js')+';HandDrag',{performance});
const model=JSON.parse(read('../../01_Player/Handcap.html')
  .split('<script id="model" type="application/json">')[1].split('</script>')[0]);
const rest=model.gloveRig.map(r=>r.joints),shoulders=model.anchors.map(a=>a[0]);
const centre=(points,k)=>points[0][k]/2+[5,9,13,17].reduce((sum,i)=>sum+points[i][k]/8,0);
const mapping=()=>mapModule.create(rest,shoulders);

function scene(s,{aspect=16/9,u=0,v=.35,tilt=0,head=.08,span=.36,age=0,
                  flip=false,depth=.1,curl=0,confidence=.99,angle=.2}={}){
  const c=Math.cos(tilt),a=Math.sin(tilt),sign=s?-1:1;
  // Input u is positive to the viewer's right in the mirrored preview.
  const point=(u,v)=>({x:.47+span*(-u*c-v*a),y:.46+span*aspect*(v*c-u*a),
                       visibility:confidence,z:0,world:{z:0}});
  const face=[];
  face[234]={x:.47+head-.065,y:.20,z:0};face[454]={x:.47+head+.065,y:.20,z:0};
  const world=rest[s].map(([x,y,z])=>{
    const w=flip?-x:x;
    return {x:(Math.sin(angle)*w-sign*Math.cos(angle)*y)/1000,
            y:(sign*Math.cos(angle)*w+Math.sin(angle)*y)/1000,z:-z/1000};
  });
  const mid=point(u,v);
  const points=world.map(q=>({x:mid.x+(q.x-centre(world,'x'))*span/.38,
    y:mid.y+(q.y-centre(world,'y'))*span*aspect/.38,z:q.z}));
  const body=[point(-.5,0),point(.5,0),point(-.6,.68),point(.6,.68),point(-.55,.42),point(.55,.42)];
  body[5-s]={...points[0],world:{z:-depth},visibility:.98};
  const h={side:s?'Left':'Right',trackId:s+1,points,raw:points,world,palmPx:91,
    fingers:Array.from({length:5},()=>({reliable:true,curl})),body,bodyAge:age};
  return {face,h,aspect};
}

test('palm reaches the sternum and crosses to the opposite side with either hand',()=>{
  for(const s of [0,1])for(const aspect of [.85,4/3,16/9])for(const tilt of [-.22,.18]){
    const m=mapping(),rig=Drag.create({model,canvas:{}});
    let t=0;
    const draw=()=>rig.frame(634,[0,0,1280,720],model.root[634],t);
    draw();
    for(const [u,gain,head] of [[0,.55,.06],[-.29,1.35,-.07],[.29,1,.08],[0,1.2,-.09]]){
      for(let i=0;i<55;i++){
        const {face,h}=scene(s,{u,head,aspect,tilt,age:(i%4)*16});
        m.observe(face,t,aspect);
        const goals=m.update([h],t,aspect,gain);
        assert.equal(goals[1-s],null);
        assert.ok(goals[s].chest?.weight>.99);
        rig.track(goals,t);t+=16;draw();
      }
      const [,,x,y]=draw()[s],q=rig.joints(s);
      const err=Math.hypot(x+centre(q,0)-(481.5+359*u),y+centre(q,1)-(679+359*.35));
      assert.ok(err<1,'palm error '+[s,u,tilt,err]);
    }
  }
});

test('flat palm moves continuously through centre without clamping or changing fingers',()=>{
  const m=mapping(),free=mapModule.create(rest);
  let prior;
  for(let i=0;i<=120;i++){
    const t=i*20,u=.38-.76*i/120,{face,h,aspect}=scene(0,{u,span:.29,head:-.08});
    m.observe(face,t,aspect);free.observe(face,t,aspect);
    const goal=m.update([h],t,aspect,1)[0];
    assert.deepEqual(goal.joints,free.update([h],t,aspect,1)[0].joints);
    const x=goal.x+centre(goal.joints,0);
    assert.ok(Math.abs(x-481.5-359*u)<4);
    if(i)assert.ok(x<prior&&prior-x<5);
    prior=x;
  }
});

test('raised hands, distant palms, clenched fingers and unreliable shoulders stay free of chest contact',()=>{
  for(const opts of [{flip:true},{u:.7},{v:-.2},{v:.88},{depth:.5},{confidence:.2},{curl:.8},{age:130}]){
    const {h,face,aspect}=scene(0,{aspect:4/3,...opts}),m=mapping();
    m.observe(face,0,aspect);
    const g=m.update([h],0,aspect,1)[0];
    assert.equal(g.chest,undefined,JSON.stringify(opts));
    // Free of chest contact, the wrist follows the shoulder frame (span .36
    // around .47,.46) off the head, and the face without trusted shoulders.
    const {x,y}=h.points[0],fx=483+244*(.55-x)/.13,fy=410+244*(y-.20)/(.13*aspect);
    const u=-(x-.47)/.36,v=(y-.46)/(.36*aspect);
    const [ex,ey]=opts.confidence||opts.age?[fx,fy]:[481.5+359*u,679+359*v];
    assert.ok(Math.abs(g.x-ex)<1e-6&&Math.abs(g.y-ey)<1e-6,JSON.stringify(opts));
  }
});

test('bad shoulder frames cannot reset the age, both palms share one chest frame',()=>{
  const m=mapping();
  const {face,h,aspect}=scene(0,{u:-.2});
  const other=scene(1,{u:.2}).h;
  for(let t=0;t<=600;t+=20){
    m.observe(face,t,aspect);
    const pair=[h,other].map(p=>({...p,bodyAge:t}));
    const goals=m.update(t%40?pair.reverse():pair,t,aspect,1);
    if(t<100)for(const [s,g] of goals.entries())
      assert.ok(Math.abs(g.chest.x-481.5-(s?1:-1)*359*.2)<1e-6);
    if(t>=260)assert.ok(goals.every(g=>!g.chest));
  }
});

test('a hand lowered from the face to the waist stays within reach and moves continuously',()=>{
  for(const s of [0,1]){
    const m=mapping(),free=mapModule.create(rest),[ax,ay]=shoulders[s];
    let prior,t=0;
    // Wrist path from beside the face (v -.85) to the waist (v 1.05), in
    // shoulder widths. Hands stay open and edge-on, free of chest contact.
    for(let v=-.85;v<=1.0501;v+=.02,t+=20){
      const {face,h,aspect}=scene(s,{u:s?-.35:.35,v,curl:.8,aspect:4/3,head:0});
      m.observe(face,t,aspect);free.observe(face,t,aspect);
      const g=m.update([h],t,aspect,1)[s],f=free.update([h],t,aspect,1)[s];
      assert.equal(g.chest,undefined);
      // Body rate is 7.2 a step. Passing the jaw the hand gives back the
      // face mapping's lead, at most 2.2 times as fast.
      if(prior)assert.ok(Math.hypot(g.x-prior.x,g.y-prior.y)<16,`jump at v ${v.toFixed(2)}`);
      prior=g;
      if(v>1.04){
        // A person's waist is about 1.05 shoulder widths below the shoulders,
        // within the model's 634-unit arm; face widths put it past reach.
        assert.ok(Math.hypot(g.x-ax,g.y-ay)<600);
        assert.ok(Math.hypot(f.x-ax,f.y-ay)>700);
      }
    }
  }
});

test('a raised arm keeps the user proportions and the range slider extends only the free arm',()=>{
  for(const s of [0,1]){
    const sign=s?-1:1,[ax,ay]=shoulders[s],span=.27,aspect=4/3;
    let last=-Infinity;
    // Palm on a circle .85 shoulder widths from the user's shoulder, raised
    // from horizontal to vertical beside the head. Face-width scaling put
    // it 1.4 of her shoulder widths from her shoulder (shoulders 2.1 face
    // widths apart against her 1.47); the shoulder frame keeps the ratio.
    for(let deg=0;deg<=90;deg+=10){
      const a=deg*Math.PI/180;
      const {face,h}=scene(s,{u:sign*(.5+.85*Math.cos(a)),v:-.85*Math.sin(a),span,curl:.8,aspect,head:0});
      const w=h.points[0],u=-(w.x-.47)/span,v=(w.y-.46)/(span*aspect);
      const m=mapping();m.observe(face,0,aspect);
      const g=m.update([h],0,aspect,1)[s];
      assert.ok(g,`${s} ${deg} ${w.x} ${w.y}`);
      const dx=sign*(g.x-ax),dy=ay-g.y,angle=Math.atan2(dy,dx)*180/Math.PI;
      assert.ok(Math.hypot(dx,dy)<450,`${s} ${deg} reach ${Math.hypot(dx,dy)}`);
      assert.ok(angle>last,`${s} ${deg} angle ${angle}`);
      last=angle;
      if(deg<=40){
        assert.ok(Math.hypot(g.x-481.5-359*u,g.y-679-359*v)<1,`${s} ${deg}`);
        // Beside the shoulder the arm is free: 130% reaches 1.3 times as far.
        const far=m.update([h],20,aspect,1.3)[s];
        assert.ok(Math.abs(Math.hypot(far.x-ax,far.y-ay)/Math.hypot(dx,dy)-1.3)<.01,`${s} ${deg}`);
      }
    }
    // On the torso and on the cheek the slider changes nothing.
    for(const opts of [{u:sign*.2,v:.6},{u:sign*.1,v:-.72}]){
      const {face,h}=scene(s,{...opts,curl:.8,aspect,head:sign*.03});
      const m=mapping();m.observe(face,0,aspect);
      const a=m.update([h],0,aspect,1)[s],b=m.update([h],20,aspect,1.35)[s];
      assert.ok(Math.hypot(a.x-b.x,a.y-b.y)<1,JSON.stringify(opts));
    }
  }
});

test('frame edges: a wrist just below the frame is used, a hand out through the top follows Pose',()=>{
  const aspect=4/3,move=(h,dx,dy)=>{for(const p of h.points){p.x+=dx;p.y+=dy}};
  for(const s of [0,1]){
    const sign=s?-1:1;
    // Palm in frame, wrist 2% below it: still a hand.
    {
      const {face,h}=scene(s,{u:sign*.3,v:.9,curl:.8,aspect,angle:Math.PI/2});
      move(h,0,1.02-h.points[0].y);
      assert.ok(centre(h.points,'y')<.98);
      const m=mapping();m.observe(face,0,aspect);
      assert.ok(m.update([h],0,aspect,1)[s]);
    }
    // Raised beside the head, then out through the top. The elbow stays in
    // view; Pose rates the wrist outside the image as barely visible.
    const {face,h}=scene(s,{u:sign*.85,v:-.75,curl:.8,aspect});
    assert.ok(centre(h.points,'y')<.14&&centre(h.points,'y')>0);
    const m=mapping();
    const body=h.body.map(p=>({...p}));
    body[3-s]={...body[3-s],x:h.points[0].x+sign*.05,y:h.points[0].y+.2};
    const pose=(dy,vis)=>({bodyAge:0,body:body.map((p,i)=>i===5-s||i===3-s?
      {...p,y:(i===5-s?h.points[0].y:p.y)+dy,x:i===5-s?h.points[0].x:p.x,visibility:i===5-s?vis:.95}:p)});
    m.observe(face,0,aspect);
    const seen=m.update([{...h,body}],0,aspect,1,null,pose(0,.9))[s];
    let t=0,g;
    for(let i=1;i<=30;i++){
      t=i*33;m.observe(face,t,aspect);
      g=m.update([],t,aspect,1,null,pose(-.004*i,.05))[s];
      assert.ok(g?.inferred,`${s} frame ${i}`);
    }
    // Followed the raised arm upwards on her side.
    assert.ok(g.y<seen.y-20&&Math.abs(g.x-seen.x)<20);
    // Pose loses the wrist: released.
    for(let i=1;i<=12;i++){t+=33;m.observe(face,t,aspect);g=m.update([],t,aspect,1,null,{bodyAge:0,body:body.map(p=>({...p,visibility:0}))})[s]}
    assert.equal(g,null);
    // Lowered out through the bottom: no following.
    const low=scene(s,{u:sign*.3,v:.9,curl:.8,aspect,angle:Math.PI/2}),n=mapping();
    move(low.h,0,.95-centre(low.h.points,'y'));
    n.observe(low.face,0,aspect);
    assert.ok(n.update([low.h],0,aspect,1,null,{bodyAge:0,body:low.h.body})[s]);
    n.observe(low.face,33,aspect);
    assert.equal(n.update([],33,aspect,1,null,{bodyAge:0,body:low.h.body})[s],null);
  }
});

test('a lost face is carried by the shoulders: hands keep their place while the person moves',()=>{
  const aspect=4/3;
  for(const s of [0,1]){
    const sign=s?-1:1,m=mapping(),ref=mapping();
    let t=0,before;
    // A hand on the belly, then the face drops out for 4 s while the whole
    // person moves 8% of the image sideways; the face then returns there.
    for(let i=0;i<=150;i++,t+=33){
      const dx=i<30?0:Math.min(.08,(i-30)*.002);
      const {face,h}=scene(s,{u:sign*.25,v:.75,curl:.8,aspect});
      for(const p of [...face.filter(Boolean),...h.points,...h.body])p.x+=dx;
      const pose={bodyAge:0,body:h.body};
      const lost=i>=30&&i<150;
      if(!lost)m.observe(face,t,aspect);
      ref.observe(face,t,aspect);
      const g=m.update([h],t,aspect,1,null,pose)[s],r=ref.update([h],t,aspect,1,null,pose)[s];
      assert.ok(g,`${s} frame ${i}`);
      if(i===29)before=g;
      // Same place as with the face in view, and as before the move.
      assert.ok(Math.hypot(g.x-r.x,g.y-r.y)<3,`${s} frame ${i} ${g.x-r.x} ${g.y-r.y}`);
      if(i>=30)assert.ok(Math.hypot(g.x-before.x,g.y-before.y)<3,`${s} frame ${i}`);
    }
  }
});

test('one hand followed out of the top while the other stays in view',()=>{
  const aspect=4/3,m=mapping();
  const up=scene(0,{u:.85,v:-.75,curl:.8,aspect}),low=scene(1,{u:-.3,v:.6,curl:.8,aspect});
  const body=up.h.body.map((p,i)=>i===4?low.h.body[4]:p);
  body[3]={...body[3],x:up.h.points[0].x+.05,y:up.h.points[0].y+.2,visibility:.95};
  const other={...low.h,body};
  m.observe(up.face,0,aspect);
  // Seen without its own body landmarks, so it never gets an elbow record.
  assert.ok(m.update([{...up.h,body:null},other],0,aspect,1,null,{bodyAge:0,body})[0]);
  for(let i=1;i<=40;i++){
    const t=i*33,b=body.map((p,j)=>j===5?{...p,y:up.h.points[0].y-.004*i,visibility:.05}:j===3?{...p,y:p.y-.004*i}:p);
    m.observe(up.face,t,aspect);
    const g=m.update([{...other,body:b}],t,aspect,1,null,{bodyAge:0,body:b});
    assert.ok(g[0]?.inferred&&g[1],`frame ${i}`);
  }
});

test('a fast exit is followed by the body model alone; a stale exit is not revived',()=>{
  const aspect=4/3;
  for(const s of [0,1]){
    const sign=s?-1:1;
    const {face,h}=scene(s,{u:sign*.85,v:-.75,curl:.8,aspect});
    const body=h.body.map(p=>({...p}));
    body[3-s]={...body[3-s],x:h.points[0].x+sign*.05,y:h.points[0].y+.2};
    const wrist=h.points[0],elbow=body[3-s];
    // The body model only: the hand engine runs Pose only with a hand.
    // The hand leaves in one frame; the wrist then lags and catches up.
    const model=(t,dy,vis=.1)=>{
      const w={x:wrist.x,y:wrist.y+dy,visibility:vis},e={...elbow,y:elbow.y+dy,visibility:.95};
      return {wrists:s?{left:w,leftElbow:e,right:null,rightElbow:null,t}:{right:w,rightElbow:e,left:null,leftElbow:null,t}};
    };
    const m=mapping();
    m.observe(face,0,aspect);
    const seen=m.update([{...h,body}],0,aspect,1,null,{bodyAge:0,body,...model(0,0,.9)})[s];
    let g;
    for(const [i,dy] of [[1,0],[2,-.2],[3,-.2],[4,-.24],[5,-.26],[6,-.27]]){
      const t=i*33;m.observe(face,t,aspect);
      g=m.update([],t,aspect,1,null,model(t,dy))[s];
      assert.ok(g?.inferred,`${s} frame ${i}`);
    }
    assert.ok(g.y<seen.y-30,`${s} followed upwards`);
    // Pose has no wrist for 0.6 s after the exit, then reports one there
    // again: that is not the hand that left.
    const n=mapping();
    n.observe(face,0,aspect);
    n.update([{...h,body}],0,aspect,1,null,{bodyAge:0,body});
    let late;
    for(let i=1;i<=30;i++){
      const t=i*33;n.observe(face,t,aspect);
      const back=body.map((p,k)=>k===5-s?{...p,x:wrist.x,y:wrist.y-.05,visibility:.9}:p);
      late=n.update([],t,aspect,1,null,i<18?null:{bodyAge:0,body:back,...model(t,-.05,.9)})[s];
    }
    assert.equal(late,null);
  }
});

test('a hand slid out sideways from the face at eye level keeps moving',()=>{
  for(const s of [0,1]){
    const sign=s?-1:1,m=mapping();let prior,t=0,min=Infinity;
    // The face mapping is faster than the shoulder frame (7.2 a step);
    // leaving the head the hand gives back its lead without stalling.
    for(let u=-.1;u<=1.3;u+=.02,t+=20){
      const {face,h,aspect}=scene(s,{u:sign*u,v:-.62,curl:.8,aspect:4/3,head:0});
      m.observe(face,t,aspect);
      const g=m.update([h],t,aspect,1)[s];
      if(prior&&u>.3)min=Math.min(min,Math.hypot(g.x-prior.x,g.y-prior.y));
      prior=g;
    }
    assert.ok(min>.75*7.18,`${s} min step ${min}`);
  }
});

test('a followed arm is held through a Pose gap and let go once the person has left',()=>{
  const aspect=4/3;
  for(const s of [0,1]){
    const sign=s?-1:1;
    const {face,h}=scene(s,{u:sign*.85,v:-.75,curl:.8,aspect});
    const body=h.body.map(p=>({...p}));
    body[3-s]={...body[3-s],x:h.points[0].x+sign*.05,y:h.points[0].y+.2};
    const wrist=h.points[0],elbow=body[3-s];
    const model=(t,dy)=>{
      const w={x:wrist.x,y:wrist.y+dy,visibility:.9},e={...elbow,y:elbow.y+dy,visibility:.95};
      return {wrists:s?{left:w,leftElbow:e,right:null,rightElbow:null,t}:{right:w,rightElbow:e,left:null,leftElbow:null,t}};
    };
    const run=seen=>{
      const m=mapping();
      m.observe(face,0,aspect);
      m.update([{...h,body}],0,aspect,1,null,{bodyAge:0,body,...model(0,0)});
      const out=[];
      for(let i=1;i<=13;i++){
        const t=i*33;
        // Out through the top with Pose following, then no Pose at all.
        if(i<=3||seen)m.observe(face,t,aspect);
        out.push(m.update([],t,aspect,1,null,i<=3?model(t,-.06*i):null)[s]);
      }
      return out;
    };
    // The face is still seen: Pose skipped frames, the glove holds.
    const gap=run(true);
    assert.ok(gap[10]?.inferred,`${s} held through the gap`);
    // Face and Pose both gone a quarter second: the person walked out.
    const left=run(false);
    assert.ok(left[9]?.inferred,`${s} still following`);
    assert.equal(left[10],null,`${s} let go`);
  }
});

test('palms pressed together keep both gloves on their own wrists while MediaPipe sees one hand',()=>{
  const aspect=4/3;
  const pair=gap=>[0,1].map(s=>scene(s,{u:(s?-1:1)*gap,v:.62,curl:.2,aspect}));
  // Pose wrists of the pair; pressed palms bring them within a few cm.
  const wristsOf=(hands,t,close)=>{
    const [r,l]=hands.map(x=>x.h.points[0]),mx=(r.x+l.x)/2;
    return close?{right:{...r,x:mx-.02,visibility:.9},left:{...l,x:mx+.02,visibility:.9},t}:
      {right:{...r,visibility:.9},left:{...l,visibility:.9},t};
  };
  const m=mapping();
  let t=0,g;
  // Seen apart first, then pressed: MediaPipe now fits only the right hand
  // and calls it a left hand, as it does for palms pressed together.
  for(let i=0;i<10;i++,t+=33){
    const hands=pair(.3);m.observe(hands[0].face,t,aspect);
    g=m.update(hands.map(x=>x.h),t,aspect,1,null,{wrists:wristsOf(hands,t)});
    assert.ok(g[0]&&g[1],`apart ${i}`);
  }
  for(let i=0;i<20;i++,t+=33){
    const hands=pair(.04);m.observe(hands[0].face,t,aspect);
    const one={...hands[0].h,side:'Left',trackId:5};
    g=m.update([one],t,aspect,1,null,{wrists:wristsOf(hands,t,true)});
  }
  assert.ok(g[0]?.pressed&&g[1]?.pressed,'both gloves pressed');
  // The person's right glove stays on the right wrist (drawn further right).
  assert.ok(g[0].x>g[1].x,`sides ${g[0].x} ${g[1].x}`);
  // Hands seen apart again: normal tracking.
  for(let i=0;i<4;i++,t+=33){
    const hands=pair(.3);m.observe(hands[0].face,t,aspect);
    g=m.update(hands.map(x=>x.h),t,aspect,1,null,{wrists:wristsOf(hands,t)});
  }
  assert.ok(g[0]&&g[1]&&!g[0].pressed&&!g[1].pressed,'released');
});
