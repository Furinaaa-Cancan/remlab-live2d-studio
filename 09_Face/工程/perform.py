"""两段检验用的输入，都只在 GNM 三维头上做：
情绪表演   十几种夸张表情，用 gnm_pose 的基础动作按比例加出来
随机组合   每次随机抽几个动作、随机左右、随机强弱和眼神，算法事先没见过
桑多涅这边没有任何对应的预设，全部由读数自动得到。"""
import shared,sys
import numpy as np
from scipy.ndimage import gaussian_filter1d as G
from motion import spring
import gnm_pose as GP
FPS=30;REST=GP.load_basis()[0]
def LR(k,v):return {k+'L':v,k+'R':v}
# 名字、帧数、三维头上的动作配比、眼神 (左右度, 上下度)、头 (偏航, 俯仰, 歪头)、附加动作
SCENE=[
 ('平静',14,{},(0,0),(0,0,0),None),
 ('生气',50,{**LR('眉压',1.),**LR('下睑',.6),**LR('嘴角撇',.9),**LR('腮鼓',.45),'皱鼻':.7},(0,-3),(-4,-5,3),'哼'),
 ('暴怒',56,{**LR('眉压',1.15),**LR('瞪眼',.6),'大张口':1.05,'扯嘴':1.1,**LR('嘴角撇',.7),'皱鼻':1.},(0,0),(0,3,0),'吼'),
 ('大哭',58,{**LR('眉内扬',1.1),**LR('闭眼',.66),**LR('下睑',.7),'大张口':.55,**LR('嘴角撇',1.1)},(0,4),(4,5,-5),'抽泣'),
 ('震惊',46,{**LR('眉挑',1.1),**LR('瞪眼',1.2),'大张口':.80,'收圆':.9,'噘嘴':.25,**LR('嘴角撇',.35)},(0,0),(0,8,0),'后仰'),
 ('翻白眼',60,{**LR('眉挑',.45),**LR('闭眼',.12),'歪嘴':.7,'嘴角撇L':.6},'翻',(7,8,6),None),
 ('吐舌',48,{'闭眼R':1.05,'下睑R':.8,'眉挑L':.6,**LR('嘴角扬',.7),'吐舌':.95,'大张口':.22,'舌偏':-.6},(0,0),(6,2,-9),None),
 ('鬼脸',64,{'眉挑L':1.,'眉压R':.9,**LR('瞪眼',.7),'吐舌':1.15,'大张口':.42,'扯嘴':.5},'斗',(0,0,0),'甩舌'),
 ('得意',46,{'眉挑L':.9,'眉压R':.3,**LR('闭眼',.36),'嘴角扬R':1.2,'歪嘴':.45},(-14,-6),(-9,9,5),None),
 ('嫌弃',46,{'眉压L':.5,'眉压R':.95,**LR('闭眼',.42),'皱鼻':1.,'嘴角撇L':1.1,'歪嘴':-.8},(22,-4),(-10,4,-4),None),
 ('害羞',46,{**LR('眉内扬',.8),**LR('闭眼',.25),**LR('嘴角扬',.55),'噘嘴':.4},(-17,-14),(10,-9,6),None),
 ('大笑',50,{**LR('闭眼',1.1),**LR('下睑',1.3),**LR('嘴角扬',1.1),'大张口':.8,**LR('眉挑',.45)},(0,0),(0,3,4),'笑'),
 ('用力挤眼',46,{**LR('闭眼',1.15),**LR('下睑',1.4),**LR('眉压',1.05),'皱鼻':1.1,'扯嘴':.45,**LR('嘴角撇',.4)},(0,0),(0,-6,-5),'发抖'),
 ('左右鼓',56,{'噘嘴':.8},(0,0),(0,0,0),'换腮'),
 ('晕',60,{**LR('眉内扬',.7),**LR('瞪眼',.35),'大张口':.3,'嘴角撇L':.8,'歪嘴':.5},'转',(0,0,0),'画圈'),
 ('平静',20,{},(0,0),(0,0,0),None)]
MARKS=[]

