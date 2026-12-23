"""绑定参数 -> 看得见的量，单位都是原画像素（960x1200 那张；网页大图里 1 像素约 2.45 屏幕像素）。
眼皮两条线照 detail.py 里 eyePainter 的公式算，已和网页里取出来的曲线对过。"""
import json
import numpy as np
from 管线 import TMP,OUT
COL=np.array(json.loads((OUT/'脚本/眼睛列.json').read_text()))          # 2 眼 x 132 列 x (top,shut,squeeze,arc,edge,low)
BROW=42.                                                             # 眉毛贴图中心到两端有墨处的距离
def lift(a,b,v):t=np.clip((v-a)/np.where(b==a,1e-9,b-a),0,1);return t*t*(3-2*t)
mix=lambda a,b,t:a+(b-a)*t
def eye(q,s,cols=slice(52,82)):
    side=0 if s=='L' else 1;C=COL[side];x=np.arange(132)[cols];top,shut,sq,arc,edge,low=C[cols].T
    face=1 if side else -1;SV,SE=-51,41;SB=COL[side][int(np.floor(66-8*face+.5)),1]+3
    o=(x-66)*face;u=np.clip((o-SV)/(SE-SV),0,1);bow=SB+12.5-27*np.sin(np.pi*(.045+.91*u**1.06))**.90-3.6*(1-u)+2.2*u
    g=lambda k:np.asarray(q[k],float)[:,None]
    c=np.clip(g('blink'+('Left' if s=='L' else 'Right')),0,1);A,Bp,la,lb=g('lidUpA'+s),g('lidUpB'+s),g('lidLowA'+s),g('lidLowB'+s)
    upM,loM=(A+Bp)/2,(la+lb)/2;B=g('beam')*(1-.7*lift(.8,3.5,loM)*(1-lift(.05,.40,c)))
    cs=np.clip(c/.66,0,1);cu=mix(c,cs**1.4,B);t=np.clip((x-37)/58,0,1)
    U=mix(A,Bp,t)*np.where(upM>0,1-.6*B,1);L=mix(la,lb,t)
    show=1-lift(mix(.68,.58,B),mix(.88,.68,B),c)
    line=mix(top,mix(shut,bow,B),cu)+arc*U*(1-c)
    rim0=c*np.minimum(10,np.maximum(0,low-shut-3))-arc*L*(1-c)**2
    seal=lift(.52,mix(.86,.78,B),c);push=np.maximum(0,low-bow-2)*np.minimum(1,(.10+.034*np.maximum(0,upM))*(1-cs)+cs**.85)+arc*np.maximum(0,-L)*.6*(1-c)**2
    rim1=mix(rim0,push,B);rim=mix(rim1,np.maximum(rim1,low-line-1),seal);line=line-1.13*(1-c)*arc      # 原画眼睛自带的一点睁大
    return line,line+show*np.maximum(0,low-rim-line)
def channels(q):
    d={}
    for s in 'LR':
        sg=1 if s=='L' else -1;y,a=q['browY'+s],q['browSlope'+s]
        k=1. if s=='L' else -1.                                      # 画面左眉的内端在贴图右边
        blink=2.7*np.clip(q['blink'+('Left' if s=='L' else 'Right')],0,1)      # 闭眼时画法里眉毛跟着落一点
        d['眉内'+s]=y+BROW*np.sin(a)*k+blink;d['眉外'+s]=y-BROW*np.sin(a)*k+blink;d['眉拢'+s]=q['browX'+s]*sg;d['眉弓'+s]=q['arch'+s]
        up,lo=eye(q,s);d['上睑'+s]=up.mean(1);d['下睑'+s]=lo.mean(1);d['眼缝'+s]=(lo-up).mean(1)
        up,_=eye(q,s,slice(40,92));e=up[:,-8:].mean(1)-up[:,:8].mean(1);d['睑斜'+s]=e*(-k)      # 正：外眼角更低
        d['眼珠x'+s]=q['ex'+s];d['眼珠y'+s]=q['ey'+s];d['瞳缩'+s]=26*(q['is'+s]-1)
        d['腮鼓'+s]=13*q['嘴.f'+('l' if s=='L' else 'r')]
        d['颊X'+s]=q[f'cheek{s}X']*-sg;d['颊Y'+s]=q[f'cheek{s}Y'];d['弯眼'+s]=q['joy'+s];d['挤眼'+s]=q['gt'+s]
    d['嘴角']=-q['嘴.sag'];d['嘴宽']=q['嘴.w']/2;d['开口']=q['嘴.h'];d['嘴角L'],d['嘴角R']=.68*d['嘴角']+q['嘴.k']/2,.68*d['嘴角']-q['嘴.k']/2;d['嘴斜']=q['嘴.k']/2;d['嘴移']=q['嘴.x'];d['收圆']=q['嘴.r'];d['嘟嘴']=q['嘴.p'];d['咬牙']=q['嘴.c']
    d['鼻']=q['noseY'];d['下巴']=q['chinY'];d['舌长']=35*q['tg'];d['舌偏']=14*q['tx']*np.clip(q['tg'],0,1)
    for a,b in dict(红脸='red',怒筋='vein',蒸汽='steam',吓青='blue',眼泪='tear',转圈='spiral',冒汗='sweat',脸红='flush',眯弯='beam').items():d[a]=q[b]
    return d
PART={'左眉':['眉内L','眉外L','眉拢L'],'右眉':['眉内R','眉外R','眉拢R'],'左眼':['上睑L','下睑L'],'右眼':['上睑R','下睑R'],
      '嘴':['嘴角','嘴宽','开口','嘴斜','嘴移'],'左腮':['腮鼓L','颊XL','颊YL'],'右腮':['腮鼓R','颊XR','颊YR'],'鼻':['鼻'],'下巴':['下巴'],'舌':['舌长']}
SYMBOL=['红脸','怒筋','蒸汽','吓青','眼泪','转圈','冒汗','脸红','弯眼L','弯眼R','挤眼L','挤眼R']
def parts(d,rest,at):
    """at 帧相对平静的变化，每个部位取动得最多的那一项（像素）。"""
    return {k:float(max(abs(d[c][at]-rest[c]) for c in v)) for k,v in PART.items()}
