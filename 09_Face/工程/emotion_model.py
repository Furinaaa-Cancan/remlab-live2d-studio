"""给下载来的情绪模型多露一个输出：最后一层分类之前的脸部特征。只在文件里加一个输出口，权重一个字节不动。
python3 -B 工程/emotion_model.py   →  _运行/情绪模型/emotion.onnx"""
from pathlib import Path
import os
D=Path(os.environ.get('FACE_RUN') or Path(__file__).resolve().parent.parent/'_运行')/'情绪模型'
def varint(b,i):
    n=s=0
    while 1:
        c=b[i];i+=1;n|=(c&127)<<s;s+=7
        if c<128:return n,i
def put(n):
    o=bytearray()
    while n>127:o.append(n&127|128);n>>=7
    o.append(n);return bytes(o)
def fields(b):
    i=0
    while i<len(b):
        a=i;k,i=varint(b,i);f,w=k>>3,k&7
        if w==2:n,i=varint(b,i);v=b[i:i+n];i+=n
        elif w==0:v,i=varint(b,i)
        else:n=8 if w==1 else 4;v=b[i:i+n];i+=n
        yield f,v,a,i
def main():
    b=(D/'enet_b0_8_va_mtl.onnx').read_bytes();graph=[(v,a,e) for f,v,a,e in fields(b) if f==7];assert len(graph)==1;g,a,e=graph[0]
    nodes=[v for f,v,*_ in fields(g) if f==1];last=nodes[-1];kind=[v for f,v,*_ in fields(last) if f==4][0];name=[v for f,v,*_ in fields(last) if f==1][0];assert kind==b'Gemm',kind
    # ValueInfoProto{name, type{tensor_type{elem_type:float}}}
    info=b'\x0a'+put(len(name))+name+b'\x12\x04\x0a\x02\x08\x01';g2=g+b'\x62'+put(len(info))+info
    (D/'emotion.onnx').write_bytes(b[:a]+b'\x3a'+put(len(g2))+g2+b[e:]);print('分类前的特征',name.decode(),'文件',len(b),'→',(D/'emotion.onnx').stat().st_size)
if __name__=='__main__':main()
