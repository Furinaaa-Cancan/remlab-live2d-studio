// Run the same private expression functions as the player, without a camera,
// graphics context or additional public hooks in the standalone viewer.
const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const source=fs.readFileSync(path.join(__dirname,'../expressions.js'),'utf8');
const {pose,eyelid,mouthChannels,cheekPainter}=vm.runInNewContext(
  source.replace('return {create,modes};','return {pose,eyelid,mouthChannels,cheekPainter};')+
  ';Expressions');
const live=(touch,face={})=>pose(null,0,'live',0,0,{clock:1.25,...face,touch});
const channels=['leftCheek','rightCheek','leftEye','rightEye','nose','forehead','chin'];
const all=value=>Object.fromEntries(channels.map(k=>[k,value]));

test('zero strength and release restore the exact live pose, other modes ignore touch',()=>{
  const input={mouth:.57,blink:.37,smile:.21,cheek:.6};
  const original=live(undefined,input);
  assert.deepEqual(live({},input),original);
  assert.deepEqual(live(all(0),input),original);
  live(all(1),input);
  assert.deepEqual(live(null,input),original);
  for(const mode of ['neutral','wink','smile','laugh','wow','pout']){
    assert.deepEqual(pose(null,3,mode,11,4,{touch:all(1)}),pose(null,3,mode,11,4));
  }
});

test('a cheek contact squints, smiles and repaints only its half of the blush texture',()=>{
  for(const [side,key] of ['leftCheek','rightCheek'].entries()){
    const p=live({[key]:1});
    const eye=eyelid(p,side);
    assert.ok(eye.c>.25&&eye.c<.65&&eye.happy>0);
    assert.deepEqual(eyelid(p,1-side),eyelid(live(),1-side));
    assert.ok(p.smile>.5);
    const image={},overlays=[];
    const ctx={
      canvas:{width:278,height:98},clearRect(){},
      drawImage(img,...args){
        assert.equal(img,image);
        if(args.length===8)overlays.push([this.globalAlpha,...args]);
      }
    };
    cheekPainter(ctx,image)(p);
    assert.equal(overlays.length,1);
    const [alpha,sx,,sw,,dx,,dw]=overlays[0];
    assert.ok(alpha>.5&&alpha<=1);
    assert.deepEqual([sx,sw,dx,dw],[side*139,139,side*139,139]);
    assert.equal(ctx.globalAlpha,1);
  }
});

test('an eye closes independently, without opening a tracked blink or wink',()=>{
  for(const [side,key] of ['leftEye','rightEye'].entries()){
    const p=live({[key]:1});
    assert.equal(eyelid(p,side).c,1);
    assert.equal(eyelid(p,1-side).c,0);
    assert.equal(p.smile,0);
    const blink=live({[key]:.4},{blink:.7});
    assert.ok(eyelid(blink,side).c>=.7);
    assert.equal(eyelid(blink,1-side).c,.7);
  }
  const wink=live({rightEye:1},{wink:1});
  for(const side of [0,1]){
    assert.equal(eyelid(wink,side).c,1);
    assert.equal(eyelid(live(all(.35),{blink:1}),side).c,1);
  }
});

test('nose, forehead and chin have distinct bilateral reactions',()=>{
  const nose=live({nose:1}),forehead=live({forehead:1}),chin=live({chin:1});
  assert.deepEqual(eyelid(nose,0),eyelid(nose,1));
  assert.ok(eyelid(nose,0).c>.5&&eyelid(nose,0).c<1);
  assert.ok(mouthChannels(nose).k>.5&&nose.touch[0].tilt<0);
  assert.ok(forehead.wide>live().wide&&forehead.touch[0].browY<0);
  assert.equal(eyelid(forehead,0).c,0);
  assert.equal(forehead.smile,0);
  assert.ok(chin.smile>0&&chin.smile<live({leftCheek:1}).smile);
  assert.ok(eyelid(chin,0).c>0&&eyelid(chin,0).c<.3);
});

test('contact never changes the live or spoken mouth aperture',()=>{
  for(const mouth of [0,.04,.1,.13,.3,.62,1])for(const weight of [0,.25,1]){
    for(const extra of [{},{pout:.46,wow:.3,laugh:.2}]){
      const data={...extra,mouth};
      const p=live(all(1),data),baseline=live(undefined,data);
      p.speech=baseline.speech={weight,open:.37};
      const before=mouthChannels(baseline),after=mouthChannels(p);
      assert.equal(p.open,baseline.open);
      assert.equal(p.pout,baseline.pout);
      assert.equal(after.e,before.e);
      assert.equal(after.a,before.a);
      if(before.a>0||weight)assert.equal(after.k,before.k);
    }
  }
});

test('continuous envelopes combine without stepping or changing the input object',()=>{
  let last=live();
  for(let n=1;n<=100;n++){
    const t=n/100,raw=Object.freeze(all(t)),next=live(raw);
    for(const side of [0,1]){
      const a=eyelid(last,side),b=eyelid(next,side);
      assert.ok(b.c>=a.c&&b.c<=1&&b.c-a.c<.011);
      assert.ok(b.happy>=0&&b.happy<=1);
      assert.equal(next.touch[side].blush,t);
    }
    assert.ok(next.smile>=last.smile&&next.smile<=1);
    last=next;
  }
});
