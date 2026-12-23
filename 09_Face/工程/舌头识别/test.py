"""python3 test.py 模型 片段,片段"""
import sys,json,base64,numpy as np,torch
T='_tmp/';sys.path.insert(0,T+'tongue')
from net import *
net=Net();net.load_state_dict(torch.load(T+f'tongue/{sys.argv[1]}.pt'));net.eval()
for n in sys.argv[2].split(','):
    R=json.load(open(T+f'tongue/{n}.json'));ok=[i for i,r in enumerate(R) if r and r['mouth']];X=np.stack([np.frombuffer(base64.b64decode(R[i]['mouth']['b']),np.uint8).reshape(116,92,3) for i in ok]).transpose(0,3,1,2)/255.
    with torch.no_grad():o=net(prep(torch.from_numpy(X).float())).numpy()
    O=np.full((len(R),3),np.nan);O[ok]=o
    try:lab=json.load(open(T+f'weak/labels_{n}.json'))
    except FileNotFoundError:lab=[dict(emotion='',intensity=i,start=i,end=i+30,apex=[i,i+30]) for i in range(0,len(R),30)]
    print(n,'  '.join(f"{l['emotion']}{l['intensity']}: "+'%.1f %.2f %+.1f'%tuple(np.nanmedian(O[(l.get('apex') or [5,40])[0]:(l.get('apex') or [5,40])[1]],0))+' 最高%.1f'%np.nanmax(O[(l.get('apex') or [5,40])[0]:(l.get('apex') or [5,40])[1],0]) for l in lab))
