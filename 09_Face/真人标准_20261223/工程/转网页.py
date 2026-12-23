"""谷歌 GLR 小模型（TFLite）→ ONNX，好在网页的运行库里跑。用带 onnx 的环境：envs/sep/bin/python 转网页.py 输出.onnx
只换格式，不改一个权重；卷积那段改成通道在前。"""
import struct,sys,numpy as np,onnx;from onnx import helper as H,numpy_helper as NH,TensorProto as TP;from pathlib import Path
b=(Path(__file__).resolve().parents[2]/'GLR对比_20261222/权重/model.tflite').read_bytes();U=lambda o:struct.unpack_from('<I',b,o)[0];I=lambda o:struct.unpack_from('<i',b,o)[0]
def fld(o,i):
    vt=o-I(o);n=struct.unpack_from('<H',b,vt)[0]//2-2
    if i>=n:return None
    v=struct.unpack_from('<H',b,vt+4+2*i)[0];return o+v if v else None
ref=lambda p:p+U(p)
def vec(p):return (ref(p)+4,U(ref(p))) if p else (0,0)
ints=lambda p:(lambda a:[I(a[0]+4*i) for i in range(a[1])])(vec(p))
opt=lambda o,i,k='b',d=0:(lambda p:d if p is None else (struct.unpack_from('<b',b,p)[0] if k=='b' else I(p)))(fld(o,i)) if o else d
R=U(0);p,n=vec(fld(R,1));CODE=[]
for i in range(n):o=ref(p+4*i);a=fld(o,0);c=fld(o,3);CODE.append(max(b[a] if a else 0,I(c) if c else 0))
bp,bn=vec(fld(R,4));sg=ref(vec(fld(R,2))[0]);tp,tn=vec(fld(sg,0));DT={0:np.float32,2:np.int32,4:np.int64,3:np.uint8,6:np.bool_,1:np.float16};SH={};TY={};CONST={}
for i in range(tn):
    o=ref(tp+4*i);SH[i]=ints(fld(o,0));TY[i]=opt(o,1);bi=fld(o,2);bi=U(bi) if bi else 0;bo=ref(bp+4*bi);d=fld(bo,0)
    if bi and d:a,m=vec(d);CONST[i]=np.frombuffer(b[a:a+m],DT[TY[i]]).reshape(SH[i]) if m else np.zeros(SH[i],DT[TY[i]])
    elif bi and fld(bo,1):a,m=struct.unpack_from('<Q',b,fld(bo,1))[0],struct.unpack_from('<Q',b,fld(bo,2))[0];CONST[i]=np.frombuffer(b[a:a+m],DT[TY[i]]).reshape(SH[i])
N=[];INIT={};lay={};uid=[0]
def ini(v,h='c'):
    v=np.asarray(v);v=v.astype(np.int64) if v.dtype==np.int32 else v;uid[0]+=1;n=f'{h}_{uid[0]}';INIT[n]=NH.from_array(np.ascontiguousarray(v),n);return n
def node(t,i,o,**a):N.append(H.make_node(t,i,[o],name=f'n{len(N)}_{t}',**a));return o
nm=lambda i:f't{i}'
def get(i,want=None):                                  # want：'chw' 或 'hwc'
    if i in CONST:
        v=CONST[i]
        if want=='chw' and v.ndim==4:v=v.transpose(0,3,1,2)
        return ini(v)
    if lay.get(i)=='chw' and want!='chw':
        uid[0]+=1;return node('Transpose',[nm(i)],f'x{uid[0]}',perm=[0,2,3,1])
    return nm(i)
def act(x,a,o):
    if a==0:N[-1].output[0]=o;return
    assert a in(1,3);uid[0]+=1;m=f'a{uid[0]}';N[-1].output[0]=m;node('Relu',[m],o) if a==1 else node('Clip',[m,ini(np.float32(0)),ini(np.float32(6))],o)