def play(base,lib,scene):
    names=list(lib);A=[];eye=[];head=[];marks=[];n0=0
    for name,n,mix,gaze,h,act in scene:
        t=np.arange(n)/FPS;w=np.zeros((n,len(names)));e=np.zeros((n,2,2));H=np.tile(np.array(h,float),(n,1))
        for k,v in mix.items():w[:,names.index(k)]=v
        put=lambda k,v:w.__setitem__((slice(None),names.index(k)),v)
        if isinstance(gaze,tuple):e[:]=gaze
        elif gaze=='翻':u=np.clip((t-.25)/1.1,0,1);e[:,:,1]=(40*np.sin(np.pi*np.clip(u*1.12,0,.62)))[:,None];e[:,:,0]=(18*np.cos(np.pi*u))[:,None]
        elif gaze=='斗':e[:,0]=(24,-5);e[:,1]=(-24,-5)
        elif gaze=='转':a=2*np.pi*2.1*t;e[:,:,0]=(24*np.cos(a))[:,None];e[:,:,1]=(24*np.sin(a))[:,None]
        s=lambda f,a:a*np.sin(2*np.pi*f*t)
        if act=='哼':H[:,0]+=np.where(t>.9,-9,0);H[:,1]+=s(1.4,1.5)
        if act=='吼':H[:,0]+=s(5.5,4.5);H[:,2]+=s(7,2.);put('大张口',1.05+s(6,.08))
        if act=='抽泣':H[:,1]+=s(3.2,3.);put('大张口',.55+s(3.2,.22));put('下睑L',.7+s(3.2,.3));put('下睑R',.7+s(3.2,.3))
        if act=='后仰':H[:,1]+=5*np.exp(-t*5);H[:,2]+=s(9,.9)
        if act=='甩舌':put('舌偏',s(2.2,1.1));H[:,2]=s(1.1,8);H[:,0]=s(1.1,5)
        if act=='笑':H[:,1]+=s(4.4,3.5);put('大张口',.8+s(4.4,.22))
        if act=='发抖':H[:,0]+=s(8.5,1.6);H[:,2]+=s(7.3,1.)
        if act=='换腮':u=s(1.35,1.);put('腮鼓L',np.clip(u*3,0,1));put('腮鼓R',np.clip(-u*3,0,1));H[:,0]=-6*np.tanh(2*u);e[:,:,0]=(-16*np.tanh(2*u))[:,None]
        if act=='画圈':H[:,0]=9*np.cos(2*np.pi*1.05*t);H[:,1]=6*np.sin(2*np.pi*1.05*t);H[:,2]=6*np.sin(2*np.pi*1.05*t+1)
        A.append(w);eye.append(e);head.append(H)
        if name!='平静':marks.append([name,n0+int(n*.62)])
        n0+=n
    w=np.concatenate(A);e=np.concatenate(eye);H=np.concatenate(head)
    w=np.stack([spring(v,4.6,.8) for v in w.T],1);e=np.stack([spring(v,6,.9) for v in e.reshape(len(e),-1).T],1).reshape(e.shape)
    # 舌头伸出来之前嘴要先张开，上下牙之间得容得下舌头
    j,t_=names.index('大张口'),names.index('吐舌');w[:,j]=np.maximum(w[:,j],.60*np.clip(w[:,t_]*1.15,0,1))
    # 自然眨眼，避开已经闭眼的时候
    for c in range(26,len(w),83):
        b=np.clip(1.2-abs(np.arange(len(w))-c)/2.4,0,1)
        for s_ in 'LR':
            j=names.index('闭眼'+s_)
            if w[max(0,c-16):c+17,j].max()<.6:w[:,j]=np.maximum(w[:,j],b)
    # 上下眼皮刚好碰上就停：下眼皮顶上来多少，上眼皮就少下来多少，不互相压过去
    gap=lambda c,s:(lambda D,e:(D[...,e['low'][0],1]+D[...,e['low'][1],1]-D[...,e['up'][0],1]-D[...,e['up'][1],1])/2)(np.einsum('...e,ejk->...jk',c,GP.LB),GP.EYE[s])
    M=np.array([lib[k] for k in names])
    for s_ in 'LR':
        j=names.index('闭眼'+s_);dg=np.array([gap(v,s_) for v in M]);R=REST[:,1];e_=GP.EYE[s_];g0=gap(base,s_)+(R[e_['low'][0]]+R[e_['low'][1]]-R[e_['up'][0]]-R[e_['up'][1]])/2
        o=w.copy();o[:,j]=0;most=np.maximum(0,(g0+o@dg+.45)/-dg[j]);w[:,j]=np.minimum(w[:,j],most)
    ajar=np.max([w[:,names.index(k)]*g for k,g in(('大张口',1),('吐舌',1),('扯嘴',.1),('收圆',1))],0)
    return GP.seal(GP.cover(base+w@np.array([lib[k] for k in names])),REST,1-np.clip((ajar-.04)/.12,0,1)),e,H,marks

def random_scene(lib,seed=7,count=30):
    r=np.random.default_rng(seed);sc=[('平静',12,{},(0,0),(0,0,0),None)]
    eyes=['眉压','眉挑','眉内扬','闭眼','瞪眼','下睑'];side=['嘴角扬','嘴角撇','腮鼓'];mouth=['大张口','收圆','噘嘴','扯嘴','歪嘴','皱鼻','吐舌']
    for i in range(count):
        mix={}
        for k in r.choice(eyes,r.integers(1,4),replace=False):
            if r.random()<.5:mix|=LR(k,round(float(r.uniform(.3,1.2)),2))
            else:mix[k+r.choice(['L','R'])]=round(float(r.uniform(.4,1.25)),2)
        for k in r.choice(side,r.integers(0,3),replace=False):mix[k+r.choice(['L','R'])]=round(float(r.uniform(.3,1.2)),2)
        for k in r.choice(mouth,r.integers(1,3),replace=False):mix[k]=round(float(r.uniform(.25,1.05)*(r.choice([-1,1]) if k=='歪嘴' else 1)),2)
        sc.append((f'{i+1}',22,mix,tuple(r.uniform(-28,28,2).round(0)),tuple(r.uniform([-13,-9,-9],[13,9,9]).round(0)),None))
    return sc
def main():
    base,lib=GP.library();import json
    for name,sc in (('情绪表演',SCENE),('随机组合',random_scene(lib))):
        c,e,H,marks=play(base,lib,sc);out=GP.clip(name,c,e,H);(out/'marks.json').write_text(json.dumps(marks,ensure_ascii=False));print(name,len(c),'帧',round(len(c)/FPS,1),'秒')
if __name__=='__main__':main()
