"""把网页要用的小数据导出到 03_Assets/Face：三维头的动作表、脸上的肉、漫画符号的小图。
python3 -B 工程/site_data.py    先跑过 live_model.py 和 flesh.py，14 张手绘分件放在 平涂/NB3分件 或 FACE_ART

02_Source/live_face.py 用这些数据和本文件夹的算法拼成在线播放器的「新表情」。谷歌的原始权重不在里面。"""
from shared import BASE,RUN
from pathlib import Path
import json,os
import flesh
from PIL import Image

OUT=BASE.parent/'03_Assets/Face'
ART=Path(os.environ.get('FACE_ART') or BASE/'平涂/NB3分件')
# 礼物盒只有剧情短片用；head 只给本机网页画三维头小窗
SKIP={'礼物盒'}

def dump(name,data):
    text=json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False)
    (OUT/name).write_text(text+'\n',encoding='utf-8',newline='\n');print(name,round(len(text)/1e3),'KB')

def main():
    (OUT/'marks').mkdir(parents=True,exist_ok=True)
    model=json.loads((RUN/'live_model.json').read_text(encoding='utf-8'))['model']
    dump('head.json',{k:v for k,v in model.items() if k!='head'})
    dump('flesh.json',flesh.payload())
    art=[p for p in sorted(ART.glob('*.png')) if p.name[0]!='.' and p.stem not in SKIP]
    if len(art)!=13:raise SystemExit(f'{ART} 里要有 13 张符号小图，现在 {len(art)} 张')
    for p in art:Image.open(p).save(OUT/'marks'/(p.stem+'.webp'),lossless=True,method=6)
    print('marks',len(art),'张')

if __name__=='__main__':main()
