"""用没拿来做表的强度（0.07、0.17…0.97）检验：过一遍 calibrate() 之后，看见的幅度和写的强度成不成正比。"""
import sys
from 扫描 import *
import 分析
from 可控性 import calibrate,calibrate_mix
XS=np.round(np.arange(.07,1.,.1),2)
KEY={'舌偏+吐舌':'舌偏','舌偏-吐舌':'舌偏-'}
def mix(n,x):
    if n in KEY:return {'吐舌':1.,'舌偏':(1 if '+' in n else -1)*calibrate(KEY[n],x)}
    return calibrate_mix({k:v*x for k,v in JOB[n](1.).items()})
def main(k,m):
    o=TMP/f'验证{k}.json';R=json.loads(o.read_text()) if o.exists() else {}
    for i,n in enumerate(分析.names()):
        if i%m!=k or n in R:continue
        d=分析.load(n);v,c=分析.main_of(n,d);full=v[d['level']<=1].max();s=分析.MAIN[分析.base(n)][1];before=[float(np.interp(x,d['level'],v)/full) for x in XS]
        after=[float(s*(通道.channels(go([calm(A),beat(mix(n,x),N),calm(Z)],blink=False,name=f'验{k}'))[c][90]-d[c][0,90])/full) for x in XS]
        R[n]=dict(前=before,后=after);e=lambda y:(round(float(abs(np.array(y)-XS).max()),3),round(float(abs(np.array(y)-XS).mean()),3));print(n,'前 最大/平均',e(before),'后',e(after),flush=True);o.write_text(json.dumps(R,ensure_ascii=False))
if __name__=='__main__':main(int(sys.argv[1]),int(sys.argv[2]))
