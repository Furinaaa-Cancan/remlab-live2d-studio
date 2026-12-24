# 面部＋情绪 自适应算法

REM Lab 做的一套表情算法。摄像头、视频或一段文字剧本先变成三维头上的动作，再由同一套算法转成 Live2D 角色的表情。角色这边没有「生气」「震惊」之类的预设动画。目前只在桑多涅一个角色上做过。

这个文件夹是**源码和自己训练的小权重**。桑多涅的网页里有一个默认关着的[试用开关](#网页里的试用版)，不用另外准备东西。单独跑这个文件夹里的页面，还缺几样，见[还缺什么](#还缺什么)。

**English.** Source code and small trained weights for REM Lab's adaptive face and emotion algorithm. A webcam, a video or a written script becomes motion on a 3D head, and one mapping turns that into a Live2D character's expression. It has been tried on one character. Sandrone's web page can try it through a switch that is off by default (see `02_Source/live_face.py`). The local pages in this folder do not run as is: Google's GNM weights, the emotion model and the matching player are not included. Noncommercial use only.

## 怎么算的

| 步骤 | 做什么 | 代码 |
| --- | --- | --- |
| 找五官 | MediaPipe 给 478 个点，转正头，减掉你平常的脸 | [live_engine.js](工程/live_engine.js) |
| 量毫米 | 读出眉、眼、嘴、鼻、腮、下巴共 22 项各动了几毫米。每帧先给一版，每秒约 10 次再用 GLR 小模型和整张脸的特征细看、校正 | [real_read.js](工程/real_read.js)、[glr_gpu.js](工程/glr_gpu.js) |
| 倒着算 | 求出 Google GNM 三维头的动作各做了几成，让她脸上动的毫米数对得上 | [live.js](工程/live.js)、[live_model.py](工程/live_model.py) |
| 猜心情 | 脸形、整张脸、声音、教过的样子，四路打分合起来，持续一会儿才算数 | [emotion_fuse.js](工程/emotion_fuse.js)、[emotion_engine.js](工程/emotion_engine.js)、[voice.js](工程/voice.js) |
| 补盲区 | 吐舌头、鼓腮、抿嘴由自己训练的小权重认 | [tongue_read.js](工程/tongue_read.js)、[puff_read.js](工程/puff_read.js)、[face_read.js](工程/face_read.js) |
| 画出来 | 毫米读数连续变成眉、眼、嘴、腮的形状，每个部位各有一根弹簧 | [motion.py](工程/motion.py)、[live2d_mouth.js](工程/live2d_mouth.js)、[mesh.js](工程/mesh.js)、[平涂](平涂/) |

离线流程用 [expressive.py](工程/expressive.py) 在三维脸上量读数，[perform.py](工程/perform.py) 编动作，[assemble.py](工程/assemble.py) 出网页。

## 「自适应」指什么

- **平常的脸**：开头约 1.5 秒记住放松的样子，之后慢慢重认。
- **动作幅度**：边用边学这个人能做到多大，有上限，静止时的抖动不会被放大。
- **触发门槛**：平时脸动得多，门槛就高一些。

小权重和情绪打分的规则是固定的，使用时不会再训练。

## 成绩

真人照片 2,756 张、10 个人、65 种表情，每张配着多相机重建的真实三维脸当标准答案。考谁就不让权重学过谁。

| 她脸上最后做出来的 | 改之前 | 现在 |
| --- | ---: | ---: |
| 22 项平均误差（毫米） | 2.14 | 1.21 |
| 同上，转头约 21 度 | 2.22 | 1.27 |
| 嘴明显歪向一边时，她也歪对了 | 24% | 56% |
| 半闭的眼睛差几成 | 0.36 | 0.17 |
| 说话时误冒怒筋、眼泪、吓青（369 张里） | 92 | 19 |
| 使劲挤眼，出「> <」 | 58% | 67% |
| 抿嘴压眉，出怒筋或「> <」 | 71% | 77% |
| 放松张嘴、闭眼，误冒眼泪 | 6% | 1% |
| 两边一起鼓气，认成两边 | 80% | 86% |
| 同上，转头约 21 度 | 53% | 79% |
| 只鼓一边，认对那一边 | 75% | 82% |
| 别的表情误当成鼓腮（2,490 张里） | 75 | 68 |
| 舌头往左、往右伸，跟着伸出来（舌头真伸出来的 57 张里） | 16% | 84% |

只比单张照片的读数，同样校准后，这一版平均差 0.91 毫米，GLR-Small 1.02，MediaPipe 点位 1.12。谷歌 1.6 GB 的 GLR-Large 是 0.84，仍比这一版准，但网页里跑不了。没有上过公开排行榜。

- 一些门槛是看着这批成绩定的，照片又都是摄影棚灯光，实际用起来会略低。
- 找五官一次约 15 毫秒。细看一次约 65–84 毫秒；没有显卡时自动用简版，约 35 毫秒，误差 1.31 毫米。都在一台 Apple 芯片的 Mac 上量的。
- 真人说话素材共 199 秒，没有误触发眼泪、怒筋这类符号。

完整成绩和脚本见 [真人标准_20261223](真人标准_20261223/README.md)。吐舌头、抿嘴和更早的对比见 [GLR对比_20261222](GLR对比_20261222/README.md)。

**还差的**

- 没有请真人对着摄像头正式测过生气和哭。
- 难过有时被当成生气，害怕和惊讶会混。
- 嘴歪、下巴歪、腮帮子最弱；一边嘴角常常跟得偏轻。
- 眉头比真人抖，约 2.5 倍。
- 侧脸太多、光线暗、头发挡住眉毛时会变差。

## 网页里的试用版

两位角色的摄像头卡片里都有「新表情（试用）」，**默认关着**，关着时角色和原来一样。打开后把脸的算法和画法整套换上去；头、身体、手和衣服仍用原来的。关掉开关、停止摄像头、下载失败或设备画不动时，整套换回原来的表情。

哥伦比娅用同一套画法，只换了眉眼嘴的位置、眉毛和眼睛的颜色，见 [live_face_columbina.js](../02_Source/live_face_columbina.js)。

卡片左上角的「三维脸」是同一份算法的另一个出口：把算出来的动作直接做在 Google GNM 三维头上，开启摄像头后默认显示，可以关掉。算法约 0.9 MB，三维头约 0.6 MB，两样都只在开启摄像头后下载。

拼包和对接在 [live_face.py](../02_Source/live_face.py)，算法直接取自这个文件夹，没有第二份。改了 `工程/` 或 `平涂/` 后重建网页就会带上；播放器的代码变了、对不上时，构建会报错并写出是哪一句。

| | 公开网页用的 | 本机加上情绪识别 |
| --- | --- | --- |
| 开启摄像头后多下载 | 1.5 MB | 再加约 34 MB |
| 靠什么认 | 面部点、52 个读数、嘴和眼白的像素 | 再加整张脸的情绪模型和 GLR 小模型 |
| 笑、哭、大喊、惊讶、翻白眼、眨眼、吐舌、转晕 | 有 | 有 |

上表最后一行是拿同一段三维头模视频对比出来的，没有请真人正式测过。哭的眼泪要从闭眼算起撑住 1.3–1.5 秒才出来，两种差不多，这样平常眯一下眼不会掉泪。同一批真人照片上，不带情绪识别时动作误差大约多 13%。

情绪模型的权重只允许做研究，所以公开网页不带。本机想试，构建时加上放模型的文件夹：

```bash
python3 02_Source/site_capture.py --dist <空文件夹> --mood <情绪模型文件夹>
```

## 文件夹

| 位置 | 内容 |
| --- | --- |
| [工程](工程/) | 实时识别、三维头读数、情绪合判、画法 |
| [工程/舌头识别](工程/舌头识别/README.md) | 看舌头的小网络：造图、训练、考试 |
| [基础](基础/) | 前一版留下、现在还在用的 5 个模块 |
| [平涂](平涂/) | 闭眼、眼泪和漫画符号的画法，接进播放器 |
| [GLR对比_20261222](GLR对比_20261222/README.md) | 和 GLR-Small 的对比，一边嘴角和鼓腮是怎么学出来的 |
| [真人标准_20261223](真人标准_20261223/README.md) | 用真人三维脸校准：量法、学习、考试 |
| [延伸_剧情演出](延伸_剧情演出/README.md) | 不开摄像头，写剧本让她演 |

## 还缺什么

以下都没有放进仓库。默认路径可以用环境变量改，见 [shared.py](工程/shared.py)。

| 缺的 | 放在哪 | 说明 |
| --- | --- | --- |
| GNM、GMR、Mapper 权重 | `基础/_运行/weights/` | 谷歌发布，自行获取。文件校验值在 [predict.py](基础/predict.py) |
| `播放器.html` | `基础/_运行/` | 2026-12-13 本地打包的桑多涅播放器，git 历史里没有。只有这个文件夹自己的页面用它，网页版已经对接到仓库现在的播放器 |
| 情绪模型和 onnxruntime-web | `_运行/情绪模型/` | EmotiEffLib 的 `enet_b0_8_va_mtl`，下载后运行 [emotion_model.py](工程/emotion_model.py) |
| GLR 小模型的两半 | `_运行/情绪模型/` | 谷歌发布，自行获取 `model.tflite`，再依次运行 [转网页.py](真人标准_20261223/工程/转网页.py) 和 [拆两半.py](真人标准_20261223/工程/拆两半.py)，得到 `glr_a.json`、`glr_a.bin`、`glr_b.onnx`。要留下的 269 个点（脸上 240 个、舌头上 29 个）在 [网页用的点.json](真人标准_20261223/工程/网页用的点.json) |
| 14 张手绘分件 | `平涂/NB3分件/` | 眼泪、怒筋等小图的原图。网页用的 13 张在 [03_Assets/Face](../03_Assets/Face/README.md) |
| 动作库用到的片段 | `_运行/表情变化/` 等 | 来自真人视频，不公开 |

东西齐了以后，在 `09_Face` 里运行：

```bash
python3 -B 工程/live_model.py   # 从三维头提出网页要用的小模型，约 20 秒
python3 -B 工程/live.py         # 生成实时识别网页
python3 -B 工程/site_data.py    # 更新 03_Assets/Face，网页的试用版用
```

需要 numpy、scipy、opencv-python、Pillow、playwright、ai-edge-litert，训练舌头网络另要 torch。`_tmp` 是评测脚本的临时目录，都以 `09_Face` 为当前目录。

## 许可和来源

程序和脚本采用 [PolyForm Noncommercial 1.0.0](../LICENSES/PolyForm-Noncommercial-1.0.0.txt)，**仅限非商用**，见 [LICENSE.md](../LICENSE.md)。权重不在这份代码许可里，来源如下。

- **真人照片**：[puff_net.json](工程/puff_net.json)、[face_net.json](工程/face_net.json)、[real_net.json](工程/real_net.json) 和 [tongue_net.json](工程/tongue_net.json) 学过 Multiface（Meta，[CC BY-NC 4.0](https://github.com/facebookresearch/multiface)）里 10 个人的照片和三维脸，只能非商用。照片和三维脸不在仓库里。
- **舌头网络**：[tongue_net.json](工程/tongue_net.json) 先用三维头造的图训练，2026-12-23 起又混着上面的真人照片补过一轮，所以同样只能非商用。只用三维头练的那一份是 [舌头_最终.pt](工程/舌头识别/舌头_最终.pt)。
- **情绪模型**：[EmotiEffLib](https://github.com/sb-ai-lab/EmotiEffLib)。代码是 Apache-2.0，权重用 AffectNet 训练，那个照片集只允许做研究。
- **三维头**：[Google GNM](https://github.com/google/GNM)，Apache-2.0。网页用的小表见 [03_Assets/Face](../03_Assets/Face/README.md)。
- **GLR、GMR**：谷歌，Apache-2.0。模型文件不在仓库里。
- **面部点**：[MediaPipe](https://github.com/google-ai-edge/mediapipe) Face Landmarker。
