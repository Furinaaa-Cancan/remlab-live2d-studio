<p align="center"><strong>简体中文</strong> · <a href="README.en.md">English</a> · <a href="LICENSE.md">仅限非商用</a></p>

<h1 align="center">REM Lab · Live2D</h1>

<p align="center">桑多涅互动立绘 · <strong>103</strong> 个部件 + 1 层背景 · <strong>9</strong> 个朝向 · <strong>13</strong> 项参数</p>

<p align="center"><a href="https://furinaaa-cancan.github.io/remlab-live2d-studio/"><strong>实时捕捉 ↗</strong></a> &nbsp;·&nbsp; <a href="https://furinaaa-cancan.github.io/remlab-live2d-studio/layers/">分层浏览 ↗</a> &nbsp;·&nbsp; <a href="https://github.com/Furinaaa-Cancan/remlab-live2d-studio/raw/refs/heads/main/01_Player/Live.html">下载实时版 HTML</a></p>

**实时捕捉**　点「开启摄像头」，面对镜头，让双肩入镜约 1.5 秒。左侧只显示骨架和轮廓。识别在浏览器内完成，摄像头画面不会上传，麦克风默认关闭。[手部与身体跟随](00_Start/HandTracking.md) · [五官定位与校准](00_Start/Tracking.md)

<p align="center">
  <a href="https://furinaaa-cancan.github.io/remlab-live2d-studio/"><img src="00_Start/Studio.jpg" width="100%" alt="桑多涅 Portal 实际界面，左侧是可拖动的立绘，右侧为风动、头部、面部、动作和表情面板"></a>
</p>

<p align="center"><a href="#四角合成与九向转头">九向转头</a> &nbsp;·&nbsp; <a href="#鼠标拖动双手">拖手</a> &nbsp;·&nbsp; <a href="#同一动作下的风力对照">风力</a> &nbsp;·&nbsp; <a href="#实时识别算法">识别</a> &nbsp;·&nbsp; <a href="#制作全流程">制作</a> &nbsp;·&nbsp; <a href="#从源码重建与验证">复现</a> &nbsp;·&nbsp; <a href="#关于-rem-lab">REM Lab</a></p>

**拖脸转头，拖白手套摆姿势。** 打开「松手保留位置」，就能先后摆好两只手。手机竖屏时，控制面板在人物下方。[查看操作指南](00_Start/Controls.md) · [看面板录屏](04_Media/Studio.mp4)

这张互动立绘由 WebGL 2 实时渲染。浏览器可直接运行，无需安装 Cubism。

## 从一张原画到 104 层 PSD

[![六个制作阶段，原画、5 层初拆、12 层细拆、15 层双眼复拆、28 层本地细分、103 个角色部件和背景](00_Start/Figures/Layers.jpg)](00_Start/Figures/Layers.jpg)

**图 1　从原画到分件。** [原画](05_Artwork/Portrait.png)在 Flow 中先拆成 5 层，再细分到 [12 层](05_Artwork/Flow-12.psd)。将双眼从 1 层拆成 4 层，得到 15 层对照稿。分开左右、补齐遮挡后得到 [28 层工作稿](05_Artwork/Refined-28.psd)。最终的 [104 层 PSD](05_Artwork/Sandrone.psd) 包含 103 个角色部件和 1 层背景。

### 103 个角色部件

