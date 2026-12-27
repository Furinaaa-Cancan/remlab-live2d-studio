# 重建与检查 · Build and checks

[中文首页](../README.md)　·　[English home](../README.en.md)　·　[仓库地图 / Repository map](README.md)　·　[源码说明 / Source guide](../02_Source/README.md)　·　[操作指南 / Controls](Controls.md)　·　[提交 PR 与本地检查 / Contributing](../CONTRIBUTING.md)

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
| `02_Source/live_face*.js`、`live_face.py`、`live_face.css`、`03_Assets/Face/` | 桑多涅「新表情（试用）」的开关、按需下载和对接，算法在 [`09_Face`](../09_Face/README.md) · The optional expressions switch |
| `02_Source/tracking_tests/` | 映射测试、假设备浏览器检查和录像对比 · Mapping tests, simulated inputs and recording comparisons |

在仓库根目录运行 `python3 02_Source/portal.py --hands` 可用当前面捕、手捕及渲染源码重建测试用的 `01_Player/Handcap.html`。更新[公开版](../01_Player/Live.html)还需执行下方的网页导出步骤。`python3 02_Source/hand_test.py` 重建独立手部检测页（本地生成 `HandTest.html`）。[操作和复测说明](HandTracking.md)

单独重建[个人校准版](Tracking.md)时，在仓库根目录执行以下命令。两个播放器均从当前渲染源码与已有模型组装，不会改写舞蹈版或普通网页。RTMW3D 实验版需在重建联动版后按 [HandTracking.md](HandTracking.md) 重新打包。

