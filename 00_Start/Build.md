# 重建与检查 · Build and checks

[中文首页](../README.md)　·　[English home](../README.en.md)　·　[操作指南 / Controls](Controls.md)

下列命令从仓库根目录执行。交互页面可以单独离线打开。修改代码或模板后才需要重新打包。以 Python 3.13 为例，分析角色语音和录制视频都需要系统能运行 FFmpeg。

Run these commands from the repository root. Each player is a standalone offline file. Rebuild after editing code or templates. These examples use Python 3.13. Dialogue analysis during packaging and video capture both require FFmpeg on the system path.

## 打包 · Build

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r 02_Source/requirements.txt
python3 02_Source/dance.py
python3 02_Source/portal.py
```

只改 `tracking.js`、`face_engine.js`、`face_ui.js`、`face_ui.css` 或界面模板时，从仓库根目录运行 `python3 02_Source/portal.py` 即可。它读取 `01_Player/Motion.html`，重建 `index.html`、`Lookbook.html`、`Facecap.html` 和 `FaceTest.html`。请勿并发运行多个构建。

For changes to the face tracker, device engine, settings panel or UI templates, run only `python3 02_Source/portal.py`. It reads `01_Player/Motion.html` and rebuilds the four offline pages listed above. Run one build at a time.

改动 `dance.js` 或 `expressions.js` 等播放器运行时代码时，先运行 `python3 02_Source/restitch.py` 复用已有模型并重拼 `Motion.html`，再运行 `portal.py`。分件、九向数据、动作或声音有变化时，按上面的完整流程运行 `dance.py` 和 `portal.py`。

After changes to player code such as `dance.js` or `expressions.js`, run `python3 02_Source/restitch.py` to reuse the packed model, then run `portal.py`. For asset changes, use the full build above.

| 位置 · Location | 修改内容 · Edit here |
| --- | --- |
| `01_Player/templates/Studio.html` | 常驻面板、移动端分组与键盘交互 · Panel, mobile groups and keyboard controls |
| `01_Player/templates/Lookbook.html` | 画册布局 · Lookbook layout |
| `02_Source/dance.js` | 参数范围、时钟和各层渲染 · Parameter ranges, timing and rendering |
| `02_Source/springs.js`, `wind.py`, `airflow.js` | 弹簧、网格权重和顶点偏移 · Springs, mesh weights and displacement |
| `02_Source/expressions.js`, `jaw.py`, `headband.py` | 表情、下巴和头饰 · Expressions, jaw and headband |
| `02_Source/hands_drag.js`, `elbow.js`, `gloves.js` | 拖手、关节和手套 · Hand input, joints and gloves |
| `02_Source/tracking.js`, `02_Source/face_engine.js`, `01_Player/templates/Facecap.part.html`, `03_Assets/Vendor/mediapipe/` | 摄像头面捕版 `Facecap.html` · Camera face tracking page |
| `01_Player/templates/FaceTest.html`（同上共用识别代码） | 面部识别检测页 `FaceTest.html`，不带角色 · Face-recognition check page, no character |
| `02_Source/face_ui.js`, `02_Source/face_ui.css` | 两页共用的曲线、眼睛、麦克风、灵敏度与本地设置 · Shared tracking controls and preferences |
| `02_Source/face_calibration.js`、`face_profile.js`、`face_surface.js`、`face_fit_ui.js`、`face_fit.css` | 个人校准、视线、标准参数和角色定位面板 |
| `02_Source/face_kit.py` | 从同一套代码生成[独立面捕模块](FaceTrackingKit.zip)，接入方式见[使用说明](FaceTrackingKit.md) |
| `02_Source/tracking_tests/` | 映射测试、假设备浏览器检查和录像对比 · Mapping tests, simulated inputs and recording comparisons |

在仓库根目录运行 `python3 02_Source/portal.py --hands` 可用当前面捕、手捕及渲染源码单独重建[面捕与手捕联动版](../01_Player/Live.html)。`python3 02_Source/hand_test.py` 重建独立手部检测页（本地生成 `HandTest.html`）。[操作和复测说明](HandTracking.md)

单独重建[个人校准版](Tracking.md)时，在仓库根目录执行以下命令。两个播放器均从当前渲染源码与已有模型组装，不会改写舞蹈版或普通网页。RTMW3D 实验版需在重建联动版后按 [HandTracking.md](HandTracking.md) 重新打包。

```sh
python3 02_Source/portal.py --face
python3 02_Source/portal.py --hands
python3 02_Source/face_kit.py
node --test 02_Source/tracking_tests/test_face*.cjs
python3 02_Source/tracking_tests/check_face_fit.py
python3 02_Source/tracking_tests/benchmark_arm_live.py --guide --both-hands 01_Player/Handcap.html
```

## 检查 · Verify

```sh
python3 -m pip install -r 02_Source/requirements-tools.txt
python3 -m playwright install chromium
python3 02_Source/verify_interaction.py
python3 02_Source/verify_dance.py
python3 02_Source/verify_hands.py
python3 02_Source/verify_hands.py --trace
```

交互测试用 Chromium 检查两个页面的鼠标和模拟触摸。双臂检查遍历 635 帧，分别检测左右臂从肩到手的连通性。手机模拟不能覆盖真实设备的浏览器差异。

The interaction checks use Chromium with mouse and emulated touch on both pages. The arm check inspects shoulder-to-hand continuity on both sides for all 635 frames. Phone emulation cannot cover every device or browser.

`verify_hands.py` 检查已打包的彩色手套、指缝、点击和 288 条拖动路径。加 `--trace` 可检查当前源码重新生成的矢量轮廓。运行 `python3 02_Source/compare_hands.py` 可生成 PR 的[历史版本对比页](HandFix.md)。运行 `python3 02_Source/compare_hands.py --trace` 可生成无声的临时对比页，查看已打包的手套和新描边的差异。两个命令都保留原播放器文件。

`verify_hands.py` tests the packed color gloves, gaps, picking and 288 drag paths. Use `--trace` to test freshly traced vectors. Run `python3 02_Source/compare_hands.py` for a [revision comparison](HandFix.md) or add `--trace` for a silent preview of the new outlines.

### 离线手势审核 · Offline pose review

`python3 02_Source/compare_hands.py --poses` 在本地对比页中额外预览分段的腕部和握拳修正。只对匹配的录制数据启用。普通描边和摄像头跟踪保持原来的关节方向。

`python3 02_Source/hand_review.py` 在 `.hand-review/` 生成对照图和报告。把 `template.json` 另存为 `decisions.json`，保留签名，在 `choices` 中为指定片段选择 `original` 或 `mapped`。用 `python3 02_Source/compare_hands.py --hand-decisions .hand-review/decisions.json` 检查结果。

3D 试验仅在本机运行。给 `hand_review.py` 指定 `--hand-model` 和 `--blender-python`，分别指向可信的 LibHand 模型文件和装有 bpy 4.5 的 Python。加 `--hand-toon` 可查看彩色直渲。这个模式在手腕接近直角时可能翻转，也可能覆盖基础层的手动回退。模型、彩色帧和缓存均不随网页发布。

Use `--poses` for the take-specific 2D corrections. The optional 3D review requires a locally supplied [LibHand model](https://github.com/libhand/libhand/tree/d4e85aea22cd4e591e97befb3a24ab37dcd05664/hand_model) by Marin Saric (CC BY 3.0) and an isolated Python with bpy 4.5. The experimental color pass can reverse wrist direction near a right angle and override a base-layer decision. It stays outside the live player.

```sh
python3 02_Source/verify_glove_pack.py
python3 02_Source/verify_hand_direct.py
python3 02_Source/verify_hand_select.py
```

### 面捕回归 · Face tracking

从仓库根目录开始。基础角度测试使用合成输入，增强测试需要 `raw1.json`，录像对比需要本地的 `raw1.json`、`raw2.json`。浏览器测试使用 Chromium 假摄像头和假麦克风，需要 `video/face_test.wav` 和两段 Y4M 视频。这些测试数据不在 Git 中。缺少 Y4M 时，可用 FFmpeg 从对应的本地 MP4 转换，已有文件会保留。

Start at the repository root. The base tests use synthetic inputs. The enhanced tests require `raw1.json` and replay needs both raw JSON files. Browser checks use fake devices only and need the local WAV and Y4M files. Test media and raw recordings are excluded from Git.

```sh
cd 02_Source/tracking_tests
node test_tracking.cjs ../tracking.js
node test_enhanced.cjs ../tracking.js
for clip in raw1.json raw2.json
do
  node ab_eval.cjs "$clip" baselines/tracking.v3.js ../tracking.js
  node diag2.cjs "$clip" baselines/tracking.v3.js ../tracking.js
