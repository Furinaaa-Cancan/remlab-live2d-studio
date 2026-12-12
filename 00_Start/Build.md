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

## 导出 · Record

```sh
python3 02_Source/dance_movie.py
python3 02_Source/drag_movie.py
python3 02_Source/compare_wind.py
python3 02_Source/studio_movie.py
```

依次覆盖 `04_Media` 的舞蹈、拖手、风动对照和面板演示视频。风动对照的两侧用同一帧姿态，左边 0%，右边 150%。拖手和面板演示无声。

These commands replace the dance, hand-dragging, wind comparison and Studio clips in `04_Media`. Both sides of the comparison use the same pose and timing, with 0% wind on the left and 150% on the right. The hand-dragging and Studio demos are silent.
