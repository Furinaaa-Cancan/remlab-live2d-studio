"""把 GLR-Small 剪成网页显卡能跑的样子：去掉结尾的后处理（挪到 js 里算），必要时改输入。只改计算图的头尾，权重不动。"""
import sys;from pathlib import Path
from 图 import *
import base64,re,json,time
def cut(end=564,also=(563,),float_in=False,keep=None):
    m=load();g=m.subgraphs[0];ops=g.operators;outs=[ops[end].outputs[0],*[ops[a].outputs[0] for a in also]]
    last=max(end,*also) if also else end;g.operators=ops[:last+1]
    if float_in:x=g.operators[0].outputs[0];g.operators=g.operators[1:];g.inputs=np.array([x],np.int32);g.tensors[x].name=b'image'
    g.outputs=np.array(outs,np.int32)
    for i,o in enumerate(outs):g.tensors[o].name=f'out{i}'.encode()
    if m.signatureDefs:
        s=m.signatureDefs[0];s.inputs[0].tensorIndex=int(g.inputs[0]);k=s.outputs[0];s.outputs=[]
        for i,o in enumerate(outs):t=sc.TensorMapT();t.name=f'out{i}'.encode();t.tensorIndex=int(o);s.outputs.append(t)
    if float_in:meta(m)
    return m
def meta(m):
    """浮点输入必须写明怎么归一化：(x-0)/1，也就是原样 0–255"""
    b=flatbuffers.Builder(256)
    def vec(v):
        b.StartVector(4,len(v),4);[b.PrependFloat32(x) for x in reversed(v)];return b.EndVector()
    me,st=vec([0.]),vec([1.]);b.StartObject(2);b.PrependUOffsetTRelativeSlot(0,me,0);b.PrependUOffsetTRelativeSlot(1,st,0);norm=b.EndObject()
    b.StartObject(2);b.PrependUint8Slot(0,1,0);b.PrependUOffsetTRelativeSlot(1,norm,0);pu=b.EndObject()
    b.StartVector(4,1,4);b.PrependUOffsetTRelative(pu);pv=b.EndVector()
    b.StartObject(1);b.PrependInt8Slot(0,0,0);ip=b.EndObject();b.StartObject(1);b.PrependUOffsetTRelativeSlot(0,0,0);b.EndObject()
    b.StartObject(1);b.PrependInt8Slot(0,1,0);ip=b.EndObject()          # ImageProperties: color_space RGB
    b.StartObject(3);b.PrependUint8Slot(0,2,0);b.PrependUOffsetTRelativeSlot(1,ip,0);ct=b.EndObject()
    nm=b.CreateString('image');b.StartObject(8);b.PrependUOffsetTRelativeSlot(0,nm,0);b.PrependUOffsetTRelativeSlot(3,ct,0);b.PrependUOffsetTRelativeSlot(4,pv,0);tm=b.EndObject()
    b.StartVector(4,1,4);b.PrependUOffsetTRelative(tm);iv=b.EndVector();n2=b.CreateString('s');b.StartObject(9);b.PrependUOffsetTRelativeSlot(0,n2,0);b.PrependUOffsetTRelativeSlot(2,iv,0);sg=b.EndObject()
    b.StartVector(4,1,4);b.PrependUOffsetTRelative(sg);sv=b.EndVector();n3=b.CreateString('glr');b.StartObject(8);b.PrependUOffsetTRelativeSlot(0,n3,0);b.PrependUOffsetTRelativeSlot(3,sv,0);b.Finish(b.EndObject(),b'M001')
    B=sc.BufferT();B.data=np.frombuffer(bytes(b.Output()),np.uint8);m.buffers.append(B);e=sc.MetadataT();e.name=b'TFLITE_METADATA';e.buffer=len(m.buffers)-1;m.metadata=[*(x for x in (m.metadata or []) if x.name!=b'TFLITE_METADATA'),e]
