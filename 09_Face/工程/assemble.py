"""Generate a self-contained player reusing the user's existing Sandrone model."""
from shared import HERE, RUN, BASE, render_face
import json
import numpy as np
import detail,mesh,head3d,sys
sys.path.insert(0,str(BASE/'平涂'))
from 接入 import patch
OUT=BASE/'桑多涅_v03_Live2D嘴形.html'
CLIPS=[('表情变化',54,264),('连续说话',0,210),('大声说话',0,210),('鼓气_合成',0,210),('情绪表演',0,None),('随机组合',0,None)]
def both(src,first,end):
    """新旧两版用同一份读数各算一遍，页面里可以直接对比。"""
    import adapt,adapt_v02
    new=adapt.transfer(src,first,end)
    if (src/'eyes.npz').exists():
        for f,e in zip(new['frames'],np.load(src/'eyes.npz')['gaze'][first:end]):f['eye']=np.round(e.ravel(),2).tolist()
    if (src/'marks.json').exists():
        # 三维头直接摆出来的片段，v02 没有对应的输入
        new['marks']=json.loads((src/'marks.json').read_text());return {**new,'gnm':head3d.smooth(src,first,end)}
    old=adapt_v02.transfer(src,first,end)
    frames=[{**f,'lip':{k:v for k,v in f['lip'].items() if k!='grid'}} for f in old['frames']]
    for f in frames:f.pop('pts')
    return {**new,'gnm':head3d.smooth(src,first,end),'v02':dict(frames=frames,limit=old['limit'])}
def player_html():
    render_face.SIZE=960
    player=mesh.patch(render_face.player(detail.build_detail()))
    player=player[player.index('<div id="stage">'):]
    def rep(a,b):
        nonlocal player
        assert player.count(a)==1,a;player=player.replace(a,b)
    rep("return canvas.toDataURL('image/png');","return canvas;")
    rep('crop=[faceX-350,faceY-445,700,700];','crop=[faceX-196,faceY-202,392,392];')
    # 头发、发饰沿用播放器自己的弹簧。每次绘制先按经过的时间推进，再取当前角度。
    rep('window.exportFace = sample => {\n   window.Sand.track(sample);','window.exportFace = (sample,dt=0) => {\n   window.Sand.track(sample);\n   if(dt>0){calm=false;breeze=.35;floatAir(index,null,dt)}')
    rep(' window.exportFace = (sample',""" window.noseAt = () => window.faceAt(1);
 window.faceAt = id => {
   const p=facePoints?.[id];if(!p)return null;
   const root=model.root[index],k=canvas.width/crop[2];
   return [(root[0]*p[0]+root[3]*p[1]+root[6]-crop[0])*k,(root[1]*p[0]+root[4]*p[1]+root[7]-crop[1])*k];
 };
 window.exportFace = (sample""")
    return player
def build(clips,out=OUT):
    player=player_html();mesh_,read,inside=head3d.payload([c['gnm'] for c in clips])
    clips=[{**{k:v for k,v in c.items() if k!='gnm'},'frames':[{**f,'gnm':g,'oral':o} for f,g,o in zip(c['frames'],r,m)]} for c,r,m in zip(clips,read,inside)]
    payload=json.dumps(clips,ensure_ascii=False,separators=(',',':'),allow_nan=False)
    assert '</script' not in payload.lower()
    page=(HERE/'page.html').read_text().replace('/*DATA*/',payload).replace('/*HEAD*/',json.dumps(mesh_)).replace('/*HEAD_JS*/',(HERE/'head3d.js').read_text()+(HERE/'fx.js').read_text()+(HERE/'tongue3d.js').read_text()).replace('<!--PLAYER-->',player)
    # 漫画符号、闭眼、怒吼和大哭的嘴用平涂精修版，和实时识别网页一致
    page=patch(page);a=' function draw(when,';assert page.count(a)==1;page=page.replace(a,' window.fine=window.fineKit;\n'+a)
    out.write_text(page)
    print(out.name,[(len(c['frames']),c['marks']) for c in clips],round(out.stat().st_size/1e6,1),'MB')
def main():
    clips=[]
    for name,a,b in CLIPS:
        if not (RUN/name/'expression.npz').exists():continue
        b=b or len(np.load(RUN/name/'expression.npz')['pca'])
        c=both(RUN/name,a,b);clips.append(c)
        (RUN/name/'controls.json').write_text(json.dumps({k:v for k,v in c.items() if k not in('v02','gnm')},ensure_ascii=False,allow_nan=False))
    build(clips)
if __name__=='__main__':main()
