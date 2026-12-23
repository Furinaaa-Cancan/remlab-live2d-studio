"""本机单人视频转桑多涅独立回放。输入仅从本地文件读取。"""
from shared import BASE, RUN, HERE
from assemble import build,both
from datetime import datetime
from pathlib import Path
import argparse,json,subprocess,sys

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('video',type=Path)
    parser.add_argument('--seconds',type=float,help='只处理片头指定的秒数')
    args=parser.parse_args()
    src=args.video.resolve()
    if not src.is_file():
        parser.error('找不到本地视频，请拖入一个视频文件')
    name=datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    job=RUN/('转换_'+name)
    target=BASE/'转换结果'
    if target.resolve()!=target:
        parser.error('转换结果需要保存在当前外置盘项目内，不能是符号链接')
    job.mkdir()
    command=[sys.executable,'-B',str(HERE/'from_video.py'),str(src),str(job)]
    if args.seconds is not None:command.extend(['--seconds',str(args.seconds)])
    subprocess.run(command,check=True)
    size=len(json.loads((job/'mp.json').read_text()))
    clip=both(job,0,size)
    (job/'controls.json').write_text(json.dumps({k:v for k,v in clip.items() if k not in('v02','gnm')},allow_nan=False,ensure_ascii=False))
    target.mkdir(exist_ok=True)
    page=target/f'桑多涅_嘴形_{name}.html'
    if page.exists() or page.is_symlink():raise FileExistsError(page)
    build([clip],page)
    print(f'已完成，直接打开网页查看\n{page}\n本次控制数据保存在\n{job}/controls.json')

if __name__=='__main__':main()
