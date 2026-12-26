// Offline. Use the project's Canvas implementation and the packed PNGs.
// Capture the same textures that would have been uploaded to WebGL.
const test=require('node:test'),assert=require('node:assert/strict');
const path=require('node:path'),fs=require('node:fs'),vm=require('node:vm');
const {createCanvas,Image}=require('@napi-rs/canvas');
const read=p=>fs.readFileSync(path.join(__dirname,p),'utf8');
const {layers,reference}=JSON.parse(read('../../01_Player/Handcap.html')
  .split('<script id="model" type="application/json">')[1].split('</script>')[0]);
const Expressions=vm.runInNewContext(read('../expressions.js')+';Expressions',
  {Image,document:{createElement:()=>createCanvas(1,1)}});
const FaceSurface=vm.runInNewContext(read('../face_surface.js')+';FaceSurface',{atob});
const surface=FaceSurface.create(layers);
let face;
test.before(async()=>{
  face=await Expressions.create({
    createTexture(){return {}},bindTexture(_,tex){this.texture=tex},texParameteri(){},
    texImage2D(...args){this.texture.canvas=args.at(-1)}
  },layers,reference);
});
const points=(...pose)=>surface.project(...pose,face.landmarks);
const front=()=>points(0,0,0,0,0);
const tuning={gazeX:0,gazeY:0,jelly:100,blink:0,mouth:0};
function live(p,tune=tuning){
  face.update(0,'live',0,0,null,tune,null,p);
  return front();
}
function pixels(name){
  const canvas=face.get(name).canvas;
  return canvas.getContext('2d').getImageData(0,0,canvas.width,canvas.height).data;
}
function checkPaint(p,label,name,ox,oy,ids){
  const rgba=pixels(name),w=face.get(name).canvas.width;
  for(const id of ids){
    const x=p[id][0]-ox,y=p[id][1]-oy;
    let nearest=Infinity;
    for(let j=Math.floor(y)-2;j<=y+2;j++)for(let i=Math.floor(x)-2;i<=x+2;i++){
      if(rgba[4*(j*w+i)+3]>42)
        nearest=Math.min(nearest,Math.hypot(x-i-.5,y-j-.5));
    }
    assert.ok(nearest<1.5,label+' '+name+' anchor '+id+' missed by '+nearest);
  }
}

test('both pupils follow the rendered gaze and the skin anchors remain fixed',()=>{
  const a=live({}, {...tuning,gazeX:-100,gazeY:-100});
  const b=live({}, {...tuning,gazeX:100,gazeY:100});
  for(const id of [468,473]){
    assert.ok(Math.abs(b[id][0]-a[id][0]-19)<.0001);
    assert.ok(Math.abs(b[id][1]-a[id][1]-11.4)<.0001);
  }
  const pose=[23.4,-12,.21,13,-10],rest=surface.project(...pose);
  live({blink:1,wow:1,brow_worry:.8,mouth:1,cheek:.7});
  const moving=points(...pose);
  for(const id of [33,133,263,362,168,6,4,1,280,50,152])assert.deepEqual(moving[id],rest[id]);
  for(const id of [468,473,159,145,386,374,105,334,13,14,61,291])
    assert.notDeepEqual(moving[id],rest[id]);
  assert.deepEqual(surface.project(...pose),rest);
});

test('wink, touch, blink and brow lift use the same sides as the texture painters',()=>{
  const neutral=live({}),wink=live({wink:1}),touch=live({touch:{rightEye:1}});
  assert.deepEqual(wink[386],wink[374]);
  // Wink also boosts jelly in both eyes, lifting the open upper eyelid.
  assert.ok(wink[145][1]-wink[159][1]>40);
  assert.deepEqual(wink[145],neutral[145]);
  assert.deepEqual(touch[159],touch[145]);
  assert.deepEqual(touch[386],neutral[386]);
  const brow=live({brow_up:1});
  for(const id of [70,105,107,300,334,336])
    assert.ok(Math.abs(brow[id][1]-neutral[id][1]+2)<.0001);
  for(const [top,bottom] of [[159,145],[386,374]]){
    let gap=Infinity;
    for(const blink of [0,.2,.5,.7,.9,1]){
      const p=live({blink}),next=p[bottom][1]-p[top][1];
      assert.ok(next>=0&&next<gap);gap=next;
    }
    assert.equal(gap,0);
  }
});

test('speech-only redraws open, round and reseal the lips without moving the eyes',()=>{
  const draw=speech=>{
    face.update(0,'neutral',0,0,null,tuning,speech);
    return front();
  };
  const closed=draw(),wide=draw({weight:1,wide:1,round:0,open:.85});
  const round=draw({weight:1,wide:0,round:1,open:.55});
  assert.deepEqual(closed[13],closed[14]);
  assert.ok(wide[14][1]-wide[13][1]>18);
  assert.ok(wide[61][0]-wide[291][0]>round[61][0]-round[291][0]+15);
  for(const id of [468,473,159,145,386,374,105,334])assert.deepEqual(round[id],closed[id]);
  assert.deepEqual(draw(),closed);
});

