"""给两段已有样片补上嘴角读数（用已存的关键点，不重跑视频）。"""
import shared,json,numpy as np
from from_video import corner
for name in ('表情变化','连续说话'):
    d=np.load(shared.RUN/f'核对/landmarks_{name}.npz');f=shared.RUN/name/'mp.json';rows=json.loads(f.read_text())
    for r,p,m in zip(rows,d['pts'],d['mat']):
        r['corner']=None if r['rect'] is None or np.isnan(p[0,0]) else corner(p[[61,291,168,33,263]].astype(float),m)
    f.write_text(json.dumps(rows,allow_nan=False));print(name,sum(r['corner'] is None for r in rows))
