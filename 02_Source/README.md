# 源码说明 · Source guide

[仓库地图 / Repository map](../00_Start/README.md)　·　[构建与验证 / Build](../00_Start/Build.md)

所有脚本从仓库根目录运行。文件按用途分组列出，实际都放在同一层，因为构建脚本、CI 和桌面版按现有路径读取它们。

Run every script from the repository root. The files share one folder because the build, CI and the desktop app read them by these paths. The groups below show what each one is for.

## 入口 · Entry points

| 命令 · Command | 作用 · Result |
| --- | --- |
| `site_capture.py --dist <空文件夹>` | 构建在线网页：两个播放器、分层页和海报 · Build the site |
| `portal.py` | 更新离线播放器 · Update the offline players |
| `portal.py --hands`，再运行 `site_capture.py --export` | 更新桑多涅的公开播放器 `Live.html` · Update Sandrone's live player |
| `dance.py` | 从分层图和动作数据重新打包 `Motion.html` · Repack the model |
| `poster_html.py`、`poster_bands.py` | 更新离线海报和 README 图片 · Update the offline poster and README images |

## 网页 · Site

| 文件 · Files | 作用 · Purpose |
| --- | --- |
| `site_capture.py`、`site_build.py` | 组装页面，压缩模型并检查还原结果 · Assemble pages and pack model data |
| `site_boot.js`、`capture_boot.js`、`capture_boot.css` | 分块加载、播放器启动和界面布局 · Loading, start-up and layout |
| `site_cards.py` | 分享链接的预览图和网页图标 · Link previews and browser icon |
| `live_capture.py` | 两个播放器共用的捕捉代码 · Capture code shared by both players |
| `panel_unify.py`、`panel_unify.js`、`panel_unify.css`、`panel_columbina.js` | 两个角色的统一面板 · One panel for both characters |
| `arm_constraints.py`、`columbina_body.py`、`columbina_gloves.py`、`columbina_mouth.py` | 导出时改进哥伦比娅的手臂、身体、手和嘴 · Columbina's arms, body, hands and mouth, applied at export |

## 海报 · Poster

| 文件 · Files | 作用 · Purpose |
| --- | --- |
| `site_workflow.py`、`site_system.py` | 海报文字和结构 · Text and structure |
| `workflow.css`、`workflow_system.css` | 样式 · Styles |
| `workflow.js`、`workflow_system.js`、`workflow_gl.js` | 可操作的图表和三维分层图 · Interactive figures and the 3D layer view |
| `workflow_assets.py`、`columbina_poster_assets.py`、`workflow_nine_video.py`、`workflow_system.py`、`workflow_en.py` | 打包海报素材和英文部件名 · Pack the art and English part names |
| `poster_html.py`、`poster_bands.py` | 离线海报和 README 图片 · Offline poster and README images |

## 角色模型 · Character model

| 文件 · Files | 作用 · Purpose |
| --- | --- |
| `dance.py`、`dance.html`、`dance.js` | 打包并播放模型 · Pack and play the model |
| `build.py`、`motion.py`、`transfer.py`、`mesh.js` | 贴图、九向网格和四角合成 · Textures, nine-view mesh and corner blending |
| `arm_parts.py`、`headband.py`、`jaw.py` | 袖子、头饰深度和下颌线 · Sleeves, headdress depth and jaw line |
| `springs.js`、`wind.py`、`airflow.js`、`hair_contact.js` | 头发和衣料的弹簧、风和接触 · Springs, wind and contact |
| `expressions.js` | 表情 · Expressions |
| `spoken.py`、`visemes.py`、`speech.js` | 台词、口型和播放 · Dialogue and lip sync |
| `restitch.py`、`portal.py` | 只更新脚本，或套入播放器模板 · Refresh scripts or fill the player templates |

## 手和手臂 · Hands and arms

| 文件 · Files | 作用 · Purpose |
| --- | --- |
| `elbow.js`、`hands_drag.js`、`palm_contact.js` | 手臂解算、拖动和双手接触 · Arm solver, dragging and palm contact |
| `gloves.js`、`glove_skin.js`、`live_gloves.js` | 手套绘制和蒙皮 · Glove drawing and skinning |
| `glove_pack.py`、`glove_rig.py`、`glove_turn.py`、`glove_fist.py`、`wrist_stabilize.py`、`hand_pose_library.py` | 打包手套、骨架、转腕和握拳 · Pack gloves, rig, wrist turns and fists |

## 摄像头识别 · Camera tracking

