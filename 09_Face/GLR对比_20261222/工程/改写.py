"""等价改写：只换张量的排列方式，数值不变。
一、注意力里 [头数,N,D] 三维成批相乘 → [1,头数,N,D] 四维；二、28×28 → 10×10 的重新取样 → 两次 1×1 卷积。"""
from 显卡版 import *
def add_const(m,a,name):
    B=sc.BufferT();B.data=np.frombuffer(np.ascontiguousarray(a).tobytes(),np.uint8);m.buffers.append(B);t=sc.TensorT();t.shape=np.array(a.shape,np.int32);t.type=sc.TensorType.FLOAT32 if a.dtype==np.float32 else sc.TensorType.INT32;t.buffer=len(m.buffers)-1;t.name=name.encode();m.subgraphs[0].tensors.append(t);return len(m.subgraphs[0].tensors)-1
def add_t(m,shape,name):t=sc.TensorT();t.shape=np.array(shape,np.int32);t.type=sc.TensorType.FLOAT32;t.buffer=0;t.name=name.encode();m.subgraphs[0].tensors.append(t);return len(m.subgraphs[0].tensors)-1
def opcode(m,name):
    for i,c in enumerate(m.operatorCodes):
        if OP[max(c.builtinCode,c.deprecatedBuiltinCode)]==name:return i
def mk(m,name,ins,outs,opt=None,otype=0):o=sc.OperatorT();o.opcodeIndex=opcode(m,name);o.inputs=np.array(ins,np.int32);o.outputs=np.array(outs,np.int32);o.builtinOptions=opt;o.builtinOptionsType=otype;return o
def conv1(m,x,w,y,tag):
    """最后一维从 n 变 k：1×1 卷积，w 为 [n,k]"""
    c=sc.Conv2DOptionsT();c.padding=1;c.strideW=c.strideH=c.dilationWFactor=c.dilationHFactor=1;c.fusedActivationFunction=0
    return mk(m,'CONV_2D',[x,add_const(m,w.T[:,None,None,:].astype(np.float32),tag+'w'),add_const(m,np.zeros(w.shape[1],np.float32),tag+'b')],[y],c,sc.BuiltinOptions.Conv2DOptions)
def rewrite(m):
    g=m.subgraphs[0];sh=lambda i:[int(v) for v in g.tensors[i].shape];ops=list(g.operators);new=[];alias={};tr=lambda x,p,y:mk(m,'TRANSPOSE',[x,add_const(m,np.array(p,np.int32),f'p{y}')],[y],sc.TransposeOptionsT(),sc.BuiltinOptions.TransposeOptions);k=0
    # 二：重新取样
    r=next(i for i,o in enumerate(ops) if code(m,o)=='RESHAPE' and sh(o.outputs[0])==[28,7168]);X=ops[r].inputs[0];W=const(m,ops[r+1].inputs[1]);Y=ops[r+6].outputs[0];assert [code(m,o) for o in ops[r:r+7]]==['RESHAPE','BATCH_MATMUL','TRANSPOSE','RESHAPE','BATCH_MATMUL','RESHAPE','TRANSPOSE'] and sh(Y)==[1,10,10,256]
    # X[1,i,j,c] → [1,j,c,i] → 行取样 [1,j,c,a] → [1,a,c,j] → 列取样 [1,a,c,b] → [1,a,b,c]
    a=add_t(m,[1,28,256,28],'r0');b=add_t(m,[1,28,256,10],'r1');c=add_t(m,[1,10,256,28],'r2');d=add_t(m,[1,10,256,10],'r3')
    ops[r:r+7]=[tr(X,[0,2,3,1],a),conv1(m,a,W,b,'ra'),tr(b,[0,3,2,1],c),conv1(m,c,W,d,'rb'),tr(d,[0,1,3,2],Y)]
    # 一：三维成批 → 四维
    lift=set()
    for o in ops:
        for i in [*o.inputs,*o.outputs]:
            if i>=0 and len(sh(i))==3 and sh(i)[0] in(4,8) and i not in lift:lift.add(i)
    for i in lift:g.tensors[i].shape=np.array([1,*sh(i)],np.int32)
    for o in ops:
        o.inputs=np.array([alias.get(int(i),int(i)) for i in o.inputs],np.int32);n=code(m,o)
        if n=='RESHAPE' and (int(o.outputs[0]) in lift or int(o.inputs[0]) in lift) and sh(o.inputs[0])==sh(o.outputs[0]):alias[int(o.outputs[0])]=int(o.inputs[0]);continue
        if n=='TRANSPOSE' and int(o.outputs[0]) in lift:p=const(m,o.inputs[1]);o.inputs[1]=add_const(m,np.array([0,*[v+1 for v in p]],np.int32),f'q{o.outputs[0]}')
        new.append(o)
    g.operators=new;return m
