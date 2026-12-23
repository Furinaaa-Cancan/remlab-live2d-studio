"""转好的 GLR 小模型拆成两半：前半卷积（显卡上自己算，见 glr_gpu.js）＋后半注意力（现有运行库算）。python 拆两半.py 输入.onnx 输出文件夹 留下的点.json"""
import sys,json,numpy as np,onnx;from onnx import numpy_helper as NH,utils
a,o=sys.argv[1:3];m=onnx.load(a);C={i.name:NH.to_array(i) for i in m.graph.initializer};CUT='t382';S=[];W=[];n=[0];K={}
def put(v):v=np.ascontiguousarray(v,np.float32).ravel();p=n[0];W.append(v);n[0]+=len(v);return [p,len(v)]
pre=[];ND=list(m.graph.node);use={}
for d in ND:
    for i in d.input:use[i]=use.get(i,0)+1
for d in ND:
    y=d.output[0]
    if d.op_type=='Conv':
        A={t.name:list(t.ints) or t.i for t in d.attribute};w=C[d.input[1]];g=A['group'];S.append(dict(t='pw' if w.shape[2]==1 and g==1 else 'dw' if g>1 else 'cv',x=d.input[0],y=y,ci=w.shape[1]*g,co=w.shape[0],k=w.shape[2],s=A['strides'][0],p=A['pads'][:2],act=0,w=put(w.transpose(0,2,3,1) if g==1 else w[:,0].transpose(1,2,0)),b=put(C[d.input[2]])))
    elif d.op_type in('Relu','Clip') and S and S[-1]['y']==d.input[0]:S[-1].update(y=y,act=1 if d.op_type=='Relu' else 6)
    elif d.op_type=='Add' and all(i not in C for i in d.input) and S:S.append(dict(t='add',x=d.input[0],x2=d.input[1],y=y))
    elif d.op_type in('Mul','Sub') and not S:pre.append((d.op_type,[C[i].ravel().tolist() for i in d.input if i in C][0]))
    elif d.op_type!='Identity':raise SystemExit(('没想到的层',d.op_type,y))
    if y==CUT:break
F=np.concatenate(W);h=((F.view(np.uint32)+128)>>8).astype(np.uint32);h=np.stack([h&255,h>>8&255,h>>16&255],1).astype(np.uint8);print(len(S),'步',len(F)/1e6,'M 个数，每个存 3 个字节','预处理',pre);json.dump(dict(pre=pre,steps=S,cut=CUT,n=len(F)),open(o+'/glr_a.json','w'),separators=(',',':'));h.tofile(o+'/glr_a.bin')
utils.extract_model(a,o+'/glr_b.onnx',[CUT],[t.name for t in m.graph.output],check_model=False)
b=onnx.load(o+'/glr_b.onnx');IX=np.array(json.load(open(sys.argv[3])));K=len(IX)
# 每个点各算各的，互不相干：只留下用得上的点
def cutv(v,name=''):
    ax=[i for i,n in enumerate(v.shape) if n==729];return np.take(v,IX,ax[0]) if len(ax)==1 else v
for i in b.graph.initializer:
    v=NH.to_array(i)
    if v.ndim==1 and v.dtype==np.int64 and len(v)<6 and any(x==729 for x in v):i.CopyFrom(NH.from_array(np.where(v==729,K,v),i.name))
    elif 729 in v.shape:i.CopyFrom(NH.from_array(np.ascontiguousarray(cutv(v)),i.name))
    elif v.ndim==1 and v.dtype==np.int64 and len(v)<6 and any(x>729 and x%729==0 for x in v):print('看一眼',i.name,v)
for x in b.graph.output:x.type.tensor_type.shape.dim[1].dim_value=K
# 大矩阵存半精度，打开时由运行库自己换回来
cast=[]
for i in b.graph.initializer:
    v=NH.to_array(i)
    if v.dtype==np.float32 and v.size>4000 and np.abs(v).max()<6e4:n=i.name;i.CopyFrom(NH.from_array(v.astype(np.float16),n+'_h'));cast.append(onnx.helper.make_node('Cast',[n+'_h'],[n],to=1))
for c in cast[::-1]:b.graph.node.insert(0,c)
del b.graph.value_info[:];onnx.save(b,o+'/glr_b.onnx');onnx.checker.check_model(b)
import onnxruntime as ort,os,time;I=np.load('_tmp/sota/cal448.npy')[:8].transpose(0,3,1,2)[:,None].astype(np.float32);x=onnx.load(a);x.graph.output.append(onnx.helper.make_tensor_value_info(CUT,1,[1,256,28,28]));f=ort.InferenceSession(x.SerializeToString(),providers=['CPUExecutionProvider']);so=ort.SessionOptions();so.intra_op_num_threads=1;g=ort.InferenceSession(o+'/glr_b.onnx',so,providers=['CPUExecutionProvider']);d=[]
for v in I:p,q,c=f.run(None,{'image':v});t=time.time();r=g.run(None,{CUT:c});ms=(time.time()-t)*1000;d.append([np.abs(r[0]-p[:,IX]).max(),np.abs(r[1]/q[:,IX]-1).max()])
print(K,'个点　和原模型最大差',np.max(d,0),'　后半本机',round(ms,1),'毫秒　',{f:round(os.path.getsize(o+'/'+f)/1e6,1) for f in('glr_a.bin','glr_b.onnx')})
