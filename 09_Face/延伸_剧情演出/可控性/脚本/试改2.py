"""闭眼、鼓腮、小开口露牙：把门槛换成直线试一下（只改内存里的函数，工程文件没动）。"""
from 管线 import *
import 通道,expressive,motion
LR=perform.LR;X=(.1,.2,.3,.4,.5,.6,.7,.8,1.)
def at(m):d=通道.channels(go([calm(40),beat(m,60),calm(40)],blink=False,name='试二'));return {k:round(float(v[90]-v[20]),1) for k,v in d.items()}
def show(tag):
    print('\n##',tag);print('  两眼闭 眼缝',[at(LR('闭眼',t))['眼缝L'] for t in X]);print('  鼓腮',[at(LR('腮鼓',t))['腮鼓L'] for t in X]);r=[at({'大张口':t}) for t in X];print('  张嘴 咬牙',[v['咬牙'] for v in r]);print('  张嘴 开口',[v['开口'] for v in r],flush=True)
show('现在')
es,ms=expressive.step,motion.step;line=lambda a,b,v:np.clip((v-a)/(b-a),0,1)
expressive.step=lambda a,b,v:line(.02,.97,v) if (a,b)==(.10,.86) else line(.0,1.,v) if (a,b) in((.10,.66),) else es(a,b,v)
motion.step=lambda a,b,v:line(.8,13.,v) if (a,b)==(2.7,4.4) else ms(a,b,v)*(1-ms(4.2,6.5,v)) if (a,b)==(2.2,4.2) else ms(a,b,v)
show('换成直线')
# 眼睛再试：第二道 step(.45,.95)、step(.66,.86) 和半闭那一段也换成直线
prev=expressive.step
expressive.step=lambda a,b,v:np.ones_like(v) if (a,b) in((.45,.95),(.66,.92)) else np.zeros_like(v) if (a,b)==(.66,.86) else prev(a,b,v)
print('\n## 眼睛两道门槛都换成直线\n  两眼闭 眼缝',[at(LR('闭眼',t))['眼缝L'] for t in X])
