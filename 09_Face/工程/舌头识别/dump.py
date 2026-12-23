"""跑一遍识别，连同摊平的嘴一起存。python3 -B tongue/dump.py 视频 起 止 名字"""
import sys;sys.path.insert(0,'工程')
import shared,sample,re,json,base64
from pathlib import Path
from from_video import images
v,a,b,n=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]),sys.argv[4];lead=max(0,a-10);T='_tmp/tongue/'
S=''.join(re.findall(r'<script id="mp-(?:bundle|loader|wasm|face)"[^>]*>.*?</script>',sample.PLAYER.read_text(),re.S));rows=[]
with sample.sync_playwright() as pw:
    br=pw.chromium.launch(args=['--use-angle=metal','--disable-gpu-shader-disk-cache']);p=br.new_page(offline=True);p.set_content(S)
    p.add_script_tag(content=Path('工程/live_engine.js').read_text()+'\nwindow.E=LiveEngine.create({bytes:async id=>Uint8Array.from(atob(document.getElementById(id).textContent.trim()),c=>c.charCodeAt(0)).buffer});');p.evaluate('()=>E.load()')
    for i,bmp in enumerate(images(Path(v),None)):
        if i<lead:continue
        if i>=b:break
        r=p.evaluate("""async([i,s])=>{const r=await E.detect(await createImageBitmap(await(await fetch('data:image/bmp;base64,'+s)).blob()),3000+i*1000/30);const f=a=>a&&Array.from(a,v=>+v.toFixed(5)),m=r&&r.mouth;let c='';if(m)for(let k=0;k<m.rgba.length;k+=4)c+=String.fromCharCode(m.rgba[k],m.rgba[k+1],m.rgba[k+2]);return r&&{pts:f(r.pts),mat:f(r.mat),px:f(r.px),w:r.w,h:r.h,bs:Object.fromEntries(Object.entries(r.bs).map(([k,v])=>[k,+v.toFixed(4)])),mouth:m&&{w:m.w,h:m.h,mm:+m.mm.toFixed(3),P:Object.fromEntries(Object.entries(m.P).map(([k,v])=>[k,f(v)])),b:btoa(c)}}}""",[i,base64.b64encode(bmp).decode()])
        if i>=a:rows.append(r)
    print(n,len(rows),'无脸',sum(r is None for r in rows),p.evaluate('E.stats'));br.close()
Path(T+n+'.json').write_text(json.dumps(rows))
