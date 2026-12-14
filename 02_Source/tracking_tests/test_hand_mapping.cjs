// Run on the packed rig to exercise the actual two hand proportions and topology.
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const Mapping=require('../hand_capture.js');
const read=p=>fs.readFileSync(path.join(__dirname,p),'utf8');
const Drag=vm.runInNewContext(read('../hands_drag.js')+';HandDrag',{performance});
const Elbow=vm.runInNewContext(read('../elbow.js')+';Elbow');
const drawing=read('../dance.js');
const bone=vm.runInNewContext(drawing.slice(drawing.indexOf('function bone('),drawing.indexOf('function drive('))+';bone');
const Skin=vm.runInNewContext(read('../glove_skin.js')+';GloveSkin');
const model=JSON.parse(read('../../01_Player/Handcap.html')
  .split('<script id="model" type="application/json">')[1].split('</script>')[0]);
const n=634,aspect=16/9,rest=model.gloveRig.map(r=>r.joints);
const create=()=>Drag.create({model,hit:()=>true,liveHit:()=>true,
  canvas:{getBoundingClientRect:()=>({width:1280,height:720,left:0,top:0})}});
const distance=(a,b)=>Math.hypot(...a.map((v,i)=>v-b[i]));
// A clean, trusted hand follows its measurement to within this distance in
// rig millimetres: 1 degree over an 80 mm finger. The finger pose prior is
// fitted so that unoccluded hands deviate by at most 1 degree on average.
const FOLLOW=80*Math.tan(Math.PI/180);
function person(center=.5,width=.20){
  const f=[];
  f[234]={x:center-width/2,y:.4,z:0};
  f[454]={x:center+width/2,y:.4,z:0};
  return f;
}
function hand(x,side,pose=rest[side==='Right'?0:1]){
  const world=pose.map(([x,y,z])=>({x:-x/1000,y:y/1000,z:z/1000}));
  const points=world.map(p=>({x:x+p.x,y:.68+p.y*aspect,z:p.z}));
  return {points,side,raw:points,world,palmPx:94,
    fingers:Array.from({length:5},()=>({reliable:true}))};
}
function rotateX(p,angle){
  const [x,y,z]=p,c=Math.cos(angle),s=Math.sin(angle);
  return [x,c*y-s*z,s*y+c*z];
}
function curl(bind,i,angle){
  const q=structuredClone(bind),root=q[i],tip=Math.ceil(i/4)*4;
  for(let k=i+1;k<=tip;k++)
    q[k]=rotateX(q[k].map((v,j)=>v-root[j]),angle).map((v,j)=>v+root[j]);
  return q;
}

