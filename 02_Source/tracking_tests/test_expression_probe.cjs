const test=require('node:test');
const assert=require('node:assert/strict');
const {calm}=require('./live_face_frames.json');
const {stimulus,centroid,stats}=require('./expression_probe.js');

test('one-sided probes preserve the resting sample and the opposite landmarks',()=>{
  const before=structuredClone(calm);
  for(const [action,left,right] of [['brow',334,105],['wink',386,159],['smile',291,61]]){
    for(const [side,active,still] of [['L',left,right],['R',right,left]]){
      const p=stimulus(calm,action+side,0);
      assert.notEqual(p.points[3*active+1],calm.points[3*active+1]);
      assert.equal(p.points[3*still+1],calm.points[3*still+1]);
    }
  }
  assert.deepEqual(calm,before);
  assert.throws(()=>stimulus(calm,'unknown',0));
});

test('a 7 Hz perturbation is zero mean, 6 input pixels peak to peak at 30 Hz',()=>{
  const ys=Array.from({length:60},(_,i)=>
    (stimulus(calm,'noise',i).points[1003]-calm.points[1003])*480);
  const {mean,sd,span}=stats(ys);
  assert.ok(Math.abs(mean)<1e-9 && Math.abs(sd-3/Math.SQRT2)<1e-9);
  assert.ok(span>5.9 && span<=6.01);
});

test('small raises are held through the noise range, including landmarks without a score change',()=>{
  for(const [name,left,right] of [['gentleL',3,0],['gentleR',0,3],['gentleBoth',2,2],['gentlePoints',3,3]]){
    const pose=stimulus(calm,name,0);
    assert.deepEqual(stimulus(calm,name,23),pose);
    for(const [index,amount] of [[334,left],[105,right]]){
      const y=index*3+1;
      assert.ok(Math.abs(480*(calm.points[y]-pose.points[y])-amount)<1e-9);
    }
    if(name==='gentlePoints')assert.deepEqual(pose.scores,calm.scores);
  }
});

test('brow centre uses alpha weights, including antialiased edges',()=>{
  assert.equal(centroid([0,0,0,60,0,0,0,180],1),1.25);
  assert.throws(()=>centroid([0,0,0,0],1));
  assert.throws(()=>stats([]));
  assert.throws(()=>stats([1,NaN]));
});

test('deltas remove the matching resting frame, including idle motion',()=>{
  const {summarize}=require('./expression_probe.js');
  const input=(frame,name,d)=>({frame,case:name,browYL:20+frame+d,browYR:25-frame,
    eyeL:40+d,eyeR:40,open:1,width:40,cornerL:-1,cornerR:-1,mouthY:0});
  const rows=summarize([input(1,'still',0),input(2,'still',0),input(1,'noise',0),input(2,'noise',-2)]);
  assert.equal(rows[0].spanL,1);
  assert.equal(rows[1].liftL,2);
  assert.equal(rows[1].closureL,5);
  assert.equal(rows[1].residualSdL,1);
  assert.equal(rows[1].residualSdR,0);
  const frozen=summarize([input(1,'still',0),input(2,'still',0),
    input(1,'frozen',0),{...input(1,'frozen',0),frame:2}])[1];
  assert.equal(frozen.residualSdL,0);
  assert.equal(frozen.liftR,0);
  assert.throws(()=>summarize([input(1,'still',0),input(2,'noise',-2)]));
});

test('mouth translation moves both corners without changing their height difference',()=>{
  const {summarize}=require('./expression_probe.js');
  const still={frame:1,case:'still',browYL:22,browYR:22,eyeL:40,eyeR:40,
    open:1,width:40,cornerL:12,cornerR:12,mouthY:0};
  const [,smile]=summarize([still,{...still,case:'smileL',mouthY:1,cornerL:7}]);
  assert.equal(smile.cornerLiftL,4);
  assert.equal(smile.cornerLiftR,-1);
  assert.equal(smile.cornerLiftL-smile.cornerLiftR,5);
});
