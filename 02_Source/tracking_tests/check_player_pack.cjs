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

test('only the verified small module races, each larger CDN file is fetched once',async()=>{
  const site='https://furinaaa-cancan.github.io/remlab-live2d-studio/';
  const config=page.slice(page.indexOf('const files='),page.indexOf('const meter='));
  const source=page.slice(page.indexOf('async function transfer('),page.indexOf('window.LiveAssets='));
  const load=new Function('location','fetch',config+
    'const received=new Map(),groups={face:[]};let retrying=0;'+source+';return {assemble,mirrors}');
  const keys=['mp-bundle','mp-wasm','mp-loader','mp-face','mp-hand','mp-pose'];
  const local=new Map(),original=new Map();
  for(const key of keys){
    const chunks=parts(key);
    files[key].forEach(([url],i)=>local.set(url,chunks[i]));
    const id='<script id="'+key+'" type="application/octet-stream">';
    original.set(key,Buffer.from(standalone.split(id)[1].split('</script>')[0],'base64'));
  }
  for(const mode of ['mainland','global','corrupt','short','unreachable','localhost']){
    const seen=[],fallback=[];
    const winner=mode==='global'?'cdn.jsdelivr.net':'cdn.jsdmirror.com';
    const request=async(url,options)=>{
      if(local.has(url)){fallback.push(url);return new Response(local.get(url))}
      const {hostname,pathname}=new URL(url);
      const key=keys.find(k=>mirrors[k][0]===pathname);
      seen.push({key,hostname,options});
      if(mode==='unreachable')throw new TypeError('Network failure');
      const data=Buffer.from(original.get(key));
      // A fast invalid bundle must not win, even at the right length.
      if(hostname!==winner||mode==='corrupt'&&key==='mp-hand')data[0]^=1;
      return new Response(mode==='short'&&key==='mp-pose'?data.subarray(1):data);
    };
    const {assemble,mirrors}=load({href:mode==='localhost'?'http://localhost:8080/':site+'columbina/'},request);
    await Promise.all(keys.map(async key=>{
      const actual=await assemble(key);
      assert.ok(original.get(key).equals(Buffer.from(actual)),key+' '+mode);
    }));
    const allLocal=mode==='localhost'||mode==='unreachable';
    const retry=mode==='corrupt'?'mp-hand':mode==='short'?'mp-pose':null;
    const expected=allLocal?[...local.keys()]:retry?files[retry].map(([url])=>url):[];
    assert.deepEqual(fallback.sort(),expected.sort());
    if(mode==='localhost'){assert.equal(seen.length,0);continue}
    const probes=seen.filter(r=>r.key==='mp-bundle');
    assert.deepEqual(probes.map(r=>r.hostname).sort(),['cdn.jsdelivr.net','cdn.jsdmirror.com']);
    assert.ok(probes.every(r=>r.options.signal.aborted));
    const large=seen.filter(r=>r.key!=='mp-bundle');
    assert.deepEqual(large.map(r=>r.key).sort(),allLocal?[]:keys.slice(1).sort());
    assert.ok(large.every(r=>r.hostname===winner));
    for(const {options} of seen){
      assert.equal(options.referrerPolicy,'no-referrer');
      assert.equal(options.credentials,'omit');
      assert.equal(options.redirect,'error');
    }
  }
});
