"""曲线陡的地方补几档强度，反查才准。跑两三遍，直到相邻两档的差都小于满幅的 7%。"""
import sys
from 扫描 import *
import 分析
def main(k,m):
    for i,n in enumerate(分析.names()):
        if i%m!=k:continue
        for _ in range(5):
            d=分析.load(n);v,_c=分析.main_of(n,d);L=d['level'];top=abs(v).max()
            new=[round((L[j]+L[j+1])/2,4) for j in range(len(L)-1) if abs(v[j+1]-v[j])>.07*top and L[j+1]-L[j]>.012]
            if not new:break
            rows=[通道.channels(go([calm(A),beat(JOB[n](t),N),calm(Z)],blink=False,name=f'密{k}')) for t in new]
            L2=np.r_[L,new];o=np.argsort(L2);np.savez_compressed(TMP/'scan'/f'{n}.npz',level=L2[o],**{c:np.concatenate([d[c],np.stack([r[c] for r in rows])])[o] for c in rows[0]});print(n,new,flush=True)
if __name__=='__main__':main(int(sys.argv[1]),int(sys.argv[2]))
