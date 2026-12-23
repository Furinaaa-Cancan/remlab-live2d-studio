"""生成实时识别网页：打开摄像头，桑多涅跟着你的脸动。识别模型、角色、算法全部内嵌，一个文件就能用，不联网。
python3 -B 工程/live_model.py && python3 -B 工程/live.py"""
from shared import HERE,RUN,BASE
import json,re,sys,gzip,base64
import sample
from assemble import player_html
sys.path.insert(0,str(BASE/'平涂'))
from 接入 import patch
OUT=BASE/'桑多涅_v03_实时识别.html'
def build(out=OUT):
    html=sample.PLAYER.read_text();assets=re.findall(r'<script id="mp-(?:bundle|loader|wasm|face)"[^>]*>.*?</script>',html,re.S);assert len(assets)==4
    js=lambda n:(HERE/n).read_text();page=js('live.html')
    # 情绪模型和它的运行库：压缩后内嵌，打开摄像头时才解开
    D=RUN/'情绪模型';emotion='\n'.join(f'<script id="{i}" type="application/octet-stream">{base64.b64encode(gzip.compress((D/f).read_bytes(),9)).decode()}</script>' for i,f in (('ort-lib','ort.wasm.bundle.min.mjs'),('ort-wasm','ort-wasm-simd-threaded.wasm'),('emo-model','emotion.onnx'),('glr-a','glr_a.json'),('glr-b','glr_a.bin'),('glr-c','glr_b.onnx')))
    parts={'/*ENGINE*/':js('live_engine.js')+js('glr_gpu.js')+js('emotion_engine.js')+js('voice.js'),'/*LIVE*/':js('live.js'),'/*FUSE*/':js('emotion_fuse.js'),'/*TONGUE*/':js('tongue_read.js'),'/*TONGUE_NET*/':(HERE/'tongue_net.json').read_text(),'/*PUFF*/':js('puff_read.js'),'/*PUFF_NET*/':(HERE/'puff_net.json').read_text(),'/*FACE*/':js('face_read.js'),'/*FACE_NET*/':(HERE/'face_net.json').read_text(),'/*REAL*/':js('real_read.js'),'/*REAL_NET*/':(HERE/'real_net.json').read_text(),'<!--EMOTION-->':emotion,'/*HEAD_JS*/':js('head3d.js')+js('fx.js')+js('tongue3d.js'),'/*MODEL*/':(RUN/'live_model.json').read_text(),'<!--ASSETS-->':'\n'.join(assets),'<!--PLAYER-->':player_html()}
    for k,v in parts.items():assert page.count(k)==1,k;page=page.replace(k,v)
    # 漫画符号、闭眼、怒吼和大哭的嘴用平涂精修版
    page=patch(page);a='function paint(dt){';assert page.count(a)==1;page=page.replace(a,'window.fine=window.fineKit;\n '+a)
    out.write_text(page);print(out.name,round(out.stat().st_size/1e6,1),'MB')
if __name__=='__main__':build()
