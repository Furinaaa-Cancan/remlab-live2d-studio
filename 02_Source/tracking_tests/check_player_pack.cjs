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
  const restore=new Function(page.slice(page.indexOf('function restoreFile('),page.indexOf('async function assemble('))+';return restoreFile;')();
  for(const name of ['bundle','loader','wasm','face','pose','hand']){
    const key='mp-'+name;
    assert.deepEqual(files[key].map(([url,n])=>[path.basename(url),n]),
                     sand[key].map(([url,n])=>[path.basename(url),n]));
    const header='<script id="'+key+'" type="application/octet-stream">';
    const at=standalone.indexOf(header);
    assert.ok(at>=0);
    const bytes=Buffer.from(standalone.slice(at+header.length,standalone.indexOf('</script>',at)),'base64');
    assert.ok(bytes.equals(restore(key,Buffer.concat(parts(key)))),name);
  }
});

function decoder(html,columbina){
  const begin=html.indexOf('function unpack(binary,');
  const end=html.indexOf('function arrangePanel()',begin);
  assert.ok(begin>0&&end>begin);
  return new Function('columbina',html.slice(begin,end)+';return decode;')(columbina);
}

test('Sandrone preserves the original wind fields and the quantized mesh',async()=>{
  const html=fs.readFileSync(path.join(dist,'index.html'),'utf8');
  const original=fs.readFileSync(path.resolve(__dirname,'../../01_Player/Live.html'),'utf8');
  const model=JSON.parse(original.split('<script id="model" type="application/json">')[1].split('</script>')[0]);
  const [[url]]=manifest(html).scene;
  const scene=await decoder(html,false)(fs.readFileSync(path.join(dist,url)));
  assert.equal(scene.layers.length,model.layers.length);
  for(const [i,layer] of scene.layers.entries()){
    const ref=model.layers[i];
    for(const key of ['poses','field']){
      if(!ref[key])continue;
      const bytes=Buffer.from(ref[key],'base64');
      assert.equal(layer[key].byteLength,bytes.length);
      assert.ok(layer[key].every((v,j)=>key==='poses'?
        Math.abs(v-bytes.readFloatLE(4*j))<=1/512:v===bytes.readInt16LE(2*j)),layer.name+' '+key);
    }
  }
});

test('the published decoder restores every hand sample, wind field and nine-view mesh',async()=>{
  const decode=decoder(page,true);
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

test('CDN runtime bytes are verified before use and failed requests retry on Pages',async()=>{
  const site='https://furinaaa-cancan.github.io/remlab-live2d-studio/';
  const cdn='https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.35/';
  const config=page.slice(page.indexOf('const files='),page.indexOf('const meter='));
  const source=page.slice(page.indexOf('async function transfer('),page.indexOf('window.LiveAssets='));
  const load=new Function('location','fetch',config+
    'const received=new Map(),groups={face:[]};let retrying=0;'+source+';return {assemble,mirrors}');
  for(const key of ['mp-bundle','mp-loader','mp-wasm']){
    const chunks=parts(key),bytes=Buffer.concat(chunks);
    const local=new Map(files[key].map(([url],i)=>[url,chunks[i]]));
    for(const mode of ['valid','corrupt','short','unreachable','localhost']){
      const seen=[];
      const request=async(url,options)=>{
        seen.push({url,options});
        if(local.has(url))return new Response(local.get(url));
        if(mode==='unreachable')throw new TypeError('Network failure');
        const data=Buffer.from(bytes);
        if(mode==='corrupt')data[0]^=1;
        return new Response(mode==='short'?data.subarray(1):data);
      };
      const {assemble,mirrors}=load({href:mode==='localhost'?'http://localhost:8080/':site+'columbina/'},request);
      assert.deepEqual(Object.keys(mirrors).sort(),mode==='localhost'?[]:['mp-bundle','mp-loader','mp-wasm']);
      assert.ok(bytes.equals(Buffer.from(await assemble(key))),key+' '+mode);
      if(mode!=='localhost'){
        const {url,options}=seen.shift();
        assert.ok(url.startsWith(cdn));
        assert.equal(options.referrerPolicy,'no-referrer');
        assert.equal(options.credentials,'omit');
        assert.equal(options.redirect,'error');
      }
      assert.deepEqual(seen.map(r=>r.url).sort(),mode==='valid'?[]:[...local.keys()].sort());
    }
  }
});
