# 桑多涅 · Live2D 互动立绘

[English](README.en.md)　·　[操作指南](00_Start/Controls.md)　·　[面板演示](04_Media/Studio.mp4)　·　[完整舞蹈](04_Media/Sandrone.mp4)

[![左侧是可拖动的桑多涅，右侧是常驻模型参数面板](00_Start/Studio.jpg)](01_Player/index.html)

## 直接打开

下载 [01_Player/index.html](01_Player/index.html) 的原始文件，在支持 WebGL 2 的浏览器里打开。这个 HTML 内嵌模型、舞蹈和音轨，离线可用。桌面端左边是模型，右边是常驻操作面板。窄屏会把面板移到模型下方。

1. 先选「比 V」，拖一只白手套。打开「松手保留位置」后就可以依次摆好双手。点「双手复位」让手臂回到原动作。
2. 拖动脸部转头，或拉动右侧的左右转头、抬头低头和歪头滑杆。展开「面部细节」可调视线、闭眼、嘴巴开合与果冻眼。
3. 把进度拖到开头，点播放。把风力拉到 150%，按住「按住无风」看同一段舞蹈的差别。松开恢复原值。声音默认关闭。

[画册版](01_Player/Lookbook.html) 的控制面板从右上角打开。[动作预览](01_Player/Motion.html) 适合看手势定格和慢放。[分层浏览器](05_Artwork/Layers.html) 可单看原画部件。以上页面都可以单独下载使用。

## 文件索引

| 目录 | 内容 |
| --- | --- |
| [00_Start](00_Start/) | 中英文操作指南与实际页面截图 |
| [01_Player](01_Player/) | 右侧操作面板、画册、动作页及两份可编辑模板 |
| [02_Source](02_Source/) | 四角合成、表情、手臂与手套、风动、页面打包、录制和检查脚本 |
| [03_Assets](03_Assets/) | 立绘分件和坐标、九方向形变数据、动作、手套与独立音频 |
| [04_Media](04_Media/) | [面板演示](04_Media/Studio.mp4)、[60 帧舞蹈](04_Media/Sandrone.mp4)、[鼠标拖手](04_Media/Drag.mp4)、[无风和强风对照](04_Media/Wind.mp4) |
| [05_Artwork](05_Artwork/) | 已选定稿、12 层和 28 层中间稿、[103 个角色部件的 PSD](05_Artwork/Sandrone.psd) 与分层预览 |

## 从源码重建

在仓库根目录运行以下命令。已使用 Python 3.13 验证。执行打包会更新 `01_Player` 中的三个 HTML，修改界面请编辑 `01_Player/templates` 和 `02_Source` 下的源文件。

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r 02_Source/requirements.txt
python3 02_Source/dance.py
python3 02_Source/portal.py
```

[验证与视频导出](00_Start/Build.md) 列出了可选依赖和命令。项目用 WebGL 2 与 Canvas 2D 渲染，直接读取立绘分件与动作数据，无需 Cubism。手套由原动作离线投影成二维轮廓，拖手时保留该帧的指型。领口红宝石随躯干移动，风力不会单独吹动它。

## 素材范围

本仓库是私有角色试作。原画、角色形象和音乐的使用权限分别管理。仓库访问权限不代表素材再发布许可。
