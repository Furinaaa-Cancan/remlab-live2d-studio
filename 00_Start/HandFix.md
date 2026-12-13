# 手部修复 · 本地制作、对比与回退

`hand-fix` 从 Cancan 的 `f870d69` 分出。使用 [构建环境](Build.md)，在仓库根目录运行。帧号从 0 开始，R/L 沿用分件编号。所有判断发生在打包时；播放器仍只读轮廓、金边、遮挡线、袖口遮罩和掌向，没有 3D 数据和新的运行依赖。

![每个手势一行：A 为 Cancan 原版，B 为只做 2D 修复，C 为当前构建](Figures/HandFix.jpg)

上图由 `hand_gallery.py` 从真实播放器截取：同一行共用腕点、取景和缩放。A 是 `f870d69`，B 是只做 2D 修复的 `c02f17b`，C 是当前构建。

## 做了什么

```mermaid
flowchart TD
    A["关节.npz + 手套.npz<br/>只读"] --> B["wrist_stabilize<br/>去掉单帧腕部翻转"]
    B --> C["2D 候选：握拳运动学 + 整手旋转<br/>glove_fist / glove_turn"]
    C --> D{"hand_select：按手、按连续片段判定"}
    D -->|"V·屈肘、翻掌"| E["2D 修复，通过门槛才采用"]
    D -->|"握拳段：2D 穿插多且动捕可信"| F["hand_direct：逐帧 Blender 渲染<br/>用同一帧的关节方向摆手模"]
    D -->|"其余"| G["保持原版"]
    E --> H["glove_pack：矢量轮廓 + 金边 + 遮挡线 + 袖口遮罩"]
    F --> H
    G --> H
    H --> I["播放器：只读矢量路径"]
```

- **2D 修复**（`glove_fist.py`、`glove_turn.py`）：握拳段 410–426 用指骨长度不变的正向运动学，V·屈肘 119–163 和 R 翻掌 316–324 用绕腕刚性旋转。这些关键帧修正只对本片（哈希 `6286be82…`）生效，换一段动捕不会误套。
- **逐帧 3D 握拳**（`hand_direct.py` + `hand_direct_worker.py`）：用带骨骼的现成模型（LibHand），每一帧按这一帧的 20 个关节方向摆手指，用与 2D 手套相同的针孔相机和手腕旋转取景，渲染一次深度、金边和袖口遮罩，再经 `glove_pack` 现有的 `_outline`/`_paths` 转成同一种矢量轮廓。不在帧间插值，不平滑。
- **自动选择**（`hand_select.py`）：只决定每只手每个连续片段用哪个候选，不逐帧切换。

## 直接看效果和对比

```sh
python 02_Source/dance.py --hands-only --hand-report .hand-review/packed.json \
  --hand-model /path/to/LibHand.blend --blender-python /path/to/python-with-bpy
python 02_Source/portal.py
python 02_Source/compare_hands.py          # 默认和 Cancan 的 f870d69 对比
```

打开 `01_Player/HandCompare.html`：左栏是 Cancan 原版 `f870d69`，右栏是当前构建，共用一次动画采样、一条音轨和一个进度条。可用按钮跳到张开、指向、比 V、屈肘、翻掌、收拳、双拳、指缝和结尾握拳，也可用方向键逐帧，并显示该帧哪只手有变化。

- 换基线：`compare_hands.py --base <提交> --label <名字>`。例如 `--base c02f17b` 看「只做 2D」与当前的差别，`--base main` 看和主线的差别。
- 一张图看全部手势：`python 02_Source/hand_gallery.py --out 手势.png`，A/B/C 三列同上图。`--base`、`--plain` 可换两列的基线。

不给 `--hand-model` 时只做 2D 修复。`--hands-only` 复用现有 `Motion.html` 的非手部数据，避免本机重新解码语音改动口型；去掉即全量构建。冷启动渲染约 3 分钟（271 帧，含穿插统计，6 核），之后命中 `.hand-cache/`（忽略提交），不再需要 Blender。

## 自动选择：什么时候用 3D，什么时候保持 2D

默认是 2D。同时满足下面四条的连续握拳片段才改用逐帧 3D：

1. 是握拳：四指伸展比都低（最大 ≤ 0.8、平均 ≤ 0.7，至少连续 5 帧，间隔 ≤ 2 帧并为一段）。张手、指向、比 V 不会进入。
2. 不在已调好的 2D 片段内：与 V·屈肘（119–163）或 R 翻掌（316–324）重叠的握拳段保持 2D（`2d-clip`），这两类 2D 效果更好，也不渲染。
3. 2D 网格确实有缺陷：5 个采样帧的非相邻面片穿插数中位数 ≥ 20（`2d-clean` 否决）。
4. 动作可靠：腕相对二阶差分峰值 ≤ 20 像素（`motion-outlier` 否决），且渲染出的关节与动捕的重投影误差中位数 ≤ 0.45 手大小（`poor-fit` 否决）。

