# 手部修复 · 本地制作与回退

`hand-fix` 从 `f870d69` 分出。使用 [构建环境](Build.md)，在仓库根目录运行。帧号从 0 开始，R/L 沿用分件编号。所有判断发生在打包时；播放器仍只读轮廓、金边、遮挡线、袖口遮罩和掌向，没有 3D 数据和新的运行依赖。

## 直接看效果

```sh
python 02_Source/dance.py --hands-only --hand-report .hand-review/packed.json \
  --hand-model /path/to/LibHand.blend --blender-python /path/to/python-with-bpy
python 02_Source/portal.py
python 02_Source/compare_hands.py
```

打开 `01_Player/HandCompare.html`：左栏是 `f870d69`，右栏是当前构建，共用一次动画采样、一条音轨和一个进度条。不给 `--hand-model` 时只做 2D 修复，结果与未接入手模库时相同。`--hands-only` 复用现有 `Motion.html` 的非手部数据，避免本机重新解码语音改动口型；去掉即全量构建。

## 自动选择：什么时候用 3D，什么时候保持 2D

默认是 2D 描边。同时满足以下条件的连续握拳片段，才改用 3D 手模库：

1. 四指伸展比都低（最大 ≤ 0.8、平均 ≤ 0.7，至少连续 5 帧，间隔 ≤ 2 帧并为一段）。张手、比 V、指向不会进入。
2. 2D 网格确实有缺陷：片段内 5 个采样帧的非相邻面片穿插数中位数 ≥ 20。本片所有握拳段都是 65–272，所以都满足。
3. 动作可靠：腕相对二阶差分峰值 ≤ 20 像素。
4. 手模库能跟上这一段的关节：见下。

按手、按连续片段整段判定，不逐帧切换。判定、指标和原因写入 `--hand-report`。

本片结果（残差为拟合误差除以手大小）：

| 片段 | 残差中位 | 选择 |
| --- | ---: | --- |
| R 0–4 / R 388–446 / R 453–473 | 0.318 / 0.265 / 0.304 | 3D |
| L 0–5 / L 374–381 / L 390–472 | 0.293 / 0.319 / 0.245 | 3D |
| R 163–167 / R 285–291 / R 582–618 | 0.464 / 0.456 / 0.484 | 保持 2D，待审核 |
| L 114–121 / L 583–627 | 0.501 / 0.549 | 保持 2D，待审核 |

两组残差中间有明显空档（0.32～0.45）。阈值 0.38 取在空档里，只是本片的筛选条件，不是通用的解剖标准。换一段舞蹈要重新看这个空档。

## 固定角度的手模库

`hand_model.py` 用一个带骨骼的现成模型（LibHand，Marin Saric，CC BY 3.0，不在仓库中，需自备 `.blend`；发布时按许可署名）。不新建模型，不改动模型网格和权重。

- 姿势：握拳，两档放松量（0°、6°）。
- 视角：偏航 −12/0/12/24° × 俯仰 0/12/24°，共 12 个固定角度。
- 一次渲染：24 个库条目由 Blender 离线渲出深度、金边和袖口遮罩，经现有的 `_outline`/`_paths` 转成同一种矢量轮廓，缓存在 `.hand-cache/`（忽略提交）。以后构建不再需要 Blender。
- 每帧选择：以腕为中心，对全部 20 个关节点做二维旋转加缩放（Procrustes）拟合，选误差最小的库条目，再用 Viterbi 压住来回跳变。面内旋转和缩放直接作用在矢量路径上。

本片被采用的 3D 段各只用了一个固定角度。库里只有握拳，所以其他手势一律不走 3D。

## 局限

- 只有握拳进库。比 V、屈肘、翻掌和指缝仍是 2D；直渲 V 在 L 手出现过明显异常，因此不做。
- 3D 与 2D 片段的交界没有过渡，会有一次风格切换（例如 387→388、473→474）。
- R 582–618 和 L 583–627 的结尾握拳与库拟合差，保持 2D，但原有穿插还在，已标记待审核。
- 310–335 帧的贴脸动作双手缺可靠观测，更好的渲染器无法恢复手指弯曲；R 316–324 仍只做整手旋转。
- 阈值全部在这一段上校准，未在别的动作数据上验证。

## 审核与回退

```sh
python 02_Source/hand_review.py --hand-model /path/to/LibHand.blend --blender-python /path/to/python-with-bpy
# 加 --force-model 可看被拒绝片段套上 3D 后的样子（诊断用）
```

`.hand-review/` 里每个片段一张 PNG：A 原始 2D、B 2D 修复、C 实际采用。`contacts.png` 是各 3D 段中间帧，`report.json` 给出指标。路径是袖口裁切前的示意，最终效果看播放器。

要手动改判，把 `template.json` 复制为 `decisions.json`，保留 `signature`，在 `choices` 中按片段写：

- `"3d:R:388-446": "2d"` 撤回这一段 3D，只影响这一只手这一段；`"model"` 强制采用（库跟不上的帧会报错）。
- `"R:410-426": "original"` / `"mapped"` 控制 2D 双拳修正。

打包时加 `--hand-decisions .hand-review/decisions.json`。代码或数据变了签名失效，会中止而不是悄悄换手。去掉参数恢复自动选择。不要把本机审核结果提交到协作分支。

## 回归

```sh
python 02_Source/verify_glove_pack.py
python 02_Source/verify_hand_select.py
python 02_Source/verify_hand_select.py --hand-model /path/to/LibHand.blend --blender-python /path/to/python-with-bpy
python 02_Source/verify_hands.py
python 02_Source/verify_dance.py
python 02_Source/verify_hand_compare.py
python 02_Source/verify_interaction.py
```

后四项沿用原播放器的浏览器测试环境。对照及关节回归断言针对默认选择，故意撤回片段后请先恢复默认再跑。