[打开分层浏览器 ↗](https://furinaaa-cancan.github.io/remlab-live2d-studio/layers/)　试试「闭眼」「张口」和「查看后发」。搜索「刘海」后点「单看」，可以单独检查一束头发。

| 部件 | 编号 | 总数 | 默认显示 |
| --- | :---: | ---: | ---: |
| 头发与头饰 | 001–035 | 35 | 35 |
| 脸与五官 | 036–068 | 33 | 24 |
| 肩袖与服装 | 069–099 | 31 | 31 |
| 颈部与后发 | 100–103 | 4 | 4 |
| **角色合计** | **001–103** | **103** | **94** |

[![角色分件图谱，完整编号 001 至 103，红线标出九个备用表情部件](00_Start/Figures/Atlas.jpg)](00_Start/Figures/Atlas.jpg)

**图 2　分件图谱。** 对照[图层编号和坐标](03_Assets/Layers/图层与坐标.json)，红线标出 4 件闭眼替换件（036–039）和 5 件张口替换件（058–062）。初始画面显示 94 个角色部件，算上背景，浏览器会显示 **95 / 104**。

### 眼睛与下颌的局部修复

[![双眼分为四层再合成，下颌上移 20 像素检查补颈前后的缺口和旧线](00_Start/Figures/Repair.jpg)](00_Start/Figures/Repair.jpg)

**图 3　把头抬高 20 px，检查原先遮住的区域。** 上排把眼线、高光、虹膜和眼白分开再叠回。下排固定颈肩和衣身，依次显示露底、补颈后残留的旧下巴线，以及把轮廓移回脸底后的结果。补片边缘仍有轻微明暗过渡。

## 动作与交互实录

预演里可以直接跳到[转头](07_Promo/03_Preview/Feature-tour.mp4#t=12)、[拖手](07_Promo/03_Preview/Feature-tour.mp4#t=20)和[风力对照](07_Promo/03_Preview/Feature-tour.mp4#t=35)。下方组图的时间以各自的源视频为准。

### 四角合成与九向转头

[![横转与俯仰各取三个角度的九向对照](00_Start/Figures/Nine.jpg)](00_Start/Figures/Nine.jpg)

**图 4　四角插值。** 左右转头和抬头低头各取 −30°、0°、+30°，一共九个姿态。向右上方拖动时，播放器会混合正面、正右、正上和右上四个姿态。观察远侧眼睛如何变窄，以及发箍和下巴如何跟着转动。 [看 8 秒录屏](07_Promo/03_Preview/Nine.mp4)

### 鼠标拖动双手

[![两组按住、抬手、松开的连续画面，红圈标出鼠标按住的位置](00_Start/Figures/VideoHands.jpg)](00_Start/Figures/VideoHands.jpg)

**图 5　按住、抬起、松开。** 红圈表示鼠标按住。上排先抬起画面右侧的手，松开后再拖另一只。最后一格鼠标已经离开，两只手仍停在新位置。 [看 9 秒拖手录屏](07_Promo/03_Preview/Hands.mp4)

### 同一动作下的风力对照

[![无风和 150% 风力在相同三个时刻的发梢和缎带对照](00_Start/Figures/VideoWind.jpg)](00_Start/Figures/VideoWind.jpg)

**图 6　上排无风，下排 150% 风力。** 同一列对应同一帧。看腰侧的红缎带和发梢，它们先向左扬起，收回后再甩向右边。两组保持相同的回弹设置。 [看风力对照视频](04_Media/Wind.mp4)

### Trackmaker 手势舞

[![比 V、贴脸、握拳和张手四个瞬间](00_Start/Figures/VideoDance.jpg)](00_Start/Figures/VideoDance.jpg)

**图 7　手势舞的四个瞬间。** 从比 V 到贴脸、握拳、张手，留意肩、肘、手腕与腰带如何一起移动。整段动作共 635 帧，60 fps，约 10.58 秒。 [看完整手势舞](04_Media/Sandrone.mp4)

**语音与口型**　点左上角「听语音」试听一句，再点「停止」可打断。空闲时保持安静。预演的开场和茶会邀请用了两句原声，17 句新增旁白暂用字幕。[分镜、口播与剪辑说明](07_Promo/README.md)

## 实时识别算法

[![实时识别算法组图：识别流程、面部七个表情通道、食指关节角度、贴脸与脑后遮挡、上半身跟随、袖子与长发的前后关系](00_Start/Figures/Vision.jpg)](00_Start/Figures/Vision.jpg)

**图 8　从摄像头关键点到角色。** **a** 面部、手部和姿态三个 MediaPipe 模型都在浏览器里运行，画面不上传。**b** 面部 478 个关键点换算成左右眼开合、左右眉、两侧嘴角和唇部开合 7 个通道，角色上的 70 个对应点绑定在五官图层上，随九向网格和表情移动。**c** 每只手 21 个点，按掌面算出每节手指的弯曲，图中食指中节从 26.6° 弯到 90.1° 再松开。**d** 指尖贴脸时按角色实际画出的指尖校正位置，同侧眼睛眯起、腮红加深。手绕到脑后时，整条手臂画到前发和脸的后面。合十时两只手沿掌缘对齐。**e** 左边身体固定，右边按双肩和髋部跟随。**f** 举手、垂手和摆臂时，袖子与长发按肘高和手腕方向重排前后。组图截自[检查视频](04_Media/)，都是已录关键点的回放，不含真人画面。

| 环节 | 做法 | 代码 |
| --- | --- | --- |
| 面部 | Face Landmarker 输出 478 点。五步个人校准记下本人的闭眼、张嘴、抬眉和微笑幅度，五点视线标定调整眼珠行程。档案只存数值。 | [face_engine.js](02_Source/face_engine.js) · [face_calibration.js](02_Source/face_calibration.js) · [face_profile.js](02_Source/face_profile.js) |
| 手部 | Hand Landmarker 每手 21 点。漏检时对提亮的同一帧补检，用掌根、腕速和指根布局区分左右手，One Euro 滤波按手掌大小归一化速度。 | [hand_engine.js](02_Source/hand_engine.js) · [hand_tracking.js](02_Source/hand_tracking.js) · [hand_capture.js](02_Source/hand_capture.js) |
| 手臂与身体 | Pose Landmarker Full 取肩、肘、腕、髋。手臂按肩腕距离和骨段投影求肘点，身体围绕领口叠加移动、倾斜和远近缩放。 | [hands_drag.js](02_Source/hands_drag.js) · [torso_tracking.js](02_Source/torso_tracking.js) |
| 接触与遮挡 | 指尖贴脸、掌心贴胸、合十和脑后各自判定。长发按透明度取出每束的中心线，绕开袖子弯曲。 | [face_surface.js](02_Source/face_surface.js) · [palm_contact.js](02_Source/palm_contact.js) · [hair_contact.js](02_Source/hair_contact.js) · [elbow.js](02_Source/elbow.js) |

在 M4 Pro 上用 720p、30 fps 的模拟输入测得面捕和手捕约 30 次/秒，姿态约 29 次/秒，绘制约 60 帧/秒。单目摄像头只能估计深度和接触，手悬在脸前也可能被当成贴脸。完整说明见[手部与身体跟随](00_Start/HandTracking.md)和[五官定位与校准](00_Start/Tracking.md)。

## 制作全流程

想复用到新角色，可以按下面八步从原画开始。脚本从[已拆好的分件和坐标](03_Assets/Layers/)开始打包。新角色需要重新拆图、补画和校准网格，当前流程没有导出 Cubism 模型（`.moc3`）的步骤。

<details>
<summary>1. 经 Tabbit 把定稿送进 Google Flow</summary>

这次用 Tabbit 操作浏览器，在 Google Flow 的 **Image Extract** 上传定稿，另在图片编辑器用 **Nano Banana 3（NB3）** 生成局部参考。所有位置都按工作画布左上角计，左右按观看者方向。换图时先记下实际画布尺寸。

1. 首次提取后保存头饰、头发、脸颈、身体服装、背景五张透明裁片。每张都记下文件名、左上角 x 和 y、宽高、缩放、不透明度和从前到后的层序。这样重新装配时，紧裁的发带也能落回原处。
2. 选中脸颈点剪刀，分成五官与空白脸颈。再从五官分出双眼，把余下部分拆成腮红与眉鼻嘴。空白脸颈拆成含耳脸底和颈肩。此时一共做了四次二分。
3. 拆头发，再选仍含主体头发的一层继续拆，得到短发含刘海、两侧长发、红带与碎发。头饰再拆一次，分出白金头饰和两根红带。每步看缩略图选下一层。此次七次二分后页面提示「Maximum of 12 layers reached」。
4. 按原位叠回，检查发丝高光、两套红带、黑颈饰与金坠。将身体服装向前移一层，放在脸底与颈肩之间，颈饰才完整。12 层 PSD 保存的是调整后的顺序。

</details>

<details>
<summary>2. 把双眼单独送回 Flow，再在本地分左右</summary>

在同一项目选「更多选项 → 改编工具」建立独立的 Image Extract 副本。此次直接另开原工具标签页仍会恢复那 12 层。上传原第 06 层的透明双眼 PNG，保留它在主画布的原框 **(333, 378)，299 × 72 px**。

将新出的四张图统一对回这个框，从前到后放置上下眼线与睫毛、高光、虹膜与瞳孔、眼白。每张仍含双眼。关闭原双眼层，所以参照为 **12 − 1 + 4 = 15 层**。检查虹膜颜色和眼缘，二次生成已有细微变化。

本地沿透明间隙拆左右眼、上下眼线、眉、腮红、长发和飘带，再把鼻尖和闭口线分开。半透明碎点随最近的部件保留。检查时先单独合回每个来源层，比较全图 alpha 和非透明像素的 RGBA，避免漏掉睫毛边缘。

</details>

<details>
<summary>3. 用 NB3 补画颈部，将下颌轮廓移回脸底</summary>

隐藏脸底后，颈肩上沿能看到一个贴着下巴的 V 形缺口。以下是当时给图片编辑器的任务要点，供按自己的图调整。

1. 裁出颈肩，将脸底完全遮住的上颈与缺口涂绿，保留两侧皮肤、轮廓和锁骨作参照。让 NB3 用连续暖肤色替换绿色，续接两侧细线，保留颈宽、位置、锁骨和柔和的颌下阴影。
2. 将返回的 2048 × 2048 图对齐，只取缺口处的新像素，放在原颈肩后并限制在正面脸底完全不透明的范围。修订第 10 层为 279 × 187 px，原点 (343, 510)。
3. 固定衣身、颈肩和背景，头部上移 20 px。补片填住了原先露底的 1,495 个像素，衣服上却还留着一条 V 形深线。把旧线从第 11 层衣身移回第 09 层脸底，三层配套换入，再向左右各移 16 px 看是否重影。

重开 28 层 PSD，按原顺序以 8 位 RGBA 合成。制作时记录的中性位与替换双眼后的 15 层参照相比，1,152,000 个像素中差异为 0。此处基准是 Flow 工作画布，原始定稿的尺寸和部分笔触已有变化。

</details>

<details>
<summary>4. 拆分可动部件，补齐遮挡处的纹理</summary>

- **眼和嘴**　用 NB3 另出闭眼、张口参考，对齐原眼角与嘴角，只截局部。闭眼拆成两侧睫线与眼皮褶影共 4 件，张口拆上唇缘、下唇缘、上齿、舌面、口腔底共 5 件。在 PSD 里分别切换睁眼与闭眼、闭口与张口。
- **头发和衣服**　沿发流、衣片分缝和遮挡边界细分，把两套重叠红带整理成主带和分叉尾。后脑取自 Flow 第一次生成的内发纹理，沿原发型重排，补到耳后与下颌之间。第二次后视图请求未成功。移开白结、吊坠和腰绳，用相邻衣色补齐底面。
- **验收**　移开脸组左右各 32 px、向上 20 px 看耳后和颈侧。将头饰和发束向四方移动 2、4、6 px 检查裂缝。制作时共做了 372 次小位移检查。默认合成带背景与 28 层工作稿逐像素一致，大幅动作需另查。

[图层与坐标.json](03_Assets/Layers/图层与坐标.json) 收录 103 张紧裁 PNG，头发与头饰 35、脸与五官 33、肩袖与服装 31、颈部与后发 4。正面默认显示 94 张，隐藏闭眼 036–039 和张口 058–062。背景只在 PSD 中另计。清单第一项在最前，合成时倒序粘贴。

</details>

<details>
<summary>5. 从眨眼转头做到九方向和风动</summary>

先用正面分件试眨眼与转头，再把早期蕾姆 34 版的九向几何位移按桑多涅的脸宽、五官中心重新对齐。桑多涅的纹理来自上面的分件。[registration.json](03_Assets/Rig/registration.json) 与 [face.npz](03_Assets/Rig/face.npz) 保存当前角色的配准和位移数据。

- [transfer.py](02_Source/transfer.py) 用 X、Y 各取 −30、0、+30 的九个位置生成网格，正 X 向画面右，正 Y 抬头。[dance.js](02_Source/dance.js) 在每个象限由正面、水平、竖直和斜角四个姿态插值。依次检查九个定点，再拖过两点之间，观察远眼收窄与两眼高低差。
- [jaw.py](02_Source/jaw.py) 从脸部透明边缘取轮廓，修正俯仰时的下颌弧线。[headband.py](02_Source/headband.py) 按发箍弧面投影，让发缝、鬓发和红带根部跟住头饰。抬头时再看颈影和后发是否接上。
- [wind.py](02_Source/wind.py) 分配顶点权重，[springs.js](02_Source/springs.js) 按 120 Hz 计算回弹，[airflow.js](02_Source/airflow.js) 把偏移施加到发丝、带子和衣料。先将风力置零看松手后的惯性，再恢复风力。领口红宝石应随躯干走。

</details>

<details>
<summary>6. 绑定手势舞，修复抬臂时的肩胸接缝</summary>

[关节与手套数据](03_Assets/Motion/) 来自 Trackmaker 手势舞，共 635 帧、60 fps，约 10.58 秒。[dance.py](02_Source/dance.py) 保留颈根、双肩、胸、腰和骨盆的投影，先算身体位移与弯曲，再把肩、肘、腕绑到移动后的躯干。这样横扫时腰带也会跟着走。

抬臂后旧袖子遮住的衣缘和静止手臂残线会露出来。[arm_parts.py](02_Source/arm_parts.py) 在打包时先合并 096、097、098 的肩胸肤色，修掉残线，再分给肩和躯干，衣身下保留约 28 px 交叠。沿 082 的透明边界重画两侧衣缘。[elbow.js](02_Source/elbow.js) 处理屈肘时袖子的衔接。这些修复在打包时应用，原 PSD 仍保留分件。

[wrist_stabilize.py](02_Source/wrist_stabilize.py) 修正孤立的翻腕帧，[glove_pack.py](02_Source/glove_pack.py) 离线计算遮挡并描出二维手套。[hands_drag.js](02_Source/hands_drag.js) 按肩点、臂长和拖动目标反求肘腕，保留当前帧的指型。快速拖动按路径分步求解，围绕按下时的指尖或掌心转动手腕，同时限制手臂伸展范围。手套外轮廓保留张开的指缝，握拳内部的小缺口单独闭合。可对照 [拖手演示](04_Media/Drag.mp4) 和 [风力对照](04_Media/Wind.mp4)。

</details>

<details>
<summary>7. 让手动试听的台词跟上口型</summary>

[台词清单](03_Assets/Voice/lines.json) 按顺序引用三段本地中文角色原声，剪自本地保存的 [B 站合集 BV1nJTB6bEhs](https://www.bilibili.com/video/BV1nJTB6bEhs/)。每项的 `file` 指向同目录 M4A，`text` 是字幕。替换时同步修改音频与清单，再重新打包。

[spoken.py](02_Source/spoken.py) 内嵌录音，[visemes.py](02_Source/visemes.py) 调 FFmpeg 解码为 16 kHz 单声道。每个 40 ms 窗做频谱分析，按音量、底噪和各频段能量估算开口、圆唇、展唇，每秒保存 60 个采样点。[speech.js](02_Source/speech.js) 以音频实际播放时间插值，[expressions.js](02_Source/expressions.js) 将结果混入表情。切到舞蹈、拖动人物或隐藏页面会中断台词。试听只由点击触发，每点一次播放一句。停止或播放结束后，不会自动续播。

[查看语音与字幕画面](00_Start/Voice.jpg)。口型由声学特征估算，逐字对齐仍需试听确认。

</details>

<details>
<summary>8. 发布可直接打开的互动页</summary>

[Studio 模板](01_Player/templates/Studio.html)与动作页合成离线版。把 [index.html](01_Player/index.html) 保存到本机，用支持 WebGL 2 的浏览器打开即可。模型、动作和声音已内嵌，无需安装 Cubism。[画册版](01_Player/Lookbook.html)可收起面板，[动作预览](01_Player/Motion.html)适合逐段慢放。

网页版使用 [site_capture.py](02_Source/site_capture.py) 从 [Live.html](01_Player/Live.html) 打包。首页提供面部、手指、手臂和上半身实时跟随，识别资源从本站加载。页面下方展示图 8 的识别算法组图。按[构建说明](00_Start/Build.md)在本机核对后，手动运行 [Pages 发布工作流](.github/workflows/pages.yml)。

网页会把运行时的图层、几何、台词录音发给浏览器，访客可以保存这些内容。站点不包含原始 PSD、工程脚本和历史试稿。更换素材后，发布前请确认对应的使用权限。

</details>

## 从源码重建与验证

**离线使用**　[下载单文件 HTML](https://github.com/Furinaaa-Cancan/remlab-live2d-studio/releases/download/v1.0.0/Sandrone-Live2D-v1.0.0.html)（约 17 MB），用支持 WebGL 2 的浏览器打开。模型和声音已内嵌。[v1.0.0 发布说明与校验文件](https://github.com/Furinaaa-Cancan/remlab-live2d-studio/releases/tag/v1.0.0) · [私有 npm 包说明](01_Player/README.md)

**从源码构建**　在仓库根目录使用 Python 3.13 和 FFmpeg。以下命令适用于 macOS 和 Linux。

```sh
ffmpeg -version
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r 02_Source/requirements.txt
python3 02_Source/dance.py
python3 02_Source/portal.py
```

两条脚本会依次覆盖 [Motion.html](01_Player/Motion.html)、[index.html](01_Player/index.html) 和 [Lookbook.html](01_Player/Lookbook.html)。只改页面布局时，编辑[模板](01_Player/templates/)后单跑最后一条。换角色时，分件编号、头部位移、肩点和遮罩都需要重新校准。

### 实测结果

| 检查 | 本次结果 |
| --- | --- |
| [分件与合成](03_Assets/Layers/) | 103 个编号连续，94 件默认可见。960 × 1200 透明合成图的像素校验值与记录一致。 |
| [页面交互](02_Source/verify_interaction.py) | Studio 和 Lookbook 在 1440 px 鼠标、390 px 模拟触摸下，4 组测试均通过。 |
| [双臂连通性](02_Source/verify_dance.py) | 635 帧 × 左右两侧，共 1,270 次检查，未检出肩到掌断开。 |

连通性测试只检查图像中各关节能否连到手掌。袖口穿插和肩胸重影仍要慢放检查，模拟触摸也无法覆盖所有真机。[运行验证命令](00_Start/Build.md)

<details>
<summary>用 Pillow 复核 103 张图的尺寸、层序与默认透明合成</summary>

安装上面的打包依赖后，从仓库根目录运行。末行校验值只适用于仓库原始分件，指向不含背景的 RGBA 像素。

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

<details>
<summary>换图要改哪些文件</summary>

修改 [05_Artwork](05_Artwork/) 中的 PSD 后，先将分件和坐标更新到 [03_Assets](03_Assets/)。[dance.py](02_Source/dance.py) 把下表前四行的结果写入 `Motion.html`。

| 项目文件 | 生成物 | 换图时要改什么 |
| --- | --- | --- |
| [分件 PNG 和坐标清单](03_Assets/Layers/) | 纹理与分组 | 画布为 960 × 1200。裁边后更新 `x`、`y` 和 `size`。重新编号时，同步改 [Assets](02_Source/motion.py)、`dance.py` 的 `package()` 及表情、衣袖中的编号。 |
| [九向配准与后脑补画](03_Assets/Rig/) | 九向网格、动态后发 | 换脸后重新校准[配准与位移](02_Source/transfer.py)、[眼口位置](02_Source/expressions.js)、[下颌](02_Source/jaw.py)和[头饰](02_Source/headband.py)。动画跳过分件 101–103，后发用 `Rig/后脑补画.png`。 |
| [关节与手套](03_Assets/Motion/) | 635 帧动作和手型 | 身形变动时，重定 [arm_parts.py](02_Source/arm_parts.py) 的 `ANCHORS` 和衣缘遮罩，校准 `dance.py` 的 `retarget()`。关节与手套要逐帧对应。 |
| [台词清单与录音](03_Assets/Voice/) · [舞曲](03_Assets/Audio/) | 字幕、口型轨与音频 | 只换图可保留。换台词时配对 `file` 和 `text`，重跑打包以重新分析录音。 |
| `Motion.html` 和[两份模板](01_Player/templates/) | `index.html`、`Lookbook.html` | 只改布局，编辑模板后单跑 [portal.py](02_Source/portal.py)。改素材或运行时代码则按顺序跑两条脚本。 |

</details>

<details>
<summary>怎样判断重建成功</summary>

1. **检查输出。** 两个脚本依次打印三个 HTML 的文件名和字节数，并覆盖 [01_Player](01_Player/) 下对应文件。把新生成的 `index.html` 单独复制到空目录，断网打开，应停在 2.20 秒的「比 V」。
2. **跑[验证命令](00_Start/Build.md)。** [交互测试](02_Source/verify_interaction.py) 应输出一条面板 `OK` 和四条页面 `OK`，覆盖两页的鼠标与模拟触摸。[双臂测试](02_Source/verify_dance.py) 应报告 `iteration = 1270`、`misses = 0`，即左右臂各 635 帧从肩到掌都连通。
3. **看接缝，听停顿。** 慢放 0.85–1.50 秒看肩胸，5.28 秒看屈肘，9.35 秒看指尖。调风时吊坠应贴住领口。试拖脸、固定和复位双手、调节并重置 13 项参数。逐句点播三次，确认字幕、停顿收口和结束后静音，再试播放舞蹈打断台词。

</details>

<details>
<summary>常见问题</summary>

| 现象 | 先查这里 |
| --- | --- |
| 页面一直在加载 | 在浏览器控制台运行 `!!document.createElement('canvas').getContext('webgl2')`。若为 `false`，检查浏览器图形加速设置或换支持 WebGL 2 的浏览器。若为 `true`，查控制台首条报错并对照 [init()](02_Source/dance.js)。 |
| 换台词后口型没变 | 用主页「听语音」点播，底部扬声器只管舞曲。核对 `lines.json` 指向的 M4A，检查 FFmpeg 是否可用，再依次运行两个脚本。[sample()](02_Source/speech.js) 读取录音播放时间，改字幕不会改变口型。 |
| 抬头后颈上有两条下巴线 | 暂时隐藏脸底，检查颈肩和衣身是否还留着旧 V 线。保留随脸移动的轮廓，按新图调整 [Assets](02_Source/motion.py) 的颈部补色范围。 |
| 抬臂后肩胸出现第二道肤色边线 | 单看 096–098 合层中的旧臂线，再对照 082 衣缘。按新图调整 [`_skin()` 和 `_bodice()`](02_Source/arm_parts.py) 的修补范围。 |
| 拖手变成转头，或一松手就回位 | 选「比 V」，从白手套掌心起拖。要定格，先开「松手保留位置」。换图后仍抓偏，检查 [pick()](02_Source/hands_drag.js) 使用的腕点和[手套命中区域](02_Source/gloves.js)。 |

</details>

[完整验证命令、在线版构建与录屏](00_Start/Build.md)　·　[操作说明](00_Start/Controls.md)　·　[宣传片素材](07_Promo/README.md)

## 关于 REM Lab

REM Lab 是一个独立研究实验室，聚焦 Live2D 角色建模与动态表达、AI 语音合成、AI 翻唱及 3D 角色建模四个方向，开展素材构建、实验验证与作品制作。本仓库属于 Live2D 角色建模与动态表达方向。

目前，REM Lab 的研究协作者（Collaborators）来自国内外多所高校，另有一名在多伦多工作的工程师，共同推进课题探索与工程实践。

- **国内**：清华大学、北京大学、中国科学院大学、上海交通大学、浙江大学、南京大学、北京航空航天大学、香港科技大学、武汉大学、天津大学、西安交通大学、华东师范大学等
- **海外**：英国帝国理工学院、英国剑桥大学、瑞士苏黎世联邦理工大学、英国伦敦大学学院、新加坡南洋理工大学、澳大利亚墨尔本大学、德国慕尼黑工业大学、澳大利亚国立大学、加拿大多伦多大学、英国格拉斯哥大学、美国波士顿大学等

## 使用许可

**禁止商用。** 原创代码采用 [PolyForm Noncommercial 1.0.0](LICENSES/PolyForm-Noncommercial-1.0.0.txt)。角色、原画、分件、动作数据、录音、音乐及含素材的成品不在代码许可范围内。公开下载不授予素材或成品再分发权。详见[许可范围与署名要求](LICENSE.md)。
