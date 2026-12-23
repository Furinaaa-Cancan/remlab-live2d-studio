import sys,time;from pathlib import Path
V=Path(__file__).resolve().parents[2];sys.path.insert(0,str(V/'工程'));import shared,numpy as np
from ai_edge_litert.interpreter import Interpreter
k,n=sys.argv[1],int(sys.argv[2]);p={'大':V/'真人标准_20261223/权重/glr_large.tflite','小':V/'GLR对比_20261222/权重/model.tflite','GMR':shared.ORIGINAL/'weights/gmr.tflite'}[k]
t=time.time();I=Interpreter(model_path=str(p),num_threads=n);s=I.get_signature_list();key='serving_default' if 'serving_default' in s else list(s)[0];r=I.get_signature_runner(key);d=r.get_input_details();x={a:np.zeros(b['shape'],b['dtype']) for a,b in d.items()};r(**x);print(k,n,'线程 载入',round(time.time()-t,1),end=' ');T=[]
for _ in range(3):t=time.time();r(**x);T.append(time.time()-t)
print('一帧',round(min(T),2),'秒',{a:b['shape'].tolist() for a,b in d.items()},flush=True)
