"""三维脸吐舌头：长短、嘴开大小、偏向都不同，夹着张嘴、说话、大笑。 python3 -B tongue.py 0|1|2"""
import sys;sys.path.insert(0,'工程');sys.path.insert(0,'工程/舌头识别')
import scene;LR=scene.LR;pid=int(sys.argv[1]);Z=((0,0),(0,0,0),None,'-')
S={'吐舌·嘴小':{'吐舌':1.,'大张口':.22},'吐舌·嘴大':{'吐舌':1.,'大张口':.7},'吐舌·笑':{'吐舌':1.,'大张口':.45,**LR('嘴角扬',.7)},'吐舌·偏左':{'吐舌':1.,'大张口':.4,'舌偏':.7},'吐舌·偏右':{'吐舌':1.,'大张口':.4,'舌偏':-.7},'张嘴':{'大张口':.95},'张嘴笑':{'大张口':.6,**LR('嘴角扬',1.)},'噘嘴':{'噘嘴':1.},'撇嘴':LR('嘴角撇',1.)}
scene.MIX.clear();scene.MIX.update({k:(v,*Z) for k,v in S.items()});scene.LEVELS[:]=[.45,.7,1.];scene.TARGET[:]=list(S);scene.WANT.update({k:'tongue' if '吐' in k else 'none' for k in S});scene.SWEEP[:]=[]
scene.PEOPLE[:]=[dict(id=0,seed=211,amp=1.,rest={}),dict(id=1,seed=222,amp=1.,rest={}),dict(id=2,seed=233,amp=1.,rest={})]
import render;render.main(pid,out=f'g{pid}')
