"""给 GNM 三维头摆表情。只在三维头上定目标：哪块肉动几毫米；系数由最小二乘求出。
这里没有任何桑多涅的参数，她怎么动全由后面的读数和映射决定。"""
import shared,json
import numpy as np
from geometry import W,load_basis
import puff,flesh

m=np.load(W/'gnm_head.npz')
T=m['template_vertex_positions'].astype(float)*1000;B=m['expression_basis'].astype(float)*1000
G={str(n):np.flatnonzero(m['vertex_groups'][i]>.5) for i,n in enumerate(m['vertex_group_names'])}
_,LB,*_=load_basis()                       # 383 x 70 x 3，镜像坐标：x 向画面右，y 向下
SPAN=np.r_[np.full(383,1.)]
tip=G['tongue'][T[G['tongue'],2]>112];mid=G['tongue'][(T[G['tongue'],2]>92)&(T[G['tongue'],2]<=112)];back=G['tongue'][T[G['tongue'],2]<75]
FLIPX=np.array([-1.,-1.,1.])
TB=np.stack([(B[:,ix]*FLIPX).mean(1) for ix in (tip,mid,back)],1)      # 舌尖、舌中、舌根

def solve(marks=(),tongue=None,hold=1.,ridge=.35):
    """marks: {点号:(dx,dy,dz)}；其余关键点尽量不动。舌头单独给目标。"""
    want=np.zeros((70,3));w=np.full((70,3),.35*hold)
    for k,v in dict(marks).items():want[k]=v;w[k]=[1.,1.,.5]
    A=[(LB*w[None]).reshape(383,-1)];y=[(want*w).ravel()]
    t=np.zeros((3,3)) if tongue is None else np.array(tongue,float);A.append(TB.reshape(383,-1)*(.8 if tongue is None else 1.4));y.append(t.ravel()*(.8 if tongue is None else 1.4))
    A=np.concatenate(A,1).T;y=np.concatenate(y)
    return np.linalg.solve(A.T@A+ridge*np.eye(383),A.T@y)

def both(f):return {**f('L'),**f('R')}
BROW=dict(L=[26,25,24,23,22],R=[17,18,19,20,21])      # 外 -> 内
EYE=dict(L=dict(up=[44,43],low=[46,47]),R=dict(up=[37,38],low=[41,40]))   # 外、内
S=dict(L=-1,R=1)                                       # 画面左、右
def brow(side,inner,outer,pinch=0):
    k=BROW[side];u=np.linspace(0,1,5);return {i:(-S[side]*pinch*t,outer*(1-t)+inner*t,0) for i,t in zip(k,u)}
def lid(side,up_out,up_in,low=0):
    e=EYE[side];return {e['up'][0]:(0,up_out,0),e['up'][1]:(0,up_in,0),e['low'][0]:(0,low,0),e['low'][1]:(0,low,0)}

def library():
    """基础动作，每个都是一组 GNM 系数。之后按任意比例相加。"""
    d={}
    for s in 'LR':
        d['眉压'+s]=solve(brow(s,7,1.5,2.6));d['眉挑'+s]=solve(brow(s,-6.5,-8));d['眉内扬'+s]=solve(brow(s,-7,3,1.5))
        d['瞪眼'+s]=solve(lid(s,-3.4,-3.6,1.2),ridge=.1);d['下睑'+s]=solve(lid(s,0,0,-3.),ridge=.1)
        c=54 if s=='L' else 48;q=[55,59][s=='R'];r=[53,49][s=='R'];x=S[s]
        d['嘴角扬'+s]=solve({c:(5*x,-6,-2),q:(2.5*x,-2.5,0),r:(2.5*x,-3,0)});d['嘴角撇'+s]=solve({c:(1.*x,6.5,0),q:(.5*x,3,0),r:(.5*x,2.5,0)})
        d['腮鼓'+s]=np.load(flesh.FILE)['puff_coef']['LR'.index(s)]*1.;d['腮鼓'+s]*=9/(d['腮鼓'+s]@puff.patch())['LR'.index(s)]
    lips=range(48,68);low=[57,56,58,66,65,67];jaw=[8,7,9]
    real=np.load(shared.RUN/'表情变化/expression.npz')['pca'].astype(float);at=lambda a,b:real[54+a:54+b].mean(0);base=at(97,102)
    # 闭眼用真人眨眼那几帧：383 个系数里前 100 个只管画面左眼，接着 100 个只管右眼
    shut=real[213:218].mean(0)-base
    for s,a in (('L',0),('R',100)):d['闭眼'+s]=np.zeros(383);d['闭眼'+s][a:a+100]=shut[a:a+100]
    sym=lambda e:e                                     # 真实帧里的嘴形直接拿来用
    d['大张口']=sym(at(113,117)-base);d['收圆']=sym(at(80,82)-base);d['噘嘴']=sym(at(168,175)-base)
    d['扯嘴']=solve({54:(-6,2.5,-2),48:(6,2.5,-2),55:(-3.5,5,0),59:(3.5,5,0),57:(0,5,0),53:(-3,-2,0),49:(3,-2,0),51:(0,-2.5,0)})
    d['歪嘴']=solve({**{k:(6,0,0) for k in lips}})
    d['皱鼻']=solve({31:(1,-2.5,1),32:(.5,-2.5,1),33:(0,-2,1),34:(-.5,-2.5,1),35:(-1,-2.5,1),50:(0,-2.5,0),52:(0,-2.5,0),51:(0,-2,0)})
    d['吐舌']=solve({},tongue=[(0,16,34),(0,7,24),(0,0,6)],hold=.6,ridge=.02)
    d['舌偏']=solve({},tongue=[(12,0,0),(5,0,0),(0,0,0)],hold=.5,ridge=.02)
    return base,d

