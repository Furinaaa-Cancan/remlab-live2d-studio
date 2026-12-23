"""真人素材里没有鼓气，这里直接在 GNM 的 383 维表情系数上编一段动作，再走与真人视频完全相同的转换。
只用来演示和核对「GNM 鼓气 -> Live2D 鼓气」，不代表视频识别已经在真人鼓气上验证过。"""
import shared,json
import numpy as np
from scipy.ndimage import gaussian_filter1d as G
import predict,puff,flesh
N=210
def main():
    out=shared.RUN/'鼓气_合成';out.mkdir(exist_ok=True)
    real=np.load(shared.RUN/'表情变化/expression.npz')['pca'].astype(float);at=lambda a,b:real[54+a:54+b].mean(0)
    base,pout,smile,ooh=at(97,102),at(168,175),at(187,191),at(80,82)
    # 每一侧的鼓气系数由 flesh.py 在 GNM 表情空间里求出，这里放大到真人憋一口气的程度（外鼓约 9 毫米）
    one=[c*9/(c@puff.patch())[j] for j,c in enumerate(np.load(flesh.FILE)['puff_coef'])];c=(one[0]+one[1])*9/((one[0]+one[1])@puff.patch()).mean()
    key=lambda *kv:G(np.interp(np.arange(N),*zip(*kv)),1.2)
    both=key((0,0),(18,0),(26,1),(70,1.04),(75,0),(158,0),(165,1),(184,1.05),(188,0),(209,0))*(1+.03*np.sin(np.arange(N)*1.1))
    L=key((0,0),(98,0),(105,1),(122,1),(128,0),(209,0));R=key((0,0),(126,0),(133,1),(150,1),(157,0),(209,0))
    P=np.clip(key((0,0),(14,0),(22,.8),(70,.8),(74,0),(95,0),(103,.7),(184,.7),(187,0),(209,0)),0,1)
    O=key((0,0),(72,0),(76,.55),(82,.1),(88,0),(185,0),(189,.7),(196,.1),(202,0),(209,0));S=key((0,.25),(12,.2),(18,0),(84,0),(92,.35),(98,0),(198,0),(207,1),(209,1))
    E=base+np.outer(P*(1-np.clip(both+L+R,0,1)*.6),pout-base)+np.outer(O,ooh-base)+np.outer(S,smile-base)+np.outer(both,c)+np.outer(L,one[0])+np.outer(R,one[1])
    np.savez_compressed(out/'expression.npz',pca=E.astype(np.float32))
    predict.W=shared.ORIGINAL/'weights';M=predict.Interpreter(model_path=predict.check('mapper'),num_threads=1);M.allocate_tensors()
    names=json.loads((predict.W/'mapper.json').read_text())['output_expression_names'];xr=[]
    for e in E:
        M.set_tensor(M.get_input_details()[0]['index'],e[None].astype(np.float32));M.invoke();xr.append(dict(zip(names,map(float,M.get_tensor(M.get_output_details()[0]['index'])[0]))))
    (out/'openxr.json').write_text(json.dumps(xr))
    yaw=key((0,0),(24,0),(36,13),(66,14),(80,0),(98,0),(108,-6),(122,-6),(134,6),(150,6),(160,0),(209,0));pit=key((0,0),(20,3),(30,-5),(66,-6),(80,2),(158,0),(168,-5),(184,-5),(192,4),(209,0));rol=key((0,0),(26,0),(38,-4),(66,-4),(80,0),(104,5),(122,5),(132,-5),(150,-5),(160,0),(209,3))
    (out/'mp.json').write_text(json.dumps([dict(i=i,rect=[0,0,1,1],ready=True,face={},angle=[float(yaw[i]),float(pit[i]),float(rol[i])],corner=[0,0,0]) for i in range(N)]))
    pose=json.loads((shared.RUN/'表情变化/poses.json').read_text())
    a={k:0. for k in pose[0]['a']};b={**{k:0. for k in pose[0]['b']},'xr':1.};blink=np.zeros(N)
    for t in (14,79,95,130,190):blink=np.maximum(blink,np.clip(1.25-abs(np.arange(N)-t)/2.6,0,1))
    rows=[]
    for i in range(N):
        f={**b,'blinkLeft':float(blink[i]),'blinkRight':float(blink[i]),'blink':float(blink[i]),'smile':float(S[i]*.6),'cheek':float(.2*S[i])}
        rows.append(dict(a={**a,'blinkLeft':f['blinkLeft'],'blinkRight':f['blinkRight'],'blink':f['blink']},b=f))
    (out/'poses.json').write_text(json.dumps(rows))
    g,x=puff.measure(out);print('外鼓毫米',g[[5,50,112,142,175]].round(1).tolist(),'AU',x[[5,50,112,142,175]].round(2).tolist())
if __name__=='__main__':main()