def graph(drop_tail=True):
    m=load();g=m.subgraphs[0];n=len(g.operators);xy,var=g.operators[564].outputs[0],g.operators[563].outputs[0]
    g.operators=g.operators[1:565];x=load().subgraphs[0].operators[0].outputs[0];g.inputs=np.array([x],np.int32);g.tensors[x].name=b'image';g.outputs=np.array([xy,var],np.int32);g.tensors[xy].name=b'xy';g.tensors[var].name=b'var'
    s=m.signatureDefs[0];s.inputs[0].tensorIndex=int(x);s.outputs=[]
    for i in(xy,var):t=sc.TensorMapT();t.name=g.tensors[i].name;t.tensorIndex=int(i);s.outputs.append(t)
    rewrite(m);meta(m);return m
def tail(xy,var):
    """原来结尾那 12 步"""
    m=load();o=m.subgraphs[0].operators;c=lambda k,i:float(const(m,o[k].inputs[i]));a=np.abs(xy);lo,one,edge,b,s1,s2,v=c(566,1),c(568,0),c(570,1),c(572,1),c(573,1),c(574,1),c(576,1);return a,dict(lo=lo,one=one,edge=edge,b=b,s1=s1,s2=s2,v=v)
if __name__=='__main__':
    from ai_edge_litert.interpreter import Interpreter
    m=load();o=m.subgraphs[0].operators
    for k in range(564,577):print(k,code(m,o[k]),list(o[k].inputs),list(o[k].outputs),[float(const(m,i)) for i in o[k].inputs if const(m,i) is not None and const(m,i).size==1])
    raw=save(graph());(H.parent/'权重/glr_web.tflite').write_bytes(raw);x,png,ref=sample_crop();I=Interpreter(model_content=raw,num_threads=2);I.allocate_tensors();I.set_tensor(I.get_input_details()[0]['index'],x.astype(np.float32));I.invoke();D={d['name']:I.get_tensor(d['index']) for d in I.get_output_details()};print({k:v.shape for k,v in D.items()},len(raw))
    O=Interpreter(model_content=save(cut()));O.allocate_tensors();O.set_tensor(O.get_input_details()[0]['index'],x);O.invoke();E=[O.get_tensor(d['index']) for d in O.get_output_details()];big=lambda L:next(v for v in L if v.shape[-1]==2);print('改写前后，原始输出最大差',float(abs(big(D.values())-big(E)).max()))
    np.save('_tmp/glr_raw.npy',big(E)[0])
    run,bye=session();r=run(raw,png,60)
    if 'err' in r:print('显卡不行',[l[:300] for l in r['log'] if 'ERROR' in l or 'error' in l][:4],r['err'][:1500])
    else:
        q=np.array(next(v for v in r['out'] if len(v)==1458)).reshape(-1,2);print('显卡 中位 %.1f 毫秒 95%% %.1f 第一帧 %.0f'%(r['med'],r['p95'],r['load']),'和原模型最大差',float(abs(q-big(E)[0]).max()))
    bye()
