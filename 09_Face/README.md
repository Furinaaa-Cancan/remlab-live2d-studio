# 面部＋情绪 自适应算法

REM Lab 做的一套表情算法。摄像头、视频或一段文字剧本先变成三维头上的动作，再由同一套算法转成 Live2D 角色的表情。角色这边没有「生气」「震惊」之类的预设动画。目前只在桑多涅一个角色上做过。

这个文件夹是**源码和自己训练的小权重，拉下来不能直接跑**，缺的东西见[还缺什么](#还缺什么)。

**English.** Source code and small trained weights for REM Lab's adaptive face and emotion algorithm. A webcam, a video or a written script becomes motion on a 3D head, and one mapping turns that into a Live2D character's expression. It has been tried on one character. The folder does not run as is: Google's GNM weights, the emotion model, the matching player and the artwork are not included. Noncommercial use only.

## 怎么算的

| 步骤 | 做什么 | 代码 |
| --- | --- | --- |
| 找五官 | MediaPipe 给 478 个点，转正头，减掉你平常的脸 | [live_engine.js](工程/live_engine.js) |
| 倒着算 | 求出 Google GNM 三维头的 26 个动作各做了几成 | [live.js](工程/live.js)、[live_model.py](工程/live_model.py) |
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

真人照片 763 张、10 个人，考谁就不让权重学过谁。

| 真人在做什么 | 加真人照片之前 | 现在 |
| --- | --- | --- |
| 鼓腮，134 张 | 认出 49 | 认出 125 |
| 吐舌头，79 张 | 认出 61 | 认出 73 |
| 抿嘴、把嘴唇藏起来，61 张 | 误伸舌头 6 | 误伸舌头 0 |
| 使劲噘嘴，20 张 | 误鼓 0 | 误鼓 7（变差） |

- 门槛是看着这批成绩定的，实际用起来可能略低。
- 面部识别一次约 11 毫秒，情绪约 35 毫秒，在一台 Apple 芯片的 Mac 上量的。
- 三段真人说话素材，换 14 个时刻校准，共 198 秒，没有误触发眼泪、怒筋这类符号。

和谷歌 GLR-Small 的对比、完整成绩和评测脚本见 [GLR对比_20261222](GLR对比_20261222/README.md)。

**还差的**

- 没有请真人对着摄像头正式测过生气和哭。
- 难过有时被当成生气，害怕和惊讶会混。
- 眼皮开合、一边嘴角、真人眉毛不如 GLR-Small 准。
- 侧脸太多、光线暗、头发挡住眉毛时会变差。

## 文件夹

| 位置 | 内容 |
| --- | --- |
| [工程](工程/) | 实时识别、三维头读数、情绪合判、画法 |
| [工程/舌头识别](工程/舌头识别/README.md) | 看舌头的小网络：造图、训练、考试 |
| [基础](基础/) | 前一版留下、现在还在用的 5 个模块 |
| [平涂](平涂/) | 闭眼、眼泪和漫画符号的画法，接进播放器 |
| [GLR对比_20261222](GLR对比_20261222/README.md) | 和 GLR-Small 的对比，一边嘴角和鼓腮是怎么学出来的 |
| [延伸_剧情演出](延伸_剧情演出/README.md) | 不开摄像头，写剧本让她演 |

## 还缺什么

以下都没有放进仓库。默认路径可以用环境变量改，见 [shared.py](工程/shared.py)。

| 缺的 | 放在哪 | 说明 |
| --- | --- | --- |
| GNM、GMR、Mapper 权重 | `基础/_运行/weights/` | 谷歌发布，自行获取。文件校验值在 [predict.py](基础/predict.py) |
| `播放器.html` | `基础/_运行/` | 2026-12-13 本地打包的桑多涅播放器，git 历史里没有。仓库现在的播放器后来改过，接上会提示「内嵌表情模块已变化」，需要重新对接 |
| 情绪模型和 onnxruntime-web | `_运行/情绪模型/` | EmotiEffLib 的 `enet_b0_8_va_mtl`，下载后运行 [emotion_model.py](工程/emotion_model.py) |
| 14 张手绘分件 | `平涂/NB3分件/` | 眼泪、怒筋等小图，属于素材 |
| 动作库用到的片段 | `_运行/表情变化/` 等 | 来自真人视频，不公开 |

东西齐了以后，在 `09_Face` 里运行：

```bash
python3 -B 工程/live_model.py   # 从三维头提出网页要用的小模型，约 20 秒
python3 -B 工程/live.py         # 生成实时识别网页
```

需要 numpy、scipy、opencv-python、Pillow、playwright、ai-edge-litert，训练舌头网络另要 torch。`_tmp` 是评测脚本的临时目录，都以 `09_Face` 为当前目录。

## 许可和来源

程序和脚本采用 [PolyForm Noncommercial 1.0.0](../LICENSES/PolyForm-Noncommercial-1.0.0.txt)，**仅限非商用**，见 [LICENSE.md](../LICENSE.md)。权重不在这份代码许可里，来源如下。

- **真人照片**：[puff_net.json](工程/puff_net.json) 和 [face_net.json](工程/face_net.json) 学过 Multiface（Meta，[CC BY-NC 4.0](https://github.com/facebookresearch/multiface)）里 10 个人的照片，只能非商用。照片不在仓库里。
- **舌头网络**：[tongue_net.json](工程/tongue_net.json) 只用三维头造的图训练，没有用真人照片。
- **情绪模型**：[EmotiEffLib](https://github.com/sb-ai-lab/EmotiEffLib)。代码是 Apache-2.0，权重用 AffectNet 训练，那个照片集只允许做研究。
- **三维头**：[Google GNM](https://github.com/google/GNM)，按它自己的许可使用。
- **面部点**：[MediaPipe](https://github.com/google-ai-edge/mediapipe) Face Landmarker。
