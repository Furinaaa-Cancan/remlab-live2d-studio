"""读写 tflite 的计算图。"""
import sys;from pathlib import Path
H=Path(__file__).resolve().parent;sys.path.insert(0,str(H.parents[1]/'工程'));import shared
from ai_edge_litert import schema_py_generated as sc
import flatbuffers,numpy as np
OP={v:k for k,v in vars(sc.BuiltinOperator).items() if isinstance(v,int)};TY={v:k for k,v in vars(sc.TensorType).items() if isinstance(v,int)}
def load(p=H.parent/'权重/model.tflite'):return sc.ModelT.InitFromObj(sc.Model.GetRootAs(open(p,'rb').read(),0))
def code(m,o):c=m.operatorCodes[o.opcodeIndex];return OP[max(c.builtinCode,c.deprecatedBuiltinCode)]
def save(m):b=flatbuffers.Builder(1<<20);b.Finish(m.Pack(b),b'TFL3');return bytes(b.Output())
def const(m,i):
    t=m.subgraphs[0].tensors[i];d=m.buffers[t.buffer].data
    return None if d is None or len(d)==0 else np.frombuffer(bytes(d),dict(FLOAT32='<f4',INT32='<i4',BOOL='?',UINT8='u1')[TY[t.type]]).reshape(t.shape if t.shape is not None else ())
if __name__=='__main__':
    m=load();g=m.subgraphs[0];n=len(g.operators);sh=lambda i:'-' if i<0 else ('常' if const(m,i) is not None else '')+str(list(g.tensors[i].shape))+(TY[g.tensors[i].type][0] if TY[g.tensors[i].type]!='FLOAT32' else '')
    for k in [*range(0,22),*range(200,250),*range(n-26,n)]:o=g.operators[k];print(k,code(m,o),*[sh(i) for i in o.inputs],'→',*[sh(i) for i in o.outputs])
    print('最高维数',{code(m,o) for o in g.operators for i in [*o.inputs,*o.outputs] if i>=0 and len(g.tensors[i].shape)>4})