inp=ints(fld(sg,1));out=ints(fld(sg,2));op_,on=vec(fld(sg,3));seen=[]
for k in range(on):
    o=ref(op_+4*k);c=CODE[U(fld(o,0)) if fld(o,0) else 0];X=ints(fld(o,1));Y=ints(fld(o,2))[0];q=fld(o,4);q=ref(q) if q else None;y=nm(Y);seen.append(c)
    if c==53:                                           # 图片：网页直接给 0–255 的浮点、通道在前
        if X[0]==inp[0]:lay[Y]='chw';node('Identity',['image'],y);continue
        node('Cast',[get(X[0])],y,to={0:TP.FLOAT,2:TP.INT32,6:TP.BOOL}[TY[Y]]);continue
    if c in(0,18,41,42,57):
        w='chw' if any(lay.get(i)=='chw' for i in X) else None;node({0:'Add',18:'Mul',41:'Sub',42:'Div',57:'Min'}[c],[get(i,w) for i in X],y);act(y,opt(q,0) if c!=57 else 0,y);
        if w:lay[Y]=w
        continue
    if c in(3,4):
        W=CONST[X[1]];sw,sh=opt(q,1,'i',1),opt(q,2,'i',1);a=opt(q,3 if c==3 else 4);kh,kw=W.shape[1:3];h,w_=SH[X[0]][1:3];same=opt(q,0)==0
        pad=lambda n,k,s:(lambda t:(t//2,t-t//2))(max(0,(-(-n//s)-1)*s+k-n)) if same else (0,0)
        (t,bt),(l,r)=pad(h,kh,sh),pad(w_,kw,sw);W=W.transpose(0,3,1,2) if c==3 else W.transpose(3,0,1,2);assert lay.get(X[0])=='chw',k
        node('Conv',[get(X[0],'chw'),ini(W),ini(CONST[X[2]])],y,kernel_shape=[kh,kw],strides=[sh,sw],pads=[t,l,bt,r],group=1 if c==3 else W.shape[0]);act(y,a,y);lay[Y]='chw';continue
    if c==22:node('Reshape',[get(X[0]),ini(np.array(SH[Y],np.int64))],y);continue
    if c==39:node('Transpose',[get(X[0])],y,perm=CONST[X[1]].tolist());continue
    if c==40:node('ReduceMean',[get(X[0]),ini(np.atleast_1d(CONST[X[1]]).astype(np.int64))],y,keepdims=opt(q,0));continue
    if c==76:uid[0]+=1;m=node('Sqrt',[get(X[0])],f's{uid[0]}');node('Reciprocal',[m],y);continue
    if c==126:
        ax,ay=opt(q,0),opt(q,1);z=[]
        for i,f in zip(X,(ax,ay)):
            if not f:z.append(get(i));continue
            r=len(SH[i]);pm=[*range(r-2),r-1,r-2]
            if i in CONST:z.append(ini(CONST[i].transpose(pm)))
            else:uid[0]+=1;z.append(node('Transpose',[get(i)],f'x{uid[0]}',perm=pm))
        node('MatMul',z,y);continue
    if c==9:
        W=CONST.get(X[1]);assert W is not None,(k,X);uid[0]+=1;x=get(X[0])
        if len(SH[X[0]])!=len(SH[Y]) or SH[X[0]][-1]!=W.shape[1]:x=node('Reshape',[x,ini(np.array([-1,W.shape[1]],np.int64))],f'r{uid[0]}')
        has=len(X)>2 and X[2]>=0;node('MatMul',[x,ini(W.T)],y if not has else f'm{uid[0]}')
        if has:node('Add',[f'm{uid[0]}',ini(CONST[X[2]].reshape(-1))],y)
        act(y,opt(q,0),y)
        if len(SH[X[0]])!=len(SH[Y]):m=f'q{uid[0]}';N[-1].output[0]=m;node('Reshape',[m,ini(np.array(SH[Y],np.int64))],y)
        continue
    if c==25:node('Softmax',[get(X[0])],y,axis=-1);continue
    if c==150:node('Gelu',[get(X[0])],y,approximate='tanh' if opt(q,0) else 'none');continue
    if c==2:node('Concat',[get(i) for i in X],y,axis=opt(q,0,'i'));continue
    if c in(101,158,47):node({101:'Abs',158:'Sign',47:'Exp'}[c],[get(X[0])],y);continue
    if c==63:node('LessOrEqual',[get(i) for i in X],y);continue
    if c in(64,123):node('Where',[get(i) for i in X],y);continue
    raise SystemExit(f'不认识的算子 {c}')
g=H.make_graph(N,'glr',[H.make_tensor_value_info('image',TP.FLOAT,[1,3,448,448])],[H.make_tensor_value_info(nm(i),TP.FLOAT,SH[i]) for i in out],list(INIT.values()));m=H.make_model(g,opset_imports=[H.make_opsetid('',20)]);m.ir_version=9;onnx.checker.check_model(m);onnx.save(m,sys.argv[1]);print(on,'层 →',len(N),[SH[i] for i in out],round(Path(sys.argv[1]).stat().st_size/1e6,1),'MB')
