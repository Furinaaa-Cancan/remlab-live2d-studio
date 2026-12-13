const test=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const code=fs.readFileSync(path.join(__dirname,'../face_profile.js'),'utf8');
const Profile=vm.runInNewContext(code+';FaceProfile');
const targets=[[6,0],[-38,9],[39,2],[11,28],[3,-31]];
function frame(t,x,y,flags={}){
  const pose={yaw:0,pitch:0,roll:0};
  return [{raw:{...pose,gazeX:x,gazeY:y,earL:.3,earR:.3,...flags},
    off:{...pose,gazeX:0,gazeY:0},geo:{iris:true,ear:true},
    bs:{eyeBlinkLeft:0,eyeBlinkRight:0}},true,t];
}
test('five measured directions correct centre bias, unequal ranges and cross-axis motion',()=>{
  const f=Profile.gazeMap(targets);
  for(const [i,[x,y]] of targets.entries()){
    const [u,v]=f(x,y), [a,b]=[[0,0],[-88,0],[88,0],[0,88],[0,-88]][i];
    assert.ok(Math.abs(u-a)<.001&&Math.abs(v-b)<.001);
  }
  for(let i=0;i<360;i++){
    const a=i*Math.PI/180,x=6+35*Math.cos(a),y=35*Math.sin(a);
    const at=f(x,y),near=f(x+.00001,y+.00001);
    assert.ok(at.every(v=>Number.isFinite(v)&&Math.abs(v)<=100));
    assert.ok(Math.hypot(at[0]-near[0],at[1]-near[1])<.001);
  }
});
test('blinks, head turns, dropout and stalled timestamps cannot complete a gaze target',()=>{
  const session=Profile.sight();
  let t=0,st;
  for(let i=0;i<40;i++)st=session.update(...frame(t+=33,6,0,{yaw:17}));
  assert.equal(st.index,0);
  for(let i=0;i<40;i++)st=session.update(...frame(t+=33,6,0,{earR:.04}));
  assert.equal(st.index,0);
  for(let i=0;i<40;i++)st=session.update(...frame(t,6,0));
  assert.equal(st.index,0);
  for(const [idx,[x,y]] of targets.entries()){
    for(let i=0;i<48&&st.index===idx;i++){
      const [d]=frame(t,x,y);
      st=session.update(d,i!==12,t+=33);
    }
    assert.equal(st.index,idx+1);
  }
  assert.deepEqual(JSON.parse(JSON.stringify(st.points)),targets);
});
test('reversed or degenerate gaze axes cannot override the saved mapping',()=>{
  for(const left of [[0,0],[11,2],[-30,60],[1,Infinity],null,[4,3,2]])
    assert.equal(Profile.gazeMap(targets.map((p,i)=>i===1?left:p)),null);
});
test('Cubism adapter uses model-side naming and positive eye openness',()=>{
  const v=Profile.parameters({yaw:45,pitch:12,roll:-9,gazeX:88,gazeY:-46,
    face:{blinkLeft:1,blinkRight:0,browLeft:.9,browRight:.1,smile:.6,mouth:.75}});
  assert.equal(v.ParamEyeROpen,0);assert.equal(v.ParamEyeLOpen,1);
  assert.equal(v.ParamBrowRY,.9);assert.equal(v.ParamBrowLY,.1);
  assert.equal(v.ParamAngleX,30);assert.equal(v.ParamEyeBallY,-.46);
  assert.equal(v.ParamMouthOpenY,.75);
  assert.equal(Object.keys(v).length,12);
  assert.equal(Profile.parameters(null),null);
});