test('anatomical identity at acquisition, single hand crossing and both hands crossing',()=>{
  for(const side of ['Left','Right']){
    const m=Mapping.create(rest),s=side==='Left'?1:0;
    m.observe(person(),0,aspect);
    for(let j=0;j<=18;j++){
      const goals=m.update([hand(.14+j*.04,side)],j*32,aspect,1);
      assert.equal(goals[1-s],null);
      assert.ok(goals[s].joints.length===21);
    }
  }
  const m=Mapping.create(rest);
  m.observe(person(),0,aspect);
  for(let i=0;i<=10;i++){
    const x=.24+i*.052;
    const row=[hand(x,'Left'),hand(1-x,'Right')];
    const goals=m.update(i%2?row.reverse():row,i*30,aspect,1);
    assert.equal(goals[1].x>goals[0].x,i<5);
  }
  // Without the face or Pose shoulders the last face is trusted for 3 s.
  assert.ok(m.update([hand(.2,'Left')],2900,aspect,1)[1]);
  assert.ok(m.update([hand(.2,'Left')],3010,aspect,1).every(x=>!x));
});
test('face scale, held frames and missing face',()=>{
  for(const [center,width] of [[.5,.1],[.4,.2],[.6,.17]]){
    const map=Mapping.create(rest),h=hand(center-width,'Right');
    assert.deepEqual(map.update([h],0,aspect,1),[null,null]);
    map.observe(person(center,width),10,aspect);
    assert.ok(Math.abs(map.update([h],20,aspect,1)[0].x-727)<1e-6);
    assert.ok(map.update([{...h,held:true}],50,aspect,1).every(x=>!x));
  }
});
test('no gesture, curl label, pinch flag or prerecorded frame controls the pose',()=>{
  for(const [s,side] of ['Right','Left'].entries()){
    const h=hand(.55,side),solve=Mapping.skeleton(rest[s]);
    const a=solve(h,0,aspect);
    for(const gesture of ['pinch','palm','point','victory','free','fist']){
      const other=Mapping.skeleton(rest[s])({...h,gesture,pinch:true},0,aspect);
      assert.deepEqual(a,other);
    }
    assert.ok(a.joints.every((v,j)=>distance(v,rest[s][j])<FOLLOW));
  }
});
test('each of 30 joint rotations produces continuous independent motion and a changing skin',()=>{
  for(const [s,side] of ['Right','Left'].entries()){
    const bind=rest[s],skin=Skin.create(model.gloveRig[s]);
    for(const root of [1,5,9,13,17])for(let i=root;i<root+3;i++){
      const solve=Mapping.skeleton(bind);
      let last=bind,prior=null,changes=0;
      for(let j=0;j<=40;j++){
        const expected=curl(bind,i,j*Math.PI/96);
        const q=solve(hand(.5,side,expected),j*1000/30,aspect).joints;
        const v=skin.deform(q);
        if(prior&&v.some((x,k)=>Math.abs(x-prior[k])>.01))changes++;
        prior=v.slice();
        assert.ok(distance(q[root+3],last[root+3])<5);
        for(const tip of [4,8,12,16,20])if(tip!==root+3)
          assert.ok(distance(q[tip],bind[tip])<FOLLOW);
        for(let k=root+1;k<=root+3;k++)
          assert.ok(Math.abs(distance(q[k],q[k-1])-distance(bind[k],bind[k-1]))<1e-5);
        last=q;
      }
      assert.equal(changes,40);
      assert.ok(distance(bind[root+3],last[root+3])>8);
    }
  }
});
test('thumb to index contact, release and palm roll preserve three-dimensional depth',()=>{
  const bind=rest[0],solve=Mapping.skeleton(bind);
  let q=structuredClone(bind);
  for(const [i,x] of [[4,-38],[8,-33]]){
    const base=i-3;
    for(let j=1;j<=3;j++){
      q[base+j]=[x,-89,-49].map((v,k)=>q[base][k]+j/3*(v-q[base][k]));
    }
  }
  const p=solve(hand(.4,'Right',q),0,aspect).joints;
  assert.ok(distance(p[4],p[8])<20);
  const released=solve(hand(.4,'Right'),200,aspect).joints;
  assert.ok(distance(released[4],released[8])>40);
  for(const a of [0,.46,1.32,Math.PI/2,2.8,Math.PI]){
    const pose=bind.map(([x,y,z])=>[x*Math.cos(a)-z*Math.sin(a),y,x*Math.sin(a)+z*Math.cos(a)]);
    const result=Mapping.skeleton(bind)(hand(.3,'Right',pose),0,aspect);
    assert.ok(result.joints.every((p,i)=>distance(p,pose[i])<FOLLOW));
  }
});
test('sleeve IK, actual wrist targets, below-wrist elbows and return to rest',()=>{
  const rig=create(),view=[0,0,1280,720],root=model.root[n],map=Mapping.create(rest);
  let t=0;
  const frame=()=>rig.frame(n,view,root,t);
  frame();map.observe(person(),t,aspect);
  const goals=map.update([hand(.20,'Right'),hand(.80,'Left')],t,aspect,1);
  for(let i=0;i<35;i++){rig.track(goals,t);t+=16;frame()}
  const arms=frame();
  for(let s=0;s<2;s++){
    const [ex,ey,x,y]=arms[s],joints=rig.joints(s);
    assert.ok(ey>y);assert.ok(Math.hypot(x-goals[s].x,y-goals[s].y)<1);
    const a=Math.atan2(joints[9][1],joints[9][0])-Math.atan2(y-ey,x-ex);
    assert.ok(Math.abs(Math.atan2(Math.sin(a),Math.cos(a)))<=.701);
    assert.ok(joints.every((v,i)=>v[2]===goals[s].joints[i][2]));
  }
  t+=200;frame();t+=301;
  assert.deepEqual(frame(),model.arms[n]);assert.equal(rig.active,false);
  assert.equal(rig.joints(0),null);
});
test('the arm follows a horizontal tray palm on either side of the face without rotating it',()=>{
  for(const [s,side] of ['Right','Left'].entries())for(const roll of [-1,1]){
    const rig=create(),map=Mapping.create(rest),sign=s?-1:1;
    const pose=rest[s].map(([x,y,z])=>[-sign*y,sign*roll*z,-roll*x]);
    let t=0;
    const frame=()=>rig.frame(n,[0,0,1280,720],model.root[n],t);
    frame();
    for(const [x,y] of [[908,766],[872,624],[370,736],[252,700]]){
      const targetX=s?963-x:x;
      const h=hand(.5-(targetX-483)/1220,side,pose);
      for(const p of h.points)p.y+=.4+(y-410)*aspect/1220-.68;
      h.trackId=7;
      for(let i=0;i<40;i++){
        map.observe(person(),t,aspect);
        const goals=map.update([h],t,aspect,1);
        rig.track(goals,t);t+=16;frame();
        assert.equal(rig.joints(1-s),null);
        // Some fingertips here lie beyond the image and are only partly
        // trusted. The palm itself must not rotate.
        assert.ok([0,1,5,9,13,17].every(j=>distance(rig.joints(s)[j],pose[j])<FOLLOW));
      }
      const [ex,ey,wx,wy]=frame()[s];
      assert.ok(Math.hypot(wx-targetX,wy-y)<1);
      assert.ok(Math.hypot(wx-ex,wy-ey)>95);
    }
  }
});
test('a correction moves one track to the other arm with no residual glove',()=>{
  const rig=create(),frame=t=>rig.frame(n,[0,0,1280,720],model.root[n],t);
  const goal={x:540,y:660,direction:-Math.PI/2,size:94,trackId:27};
  let t=0;
  frame(t);
  for(const s of [0,1,0]){
    const row=[null,null];
    row[s]={...goal,joints:rest[s]};
    rig.track(row,t);t+=33;
    const arms=frame(t);
    assert.equal(rig.joints(s),rest[s]);
    assert.equal(rig.joints(1-s),null);
    assert.equal(arms[1-s],model.arms[n][1-s]);
  }
});
test('an incoming track cannot inherit a flipped or bent hand from the last occupant',()=>{
  const solve=Mapping.skeleton(rest[0]);
  const pose=rest[0].map(([x,y,z])=>[-x,y,-z]);
  solve({...hand(.55,'Right',curl(rest[0],6,1)),trackId:3},0,aspect);
  const now=solve({...hand(.55,'Right',pose),trackId:4},30,aspect);
  assert.ok(now.joints.every((v,i)=>distance(v,pose[i])<FOLLOW));
});
test('cuff and fabric meet the wrist without reversing direction during foreshortening',()=>{
  for(const [,,e,,w] of model.anchors){
    const length=distance(e,w);
    let previous=1;
    for(let span=68;span<=425;span++){
      const facing=Math.sqrt(Math.max(0,1-(span/length)**2));
      const {blend,breadth,tip,shaft,open}=Elbow.profile(length,span,facing);
      assert.ok(open>=0&&open<=previous&&previous-open<.025);
      assert.equal(Elbow.profile(length,span,0).open,0);
      if(span>=.76*length)assert.equal(open,0);
      previous=open;
      const end=[span*.6,-span*.8],m=bone(e,w,[0,0],end,breadth);
      assert.ok(m[0]*m[4]-m[1]*m[3]>0);
      assert.ok(shaft>0&&tip>0);
      if(span===68)assert.ok(tip>2*span/length);
      if(span>=.76*length)assert.equal(tip,span/length);
      const k=length*tip/span;
      const rim=bone(e,w,end.map(x=>x*(1-k)),end,breadth);
      // The integrated sleeve and the glove cut must reach the same wrist.
      const total=shaft*(length-118)+118*tip+6*blend*(1-shaft);
      assert.ok(Math.abs(total-span)<1e-6);
      for(const a of [m,rim]){
        assert.ok(Math.hypot(a[0]*w[0]+a[3]*w[1]+a[6]-end[0],a[1]*w[0]+a[4]*w[1]+a[7]-end[1])<1e-6);
      }
    }
  }
});
test('mouse and fixed poses override camera input',()=>{
  const rig=create(),view=[0,0,1280,720],root=model.root[n],t=performance.now();
  rig.frame(n,view,root,t);
  const e={clientX:550,clientY:640,pointerId:1,button:0};
  assert.ok(rig.down(e));const s=rig.front;
  const goal={x:540,y:410,joints:rest[0],direction:-1.57,size:85};
  rig.track([goal,goal],t+10);
  assert.equal(rig.joints(s),null);
  rig.up(e,true);rig.track([goal,goal],t+20);
  assert.equal(rig.fixed,true);assert.equal(rig.joints(s),null);
  rig.track(null);assert.equal(rig.fixed,true);
});

