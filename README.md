# 桑多涅 · Live2D 互动立绘

**[在线互动](https://sandrone-live2d.beefyyarrow64.chatgpt.site/)**　·　**[下载独立播放器](01_Player/index.html?raw=1)**　·　[English](README.en.md)　·　[操作指南](00_Start/Controls.md)　·　[面板演示](04_Media/Studio.mp4)　·　[制作全流程](#制作全流程)

只需保存 [01_Player/index.html](01_Player/index.html) 一个文件。若打开的是 GitHub 文件页，点右上角 **Download raw file**。用支持 WebGL 2 的浏览器打开下载的 HTML，即可离线拖动人物、调参数、播放舞蹈和听台词。模型和音频都已内嵌，无需启动服务器或安装 Cubism。

[![左侧是可拖动的桑多涅，右侧是常驻模型参数面板](00_Start/Studio.jpg)](01_Player/index.html)

## 先试这几步

1. 点左上角「听语音」，每次只播放一句，显示字幕和同步口型。点「停止」可打断，空闲时保持安静。舞曲由底部扬声器控制。
2. 选「比 V」，拖白手套。打开「松手保留位置」可依次摆好两只手，点「双手复位」回到原动作。拖脸可转头。
3. 播放 [《头好痒》](04_Media/Sandrone.mp4)，把风力调到 150%，按住「按住无风」观察同一动作的发梢和衣摆。窄屏时面板在人物下方。

主页面板的 **13 项参数** 分三组。风动与衣料有风力、回弹、发丝摆幅、缎带摆幅、衣料摆幅。头部姿态有左右转头、抬头低头、歪头。面部细节有视线左右、视线上下、闭眼、嘴巴开合、果冻眼。

[画册版](01_Player/Lookbook.html) 从右上角展开面板，[动作预览](01_Player/Motion.html) 适合定格慢放，[分层浏览器](05_Artwork/Layers.html) 可以单看部件。三页均可单独下载。单句试听按钮位于主播放器。

## 制作全流程

可以从 [v04 主播版定稿](05_Artwork/Portrait.png) 开始对照各阶段，也可以直接从 [PNG 与坐标](03_Assets/Layers/) 重建网页。前半段记录了这张图的实际操作，仓库保留了中间 PSD 和最终分件。打包脚本从现有资产起步，拆图、局部生成和重新绑定新角色都需要另做。

| 阶段 | 得到了什么 | 用什么核对 |
| --- | --- | --- |
| 定稿 → Flow | 1122 × 1402 原图，进入 960 × 1200 工作画布，5 层细分到 12 层 | [Flow-12.psd](05_Artwork/Flow-12.psd) |
| 双眼复拆 → 局部修复 | 15 层参照，本地拆成 28 层，均含背景 | [Refined-28.psd](05_Artwork/Refined-28.psd) |
| 按动作拆件 | 103 个角色部件加米白背景，PSD 共 104 个像素层 | [Sandrone.psd](05_Artwork/Sandrone.psd) · [总览](05_Artwork/Layer-Overview.jpg) · [表情与后发](05_Artwork/Expressions.jpg) |
| 绑定 → 播放 | 九向网格、635 帧动作、二维手套、风动和语音 | [资产](03_Assets/) · [源码](02_Source/) · [播放器](01_Player/) |

### 1. 经 Tabbit 把定稿送进 Google Flow

这次用 Tabbit 操作浏览器，在 Google Flow 的 **Image Extract** 上传定稿，另在图片编辑器用 **Nano Banana 3（NB3）** 生成局部参考。所有位置都按工作画布左上角计，左右按观看者方向。换图时先记下实际画布尺寸。

1. 首次提取后保存头饰、头发、脸颈、身体服装、背景五张透明裁片。每张都记下文件名、左上角 x 和 y、宽高、缩放、不透明度和从前到后的层序。这样重新装配时，紧裁的发带也能落回原处。
2. 选中脸颈点剪刀，分成五官与空白脸颈。再从五官分出双眼，把余下部分拆成腮红与眉鼻嘴。空白脸颈拆成含耳脸底和颈肩。此时一共做了四次二分。
3. 拆头发，再选仍含主体头发的一层继续拆，得到短发含刘海、两侧长发、红带与碎发。头饰再拆一次，分出白金头饰和两根红带。每步看缩略图选下一层。此次七次二分后页面提示「Maximum of 12 layers reached」。
4. 按原位叠回，检查发丝高光、两套红带、黑颈饰与金坠。将身体服装向前移一层，放在脸底与颈肩之间，颈饰才完整。12 层 PSD 保存的是调整后的顺序。

### 2. 把双眼单独送回 Flow，再在本地分左右

在同一项目选「更多选项 → 改编工具」建立独立的 Image Extract 副本。此次直接另开原工具标签页仍会恢复那 12 层。上传原第 06 层的透明双眼 PNG，保留它在主画布的原框 **(333, 378)，299 × 72 px**。

将新出的四张图统一对回这个框，从前到后放置上下眼线与睫毛、高光、虹膜与瞳孔、眼白。每张仍含双眼。关闭原双眼层，所以参照为 **12 − 1 + 4 = 15 层**。检查虹膜颜色和眼缘，二次生成已有细微变化。

本地沿透明间隙拆左右眼、上下眼线、眉、腮红、长发和飘带，再把鼻尖和闭口线分开。半透明碎点随最近的部件保留。检查时先单独合回每个来源层，比较全图 alpha 和非透明像素的 RGBA，避免漏掉睫毛边缘。

### 3. 用 NB3 补颈，查清下巴线应该跟谁动

隐藏脸底后，颈肩上沿能看到一个贴着下巴的 V 形缺口。以下是当时给图片编辑器的任务要点，供按自己的图调整。

1. 裁出颈肩，将脸底完全遮住的上颈与缺口涂绿，保留两侧皮肤、轮廓和锁骨作参照。让 NB3 用连续暖肤色替换绿色，续接两侧细线，保留颈宽、位置、锁骨和柔和的颌下阴影。
2. 将返回的 2048 × 2048 图对齐，只取缺口处的新像素，放在原颈肩后并限制在正面脸底完全不透明的范围。修订第 10 层为 279 × 187 px，原点 (343, 510)。
3. 固定衣身、颈肩和背景，头部上移 20 px。补片填住了原先露底的 1,495 个像素，衣服上却还留着一条 V 形深线。把旧线从第 11 层衣身移回第 09 层脸底，三层配套换入，再向左右各移 16 px 看是否重影。

重开 28 层 PSD，按原顺序以 8 位 RGBA 合成。制作时记录的中性位与替换双眼后的 15 层参照相比，1,152,000 个像素中差异为 0。此处基准是 Flow 工作画布，原始定稿的尺寸和部分笔触已有变化。

### 4. 让每块能独立动，也让遮住的地方经得起移动

- **眼和嘴**。用 NB3 另出闭眼、张口参考，对齐原眼角与嘴角，只截局部。闭眼拆成两侧睫线与眼皮褶影共 4 件，张口拆上唇缘、下唇缘、上齿、舌面、口腔底共 5 件。在 PSD 里分别切换睁眼与闭眼、闭口与张口。
- **头发和衣服**。沿发流、衣片分缝和遮挡边界细分，把两套重叠红带整理成主带和分叉尾。后脑取自 Flow 第一次生成的内发纹理，沿原发型重排，补到耳后与下颌之间。第二次后视图请求未成功。移开白结、吊坠和腰绳，用相邻衣色补齐底面。
- **验收**。移开脸组左右各 32 px、向上 20 px 看耳后和颈侧。将头饰和发束向四方移动 2、4、6 px 检查裂缝。制作时共做了 372 次小位移检查。默认合成带背景与 28 层工作稿逐像素一致，大幅动作需另查。

[图层与坐标.json](03_Assets/Layers/图层与坐标.json) 收录 103 张紧裁 PNG，头发与头饰 35、脸与五官 33、肩袖与服装 31、颈部与后发 4。正面默认显示 94 张，隐藏闭眼 036–039 和张口 058–062。背景只在 PSD 中另计。清单第一项在最前，合成时倒序粘贴。

<details>
<summary>用 Pillow 复核 103 张图的尺寸、层序与默认透明合成</summary>

安装下方打包依赖后，从仓库根目录运行。末行校验值只适用于仓库原始分件，指向不含背景的 RGBA 像素。

```sh
python3 - <<'PY'
import hashlib, json
from pathlib import Path
from PIL import Image

root = Path("03_Assets/Layers")
doc = json.loads((root / "图层与坐标.json").read_text(encoding="utf-8"))
layers = doc["layers"]
assert [p["num"] for p in layers] == list(range(1, 104))
assert sum(p["visible"] for p in layers) == 94
canvas = Image.new("RGBA", (doc["width"], doc["height"]))
for p in reversed(layers):
    with Image.open(root / p["file"]) as part:
        assert list(part.size) == p["size"]
        if p["visible"]:
            canvas.alpha_composite(part.convert("RGBA"), (p["x"], p["y"]))
digest = hashlib.sha256(canvas.tobytes()).hexdigest()
assert digest == "fe08fc9f0f156dc8e0eb90e66f852eef267c6475e30c7e731d5052a3ed5a2c46"
print(canvas.size, digest)
PY
```

</details>

### 5. 从眨眼转头做到九方向和风动

先用正面分件试眨眼与转头，再把早期蕾姆 34 版的九向几何位移按桑多涅的脸宽、五官中心重新对齐。桑多涅的纹理来自上面的分件。[registration.json](03_Assets/Rig/registration.json) 与 [face.npz](03_Assets/Rig/face.npz) 保存当前角色的配准和位移数据。

- [transfer.py](02_Source/transfer.py) 用 X、Y 各取 −30、0、+30 的九个位置生成网格，正 X 向画面右，正 Y 抬头。[dance.js](02_Source/dance.js) 在每个象限由正面、水平、竖直和斜角四个姿态插值。依次检查九个定点，再拖过两点之间，观察远眼收窄与两眼高低差。
- [jaw.py](02_Source/jaw.py) 从脸部透明边缘取轮廓，修正俯仰时的下颌弧线。[headband.py](02_Source/headband.py) 按发箍弧面投影，让发缝、鬓发和红带根部跟住头饰。抬头时再看颈影和后发是否接上。
- [wind.py](02_Source/wind.py) 分配顶点权重，[springs.js](02_Source/springs.js) 按 120 Hz 计算回弹，[airflow.js](02_Source/airflow.js) 把偏移施加到发丝、带子和衣料。先将风力置零看松手后的惯性，再恢复风力。领口红宝石应随躯干走。

### 6. 把手势舞接到身体，修好抬臂时的胸口

[关节与手套数据](03_Assets/Motion/) 来自原《头好痒》动作，共 635 帧、60 fps，约 10.58 秒。[dance.py](02_Source/dance.py) 保留颈根、双肩、胸、腰和骨盆的投影，先算身体位移与弯曲，再把肩、肘、腕绑到移动后的躯干。这样横扫时腰带也会跟着走。

抬臂后旧袖子遮住的衣缘和静止手臂残线会露出来。[arm_parts.py](02_Source/arm_parts.py) 在打包时先合并 096、097、098 的肩胸肤色，修掉残线，再分给肩和躯干，衣身下保留约 28 px 交叠。沿 082 的透明边界重画两侧衣缘。[elbow.js](02_Source/elbow.js) 处理屈肘时袖子的衔接。这些修复在打包时应用，原 PSD 仍保留分件。

[wrist_stabilize.py](02_Source/wrist_stabilize.py) 修正孤立的翻腕帧，[glove_pack.py](02_Source/glove_pack.py) 离线计算遮挡并描出二维手套。[hands_drag.js](02_Source/hands_drag.js) 按肩点、臂长和拖动目标反求肘腕，保留当前帧的指型。快速拖动按路径分步求解，围绕按下时的指尖或掌心转动手腕，同时限制手臂伸展范围。手套外轮廓保留张开的指缝，握拳内部的小缺口单独闭合。可对照 [拖手演示](04_Media/Drag.mp4) 和 [风力对照](04_Media/Wind.mp4)。

### 7. 让手动试听的台词跟上口型

[台词清单](03_Assets/Voice/lines.json) 按顺序引用三段本地中文角色原声，剪自本地保存的 [B 站合集 BV1nJTB6bEhs](https://www.bilibili.com/video/BV1nJTB6bEhs/)。每项的 `file` 指向同目录 M4A，`text` 是字幕。替换时同步修改音频与清单，再重新打包。

[spoken.py](02_Source/spoken.py) 内嵌录音，[visemes.py](02_Source/visemes.py) 调 FFmpeg 解码为 16 kHz 单声道。每个 40 ms 窗做频谱分析，按音量、底噪和各频段能量估算开口、圆唇、展唇，每秒保存 60 个采样点。[speech.js](02_Source/speech.js) 以音频实际播放时间插值，[expressions.js](02_Source/expressions.js) 将结果混入表情。切到舞蹈、拖动人物或隐藏页面会中断台词。试听只由点击触发，每点一次播放一句。停止或播放结束后，不会自动续播。

[查看语音与字幕画面](00_Start/Voice.jpg)。口型由声学特征估算，逐字对齐仍需试听确认。

### 8. 发布可直接打开的互动页

从 [Studio 模板](01_Player/templates/Studio.html) 和动作页生成独立的 `01_Player/index.html`。先用本地 HTTP 服务检查播放、拖手、语音和 WebGL，再把这一个 HTML 放到独立站点的 `dist/index.html`。站点的 `.openai/hosting.json` 采用 `{"static":{"directory":"dist","not_found_handling":"none"}}`。首次发布时先私有部署，再把访问范围改为有链接可访问。每次更新都重新打包并在未登录的浏览器里检查。推送这个私有 GitHub 仓库不会自动更新站点。

网页会把运行时的图层、几何、录音和音乐发给浏览器，访客可以保存这些内容。站点不包含原始 PSD、工程脚本和历史试稿。更换素材后，发布前请确认对应的使用权限。

## 从源码重建与验证

在仓库根目录使用 Python 3.13，并确保系统路径能找到 **FFmpeg**。打包阶段就需要它分析语音。直接打开已打包的 HTML 无需安装这些工具。

```sh
ffmpeg -version
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r 02_Source/requirements.txt
python3 02_Source/dance.py
python3 02_Source/portal.py
```

`dance.py` 读取 [03_Assets](03_Assets/)，把模型、动作、手套、舞曲、台词和口型打进 `Motion.html`。`portal.py` 将同一运行时代码放入 [两份模板](01_Player/templates/)，输出 `index.html` 和 `Lookbook.html`。三份生成文件会被覆盖。只改外层页面时编辑模板，再运行最后一条命令。

换角色时先按新图重做分件清单与编号映射，再校准脸部位移、头箍、下颌、肩点和衣缘遮罩。当前坐标和绑定数据专用于桑多涅。只替换定稿 PNG 不会更新模型。

- 断网后单独打开新生成的主页，检查拖脸、双手定位和复位、13 项参数、三句字幕与停顿时收口。播放舞蹈应中断台词。
- 慢放 0.85–1.50 秒看横扫和肩胸接缝，5.28 秒看贴脸时的手肘，9.35 秒看张掌时的指尖。切换风力看吊坠是否仍贴在领口。
- [验证与视频导出](00_Start/Build.md) 列出额外依赖和命令。`verify_interaction.py` 检查鼠标与模拟触摸，`verify_dance.py` 逐帧检查双臂连通性。音画同步和接缝外观仍需观看确认。

## 素材范围

角色形象、原画、音乐和角色录音各有对应权利人。仓库访问权限不代表素材再发布许可。
