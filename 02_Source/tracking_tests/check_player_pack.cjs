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

function loadAssets(request,local=false){
  const site='https://furinaaa-cancan.github.io/remlab-live2d-studio/';
  const config=page.slice(page.indexOf('const files='),page.indexOf('const meter='));
  const source=page.slice(page.indexOf('async function transfer('),page.indexOf('window.LiveAssets='));
  const load=new Function('location','fetch',config+
    'const received=new Map(),groups={face:[]};let retrying=0;'+source+';return {assemble,mirrors,received}');
  return load({href:local?'http://localhost:8080/':site+'columbina/'},request);
}

test('healthy CDN files download once, only failing files try the other host before same-origin',async()=>{
  const keys=['mp-bundle','mp-wasm','mp-loader','mp-face','mp-hand','mp-pose'];
  const local=new Map(),original=new Map();
  for(const key of keys){
    const chunks=parts(key);
    files[key].forEach(([url],i)=>local.set(url,chunks[i]));
    const id='<script id="'+key+'" type="application/octet-stream">';
    original.set(key,Buffer.from(standalone.split(id)[1].split('</script>')[0],'base64'));
  }
  for(const mode of ['mainland','global','recover','corrupt','short','unreachable','localhost']){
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
      if(mode==='recover'&&key!=='mp-bundle'){
        if(hostname===winner){
          if(key==='mp-loader')throw new TypeError('Network failure');
          if(key==='mp-wasm')return new Response(null,{status:503});
          if(key==='mp-face')return new Response(data.subarray(1));
          data[0]^=1;
        }
      }else if(hostname!==winner||mode==='corrupt'&&key==='mp-hand')data[0]^=1;
      return new Response(mode==='short'&&key==='mp-pose'?data.subarray(1):data);
    };
    const {assemble,mirrors}=loadAssets(request,mode==='localhost');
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
    for(const key of keys.slice(1)){
      const hosts=large.filter(r=>r.key===key).map(r=>r.hostname);
      const retryCDN=mode==='recover'||key===retry;
      assert.deepEqual(hosts,allLocal?[]:retryCDN?[winner,'cdn.jsdelivr.net']:[winner],mode+' '+key);
    }
    for(const {options} of seen){
      assert.equal(options.referrerPolicy,'no-referrer');
      assert.equal(options.credentials,'omit');
      assert.equal(options.redirect,'error');
    }
  }
});

test('a stalled or trickling download keeps both CDN requests until verification or timeout',async t=>{
  t.mock.timers.enable({apis:['setTimeout']});
  async function tick(ms){
    t.mock.timers.tick(ms);
    await new Promise(setImmediate);
  }
  const probe=parts('mp-bundle')[0],key='mp-pose';
  const id='<script id="'+key+'" type="application/octet-stream">';
  const bytes=Buffer.from(standalone.split(id)[1].split('</script>')[0],'base64');
  const local=parts(key);
  for(const mode of ['primary','backup','trickle','idle']){
    const peers=[],fallback=[];
    const {assemble,mirrors,received}=loadAssets(async(url,{signal})=>{
      const index=files[key].findIndex(([part])=>part===url);
      if(index>=0){fallback.push(url);return new Response(local[index])}
      const {hostname,pathname}=new URL(url);
      if(pathname===mirrors['mp-bundle'][0]){
        if(hostname==='cdn.jsdelivr.net')throw Error('probe unavailable');
        await new Promise(resolve=>setTimeout(resolve,4000));
        return new Response(probe);
      }
      return new Response(new ReadableStream({
        start(stream){
          peers.push({hostname,stream,signal,pos:0});
          signal.addEventListener('abort',()=>stream.error(signal.reason));
        }
      }));
    });
    function send(peer,end){
      peer.stream.enqueue(bytes.subarray(peer.pos,end));
      peer.pos=end;
      if(end===bytes.length)peer.stream.close();
    }
    const bundle=assemble('mp-bundle');
    await tick(4000);
    assert.ok(probe.equals(Buffer.from(await bundle)));
    const result=assemble(key);
    await tick(0);
    const first=peers[0];
    // Receive a chunk after two seconds, then either stall or keep dribbling.
    const trickle=mode==='trickle';
    for(let i=1;i<=(trickle?4:1);i++){
      await tick(2000);
      send(first,i);
      await tick(0);
    }
    await tick(trickle?1999:2999);
    assert.equal(peers.length,1);
    await tick(1);
    assert.deepEqual(peers.map(p=>p.hostname),['cdn.jsdmirror.com','cdn.jsdelivr.net']);
    assert.ok(peers.every(p=>!p.signal.aborted));
    const second=peers[1];
    send(second,8);await tick(0);
    assert.equal(received.get(key),8);
    if(trickle){
      for(let i=0;i<15;i++){
        for(const peer of peers)if(!peer.signal.aborted)send(peer,peer.pos+1);
        await tick(0);await tick(2000);
        if(i<14)assert.equal(fallback.length,0);
      }
    }else if(mode==='idle'){
      await tick(9000);
      assert.ok(first.signal.aborted&&!second.signal.aborted);
      assert.equal(fallback.length,0);
      await tick(3000);
    }else send(mode==='primary'?first:second,bytes.length);
    assert.ok(bytes.equals(Buffer.from(await result)),mode);
    assert.ok(peers.every(p=>p.signal.aborted));
    await tick(60000);
    assert.equal(peers.length,2);
    assert.deepEqual(fallback,trickle||mode==='idle'?files[key].map(([url])=>url):[]);
  }
});

test('two stalled bundle probes give the same-origin module a turn after nine seconds',async t=>{
  t.mock.timers.enable({apis:['setTimeout']});
  const [bundle]=parts('mp-bundle'),probes=[];
  let fallback=0;
  const {assemble}=loadAssets(async(url,{signal})=>{
    if(url===files['mp-bundle'][0][0]){fallback++;return new Response(bundle)}
    probes.push(signal);
    return new Promise((_,reject)=>signal.addEventListener('abort',()=>reject(signal.reason)));
  });
  const result=assemble('mp-bundle');
  t.mock.timers.tick(8999);
  assert.equal(probes.length,2);
  assert.ok(probes.every(signal=>!signal.aborted));
  t.mock.timers.tick(1);
  assert.ok(bundle.equals(Buffer.from(await result)));
  assert.ok(probes.every(signal=>signal.aborted));
  assert.equal(fallback,1);
});