本片结果（残差为重投影误差除以手大小，穿插为 2D 版本的中位数）：

| 片段 | 穿插 | 残差中位 | 选择 |
| --- | ---: | ---: | --- |
| R 0–4 / R 285–291 / R 388–446 / R 453–473 / R 582–618 | 239 / 167 / 161 / 192 / 246 | 0.122 / 0.116 / 0.104 / 0.104 / 0.129 | 3D |
| L 0–5 / L 374–381 / L 390–472 / L 583–627 | 272 / 253 / 193 / 266 | 0.132 / 0.119 / 0.099 / 0.142 | 3D |
| R 163–167、L 114–121 | — | —（未渲染） | 保持 2D，在 V·屈肘内 |

2D 修复指标：R419 穿插 207→74，L 222→45；R153 腕折 40.0°→24.6°，L 77.9°→37.9°；R 315–325 峰值 23.28→14.15 像素；V+屈肘峰值 R 6.64→5.17、L 16.86→12.89。

阈值只是兜底：本片所有渲染段残差都远低于 0.45，没有出现两类之间的空档，阈值没有靠本片校准。换一段舞蹈要重新看对比图。

## 和之前固定角度手模库的区别

之前的做法是只渲染 24 个固定角度，每帧挑最像的再旋转缩放，姿态被量化，握拳外形偏离动捕，结尾握拳拟合差被拒绝。现在改为逐帧用同一帧的关节方向摆姿势，不再有库。旧代码在 `hand_model.py`，已不被任何地方调用，仅为回滚保留，确认后可单独提交删除。

## 局限

- 只有握拳走 3D。张开、指向、比 V、屈肘、翻掌、指缝仍是 2D；LibHand 是通用手型，手偏粗，线条比 2D 重，腕口与袖口的衔接有偏差。
- 3D 与 2D 片段的交界没有过渡，会有一次风格切换（例如 387→388、473→474）。
- 关节方向来自动捕，渲染不会比动捕更准。结尾握拳（R 582–618、L 583–627）动捕本身不稳，3D 只是没有穿插，姿态是否正确要看对比图。
- 310–335 帧的贴脸动作双手缺可靠观测，更好的渲染器无法恢复手指弯曲；R 316–324 仍只做整手旋转。
- 3D 手的指尖、指缝细节少于 Cancan 原版的网格线条。
- 所有阈值只在这一段上校准，未在别的动作数据上验证。
- 使用 LibHand（Marin Saric，CC BY 3.0，不在仓库中，需自备 `.blend`）。发布时按许可署名，报告 `credit` 字段已带署名文字。

## 审核与回退

```sh
python 02_Source/hand_review.py --hand-model /path/to/LibHand.blend --blender-python /path/to/python-with-bpy
# 加 --force-model 可看被拒绝片段套上 3D 后的样子（诊断用）
```

`.hand-review/` 里每个片段一张 PNG：A 原始 2D、B 2D 修复、C 实际采用。`contacts.png` 是各 3D 段中间帧，`report.json` 给出指标。路径是袖口裁切前的示意，最终效果看播放器。

要手动改判，把 `template.json` 复制为 `decisions.json`，保留 `signature`，在 `choices` 中按片段写：

- `"3d:R:388-446": "2d"` 撤回这一段 3D，只影响这一只手这一段；`"model"` 强制采用，包括被 `2d-clip` 挡掉的段。
- `"R:410-426": "original"` / `"mapped"` 控制 2D 双拳修正。

打包时加 `--hand-decisions .hand-review/decisions.json`。代码或数据变了签名失效，会中止而不是悄悄换手。去掉参数恢复自动选择。不要把本机审核结果提交到协作分支。

提交按功能拆开，可单独回滚：2D 修复、渲染器、自动选择、播放器、对比工具互不牵连；回到纯 2D 只需不带 `--hand-model` 重新打包。

## 回归

```sh
python 02_Source/verify_glove_pack.py
python 02_Source/verify_hand_direct.py --hand-model /path/to/LibHand.blend --blender-python /path/to/python-with-bpy
python 02_Source/verify_hand_select.py
python 02_Source/verify_hand_select.py --hand-model /path/to/LibHand.blend --blender-python /path/to/python-with-bpy
python 02_Source/verify_hands.py
python 02_Source/verify_dance.py
python 02_Source/verify_hand_compare.py
python 02_Source/verify_interaction.py
```

后四项沿用原播放器的浏览器测试环境。`verify_hand_direct.py` 检查相机几何、关节重投影、手腕落点以及缓存与冷渲染的字节一致；`verify_hand_select.py` 检查各门槛、单手单段回滚、未知动捕不套用关键帧修正，以及改判后只改动对应帧。同样输入重复构建，三个播放器字节一致。
