"""把网页要用的小数据导出到 03_Assets/Face：三维头的动作表和网格、脸上的肉、漫画符号的小图。
python3 -B 工程/site_data.py    先跑过 live_model.py 和 flesh.py，14 张手绘分件放在 平涂/NB3分件 或 FACE_ART

02_Source/live_face.py 用这些数据和本文件夹的算法拼成在线播放器的「新表情」。谷歌的原始权重不在里面。"""
from shared import BASE,RUN
from pathlib import Path
import base64,gzip,json,os,struct
import numpy as np
import flesh
from PIL import Image

OUT=BASE.parent/'03_Assets/Face'
ART=Path(os.environ.get('FACE_ART') or BASE/'平涂/NB3分件')
# 礼物盒只有剧情短片用
SKIP={'礼物盒'}

def dump(name,data):
    text=json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False)
    (OUT/name).write_text(text+'\n',encoding='utf-8',newline='\n');print(name,round(len(text)/1e3),'KB')

def head3d(model,mesh,step=.02):
    """左上角三维脸小窗的网格。每个主方向按它用到的最大幅度量化到 step 毫米，
    存相邻顶点的差、高低字节分开，压缩后约 0.6 MB。读的一端在 02_Source/live_head3d.js。"""
    i2=lambda s:np.frombuffer(base64.b64decode(s),'<i2').reshape(-1,3).astype(float)
    a,d=np.array(model['head']['a']),np.array(model['head']['d'])
    parts,scale=[],[]
    def put(values,s):
        q=np.diff(np.round(values/s).astype(int),axis=0,prepend=0).T.reshape(-1)
        if np.abs(q).max()>32767:raise SystemExit('三维头的量化步长太小')
        u=q.astype('<i2').view('u1').reshape(-1,2);parts.append(u[:,0].tobytes()+u[:,1].tobytes());scale.append(float(f'{s:.6g}'))
    put(i2(mesh['rest'][1])*mesh['rest'][0],step)
    for k,(s,b) in enumerate(mesh['basis']):put(i2(b)*s,step/max(1e-6,abs(a[k])+np.abs(d[:,k]).max()))
    tri=np.frombuffer(base64.b64decode(mesh['tri']),'<u4').astype(int)
    u=np.diff(tri,prepend=0).astype('<i2').view('u1').reshape(-1,2);parts+=[u[:,0].tobytes(),u[:,1].tobytes(),base64.b64decode(mesh['col'])]
    data=b''.join(parts)
    head=dict(n=mesh['n'],triangles=len(tri)//3,scale=scale,a=model['head']['a'],d=model['head']['d'],
              **{k:mesh[k] for k in('oral','local','eyes','center')})
    text=json.dumps(head,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
    out=gzip.compress(struct.pack('<I',len(data))+data+text,9,mtime=0)
    (OUT/'head3d.bin.gz').write_bytes(out);print('head3d.bin.gz',round(len(out)/1e3),'KB')

def main():
    (OUT/'marks').mkdir(parents=True,exist_ok=True)
    live=json.loads((RUN/'live_model.json').read_text(encoding='utf-8'));model=live['model']
    head3d(model,live['mesh'])
    dump('head.json',{k:v for k,v in model.items() if k!='head'})
    dump('flesh.json',flesh.payload())
    art=[p for p in sorted(ART.glob('*.png')) if p.name[0]!='.' and p.stem not in SKIP]
    if len(art)!=13:raise SystemExit(f'{ART} 里要有 13 张符号小图，现在 {len(art)} 张')
    for p in art:Image.open(p).save(OUT/'marks'/(p.stem+'.webp'),lossless=True,method=6)
    print('marks',len(art),'张')

if __name__=='__main__':main()