| 文件 · Files | 作用 · Purpose |
| --- | --- |
| `tracking.js`、`face_engine.js` | 面部结果映射和识别线程 · Face mapping and worker |
| `face_calibration.js`、`face_profile.js`、`face_surface.js` | 个人校准、标准参数和面部曲面 · Calibration, profile and face surface |
| `face_ui.js`、`face_ui.css`、`face_fit_ui.js`、`face_fit.css` | 捕捉设置和面部定位面板 · Settings and face positioning |
| `hand_engine.js`、`hand_tracking.js`、`hand_input.js`、`hand_capture.js` | 双手识别、左右判定和转成角色动作 · Hand detection, handedness and retargeting |
| `live_face.py`、`live_face.js`、`live_face_solver.js`、`live_face_kit.js`、`live_face.css` | 「新表情（试用）」：开关、按需下载、求解和绘制 · Optional expressions: switch, download, solver and painter |
| `live_face_columbina.js` | 新表情画到哥伦比娅脸上的部分 · The same expressions on Columbina's face |
| `live_head3d.js`、`live_head3d_pack.js` | 卡片里跟着表情动的 GNM 三维脸 · The live GNM head in the camera card |
| `camera_card.html`、`camera_card.css` | 两位角色共用的摄像头卡片 · The camera card both players share |
| `torso_tracking.js` | 肩膀和身体跟随 · Shoulders and torso |
| `face_kit.py`、`hand_test.py` | 生成独立面捕模块和手部检测页 · Standalone face module and hand test page |
| `rtmw_arm.js`、`rtmw_player.py` | 离线手臂识别实验 · Offline arm tracking experiment |

新的面部与情绪算法只有一份，在 [`09_Face`](../09_Face/README.md)。两位角色的网页里都有默认关闭的试用开关，由 `live_face.py` 打包。

The newer face and emotion algorithm has one copy, in [`09_Face`](../09_Face/README.md). Both players offer it as a trial switch, off by default, packed by `live_face.py`.

## 检查、对比和录制 · Checks, comparisons and recording

| 文件 · Files | 作用 · Purpose |
| --- | --- |
| [`tracking_tests/`](tracking_tests/) | CI 用的测试和本地检查 · Tests used by CI and local checks |
| `verify_interaction.py`、`verify_dance.py`、`verify_hands.py`、`verify_glove_pack.py`、`verify_hand_compare.py`、`verify_hand_direct.py`、`verify_hand_select.py` | 离线播放器和手套检查 · Offline player and glove checks |
| `compare_hands.py`、`hand_compare.html`、`hand_compare.js`、`compare_wind.py` | 新旧手部和有风无风对比 · Before-and-after comparisons |
| `hand_review.py`、`hand_select.py`、`hand_quality.py`、`hand_gallery.py` | 逐段审核手势 · Review gestures clip by clip |
| `hand_model.py`、`hand_model_worker.py`、`hand_direct.py`、`hand_direct_worker.py`、`hand_toon.py` | 只在本机运行的三维手部试验 · Local 3D hand trials |
| `dance_movie.py`、`drag_movie.py`、`studio_movie.py` | 录制 `04_Media` 的演示视频 · Record the demo clips |
| `requirements.txt`、`requirements-tools.txt` | 打包和测试依赖 · Build and test dependencies |

### 双角色表情对照 · Paired expression measurements

按[本地验证](../CONTRIBUTING.md)准备依赖，在仓库根目录运行下列命令。最后一行可加 `--channel chrome` 使用本机 Chrome。每次选一个新的输出目录。

Install the [test dependencies](../CONTRIBUTING.md) and run from the repository root. Use a fresh output directory each time. Append `--channel chrome` to the last command for an installed Chrome.

```sh
out="$(mktemp -d)"
python3 02_Source/site_capture.py --dist "$out/dist"
python3 02_Source/tracking_tests/measure_expressions.py "$out/dist" "$out/results"
```

两页的「新表情」用同一组正面关键点和表情分数，按 30 Hz 回放。每组先用 90 帧中性脸校准。左右按镜像预览的画面方向。结果包含逐帧 CSV、第 24 帧截图、单眼第 4 帧截图和 `summary.csv`。只测求解与绘制，不接摄像头，也不跑图像识别。

Both trial expression players replay the same frontal landmarks and scores at 30 Hz after 90 neutral frames per case. L/R mean screen left/right in the mirrored preview. The test covers solving and drawing without camera inference. It writes per-frame CSVs, stills at frame 24 (also frame 4 for winks) and `summary.csv`.

| 读数 · Metric | 含义 · Interpretation |
| --- | --- |
| `span`, `sd`, `residualSd` | 眉毛纹理透明度加权中心加整层位移。峰峰值、总体标准差及扣除同相位中性帧后的标准差。· Brow alpha centroid plus layer offset. Range, population SD and SD after subtracting the phase-matched neutral frame. |
| `lift`, `cornerLift`, `openDelta`, `widthDelta` | 末帧相对中性帧的抬眉、嘴角上移、唇缝和嘴宽变化。正面原画单位，遮挡前测量。· Final brow and corner rise, lip gap and width changes against neutral in frontal drawing units before occlusion. |
| `closure`, `peakClosure` | 眼缝取三处均值，按每只眼自己的中性高度换算末帧和最大闭合率。100% 为全闭，负值为睁大。· Final and peak closure from three lid gaps relative to each eye's neutral opening. 100% means shut, negative means wider. |

`still` 保留自然动作，`frozen` 固定绘制时钟，`noise` 给双眉加入 7 Hz、±3 输入像素的正弦扰动。`offsetL/R` 在求解后仅将一侧眉毛上移 8 个单位，单独核对图层方向。

`still` retains idle motion, `frozen` holds the painter clock, and `noise` adds a 7 Hz sine of ±3 input pixels to both brows. `offsetL/R` overrides one brow by 8 units upward after solving to isolate layer routing.
