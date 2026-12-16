// Check actual Pages archives against the approved standalone model, without a camera.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {test}=require('node:test');
const dist=path.resolve(process.argv[2]);
const standalone=fs.readFileSync(path.resolve(__dirname,'../../01_Player/Columbina.html'),'utf8');
const page=fs.readFileSync(path.join(dist,'columbina/index.html'),'utf8');
const manifest=html=>JSON.parse(html.match(/const files=(\{[^\n]+\});/)[1]);
const files=manifest(page);
const parts=key=>files[key].map(([url,n])=>{
  const data=fs.readFileSync(path.resolve(dist,'columbina',url));
  assert.equal(data.length,n,key);
  return data;
});

test('both players reuse identical chunks that reconstruct the six vision files',()=>{
  const sand=manifest(fs.readFileSync(path.join(dist,'index.html'),'utf8'));
  for(const name of ['bundle','loader','wasm','face','pose','hand']){
    const key='mp-'+name;
    assert.deepEqual(files[key].map(([url,n])=>[path.basename(url),n]),
                     sand[key].map(([url,n])=>[path.basename(url),n]));
    const header='<script id="'+key+'" type="application/octet-stream">';
    const at=standalone.indexOf(header);
    assert.ok(at>=0);
    const bytes=Buffer.from(standalone.slice(at+header.length,standalone.indexOf('</script>',at)),'base64');
    assert.ok(Buffer.concat(parts(key)).equals(bytes),name);
  }
});

test('the published decoder restores every hand sample, wind field and nine-view mesh',async()=>{
  const begin=page.indexOf('function unpack(binary,');
  const end=page.indexOf('function arrangePanel()',begin);
  assert.ok(begin>0&&end>begin);
  const decode=new Function('columbina',page.slice(begin,end)+';return decode;')(true);
  const scene=await decode(parts('scene')[0]);
  const marker='(()=>{const model=';
  const start=standalone.indexOf(marker)+marker.length;
  const original=JSON.parse(standalone.slice(start,standalone.indexOf(';\n',start)));
  assert.deepEqual(scene.sand.handKeys,original.sand.handKeys);
  assert.deepEqual(scene.gloveRig,original.gloveRig);
  const retained=original.frontToBack.filter(l=>![76,77,80,81].includes(l.id));
  assert.deepEqual(scene.frontToBack.map(l=>l.id),retained.map(l=>l.id));
  assert.deepEqual(scene.armArt.map(l=>l.name),original.armArt.map(l=>l.name));
  for(const [i,l] of scene.frontToBack.entries()){
    if(l.fixed)continue;
    const ref=retained[i];
    assert.equal(l.poses.length,9);
    l.poses.forEach((p,k)=>{
      const data=Buffer.from(ref.poses[k],'base64');
      assert.equal(p.byteLength,data.length);
      assert.ok(p.every((v,j)=>Math.abs(v-data.readFloatLE(4*j))<=1/512),l.name);
    });
    ref.drives?.forEach(({field},k)=>{
      const data=Buffer.from(field,'base64'),decoded=l.drives[k].field;
      assert.equal(decoded.length*2,data.length);
      assert.ok(decoded.every((v,j)=>v*512===data.readInt16LE(2*j)),l.name);
    });
  }
});