test('lid, brow and lip anchors coincide with painted pixels in all eight modes',()=>{
  for(const {id:mode} of Expressions.modes){
    face.update(0,mode);
    const p=front();
    assert.ok(Object.values(p).flat().every(Number.isFinite));
    for(const [name,ox,oy,ids] of [
      ['眼R',327,370,[386,374]],['眼L',507,370,[159,145]],
      ['眉R',344,319,[300,334,336]],['眉L',513,315,[70,105,107]],
      ['微笑',447,475,[0,13,14,17,291,61]]
    ])checkPaint(p,mode,name,ox,oy,ids);
  }
});

test('calibrated winks move the corresponding mirrored eye, including its uploaded texture',()=>{
  const pair={blinkLeft:0,blinkRight:0};
  const open=live(pair),left=pixels('眼R'),right=pixels('眼L');
  // A stale common blink or opposite-side wink must not override the pair.
  const leftWink=live({...pair,blinkLeft:1,blink:1,wink:1});
  assert.deepEqual(leftWink[386],leftWink[374]);
  assert.deepEqual(leftWink[159],open[159]);
  assert.notDeepEqual(pixels('眼R'),left);
  assert.deepEqual(pixels('眼L'),right);
  checkPaint(leftWink,'left wink','眼R',327,370,[386,374]);
  const rightWink=live({...pair,blinkRight:1,blink:1,wink:1});
  assert.deepEqual(rightWink[159],rightWink[145]);
  assert.deepEqual(rightWink[386],open[386]);
  assert.deepEqual(pixels('眼R'),left);
  assert.notDeepEqual(pixels('眼L'),right);
  checkPaint(rightWink,'right wink','眼L',507,370,[159,145]);
  const half=live({blinkLeft:.25,blinkRight:.75});
  assert.ok(half[374][1]-half[386][1]>half[145][1]-half[159][1]);
  for(const full of [
    live(pair,{...tuning,blink:100}),
    live({...pair,blinkLeft:1,touch:{rightEye:1}})
  ]){
    assert.deepEqual(full[386],full[374]);
    assert.deepEqual(full[159],full[145]);
  }
});

test('tracked brows stay still across clock phases without freezing the eyes or scripted poses',()=>{
  const first=live({clock:0,browDrift:false});
  const left=pixels('眉R'),right=pixels('眉L'),eye=pixels('眼R');
  const later=live({clock:.25,browDrift:false});
  for(const id of [70,105,107,300,334,336])assert.deepEqual(later[id],first[id]);
  assert.deepEqual(pixels('眉R'),left);
  assert.deepEqual(pixels('眉L'),right);
  assert.notDeepEqual(pixels('眼R'),eye);
  const moved=live({clock:.25,browDrift:false,browLeft:1,browRight:0});
  assert.ok(Math.abs(moved[334][1]-first[334][1]+2)<.0001);
  assert.deepEqual(moved[105],first[105]);
  // Scripted live poses without tracking keep their original idle motion.
  const idle=live({clock:0});
  assert.notDeepEqual(live({clock:.25})[334],idle[334]);
});

test('absolute brow channels independently translate the two brow textures',()=>{
  const down=live({}),left=pixels('眉R'),right=pixels('眉L');
  const a=live({brow_up:.5,browLeft:1,browRight:0});
  assert.notDeepEqual(pixels('眉R'),left);
  assert.deepEqual(pixels('眉L'),right);
  checkPaint(a,'left brow','眉R',344,319,[300,334,336]);
  const b=live({brow_up:.5,browLeft:0,browRight:1});
  assert.deepEqual(pixels('眉R'),left);
  assert.notDeepEqual(pixels('眉L'),right);
  checkPaint(b,'right brow','眉L',513,315,[70,105,107]);
  for(const id of [300,334,336,70,105,107]){
    const [active,other]=id>=300?[a,b]:[b,a];
    assert.deepEqual(other[id],down[id]);
    assert.ok(Math.abs(active[id][1]-down[id][1]+2)<.0001);
  }
});

test('asymmetric smiles lift the correct corner while preserving the central lip aperture',()=>{
  for(const mouth of [0,.7]){
    const base={mouth,smile:.5};
    const neutral=live(base);
    const a=live({...base,smileLeft:1,smileRight:0}),left=pixels('微笑');
    checkPaint(a,'left smile','微笑',447,475,[291,61,13,14]);
    const b=live({...base,smileLeft:0,smileRight:1});
    checkPaint(b,'right smile','微笑',447,475,[291,61,13,14]);
    assert.notDeepEqual(pixels('微笑'),left);
    assert.ok(a[291][1]<neutral[291][1]-1.5&&b[61][1]<neutral[61][1]-1.5);
    for(const id of [0,13,14,17]){
      assert.deepEqual(a[id],neutral[id]);
      assert.deepEqual(b[id],neutral[id]);
    }
  }
});