WK=r"""self.onmessage=async({data:d})=>{const u=(b,t)=>URL.createObjectURL(new Blob([b],{type:t}));try{
 if(d.t==='init'){self.V=await import(u(d.bundle,'text/javascript'));try{importScripts(u(d.loader,'text/javascript'))}catch(e){(0,eval)(new TextDecoder().decode(d.loader))}self.F=self.ModuleFactory;self.W=u(d.wasm,'application/wasm');return postMessage({ok:1})}
 self.ModuleFactory=self.F;self.L=[];const old=console.error,ow=console.warn,ol=console.log;for(const k of['error','warn','log'])console[k]=(...a)=>self.L.push(a.join(' '));let r={};
 try{const t0=performance.now(),E=await V.ImageEmbedder.createFromOptions({wasmLoaderPath:'',wasmBinaryPath:self.W},{baseOptions:{modelAssetBuffer:new Uint8Array(d.m),delegate:d.del},runningMode:'VIDEO'});let ts=0;const T=[];let o;for(let i=0;i<d.n;i++){const t=performance.now();o=E.embedForVideo(d.img,++ts);const h=o.embeddings.map(e=>e.floatEmbedding.length);T.push(performance.now()-t)}
  const q=T.slice(3).sort((a,b)=>a-b);r={med:q[q.length>>1],p95:q[Math.floor(q.length*.95)],load:T[0],out:o.embeddings.map(e=>Array.from(e.floatEmbedding))};E.close()}catch(e){r={err:String(e.message||e)}}
 console.error=old;console.warn=ow;console.log=ol;r.log=self.L;postMessage(r)}catch(e){postMessage({err:String(e.message||e)})}}"""
def session():
    import sample
    S=''.join(re.findall(r'<script id="mp-(?:bundle|loader|wasm)"[^>]*>.*?</script>',sample.PLAYER.read_text(),re.S));pw=sample.sync_playwright().start();b=pw.chromium.launch(args=['--use-angle=metal','--disable-gpu-shader-disk-cache']);p=b.new_page(offline=True);p.set_content(S)
    p.evaluate("""async w=>{const by=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0)).buffer,el=i=>by(document.getElementById(i).textContent.trim());window.w=new Worker(URL.createObjectURL(new Blob([w],{type:'text/javascript'})));await new Promise(ok=>{window.w.onmessage=ok;window.w.postMessage({t:'init',bundle:el('mp-bundle'),loader:el('mp-loader'),wasm:el('mp-wasm')})})}""",WK)
    def run(model,png,n=40,de='GPU'):return p.evaluate("""async([m,s,n,del])=>{const img=await createImageBitmap(await(await fetch('data:image/png;base64,'+s)).blob()),mb=Uint8Array.from(atob(m),c=>c.charCodeAt(0)).buffer;return new Promise(ok=>{w.onmessage=({data})=>ok(data);w.postMessage({m:mb,img,n,del},[mb])})}""",[base64.b64encode(model).decode(),png,n,de])
    return run,lambda:(b.close(),pw.stop())
def sample_crop():
    import cv2,跑GLR as G
    v=cv2.VideoCapture('_tmp/weak/p1.mp4');[v.read() for _ in range(300)];f=v.read()[1];z=np.load(H.parent/'数据/p1.npz')['pts'][299][:663];x,M=G.crop(cv2.cvtColor(f,cv2.COLOR_BGR2RGB),[*z.min(0),*z.max(0)]);o=G.GLR().run(image=x);return x,base64.b64encode(cv2.imencode('.png',x[0][...,::-1])[1]).decode(),o
if __name__=='__main__':
    x,png,o=sample_crop();run,bye=session();K=lambda r:[l[:230] for l in r.get('log',[]) if not re.search('GL version|error checking|Graph (success|finished)|inference_feedback',l)][:4]
    for name,m in(('剪尾·整数输入',cut()),('剪尾·浮点输入',cut(float_in=True)),('只留前 3 层',cut(4,())),('只留前 3 层·浮点',cut(4,(),True))):
        r=run(save(m),png,20);print(name,'行 %.1f 毫秒'%r['med'] if 'med' in r else '不行 '+r['err'][:120].replace('\n',' '),K(r))
    bye()
