"""整页在真浏览器里跑：双击打开的方式（file://），摄像头换成一段三维假脸的录像。python3 -B 整页测.py 网页.html 录像.mp4 [秒] [nogpu]"""
import sys,time,base64,json
from playwright.sync_api import sync_playwright
page,vid,sec=sys.argv[1],sys.argv[2],float(sys.argv[3]) if len(sys.argv)>3 else 14;gpu='nogpu' not in sys.argv
INIT="""window.__err=[];addEventListener('error',e=>__err.push(e.message));addEventListener('unhandledrejection',e=>__err.push('未处理 '+(e.reason&&e.reason.message||e.reason)));
navigator.mediaDevices.getUserMedia=async()=>{const v=document.createElement('video');v.muted=true;v.loop=true;v.src=URL.createObjectURL(new Blob([Uint8Array.from(atob(window.__vid),c=>c.charCodeAt(0))],{type:'video/mp4'}));await v.play();const s=v.captureStream(30);window.__v=v;return s};"""
with sync_playwright() as p:
    b=p.chromium.launch(channel='chromium',args=['--use-angle=metal','--autoplay-policy=no-user-gesture-required','--enable-unsafe-webgpu','--enable-features=WebGPU']);g=b.new_page(viewport=dict(width=1440,height=900));g.on('console',lambda m:print('|',m.type,m.text[:200]) if m.type in('error','warning') else None)
    g.add_init_script(INIT);g.goto('file://'+page,wait_until='load');v=base64.b64encode(open(vid,'rb').read()).decode()
    for i in range(0,len(v),4_000_000):g.evaluate('s=>{window.__vid=(window.__vid||"")+s}',v[i:i+4_000_000])
    if not gpu:g.evaluate("document.getElementById('glr-a').remove()")
    g.evaluate('()=>{live.start()}');t=time.time();R=[]
    while time.time()-t<sec:
        time.sleep(1);r=g.evaluate("""()=>({run:live.run,fps:live.fps.map(v=>+v.toFixed(0)),det:live.engine?+live.engine.stats.ms.toFixed(1):0,emo:live.emo?{ms:+live.emo.ms.toFixed(0),n:live.emo.count,gpu:live.emo.gpu,err:live.emo.error}:null,real:live.L.info.real?{ok:+live.L.info.real.ok.toFixed(2),full:live.L.info.real.full,mm:live.L.info.real.mm.map(v=>+v.toFixed(1)).join(' ')}:null,ready:live.L.real&&live.L.real.ready,err:__err,cpu:0})""");R.append(r)
    for r in (R[1],R[-1]):print(json.dumps(r,ensure_ascii=False))
    n0=R[-6]['emo']['n'] if R[-6]['emo'] else 0;print('细看每秒',round((R[-1]['emo']['n']-n0)/5,1) if R[-1]['emo'] else None);g.screenshot(path='_tmp/page.png');b.close()