SEAL=np.stack([solve({a:(0,.5,0),b:(0,-.5,0),**({51:(0,.2,0),57:(0,-.2,0)} if a==62 else {})},hold=1.4,ridge=.2) for a,b in ((61,67),(62,66),(63,65))])
def seal(coef,rest,amount):
    """该闭上的嘴闭严：内唇间距大于自然闭合时，补一点上下唇靠拢。amount 是每帧该闭多严。"""
    pair=((61,67),(62,66),(63,65));want=np.array([2.9,3.7,2.9]);M=np.stack([[(np.einsum('e,ek->k',s,LB[:,b])-np.einsum('e,ek->k',s,LB[:,a]))[1] for a,b in pair] for s in SEAL],1)
    for _ in range(2):
        D=np.einsum('te,ejk->tjk',coef,LB)[...,1]+rest[:,1];over=np.stack([np.maximum(0,D[:,b]-D[:,a]-w) for (a,b),w in zip(pair,want)],1)
        coef=coef-(amount[:,None]*over)@np.linalg.inv(M).T@SEAL
    return coef

GUM=solve({62:(0,1,0),61:(0,1,0),63:(0,1,0),51:(0,.8,0),50:(0,.7,0),52:(0,.7,0)},hold=1.4,ridge=.2);GUM=GUM/np.einsum('e,ek->k',GUM,LB[:,62])[1]
def cover(coef,limit=5.2):
    """笑开时上唇最多抬 limit 毫米，不让牙龈露出一大截。"""
    up=-np.einsum('te,ek->tk',coef,LB[:,62])[:,1];return coef+.75*np.maximum(0,up-limit)[:,None]*GUM

def clip(name,coef,eyes,angle,blink=None):
    """把一段系数存成和真人视频转换结果相同的文件。"""
    out=shared.RUN/name;out.mkdir(exist_ok=True);n=len(coef)
    np.savez_compressed(out/'expression.npz',pca=coef.astype(np.float32));np.savez_compressed(out/'eyes.npz',gaze=eyes)
    import predict
    predict.W=shared.ORIGINAL/'weights';M=predict.Interpreter(model_path=predict.check('mapper'),num_threads=1);M.allocate_tensors()
    names=json.loads((predict.W/'mapper.json').read_text())['output_expression_names'];i,o=M.get_input_details()[0]['index'],M.get_output_details()[0]['index'];xr=[]
    for e in coef:M.set_tensor(i,e[None].astype(np.float32));M.invoke();xr.append(dict(zip(names,map(float,M.get_tensor(o)[0]))))
    (out/'openxr.json').write_text(json.dumps(xr))
    D=np.einsum('te,ejk->tjk',coef,LB);corner=D[:,54,1]-D[:,48,1];corner-=np.median(corner)
    (out/'mp.json').write_text(json.dumps([dict(i=k,exact=True,rect=[0,0,1,1],ready=True,face={},angle=[float(v) for v in angle[k]],corner=[float(corner[k]),0,0]) for k in range(n)]))
    pose=json.loads((shared.RUN/'表情变化/poses.json').read_text())[0]
    (out/'poses.json').write_text(json.dumps([dict(a={k:0. for k in pose['a']},b={**{k:0. for k in pose['b']},'xr':1.}) for _ in range(n)]))
    return out
if __name__=='__main__':
    base,d=library()
    for k,v in d.items():
        D=np.einsum('e,ejk->jk',v,LB);t=np.einsum('e,ejk->jk',v,TB)[0]
        print(k,'系数最大',round(float(abs(v).max()),1),'关键点最大位移',np.abs(D).max(0).round(1),'舌尖',t.round(1))
