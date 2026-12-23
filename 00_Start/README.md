# 仓库地图 · Repository map

[中文首页](../README.md)　·　[English home](../README.en.md)　·　[在线体验 / Live demo](https://furinaaa-cancan.github.io/remlab-live2d-studio/)

## 先看哪里 · Where to go

| 想做的事 · Goal | 打开 · Open |
| --- | --- |
| 直接玩 · Try the characters | [桑多涅 Sandrone](https://furinaaa-cancan.github.io/remlab-live2d-studio/) · [哥伦比娅 Columbina](https://furinaaa-cancan.github.io/remlab-live2d-studio/columbina/) · [分层浏览 Layers](https://furinaaa-cancan.github.io/remlab-live2d-studio/layers/) |
| 了解制作过程 · See how it was made | [完整制作记录](Writeup.md) · [Full write-up](Writeup.en.md) · [离线海报 Offline poster](Poster/index.html) |
| 学会操作面板 · Learn the controls | [操作说明 Controls](Controls.md) |
| 改网页或播放器 · Change the site or a player | [构建与验证 Build](Build.md) · [源码说明 Source guide](../02_Source/README.md) |
| 用自己的画做角色 · Turn your own art into a character | [批量制模工作台 Batch workshop](../08_Batch/README.md) |
| 装到桌面 · Run it on the desktop | [桌面版 Desktop app](../06_Desktop/README.md) |
| 提交改动 · Contribute | [提交 PR Contributing](../CONTRIBUTING.md) |

## 文件夹 · Folders

| 位置 · Path | 内容 · Contents |
| --- | --- |
| `00_Start/` | 说明文档、海报和文档配图 · Guides, poster and their figures |
| `01_Player/` | 打包好的播放器。`Live.html` 和 `Columbina.html` 是网页版的来源，`index.html`、`Lookbook.html`、`Motion.html` 可离线打开 · Packed players |
| `02_Source/` | 播放器、网页和海报的源码，以及[全部测试](../02_Source/tracking_tests/) · Source and tests |
| `03_Assets/` | 分层图片、骨架、动作、声音、识别模型和海报素材 · Layers, rig, motion, voice, tracking models and poster art |
| `04_Media/` | 演示和检查视频 · Demo and check videos |
| `05_Artwork/` | 原画、PSD 和分层浏览页 · Original art, PSD files and layer viewers |
| `06_Desktop/` | macOS 和 Windows 桌面版 · Desktop app |
| `07_Promo/` | 宣传片分镜、旁白和封面 · Storyboard, narration and covers |
| `08_Batch/` | 从一张图批量生成角色的工具 · Tools that build characters in batches |
| `09_Face/` | 面部与情绪算法，含训练和测试 · Face and emotion algorithm. 桑多涅的在线播放器里是[试用开关](../09_Face/README.md#网页里的试用版)，默认关闭 · A trial switch in Sandrone's live player, off by default |
| `LICENSES/` | 第三方许可 · Third-party licences |

## 专题文档 · Topic guides

| 文档 · Guide | 说明 · About |
| --- | --- |
| [Tracking.md](Tracking.md) | 面部识别的设计、个人校准和实测 · Face tracking and calibration |
| [HandTracking.md](HandTracking.md) | 双手识别、遮挡处理和复测 · Two-hand tracking |
| [HandFix.md](HandFix.md) | 手套重制、对比页和回退 · Glove repair and comparison |
| [HandPrecision.md](HandPrecision.md) | 拖动精度和指缝 · Dragging precision and finger gaps |
| [FaceTrackingKit.md](FaceTrackingKit.md) | 可单独取用的[面捕模块](FaceTrackingKit.zip) · Standalone face tracking module |

## 哪些是生成的 · Generated files

改左边的文件不会保留，请改右边的来源再重建，命令见 [Build.md](Build.md)。

Edit the source on the right and rebuild. Changes made directly to a generated file are lost.

| 生成的文件 · Generated | 来源 · Source |
| --- | --- |
| 在线网页 · The live site | `site_capture.py --dist`，读取 `Live.html`、`Columbina.html` 和海报源码 |
| `01_Player/Live.html` | `portal.py --hands`，再运行 `site_capture.py --export` |
| `01_Player/Motion.html` | `dance.py`，或只改脚本时用 `restitch.py` |
| `01_Player/index.html`、`Lookbook.html` | `portal.py`，模板在 `01_Player/templates/` |
| `00_Start/Poster/index.html` | `poster_html.py` |
| `00_Start/Poster/Page/`、`Banner.jpg` | `poster_bands.py` |
| `03_Assets/Face/` | `09_Face/工程/site_data.py` |
| `03_Assets/Workflow/` | `workflow_assets.py`、`columbina_poster_assets.py`、`workflow_nine_video.py`、`workflow_system.py`、`site_cards.py` |

`01_Player/Columbina.html` 是验收过的单文件播放器，网页构建时直接读取，仓库里没有它的打包脚本。

`01_Player/Columbina.html` is the approved standalone player. The site reads it as is, and its packing script is not in this repository.
