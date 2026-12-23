"""鼓气。GNM 是三维头模，腮帮子往外、往前鼓能直接量出来；普通面捕只有一个常年为 0 的 cheekPuff。"""
import shared,json
import numpy as np
from geometry import W

def patch():
    with np.load(W/'gnm_head.npz') as m:
        T=m['template_vertex_positions'].astype(float)*1000
        names=[str(n) for n in m['vertex_group_names']];ext=m['vertex_groups'][names.index('skin_exterior')]>.5
        out=[]
        for s in (1,-1):                    # 先画面左（人的左脸），后画面右
            d=((s*T[:,0]-46)/16)**2+((T[:,1]-226)/17)**2
            ix=np.flatnonzero(ext&(d<4)&(s*T[:,0]>0)&(T[:,2]>70));w=np.exp(-d[ix]);w/=w.sum()
            B=m['expression_basis'][:,ix].astype(float)*1000
            out.append(np.einsum('ejk,j,k->e',B,w,[s*1.,0,.8]))
    return np.stack(out,1)                  # 383 x 2，毫米

def measure(src):
    """每帧两侧腮帮子的外鼓量（毫米）和 GNM 自带的鼓腮读数。"""
    E=np.load(src/'expression.npz')['pca'].astype(float)
    X=json.loads((src/'openxr.json').read_text())
    return E@patch(),np.array([[x['cheek_puff_l'],x['cheek_puff_r']] for x in X])
if __name__=='__main__':
    c=np.load(shared.RUN/'核对/鼓气系数.npy').astype(float);print('合成鼓气的外鼓量',(c@patch()).round(2))
    import json as j
    for n in ('表情变化','连续说话','大声说话'):
        g,a=measure(shared.RUN/n);f=54 if n=='表情变化' else 0;g=g[f:f+210]
        L=[x['lip'] for x in j.loads((shared.RUN/n/'controls.json').read_text())['frames']];h=np.array([l['h'] for l in L]);s=np.array([l['sag'] for l in L]);p=np.array([l['p'] for l in L])
        shut=h<1;print(n,'全部',np.percentile(g,[1,50,99]).round(2),'闭嘴不笑',np.percentile(g[shut&(s<3)],[1,50,99]).round(2) if (shut&(s<3)).any() else '-','闭嘴笑',g[shut&(s>=3)].max().round(2) if (shut&(s>=3)).any() else '-','嘟嘴时',g[p>.4].max().round(2) if (p>.4).any() else '-','左右差最大',abs(g[:,0]-g[:,1]).max().round(2))
