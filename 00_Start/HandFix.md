# 手部修复 · 本地制作与回退

`hand-fix` 从 `f870d69` 分出。使用 [构建环境](Build.md)，在仓库根目录运行。帧号从 0 开始，R/L 沿用分件编号。所有修改发生在打包时；播放器仍只读轮廓、金边、遮挡线、袖口遮罩和掌向。不要把审核目录打进播放器。

## 直接看效果

```sh
python 02_Source/dance.py --hands-only --hand-report .hand-review/packed.json
python 02_Source/portal.py
python 02_Source/compare_hands.py
```

打开 `01_Player/HandCompare.html`。左栏读取 Git 中 `f870d69` 的手套，右栏读取当前 `index.html`。共用一次动画采样、一条音轨和一个进度条。可切全景、R 手或 L 手，左右箭头逐帧。对照页只在本地生成。`--hands-only` 要求已有同一段动作的 `Motion.html`，复用非手部数据，避免本机重新解码语音而改动口型。去掉此参数即常规全量构建。

## 决策与局限

- `hand_pose_library.py` 用四指的三维弦长/骨长比粗分张手、指向、比 V 和握拳。只有双拳提供逐指三维方向参考；其余修正是本段表演的绕腕旋转，**不是**一套能自动重建任意舞蹈的解剖模型。换关节轨道后不沿用这些关键帧。
- `hand_select.py` 在稳定腕带之后按单手、连续片段评估候选。比较两端接缝在内的腕相对二阶差分峰值（源像素）、关键帧腕折角和握拳网格相交面片对。峰值不能超过原来的 1.1 倍与 7 中较大者。屈肘要求角度减小超过 10°，翻掌要求峰值低于原值的 65%，双拳要求交叉对数减半以上。阈值是本片筛选条件，不是生理限制。
- 119–163 是比 V 到屈肘的连续动作；R316–324 只转整手，319 留原样；410–426 双手分别决策，指节按原骨长做正向运动学。310–335 双手缺乏可靠观测，不能证明修正还原了真实手指弯曲。
- 其他位置峰值超过 20 或腕折角超过 100°，合并为待看片段，默认留原姿态。快动作也会触发，不据此强制平滑。`original` 表示回到腕带稳定后的原姿态，仍用当前描边；要逐像素对比历史版本请用左栏。

## 可选：审核与复用

```sh
python 02_Source/hand_review.py
# 如需第三栏，改用下面这一条；参数是另一个装有 bpy 4.5 和 NumPy 的 Python
python 02_Source/hand_review.py --blender-python ../.venv-blender/bin/python
```

`.hand-review/` 下的 `report.json` 列出每只手的指标、自动选择和原因。PNG 每行同一帧，A 为原姿态，B 为映射，C 为 Blender 高采样后再描边。只有异常提示而无修复候选时仅显示 A。这是袖口裁切前的路径示意，最终效果看播放器。

只有映射后仍有穿插的双拳片段进入可选渲染（本片 34 个手部画面）。Cycles 使用已有手套网格和原投影，以 1.5 倍线性采样输出材质与深度，再复用原有矢量描边。不会更换手模、补回遮挡的观测或消除网格穿插。整段须保持轮廓环数、内部线条有无一致，轮廓与金边的异或面积分别小于原手套面积的 2.5% 和 1.5%。通过仅表示可供选择，不表示更自然。

1. 将 `template.json` 复制为同目录 `decisions.json`，保留 `signature`。在 `choices` 中按片段写选择，例如 `"R:410-426": "original"` 只撤回 R 手双拳；`"mapped"` 指定映射。未指定的仍自动选择。
2. 若决定采用第三栏，把该片段 `approval` 的完整 `blender:…` 字符串填作选择值，同时保留对应 `.npz`。数据、代码或缓存不匹配会中止打包，不会静默换手。重新审核不会覆盖 `decisions.json`。
3. 重打包时加上 `--hand-decisions .hand-review/decisions.json`，再运行 `portal.py` 和 `compare_hands.py`。不需要再次运行 Blender。去掉参数重建即恢复默认。不要把本机审核结果提交到协作分支。

## 默认结果回归

```sh
python 02_Source/verify_glove_pack.py
python 02_Source/verify_hand_select.py
# 已生成三栏候选时，可改跑上一条的扩展版：
python 02_Source/verify_hand_select.py --review .hand-review
python 02_Source/verify_hands.py
python 02_Source/verify_dance.py
python 02_Source/verify_hand_compare.py
python 02_Source/verify_interaction.py
```

最后四项沿用原播放器的浏览器测试环境。对照及关节回归断言针对默认选择，故意撤回片段后请先恢复默认再跑整套测试。