```sh
python3 02_Source/portal.py --face
python3 02_Source/portal.py --hands
python3 02_Source/face_kit.py
npm ci --prefix 02_Source/tracking_tests --ignore-scripts --no-audit --no-fund
npm test --prefix 02_Source/tracking_tests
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
node --test test_face_calibration.cjs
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

[桑多涅](https://furinaaa-cancan.github.io/remlab-live2d-studio/) · [哥伦比娅](https://furinaaa-cancan.github.io/remlab-live2d-studio/columbina/) · [手与手臂](https://furinaaa-cancan.github.io/remlab-live2d-studio/#wf-hands) · [分层浏览](https://furinaaa-cancan.github.io/remlab-live2d-studio/layers/) · [离线海报](Poster/index.html) · [发布记录](https://github.com/Furinaaa-Cancan/remlab-live2d-studio/actions/workflows/pages.yml)

从仓库根目录重建。首次导出需要安装上文的测试依赖及 Chromium。前两条命令只重建桑多涅的本地联动版和[公开版](../01_Player/Live.html)。[哥伦比娅](../01_Player/Columbina.html)直接使用验收版单文件，首屏图为 `01_Player/Columbina.webp`。只预览已提交的版本时，安装 NumPy、Pillow 后从第三条开始即可。

The first two commands rebuild Sandrone with the test dependencies and Chromium. The site reads Columbina’s approved standalone player and preview directly. To preview the committed release, install NumPy and Pillow and start at the third command.

```sh
python3 02_Source/portal.py --hands
python3 02_Source/site_capture.py --export
out="$(mktemp -d)"
python3 02_Source/site_capture.py --dist "$out/dist"
python3 -m http.server 8080 --bind 127.0.0.1 --directory "$out/dist"
```

打开 [localhost:8080](http://localhost:8080/)。点击头像切换角色。切换会关闭当前摄像头，新页面在点击开启后才请求权限。本地预览从同一站点载入六个带内容哈希的识别资源，桑多涅保留三句台词。发布包不包含舞曲、舞蹈时间轴、原始测试录像或个人校准档案。

正式站点在原网址提供一个小入口。入口分别从 [JSDMirror](https://github.com/jsdmirror/JSDMirror) 和 [jsDelivr](https://www.jsdelivr.com/network) 请求当前角色的页面包。只采用先通过长度和 SHA-256 校验的一份，取消另一请求。两条线路都失败时加载 GitHub Pages 同站副本。包里只有当前角色的页面、交互代码和角色数据，不含摄像头识别文件。角色数据随包到达，因此包内省去静态预览图。未打包的完整页面仍保留预览。页面原有的海报锚点和两位角色的网址不变。

首次打开原网址仍需等待 GitHub Pages 返回 HTML。浏览器读到头部的启动脚本时就开始取角色包。支持 Service Worker 时会安装同目录的 `entry-worker.js`，内含本次发布的两个小入口。安装成功后，回访和切换角色直接取本机入口，同时浏览器在后台检查更新。新版本激活后在下次导航使用。需要立即读原站入口可在地址后加 `?fresh=1`。它只接管两个入口的无查询参数 GET 导航，不拦截资源、分层浏览和其他站点。

**直接分享网页**　可将同一次发布生成的 `REM-Lab.html` 作为独立 HTTPS 静态站点的 `index.html`，访客直接点链接即可。只使用项目方控制的独立站点，避免与其他发布者共用摄像头授权。它按提交号加载与原站一致的角色包，海报、分层浏览和回源分块仍用原站，切换角色和页内定位留在当前入口。必须允许访问两个 CDN 及原站，并在原站更新后同步发布新入口。原网址不跳转。

**本地加速入口**　从 [原站下载 REM-Lab.zip](https://furinaaa-cancan.github.io/remlab-live2d-studio/REM-Lab.zip)，解压后用 Chrome 打开 `REM-Lab.html`。文件内含两位角色的版本和校验摘要，打开时直接从 CDN 获取角色，跳过原站 HTML 请求。仍需联网，海报、分层浏览和回源资源使用原站。切换角色仍走本地文件。新版本发布后重新下载即可更新。无须安装服务、登录或关闭浏览器安全保护。

获得摄像头权限后才请求识别文件。两条线路并行获取同一个小模块，首个通过校验的模块直接投入使用。其余运行库和面部、双手、身体三个模型优先各下载一份。无需查询访客所在地区。两家服务可见 IP 和网站来源。请求不带凭据和来源页面路径，音视频只在本机处理。普通本地构建及其他域名的预览只用同站资源。

运行库固定为 MediaPipe Tasks Vision 0.10.35，三个模型来自仓库公开的 `03_Assets/Vendor/mediapipe/`。模型和运行库均以构建时原始文件的长度和 SHA-256 摘要校验。小模块的两条探测请求最多等待 9 秒。其他文件连续 3 秒无数据或 10 秒时进度不足三分之一，就为该文件再开一条 CDN 线路，保留原请求。请求出错或校验不符也会启用备用线路。第一份通过校验的内容生效，另一条立即取消。单条大文件请求连续 12 秒无进展或合计 30 秒就终止，两个 CDN 都失败后才用同站分块。同站最多同时传输三个分块，WASM、身体与手部模型按最多 3 MiB 切块。更新文件后同步修改 `02_Source/site_capture.py` 的 `RUNTIME_PATH` 和 `MODEL_PATH`，确认其指向包含新版本的固定地址。手部可先工作，身体就绪后加入肩肘腕复核。

修改页面、角色或脚本后，用上述 `--dist` 命令生成新的完整站点，再运行 `python3 02_Source/site_entry.py "$out/dist" --pack` 并提交 `03_Assets/Web/` 中两个更新的页面包。CI 先对完整站点做检查，随后逐字节核对包里的 HTML 和角色数据，只对一致的页面生成小入口，使用本次提交号固定分发路径。如果漏更新，CI 会发出警告并沿用刚构建和测试的完整页面。入口另测原站、本地文件及独立 HTTPS 站点的启动、角色切换链接和损坏后的同站恢复。测试等待实际 WebGL 绘制和按钮就绪，再拖动角色，核对桑多涅的面部标记和哥伦比娅的头部角度确实随鼠标改变。

向下滚动或直达海报锚点时，页面才启动海报并加载相应图表。三段台词仅在点击时请求。

发布时对网格差分做 ZigZag 编码，并将三个识别模型的奇偶字节分组，改善 gzip 压缩率。下载完成后先恢复模型原始字节，再交给识别线程。用 `node 02_Source/tracking_tests/check_player_pack.cjs "$out/dist"` 验证模型字节、两位角色的网格和风动场。

手部识别活跃时，面部和身体任务在取帧后稍晚提交到 GPU，给双手识别留出时间。播放器按摄像头帧间隔平滑估计手部耗时。连续超时先将角色绘制限制在约 30 帧/秒，若仍严重超时且输入足够快，再交替更新面部和身体。负载下降后分级恢复，手离开或关闭手捕后解除限制。界面上的手捕帧率按实际返回的检测结果计数。

网页导出保留哥伦比娅纹理的原始分辨率与透明通道，颜色采用 WebP 有损压缩。复用相同的纹理，去掉始终被可动袖子替代的四个静态袖片。九向网格每个坐标最多偏移 1/512 原图像素，风动场与 635 帧手部记录无损还原。原始立绘和离线验收文件不受影响。

两位角色共用一张摄像头卡片（`camera_card.html`、`camera_card.css`）。开启摄像头后，左上角的「三维脸」用 Google GNM 三维头实时画出识别到的表情，要下载约 1.5 MB，可以关掉；小窗口和手机上不显示，也不下载。

「新表情（试用）」默认关闭，和三维脸用同一份算法。失败或关闭时换回原来的表情。公开网页不带只许研究用的情绪模型，本机构建可加 `--mood <文件夹>`，见 [09_Face](../09_Face/README.md#网页里的试用版)。

Both characters share one camera card. Its 3D head (三维脸) shows the solved expression on Google's GNM head in real time. It downloads about 1.5 MB after the camera starts, can be switched off, and is skipped in small windows. The 新表情 switch is off by default and uses the same solver.

网页导出时，两位角色共用面部、肩部和手部识别。手掌和手腕相符时可在首帧响应，证据不足时等待下一次观测。双手中有一只短暂漏检时，识别线程会在剩余时间允许的情况下，按上一对手掌的位置复查当前画面。两位角色各自保留服装、动作幅度和绘制方式。导出不会改写两份离线播放器。

The web build shares face, shoulder and hand tracking. When one hand disappears briefly, the worker can search the current image near its last confirmed position. Each character keeps its own rig and clothing. The standalone input files stay unchanged.

每页都写入标题、简介、图标和分享链接的预览图。角色预览图或桌面图标更换后，运行 `python3 02_Source/site_cards.py` 重新生成。打不开的地址会显示 `404.html`。分层浏览页里的部件从 PNG 转成无损 WebP，构建时逐像素核对，`05_Artwork` 里的原文件不变。

Each page has a title, summary, icon and link preview. Run `python3 02_Source/site_cards.py` after changing a player's preview picture or the desktop icon. Unknown addresses show `404.html`. The layer viewers use lossless WebP, checked pixel by pixel against the PNG parts during the build.

角色完全滚出视口后，页面暂停角色绘制和视频帧推理。返回时恢复当前姿势。浏览器切换页面时，原页面停止相机并释放识别线程，后退后需手动重新开启。海报中的三维图离屏 0.5 秒后释放图集纹理和屏幕尺寸的绘图缓冲区，保留图层选择和视角。哥伦比娅的手形在局部坐标下完全相同时复用着色结果，最终的位置和遮挡仍按当前帧计算。

下面的测试使用 Node.js 内置模块，检查捕捉启停、手部判定、手形复用、两页实际加载的识别代码、识别分块与角色数据还原、遮肩和屈肘回位，以及公开文件清单和内容哈希。先构建网页，再在同一终端运行。

```sh
node --test 02_Source/tracking_tests/test_hand_input.cjs 02_Source/tracking_tests/test_capture_lifecycle.cjs
(
  set -e
  for check in 02_Source/tracking_tests/check_*.cjs; do
    node "$check" "$out/dist"
  done
  python3 02_Source/tracking_tests/check_live_web.py --synthetic "$out/dist"
)
```

最后一条需要 Playwright 和 Chromium，使用浏览器的合成画面测试预览、弱网重试、按需启动、资源复用、离屏暂停、返回恢复及关闭摄像头。去掉 `--synthetic` 会使用上文的本地录制素材，额外验证人脸和身体姿态识别。

海报和两份 README 共用[第一、二部分](../02_Source/site_workflow.py)和[总览及第三、四部分](../02_Source/site_system.py)的源文件。在上面的网页构建完成后，用同一终端的 `$out` 重建 HTML、制作记录的横幅和 2400 像素宽的海报切片。导出切片需要 Playwright、Chromium 和 Pillow。

```sh
python3 02_Source/poster_html.py
python3 02_Source/poster_bands.py --dist "$out/dist" --out 00_Start/Poster
```

直接打开 `00_Start/Poster/index.html` 即可离线查看图表。顶部、图 5（Split tree）或图 13 的头像同步切换主图、原画坐标、逐轮拆分、拆分树、眼层、图层目录和分件浏览。点击树上的编号可查看对应拆分轮次。点击 Open 打开当前角色的单文件播放器。两套海报使用各自的分层清单和图集，哥伦比娅从 4 层起步，经过 12、15、20 和 22 层。需要重新打包她的图集时，在构建网页前运行 `python3 02_Source/columbina_poster_assets.py "哥伦比娅_人物设定的路径"`。第 9 节使用 `03_Assets/Hands/` 的角色截图和 635 帧腕部相对坐标，以及 `04_Media/HandJointCheck.mp4` 的食指弯曲测试。页面不需要原始测试录像。第三、四部分的截图、录制片段和读数由 `02_Source/workflow_system.py` 打包进 `03_Assets/Workflow/`，构建时直接读取。

Open [localhost:8080](http://localhost:8080/) and switch players with the portraits. Switching stops capture. The new player waits for a click before starting the camera. To rebuild the offline poster and both README image sets, run the two poster commands above after building the site. The HTML embeds both sets of layers. The portraits switch Figures 2–6, 13 and 14 in place. Select a numbered cut in the tree to replay that round. Open launches the selected player. The image export uses Playwright, Chromium and Pillow.

两位角色、手部素材和网页构建文件的清单见 [CI 工作流](../.github/workflows/ci.yml)。发布时在 `main` 上手动运行 [Publish the interactive demo](../.github/workflows/pages.yml)，通过同一组检查后才会部署。

## 导出 · Record

```sh
python3 02_Source/dance_movie.py
python3 02_Source/drag_movie.py
python3 02_Source/compare_wind.py
python3 02_Source/studio_movie.py
```

依次覆盖 `04_Media` 的舞蹈、拖手、风动对照和面板演示视频。风动对照的两侧用同一帧姿态，左边 0%，右边 150%。拖手和面板演示无声。

These commands replace the dance, hand-dragging, wind comparison and Studio clips in `04_Media`. Both sides of the comparison use the same pose and timing, with 0% wind on the left and 150% on the right. The hand-dragging and Studio demos are silent.
