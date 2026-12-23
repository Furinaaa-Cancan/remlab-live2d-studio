"""把整脸特征和谷歌的点打包给 整条.js 用。python3 -B 给js.py → sota/js_人.bin/.json"""
import json,glob,os,numpy as np;from 打分 import S
Q=S.replace('/mf/','/sota/');ix=np.array(json.load(open(Q+'ix2.json')))
for f in sorted(glob.glob(Q+'g_[0-9]*.npz')):
    q=os.path.basename(f)[2:-4];g=np.load(f);e=np.load(S+f'emb_{q}.npz');ei={str(k):i for i,k in enumerate(e['k'])};K=[str(k) for k in g['k'] if str(k) in ei];gi={str(k):i for i,k in enumerate(g['k'])}
    E=e['e'];np.array([np.r_[E[ei[k]][0],g['p'][gi[k]][ix].ravel()] for k in K],np.float32).tofile(Q+f'js_{q}.bin');json.dump(K,open(Q+f'js_{q}.json','w'))