test('face-relative wrist targets reach past the old box and the shoulder limits the arm radially',()=>{
  for(const [s,side] of ['Right','Left'].entries()){
    const rig=create(),map=Mapping.create(rest),sign=s?-1:1;
    const frame=()=>rig.frame(n,[0,0,1280,720],model.root[n],t);
    let t=0;frame();
    for(const [dx,dy] of [[535*sign,269],[820*sign,269],[900*sign,269],[205*sign,-350],[-448*sign,90]]){
      const k=244/.115,h=hand(.5-dx/k,side);
      for(const p of h.points)p.y+=.4+dy*aspect/k-.68;
      for(let i=0;i<90;i++){
        map.observe(person(.5,.115),t,aspect);
        const goals=map.update([h],t,aspect,1);
        rig.track(goals,t);t+=16;frame();
      }
      const [,,x,y]=frame()[s];
      assert.ok(Math.hypot(x-483-dx,y-410-dy)<.5,'wrist '+[s,x,y,dx,dy]);
    }
  }
});
// A whole fist bends every joint of the four fingers at once, about the knuckle line.
function fist(bind,deg){
  const q=structuredClone(bind),k=bind[5].map((v,i)=>v-bind[17][i]),m=Math.hypot(...k);
  const axis=k.map(v=>v/m);
  const turn=(p,a)=>{
    const c=Math.cos(a),s=Math.sin(a),d=axis[0]*p[0]+axis[1]*p[1]+axis[2]*p[2];
    const x=[axis[1]*p[2]-axis[2]*p[1],axis[2]*p[0]-axis[0]*p[2],axis[0]*p[1]-axis[1]*p[0]];
    return p.map((v,i)=>v*c+x[i]*s+axis[i]*d*(1-c));
  };
  for(const root of [5,9,13,17])for(let j=0;j<3;j++){
    const pivot=q[root+j];
    for(let i=root+j+1;i<=root+3;i++)
      q[i]=turn(q[i].map((v,k)=>v-pivot[k]),deg[j]*Math.PI/180).map((v,k)=>v+pivot[k]);
  }
  return q;
}
function bends(q,root){
  const d=(a,b)=>q[b].map((v,i)=>v-q[a][i]);
  const angle=(u,v)=>Math.acos(Math.max(-1,Math.min(1,
    u.reduce((s,x,i)=>s+x*v[i],0)/(Math.hypot(...u)*Math.hypot(...v)))))*180/Math.PI;
  return [angle(d(0,9),d(root,root+1)),angle(d(root,root+1),d(root+1,root+2)),
    angle(d(root+1,root+2),d(root+2,root+3))];
}
test('a distrusted or occluded finger keeps its measured bend on acquisition and after a dropout',()=>{
  const Tracking=require('../hand_tracking.js');
  const near=(a,b,tol,label)=>a.forEach((v,j)=>assert.ok(Math.abs(v-b[j])<tol,`${label} ${a} vs ${b}`));
  for(const [s,side] of ['Right','Left'].entries())for(const sign of [1,-1]){
    const bind=rest[s],pose=fist(bind,[85,100,70].map(a=>a*sign));
    const distrust=(root,q=pose)=>{
      const h=hand(.55,side,q);
      h.fingers[(root-1)/4].reliable=false;
      return h;
    };
    // The whole fist, every finger trusted.
    let solve=Mapping.skeleton(bind),q=solve(hand(.55,side,pose),0,aspect).joints;
    for(const root of [5,9,13,17])near(bends(q,root),bends(pose,root),1.5,'fist');
    // The tracker's trust flag alone does not open a finger: on the first
    // frame of a track, the next frame, and after a gap.
    for(const root of [5,9,13,17]){
      solve=Mapping.skeleton(bind);
      for(const t of [0,33,400])
        near(bends(solve(distrust(root),t,aspect).joints,root),bends(pose,root),1.5,`${side} ${root} ${t}`);
    }
    // A hidden fingertip squashed onto its last knuckle: the measured
    // joints stay, the last one is filled in from the finger's other joints.
    const squashed=structuredClone(pose);
    squashed[12]=squashed[11].map((v,i)=>v+.004*(pose[12][i]-v));
    const [mcp,pip,dip]=bends(Mapping.skeleton(bind)(distrust(9,squashed),0,aspect).joints,9),want=bends(pose,9);
    near([mcp,pip],want.slice(0,2),1,'squashed');
    assert.ok(Math.abs(dip-want[2])<10&&dip>45,`squashed tip ${dip} vs ${want[2]}`);
    // A whole finger collapsed onto its knuckle has no direction of its own.
    // It closes with the rest of the fist, never to the open bind shape.
    const collapsed=structuredClone(pose);
    for(const i of [14,15,16])collapsed[i]=collapsed[13].map((v,k)=>v+.002*(pose[i][k]-v));
    q=Mapping.skeleton(bind)(distrust(13,collapsed),0,aspect).joints;
    bends(q,13).forEach((a,j)=>assert.ok(a>45&&Math.abs(a-bends(pose,13)[j])<30,`collapsed ${bends(q,13)}`));
    // Pointing with the index fingertip just beyond the image: the straight
    // index stays straight and the curled fingers stay curled.
    const point=structuredClone(pose);
    for(let i=5;i<=8;i++)point[i]=[bind[5][0],-Math.hypot(...bind[i]),bind[i][2]];
    const h=hand(.55,side,point),shift=h.points[8].y+.008;
    for(const v of h.points)v.y-=shift;
    const d=Tracking.measure({points:h.raw,world:h.world,label:side,score:.99},1280,720);
    assert.ok(!d.fingers[1].reliable&&d.fingers[2].reliable);
    Object.assign(h,{fingers:d.fingers,edge:d.edge,trackId:1});
    q=Mapping.skeleton(bind)(h,0,aspect).joints;
    near(bends(q,5).slice(0,2),bends(point,5).slice(0,2),5,'pointing index');
    assert.ok(bends(q,5)[2]<30,`pointing index tip ${bends(q,5)}`);
    near(bends(q,9),bends(point,9),2,'pointing middle');
  }
});
