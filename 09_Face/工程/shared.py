"""公共路径。权重、片段和中间结果都不在仓库里，默认找 09_Face/_运行 和 09_Face/基础/_运行，也可以用环境变量指到别处：
FACE_RUN       中间结果、live_model.json、情绪模型
FACE_BASE_RUN  谷歌 GNM、GMR、Mapper 的权重（weights/）和基础片段
REMLAB_REPO    仓库根目录，默认就是本仓库
FACE_PLAYER    播放器网页，默认 09_Face/基础/_运行/播放器.html，不在仓库里，见 README"""
from pathlib import Path
import os,sys
HERE=Path(__file__).resolve().parent
BASE=HERE.parent
V1=BASE/'基础'
RUN=Path(os.environ.get('FACE_RUN') or BASE/'_运行')
ORIGINAL=Path(os.environ.get('FACE_BASE_RUN') or V1/'_运行')
def environment():
    (RUN/'tmp').mkdir(parents=True,exist_ok=True)
    os.environ.update(TMPDIR=str(RUN/'tmp'),TMP=str(RUN/'tmp'),TEMP=str(RUN/'tmp'),PYTHONDONTWRITEBYTECODE='1')
    sys.dont_write_bytecode=True
    sys.path += [str(ORIGINAL/'lib'),str(V1)]
environment()
import render_face
render_face.RUNTIME=RUN
render_face.environment=environment
