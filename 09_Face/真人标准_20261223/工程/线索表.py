"""把关.py 要用的表：每张照片留一人考出来的读数（有显卡 O、没显卡 M）和真实三维脸的毫米数。python3 -B 线索表.py → sota/both.npz（约 1.5 分钟）"""
import json,numpy as np,学 as L,合学 as H
d=L.data(np.array(json.load(open(L.Q+'ix.json'))));f=L.Fit(d);O=f.lopo(*H.FULL,more=True);M=f.lopo(*H.MID,more=True);np.savez(L.Q+'both.npz',O=O,M=M,Y=d['Y'],x=d['x'],q=d['q'],k=d['k'],same=d['same']);print(O.shape)