done
for stem in face_test face_test2
do
  if [ ! -f "video/$stem.y4m" ]
  then
    ffmpeg -nostdin -n -i "video/$stem.mp4" -pix_fmt yuv420p "video/$stem.y4m"
  fi
done
python3 check_panel.py
python3 check_head_pose.py
python3 check_curves.py
python3 check_microphone.py
python3 check_facetest.py
python3 check_facetest.py video/face_test2.y4m
cd ../..
```

`check_curves.py` 逐页检查相同输入下的曲线响应、眼睛同步、两种音频口型、隐藏时停止采集和刷新后恢复设置。`check_microphone.py` 模拟延迟授权、拒绝、音频恢复超时及断开重试，包含一次 15 秒的实际超时。`check_facetest.py` 对两页分别检查 Worker 与主线程，检测页另验 JSON 导出。结果说明见 [Tracking.md](Tracking.md)。

`check_head_pose.py` 读取 WebGL 旋转和位移，检查中性角度、左右歪头、手动微调和退出面捕后恢复原姿势。性能复测可在仓库根目录运行 `python3 02_Source/tracking_tests/benchmark_face.py`，也可以依次附上两个版本的 `01_Player` 目录。测试期间请避免并行运行其他性能测试。100% 表示一个逻辑核心，计入 Chromium 的 GPU 进程使用的 CPU 时间。

## 实时捕捉网页版 · Live capture on GitHub Pages

[在线体验](https://furinaaa-cancan.github.io/remlab-live2d-studio/) · [分层浏览](https://furinaaa-cancan.github.io/remlab-live2d-studio/layers/) · [公开版单文件](../01_Player/Live.html) · [发布记录](https://github.com/Furinaaa-Cancan/remlab-live2d-studio/actions/workflows/pages.yml)

从仓库根目录重建。首次导出需要安装上文的测试依赖及 Chromium。前两条命令生成本地联动版和正面自然表情的公开版，并用同一站姿绘制首屏预览。只预览已提交的版本时，安装 NumPy、Pillow 后从第三条开始即可。

With the test dependencies and Chromium installed, run the first two commands after changing the tracking code or character. To preview the committed release, install NumPy and Pillow and start at the third command.

```sh
python3 02_Source/portal.py --hands
python3 02_Source/site_capture.py --export
out="$(mktemp -d)"
python3 02_Source/site_capture.py --dist "$out/dist"
python3 -m http.server 8080 --bind 127.0.0.1 --directory "$out/dist"
```

打开 [localhost:8080](http://localhost:8080/)。点击开启摄像头之后才请求权限。网页从同一站点载入六个带内容哈希的识别资源，保留三句台词。发布包不包含舞曲、舞蹈时间轴、原始测试录像或个人校准档案。

首页内嵌站姿预览，先下载角色网格和纹理，再逐步开启面部、身体识别。摄像头按钮可用后即可开始面捕，双手模型在实际启用时下载。进度根据已读字节计算，秒数从打开网页开始，稍后单独启动手捕时重新计时。识别文件使用内容哈希，同一页面的识别线程共用下载。三段台词仅在点击时请求。

在同一终端运行 `python3 02_Source/tracking_tests/check_live_web.py "$out/dist"` 可以测试预览、正面姿势、弱网重试、分阶段启动、资源复用及关闭摄像头。测试使用上文的本地模拟摄像头素材。

将 `01_Player/Live.html`、`01_Player/Live.webp`、[构建脚本](../02_Source/site_capture.py)及网页加载代码一起提交到 `main`，再到 Actions 手动运行 **Publish the interactive demo**。

Open [localhost:8080](http://localhost:8080/) and check both the camera and the layer viewer. The camera starts only after a click. The build serves six same-origin vision assets and keeps the spoken lines. It excludes the dance, music, test recordings and calibration profiles. Commit `01_Player/Live.html` and its matching `01_Player/Live.webp` preview along with the build and loader changes to `main`, then manually run **Publish the interactive demo**.

## 导出 · Record

```sh
python3 02_Source/dance_movie.py
python3 02_Source/drag_movie.py
python3 02_Source/compare_wind.py
python3 02_Source/studio_movie.py
```

依次覆盖 `04_Media` 的舞蹈、拖手、风动对照和面板演示视频。风动对照的两侧用同一帧姿态，左边 0%，右边 150%。拖手和面板演示无声。

These commands replace the dance, hand-dragging, wind comparison and Studio clips in `04_Media`. Both sides of the comparison use the same pose and timing, with 0% wind on the left and 150% on the right. The hand-dragging and Studio demos are silent.
