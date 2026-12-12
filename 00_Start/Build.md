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

`dance.py` 将 03_Assets 下的分件、九向数据、动作和声音打包为 `01_Player/Motion.html`。`portal.py` 将同一个运行时放进两份模板，输出 `index.html` 和 `Lookbook.html`。只改界面模板时，单独运行最后一条即可。打包会覆盖这三份生成文件。

`dance.py` packs the layers, directional rig, motion and audio in 03_Assets into `01_Player/Motion.html`. Then `portal.py` embeds the same runtime in both templates and writes `index.html` and `Lookbook.html`. For template edits alone, run the last command. The build replaces the generated files.

| 位置 · Location | 修改内容 · Edit here |
| --- | --- |
| `01_Player/templates/Studio.html` | 常驻面板、移动端分组与键盘交互 · Panel, mobile groups and keyboard controls |
| `01_Player/templates/Lookbook.html` | 画册布局 · Lookbook layout |
| `02_Source/dance.js` | 参数范围、时钟和各层渲染 · Parameter ranges, timing and rendering |
| `02_Source/springs.js`, `wind.py`, `airflow.js` | 弹簧、网格权重和顶点偏移 · Springs, mesh weights and displacement |
| `02_Source/expressions.js`, `jaw.py`, `headband.py` | 表情、下巴和头饰 · Expressions, jaw and headband |
| `02_Source/hands_drag.js`, `elbow.js`, `gloves.js` | 拖手、关节和手套 · Hand input, joints and gloves |

## 检查 · Verify

```sh
python3 -m pip install -r 02_Source/requirements-tools.txt
python3 -m playwright install chromium
python3 02_Source/verify_interaction.py
python3 02_Source/verify_dance.py
```

交互测试用 Chromium 检查两个页面的鼠标和模拟触摸。双臂检查遍历 635 帧，分别检测左右臂从肩到手的连通性。手机模拟不能覆盖真实设备的浏览器差异。

The interaction checks use Chromium with mouse and emulated touch on both pages. The arm check inspects shoulder-to-hand continuity on both sides for all 635 frames. Phone emulation cannot cover every device or browser.

## 在线版 · Web build

先完成打包并安装上面的测试依赖和 Chromium。在仓库根目录运行以下命令，输出到一个全新的临时目录。用终端打印的本机地址访问页面，按 Ctrl+C 结束本机预览。

Build the offline player and install the test tools and Chromium above. Run these commands from the repository root. Open the local URL and press Ctrl+C to stop the preview.

```sh
out="$(mktemp -d)"
python3 02_Source/site_build.py "$out"
python3 -m http.server 8080 --bind 127.0.0.1 --directory "$out/dist"
```

[构建脚本](../02_Source/site_build.py)在首页内嵌首帧预览，将无损纹理、网格和手套压进带哈希的模型文件。舞曲和三句语音各自按需加载。首次打开时，检查右侧面板在加载完成后出现，试拖手、播放、按住无风、点播一句再停止。

The [builder](../02_Source/site_build.py) embeds a poster in the page and packs lossless textures, meshes and gloves into a hashed model file. Music and three voice clips load on demand. Check that the controls appear when the poster clears. Test dragging, dance playback, wind suspension and a single spoken line.

### GitHub Pages

[打开互动页](https://furinaaa-cancan.github.io/sandrone-live2d/)　·　[查看发布记录](https://github.com/Furinaaa-Cancan/sandrone-live2d/actions/workflows/pages.yml)

确认 `01_Player/index.html` 已更新并推送到 `main`。在 Actions 选择 **Publish the interactive demo**，点击 **Run workflow**，选择 `main`。工作流先从离线版构建首页、模型和四段音频，再把分层浏览器放到 `layers/`，把 README 使用的七段录屏放到 `media/`。这些资源按链接单独打开。发布后检查拖手、参数、声音、图层切换和视频播放。

Commit the updated offline player to `main` and push. Under Actions, select **Publish the interactive demo** and choose **Run workflow** on `main`. The workflow builds the player, model and four audio clips. It adds the standalone layer viewer under `layers/` and seven README videos under `media/`. They load on separate visits. Check dragging, controls, audio, layer toggles and video playback after deployment.

## 导出 · Record

```sh
python3 02_Source/dance_movie.py
python3 02_Source/drag_movie.py
python3 02_Source/compare_wind.py
python3 02_Source/studio_movie.py
```

依次覆盖 `04_Media` 的舞蹈、拖手、风动对照和面板演示视频。风动对照的两侧用同一帧姿态，左边 0%，右边 150%。拖手和面板演示无声。

These commands replace the dance, hand-dragging, wind comparison and Studio clips in `04_Media`. Both sides of the comparison use the same pose and timing, with 0% wind on the left and 150% on the right. The hand-dragging and Studio demos are silent.
