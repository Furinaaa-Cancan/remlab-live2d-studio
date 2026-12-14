<p align="center"><strong>简体中文</strong> · <a href="README.en.md">English</a> · <a href="LICENSE.md">仅限非商用</a></p>

<h1 align="center">REM Lab · Live2D</h1>

<p align="center"><a href="https://furinaaa-cancan.github.io/remlab-live2d-studio/#workflow"><img src="00_Start/Poster/Banner.jpg" width="100%" alt="Poster title: From a Single Illustration to a 104-Layer Real-Time Character, © 2026 REM Lab"></a></p>

<p align="center"><b>从一张原画到 104 层实时角色</b><br>Tabbit 操作 Google Flow 拆分图层 · Nano Banana 3 补画遮挡区域 · Python 精拆与重建 · 九向网格与四角合成</p>

<p align="center"><a href="https://furinaaa-cancan.github.io/remlab-live2d-studio/"><strong>实时捕捉 ↗</strong></a> &nbsp;·&nbsp; <a href="https://furinaaa-cancan.github.io/remlab-live2d-studio/#workflow">在线海报 ↗</a> &nbsp;·&nbsp; <a href="https://furinaaa-cancan.github.io/remlab-live2d-studio/layers/">分层浏览 ↗</a> &nbsp;·&nbsp; <a href="https://github.com/Furinaaa-Cancan/remlab-live2d-studio/raw/refs/heads/main/01_Player/Live.html">下载实时版 HTML</a></p>

<p align="center"><a href="#摘要">摘要</a> &nbsp;·&nbsp; <a href="#0-方法总览">方法</a> &nbsp;·&nbsp; <a href="#2-tabbit--google-flow七次剪刀5--12-层">拆分</a> &nbsp;·&nbsp; <a href="#4-nano-banana-3-补画颈部">补画</a> &nbsp;·&nbsp; <a href="#6-python-精拆与重建15--28--103--1">精拆</a> &nbsp;·&nbsp; <a href="#7-九向网格与四角合成">九向</a> &nbsp;·&nbsp; <a href="#8-物理表情与实时驱动">实时驱动</a> &nbsp;·&nbsp; <a href="#复现与验证">复现</a> &nbsp;·&nbsp; <a href="#关于-rem-lab">REM Lab</a></p>

<p align="center"><a href="00_Start/Poster/Fig01_Overview_zh.jpg"><img src="00_Start/Poster/Fig01_Overview_zh.jpg" width="100%" alt="角色分层的爆炸视图，八个阶段：原画、Flow 初次提取 5 层、七次剪刀 12 层、双眼二次拆分 15 层、Python 精拆 28 层、103 个部件按组分开、全部部件按 PSD 顺序排列、合回 104 层"></a></p>

**图 1　角色分层的爆炸视图。** 截自在线海报，由 WebGL 2 实时渲染；每个贴图四边形都是第一版的原始图层，按画布坐标摆放。**a** 原画；**b** Flow 初次提取的 5 层；**c** 七次剪刀操作后的 12 层；**d** 双眼二次拆分后的 15 层；**e** 28 个精拆层；**f** 按组分开的 103 个部件；**g** 按 PSD 顺序排列的全部部件，每件连线回到它在角色上的位置；**h** 重新合成的 104 层。

## 摘要

本项目给出一条流程：把 Codex 生成的一张正面原画转换为 **103 个可独立运动的部件**和 1 层背景，并在浏览器中由 WebGL 2 实时渲染。图层拆分在云端完成：Tabbit 逐步操作 Google Flow 的 Image Extract 工具，每轮只拆一个图层，并记录每个透明部件及其坐标与层序。原画中被遮挡的区域，即颈部、后脑、闭眼与张口，由 Nano Banana 3 补画，并且只通过遮罩合成回去。本地 Python 处理在这些结果就绪之后才开始：精拆部件，检查运动时露出的区域，并构建带四角合成的九向网格。

| **7** | **15** | **3** | **103 + 1** | **9** | **0** |
| :---: | :---: | :---: | :---: | :---: | :---: |
| Flow 剪刀操作<br>5 → 12 层 | 参照层<br>双眼拆成 4 层 | NB3 补画<br>颈部、后脑、眼与嘴 | PSD 图层<br>正面可见 94 个 | 采样方向<br>每件 9 组同拓扑顶点 | 正面合成差异（px）<br>15 → 28 → 104 |

**主要贡献**

- **云端拆分，本地精修。** Flow 返回的部件在遮挡处仍保留素材；NB3 只补画部件移动后真正露出的像素。
- **每一步都可复核。** 每次剪刀操作都附带原位清单，每次替换都与正面合成比对。
- **九向采样与四角修正。** 斜角姿态单独采样并修正，而不是用水平与竖直位移相加来近似。

## 0 方法总览

| 步骤 | 做法 | 工具 | 结果 | 章节 |
| :---: | --- | --- | ---: | :---: |
| 01 | **Codex 原画**：v04 主播立绘，1122 × 1402 | Codex | 1 张图 | [§1](#1-原画与工作画布) |
| 02 | **Google Flow Image Extract**：由 Tabbit 操作，七次剪刀 | Tabbit | 12 层 | [§2](#2-tabbit--google-flow七次剪刀5--12-层) |
| 03 | **双眼二次拆分**：只送透明双眼层，12 − 1 + 4 | Flow | 15 层 | [§3](#3-双眼二次拆分12--15-层) |
| 04 | **Nano Banana 3 补画**：颈部、后脑、眼与嘴，遮罩合成 | NB3 | 3 处 | [§4](#4-nano-banana-3-补画颈部) [§5](#5-nano-banana-3-补画后脑与表情) |
| 05 | **Python 精拆**：15 → 28 → 103 个部件 + 背景 | Python | 104 层 | [§6](#6-python-精拆与重建15--28--103--1) |
| 06 | **九向网格 + 四角合成**：蕾姆 v34 几何，斜角单独采样 | Python | 9 个方向 | [§7](#7-九向网格与四角合成) |
| 07 | **物理 · 表情 · 骨骼**：作用于同一组 103 个部件 | WebGL 2 | 9 个替换件 | [§8](#8-物理表情与实时驱动) |
| 08 | **实时渲染 · 单文件 HTML**：本机面部与手部跟随 | WebGL 2 | 60 fps | [§8](#8-物理表情与实时驱动) |

想复用到新角色，可以按 01 到 08 依次进行。脚本从[已拆好的分件和坐标](03_Assets/Layers/)开始打包。新角色需要重新拆图、补画和校准网格，当前流程没有导出 Cubism 模型（`.moc3`）的步骤。 每节末尾的「做法细节」可以展开查看具体操作。

## 1 原画与工作画布

<p align="center"><a href="00_Start/Poster/Fig02_Canvas.jpg"><img src="00_Start/Poster/Fig02_Canvas.jpg" width="440" alt="v04 原画叠加 Flow 工作画布坐标网格"></a></p>

**图 2　选定的 v04 原画与 Flow 工作画布坐标系。** 原点在左上角，x 向右、y 向下；之后所有遮罩、位移和配准都在这个坐标系中表示。

| 原画 | SHA-256 | 画布 | 左 / 右 |
| --- | --- | --- | --- |
| 1122 × 1402 PNG | `ee2dddad54e8…` | 960 × 1200，Flow 返回 | 按观看者方向，“左”指角色右侧 |

## 2 Tabbit × Google Flow：七次剪刀，5 → 12 层

Tabbit 把原画上传到一个未用过的 Image Extract 工具，Flow 先返回 **5 层**。之后每轮只选 **一个** 图层并点剪刀；生成完全结束后原位导出，并核对“新增两层、减少一层”。第七轮后剩 12 层，剪刀不可再用。每次付费操作都单独确认。

<p align="center"><a href="00_Start/Poster/Fig03_FlowRounds.jpg"><img src="00_Start/Poster/Fig03_FlowRounds.jpg" width="100%" alt="第 3 轮：左为从前到后分开的 Flow 图层，右为 Tabbit 的操作记录"></a></p>

**图 3　七次剪刀操作的逐轮回放（此处为第 3 轮）。** 左：当前 Flow 图层从前到后分开，红色为本轮选中的图层；右：每轮的操作与回执。图层名中的 “Front”“Back” 是 Flow 给两个新子层起的名字。

<p align="center"><a href="00_Start/Poster/Fig04_SplitTree.jpg"><img src="00_Start/Poster/Fig04_SplitTree.jpg" width="100%" alt="5 层到 12 层的拆分树"></a></p>

**图 4　拆分树。** 每个缩略图都按该层在整张画布上的位置显示，圆圈中的数字是剪刀操作的实际顺序；虚线框的中间层由两个子层合成显示，红色为第 3 轮。

> **操作约定**　只选一个图层再点剪刀 · 生成完全结束后再原位导出 · 核对新增两层、减少一层，否则停止 · 每次付费操作单独确认
>
> **人工调层序（12 层）**　Flow 原生顺序末尾为 09 脸底、10 颈肩、11 身体、12 背景，颈部挡住了服装的黑色颈饰和金坠。改为 **09 → 11 → 10 → 12** 后改动 20,856 px，与 12 层 PSD 一致（0 px）。Flow 自己的清单保持原样。

<details>
<summary>做法细节 · 经 Tabbit 把定稿送进 Google Flow</summary>

这次用 Tabbit 操作浏览器，在 Google Flow 的 **Image Extract** 上传定稿，另在图片编辑器用 **Nano Banana 3（NB3）** 生成局部参考。所有位置都按工作画布左上角计，左右按观看者方向。换图时先记下实际画布尺寸。

1. 首次提取后保存头饰、头发、脸颈、身体服装、背景五张透明裁片。每张都记下文件名、左上角 x 和 y、宽高、缩放、不透明度和从前到后的层序。这样重新装配时，紧裁的发带也能落回原处。
2. 选中脸颈点剪刀，分成五官与空白脸颈。再从五官分出双眼，把余下部分拆成腮红与眉鼻嘴。空白脸颈拆成含耳脸底和颈肩。此时一共做了四次二分。
3. 拆头发，再选仍含主体头发的一层继续拆，得到短发含刘海、两侧长发、红带与碎发。头饰再拆一次，分出白金头饰和两根红带。每步看缩略图选下一层。此次七次二分后页面提示「Maximum of 12 layers reached」。
4. 按原位叠回，检查发丝高光、两套红带、黑颈饰与金坠。将身体服装向前移一层，放在脸底与颈肩之间，颈饰才完整。12 层 PSD 保存的是调整后的顺序。

</details>

## 3 双眼二次拆分：12 → 15 层

在同一项目中另建一个独立的工具副本，只上传透明双眼层（原第 06 层，原点 (333, 378)，299 × 72）。Flow 返回四张透明图，每张仍含双眼；用 Lanczos 重采样后放回双眼原来的原点。

<p align="center"><a href="00_Start/Poster/Fig05_Eyes.jpg"><img src="00_Start/Poster/Fig05_Eyes.jpg" width="720" alt="四层眼睛从前到后分开：睫线、高光、虹膜与瞳孔、眼白"></a></p>

**图 5　四层眼睛分开再合回。** 标签为 Flow 返回的原始裁切尺寸。

**表 1　四层眼睛的尺寸与放置位置**

| 从前到后 | Flow 原始 | 放置 | 原点 |
| --- | ---: | ---: | ---: |
| 睫线 | 1023 × 234 | 293 × 67 | (336, 380) |
| 高光 | 669 × 145 | 192 × 41 | (385, 401) |
| 虹膜与瞳孔 | 705 × 193 | 202 × 55 | (382, 390) |
| 眼白 | 1044 × 252 | 299 × 72 | (333, 378) |

替换双眼改动 8,810 px；从这一版起，以它作为正面一致性的基准。

<details>
<summary>做法细节 · 把双眼单独送回 Flow，再在本地分左右</summary>

在同一项目选「更多选项 → 改编工具」建立独立的 Image Extract 副本。此次直接另开原工具标签页仍会恢复那 12 层。上传原第 06 层的透明双眼 PNG，保留它在主画布的原框 **(333, 378)，299 × 72 px**。

将新出的四张图统一对回这个框，从前到后放置上下眼线与睫毛、高光、虹膜与瞳孔、眼白。每张仍含双眼。关闭原双眼层，所以参照为 **12 − 1 + 4 = 15 层**。检查虹膜颜色和眼缘，二次生成已有细微变化。

本地沿透明间隙拆左右眼、上下眼线、眉、腮红、长发和飘带，再把鼻尖和闭口线分开。半透明碎点随最近的部件保留。检查时先单独合回每个来源层，比较全图 alpha 和非透明像素的 RGBA，避免漏掉睫毛边缘。

</details>

## 4 Nano Banana 3 补画：颈部

脸底在下巴处结束，抬头时颈部上方会露出透明区域。先把整组头部移开，看清缺口，再让 Nano Banana 3 **只在缺口里续画**。生成图从不整张使用，只保留遮罩内的像素，放在原颈肩之后。

<table>
<tr>
<td width="38%" valign="top"><a href="00_Start/Poster/Fig06_NeckGap.jpg"><img src="00_Start/Poster/Fig06_NeckGap.jpg" width="100%" alt="头部上移 20 px，左为只换颈部，右为 NB3 补画后"></a></td>
<td width="62%" valign="top"><a href="00_Start/Poster/Fig07_NeckSteps.jpg"><img src="00_Start/Poster/Fig07_NeckSteps.jpg" width="100%" alt="补颈四步"></a><br><a href="00_Start/Poster/Fig08_Jaw.jpg"><img src="00_Start/Poster/Fig08_Jaw.jpg" width="100%" alt="下巴线跟随脸部"></a></td>
</tr>
</table>

**图 6　头部上移 20 px 后露出的缺口。** 品红色为颈部变成完全透明、会露出背景的像素：只用 Flow 颈部时 1,494 px，换入 NB3 补画后为 0。原记录中只换颈部时，上移 20 px、左移 16 px、右移 16 px 分别多遮住 1,495、105、77 px。

**图 7　补颈四步。** (1) 裁出原颈部周围 320 px 方块；(2) 把被脸底完全盖住的上颈和 V 形缺口涂绿；(3) NB3 续出肤色、明暗和颈部线条，输出 2048 px；(4) 只保留绿色遮罩内的部分，颈肩层改动 4,313 px。NB3 的输出只是缺口内的颜色来源，锁骨和颈宽保持原画。

**图 8　下巴线跟随脸部。** 只换颈部时，旧的 V 形线留在原地，身体层上还有一段深色下巴线。把 487 个身体像素移回脸底，并把脸底、颈肩和身体三层一起替换后，正面合成差 0 px，下巴线随脸移动。

<details>
<summary>做法细节 · 用 NB3 补画颈部，将下颌轮廓移回脸底</summary>

隐藏脸底后，颈肩上沿能看到一个贴着下巴的 V 形缺口。以下是当时给图片编辑器的任务要点，供按自己的图调整。

1. 裁出颈肩，将脸底完全遮住的上颈与缺口涂绿，保留两侧皮肤、轮廓和锁骨作参照。让 NB3 用连续暖肤色替换绿色，续接两侧细线，保留颈宽、位置、锁骨和柔和的颌下阴影。
2. 将返回的 2048 × 2048 图对齐，只取缺口处的新像素，放在原颈肩后并限制在正面脸底完全不透明的范围。修订第 10 层为 279 × 187 px，原点 (343, 510)。
3. 固定衣身、颈肩和背景，头部上移 20 px。补片填住了原先露底的 1,495 个像素，衣服上却还留着一条 V 形深线。把旧线从第 11 层衣身移回第 09 层脸底，三层配套换入，再向左右各移 16 px 看是否重影。

重开 28 层 PSD，按原顺序以 8 位 RGBA 合成。制作时记录的中性位与替换双眼后的 15 层参照相比，1,152,000 个像素中差异为 0。此处基准是 Flow 工作画布，原始定稿的尺寸和部分笔触已有变化。

</details>

## 5 Nano Banana 3 补画：后脑与表情

去掉脸以后，后脑中间原本是背景。Flow 返回的内发纹理按遮罩映射成 #101–103 三层。闭眼和张口各用一张 NB3 参考图：缩到 720 px 并排除改动区域，用 SIFT 特征和 RANSAC 匹配，在 1440 px 上配准，只截取两眼角或两嘴角之间的区域。

<p align="center"><a href="00_Start/Poster/Fig09_BackHair.jpg"><img src="00_Start/Poster/Fig09_BackHair.jpg" width="520" alt="去掉脸后的后脑，左为无后脑底，右为加入 101–103"></a></p>

**图 9　去掉脸以后的后脑（只看头发与头饰层）。** 左半为无后脑底，右半加入 #101–103；下方为 Flow 内发纹理与按发型得到的遮罩。原记录中脸组左移 32 px、右移 32 px、上移 20 px 时，后发分别多遮住 1,675、1,619、2,093 个原本接近透明的像素。

<p align="center"><a href="00_Start/Poster/Fig10_Expressions.jpg"><img src="00_Start/Poster/Fig10_Expressions.jpg" width="720" alt="NB3 闭眼与张口参考经配准裁切成替换件"></a></p>

**图 10　闭眼与张口。** NB3 参考图经配准与裁切成为替换件：闭眼 #036–039 替换睁眼 #040–053，张口 #058–062 替换 #057。原先被遮住的地方补上皮肤、虹膜底色或口腔颜色。

## 6 Python 精拆与重建：15 → 28 → 103 + 1

**15 → 28：** 透明连通域把左右、上下分开；零散的半透明像素按距离归到最近的部件，画布坐标保持不变。全部 1,152,000 个像素的差异为 0。**28 → 103：** 分割线沿分缝、发卷和交叠边界走；发根固定；被上层盖住的头顶和耳后向外延伸，掀起一缕头发时下面仍是对得上的纹理。合并后逐件读回名称、可见性、位置、尺寸和 RGBA 并核对。

<p align="center"><a href="00_Start/Poster/Fig11_Sankey.jpg"><img src="00_Start/Poster/Fig11_Sankey.jpg" width="100%" alt="15 层到 28 层再到 103 个部件的去向"></a></p>

**图 11　各阶段图层的去向。** 色带宽度与部件数成正比，颜色对应最终四组。脸与五官从 17 件（双眼 10 件、其他五官 7 件）增加到 33 件。

<p align="center"><a href="00_Start/Figures/Atlas.jpg"><img src="00_Start/Figures/Atlas.jpg" width="100%" alt="全部 103 个部件，编号 001 至 103，红线标出九个替换件"></a></p>

**图 12　全部 103 个部件，按 PSD 顺序编号。** 红线标出默认隐藏的 9 个替换件（闭眼 036–039、张口 058–062）；正面显示 94 个部件，另有 1 层背景。对照[图层编号和坐标](03_Assets/Layers/图层与坐标.json)。

| 部件 | 编号 | 总数 | 默认显示 |
| --- | :---: | ---: | ---: |
| 头发与头饰 | 001–035 | 35 | 35 |
| 脸与五官 | 036–068 | 33 | 24 |
| 肩袖与服装 | 069–099 | 31 | 31 |
| 颈部与后发 | 100–103 | 4 | 4 |
| **角色合计** | **001–103** | **103** | **94** |

<p align="center"><a href="00_Start/Poster/Fig13_Explorer.jpg"><img src="00_Start/Poster/Fig13_Explorer.jpg" width="100%" alt="28 到 103 逐层拆解：服装与身体拆成 31 件"></a></p>

**图 13　28 → 103 逐层拆解（此处为“服装与身体”，31 件）。** 在线海报中可以选择 27 个精拆层中的任意一个：它在淡色剪影上以金色高亮，拆出的部件编号、加框并连线回原位；“+”收录由 NB3 或 Flow 补画、而不是剪出来的 12 个部件。

[打开分层浏览器 ↗](https://furinaaa-cancan.github.io/remlab-live2d-studio/layers/)　试试「闭眼」「张口」和「查看后发」。搜索「刘海」后点「单看」，可以单独检查一束头发。

<details>
<summary>做法细节 · 拆分可动部件，补齐遮挡处的纹理</summary>

- **眼和嘴**　用 NB3 另出闭眼、张口参考，对齐原眼角与嘴角，只截局部。闭眼拆成两侧睫线与眼皮褶影共 4 件，张口拆上唇缘、下唇缘、上齿、舌面、口腔底共 5 件。在 PSD 里分别切换睁眼与闭眼、闭口与张口。
- **头发和衣服**　沿发流、衣片分缝和遮挡边界细分，把两套重叠红带整理成主带和分叉尾。后脑取自 Flow 第一次生成的内发纹理，沿原发型重排，补到耳后与下颌之间。第二次后视图请求未成功。移开白结、吊坠和腰绳，用相邻衣色补齐底面。
- **验收**　移开脸组左右各 32 px、向上 20 px 看耳后和颈侧。将头饰和发束向四方移动 2、4、6 px 检查裂缝。制作时共做了 372 次小位移检查。默认合成带背景与 28 层工作稿逐像素一致，大幅动作需另查。

[图层与坐标.json](03_Assets/Layers/图层与坐标.json) 收录 103 张紧裁 PNG，头发与头饰 35、脸与五官 33、肩袖与服装 31、颈部与后发 4。正面默认显示 94 张，隐藏闭眼 036–039 和张口 058–062。背景只在 PSD 中另计。清单第一项在最前，合成时倒序粘贴。

</details>

## 7 九向网格与四角合成

几何迁移自蕾姆 v34：X、Y 各取 −30、0、+30，共九个姿态。位移相对正面测量，并在各五官的局部坐标中拟合（鼻尖整体平移；眉、眼、嘴再加一阶形变；耳朵加二阶项）。每个可动部件因此得到 **九组同拓扑的 XY 顶点**，UV 仍来自桑多涅的分件。

<p align="center"><a href="00_Start/Figures/Nine.jpg"><img src="00_Start/Figures/Nine.jpg" width="100%" alt="横转与俯仰各取三个角度的九向对照"></a></p>

**图 14　九个采样方向的实际渲染。** X、Y 为模型参数；X 为正时头转向画面右侧，Y 为正时抬头。向右上方拖动时，播放器混合正面、正右、正上和右上四个姿态。[看 8 秒录屏](07_Promo/03_Preview/Nine.mp4)

```math
P = C + a\,(H - C) + b\,(V - C) + ab\,(D - H - V + C)
```

在当前象限中，C 为正面，H 为水平端，V 为竖直端，D 为采样的斜角；a、b 为两个参数的绝对值除以 30。最后一项只在斜向起作用：纯转头、纯俯仰和正面时为零，两轴都到端点时正好到达采样的 D。

<table>
<tr>
<td width="58%" valign="top">

**表 2　右上角的位移**（px，图像 y 轴向下）

| 中间网格顶点 | 水平 | 竖直 | 与相加之差 |
| --- | ---: | ---: | ---: |
| 脸轮廓 | +24.63 | −20.11 | +0.70 |
| 画面左眼（角色右眼） | +34.21 | −25.76 | **−3.60** |
| 画面右眼（角色左眼） | +26.38 | −16.55 | **+5.45** |
| 鼻尖 | +41.67 | −30.67 | +0.71 |
| 微笑 | +39.08 | −29.58 | +0.97 |

</td>
<td width="42%" valign="top"><a href="00_Start/Poster/Fig15_CornerBlend.jpg"><img src="00_Start/Poster/Fig15_CornerBlend.jpg" width="100%" alt="四角合成示意"></a></td>
</tr>
</table>

**图 15　四角合成示意（a = 0.70，b = 0.60）。** 灰色为水平与竖直位移相加，红色为四角合成，红线段对应 ab 项。右上角两眼的竖直位移相差约 9.21 px，正由这一项补上。

<details>
<summary>做法细节 · 从眨眼转头做到九方向和风动</summary>

先用正面分件试眨眼与转头，再把早期蕾姆 34 版的九向几何位移按桑多涅的脸宽、五官中心重新对齐。桑多涅的纹理来自上面的分件。[registration.json](03_Assets/Rig/registration.json) 与 [face.npz](03_Assets/Rig/face.npz) 保存当前角色的配准和位移数据。

- [transfer.py](02_Source/transfer.py) 用 X、Y 各取 −30、0、+30 的九个位置生成网格，正 X 向画面右，正 Y 抬头。[dance.js](02_Source/dance.js) 在每个象限由正面、水平、竖直和斜角四个姿态插值。依次检查九个定点，再拖过两点之间，观察远眼收窄与两眼高低差。
- [jaw.py](02_Source/jaw.py) 从脸部透明边缘取轮廓，修正俯仰时的下颌弧线。[headband.py](02_Source/headband.py) 按发箍弧面投影，让发缝、鬓发和红带根部跟住头饰。抬头时再看颈影和后发是否接上。
- [wind.py](02_Source/wind.py) 分配顶点权重，[springs.js](02_Source/springs.js) 按 120 Hz 计算回弹，[airflow.js](02_Source/airflow.js) 把偏移施加到发丝、带子和衣料。先将风力置零看松手后的惯性，再恢复风力。领口红宝石应随躯干走。

</details>

## 8 物理、表情与实时驱动

头发物理、表情、口型和骨骼动作都作用在这 103 个部件上，由 WebGL 2 在浏览器中实时渲染，并打包成单个 HTML 文件。在线页面顶部的控制面板就是最终应用：跟随识别完全在本机运行，摄像头画面不会上传。

<p align="center"><a href="00_Start/Studio.jpg"><img src="00_Start/Studio.jpg" width="100%" alt="在线控制面板：左侧是可拖动的立绘，右侧为风动、头部、面部、动作和表情面板"></a></p>

**图 16　在线控制面板。** 左侧为可拖动的立绘，右侧为风动、头部、面部、动作和表情面板；手机竖屏时面板在人物下方。

**实时捕捉**　点「开启摄像头」，面对镜头，让双肩入镜约 1.5 秒。左侧只显示骨架和轮廓。识别在浏览器内完成，摄像头画面不会上传，麦克风默认关闭。[手部与身体跟随](00_Start/HandTracking.md) · [五官定位与校准](00_Start/Tracking.md)

**拖脸转头，拖白手套摆姿势。** 打开「松手保留位置」，就能先后摆好两只手。手机竖屏时，控制面板在人物下方。[查看操作指南](00_Start/Controls.md) · [看面板录屏](04_Media/Studio.mp4)

<p align="center"><a href="00_Start/Figures/Vision.jpg"><img src="00_Start/Figures/Vision.jpg" width="100%" alt="实时识别算法组图：识别流程、面部七个表情通道、食指关节角度、贴脸与脑后遮挡、上半身跟随、袖子与长发的前后关系"></a></p>

**图 17　从摄像头关键点到角色。** **a** 面部、手部和姿态三个 MediaPipe 模型都在浏览器里运行，画面不上传。**b** 面部 478 个关键点换算成左右眼开合、左右眉、两侧嘴角和唇部开合 7 个通道，角色上的 70 个对应点绑定在五官图层上，随九向网格和表情移动。**c** 每只手 21 个点，按掌面算出每节手指的弯曲，图中食指中节从 26.6° 弯到 90.1° 再松开。**d** 指尖贴脸时按角色实际画出的指尖校正位置，同侧眼睛眯起、腮红加深。手绕到脑后时，整条手臂画到前发和脸的后面。合十时两只手沿掌缘对齐。**e** 左边身体固定，右边按双肩和髋部跟随。**f** 举手、垂手和摆臂时，袖子与长发按肘高和手腕方向重排前后。组图截自[检查视频](04_Media/)，都是已录关键点的回放，不含真人画面。

| 环节 | 做法 | 代码 |
| --- | --- | --- |
| 面部 | Face Landmarker 输出 478 点。五步个人校准记下本人的闭眼、张嘴、抬眉和微笑幅度，五点视线标定调整眼珠行程。档案只存数值。 | [face_engine.js](02_Source/face_engine.js) · [face_calibration.js](02_Source/face_calibration.js) · [face_profile.js](02_Source/face_profile.js) |
| 手部 | Hand Landmarker 每手 21 点。漏检时对提亮的同一帧补检，用掌根、腕速和指根布局区分左右手，One Euro 滤波按手掌大小归一化速度。 | [hand_engine.js](02_Source/hand_engine.js) · [hand_tracking.js](02_Source/hand_tracking.js) · [hand_capture.js](02_Source/hand_capture.js) |
| 手臂与身体 | Pose Landmarker Full 取肩、肘、腕、髋。手臂按肩腕距离和骨段投影求肘点，身体围绕领口叠加移动、倾斜和远近缩放。 | [hands_drag.js](02_Source/hands_drag.js) · [torso_tracking.js](02_Source/torso_tracking.js) |
| 接触与遮挡 | 指尖贴脸、掌心贴胸、合十和脑后各自判定。长发按透明度取出每束的中心线，绕开袖子弯曲。 | [face_surface.js](02_Source/face_surface.js) · [palm_contact.js](02_Source/palm_contact.js) · [hair_contact.js](02_Source/hair_contact.js) · [elbow.js](02_Source/elbow.js) |

在 M4 Pro 上用 720p、30 fps 的模拟输入测得面捕和手捕约 30 次/秒，姿态约 29 次/秒，绘制约 60 帧/秒。单目摄像头只能估计深度和接触，手悬在脸前也可能被当成贴脸。完整说明见[手部与身体跟随](00_Start/HandTracking.md)和[五官定位与校准](00_Start/Tracking.md)。

### 交互实录

预演里可以直接跳到[转头](07_Promo/03_Preview/Feature-tour.mp4#t=12)、[拖手](07_Promo/03_Preview/Feature-tour.mp4#t=20)和[风力对照](07_Promo/03_Preview/Feature-tour.mp4#t=35)。下方组图的时间以各自的源视频为准。

[![两组按住、抬手、松开的连续画面，红圈标出鼠标按住的位置](00_Start/Figures/VideoHands.jpg)](00_Start/Figures/VideoHands.jpg)

**图 18　按住、抬起、松开。** 红圈表示鼠标按住。上排先抬起画面右侧的手，松开后再拖另一只。最后一格鼠标已经离开，两只手仍停在新位置。 [看 9 秒拖手录屏](07_Promo/03_Preview/Hands.mp4)

[![无风和 150% 风力在相同三个时刻的发梢和缎带对照](00_Start/Figures/VideoWind.jpg)](00_Start/Figures/VideoWind.jpg)

**图 19　上排无风，下排 150% 风力。** 同一列对应同一帧。看腰侧的红缎带和发梢，它们先向左扬起，收回后再甩向右边。两组保持相同的回弹设置。 [看风力对照视频](04_Media/Wind.mp4)

[![比 V、贴脸、握拳和张手四个瞬间](00_Start/Figures/VideoDance.jpg)](00_Start/Figures/VideoDance.jpg)

**图 20　手势舞的四个瞬间。** 从比 V 到贴脸、握拳、张手，留意肩、肘、手腕与腰带如何一起移动。整段动作共 635 帧，60 fps，约 10.58 秒。 [看完整手势舞](04_Media/Sandrone.mp4)

**语音与口型**　点左上角「听语音」试听一句，再点「停止」可打断。空闲时保持安静。预演的开场和茶会邀请用了两句原声，17 句新增旁白暂用字幕。[分镜、口播与剪辑说明](07_Promo/README.md)

<details>
<summary>做法细节 · 绑定手势舞，修复抬臂时的肩胸接缝</summary>

[关节与手套数据](03_Assets/Motion/) 来自 Trackmaker 手势舞，共 635 帧、60 fps，约 10.58 秒。[dance.py](02_Source/dance.py) 保留颈根、双肩、胸、腰和骨盆的投影，先算身体位移与弯曲，再把肩、肘、腕绑到移动后的躯干。这样横扫时腰带也会跟着走。

抬臂后旧袖子遮住的衣缘和静止手臂残线会露出来。[arm_parts.py](02_Source/arm_parts.py) 在打包时先合并 096、097、098 的肩胸肤色，修掉残线，再分给肩和躯干，衣身下保留约 28 px 交叠。沿 082 的透明边界重画两侧衣缘。[elbow.js](02_Source/elbow.js) 处理屈肘时袖子的衔接。这些修复在打包时应用，原 PSD 仍保留分件。

[wrist_stabilize.py](02_Source/wrist_stabilize.py) 修正孤立的翻腕帧，[glove_pack.py](02_Source/glove_pack.py) 离线计算遮挡并描出二维手套。[hands_drag.js](02_Source/hands_drag.js) 按肩点、臂长和拖动目标反求肘腕，保留当前帧的指型。快速拖动按路径分步求解，围绕按下时的指尖或掌心转动手腕，同时限制手臂伸展范围。手套外轮廓保留张开的指缝，握拳内部的小缺口单独闭合。可对照 [拖手演示](04_Media/Drag.mp4) 和 [风力对照](04_Media/Wind.mp4)。

</details>

<details>
<summary>做法细节 · 让手动试听的台词跟上口型</summary>

[台词清单](03_Assets/Voice/lines.json) 按顺序引用三段本地中文角色原声，剪自本地保存的 [B 站合集 BV1nJTB6bEhs](https://www.bilibili.com/video/BV1nJTB6bEhs/)。每项的 `file` 指向同目录 M4A，`text` 是字幕。替换时同步修改音频与清单，再重新打包。

[spoken.py](02_Source/spoken.py) 内嵌录音，[visemes.py](02_Source/visemes.py) 调 FFmpeg 解码为 16 kHz 单声道。每个 40 ms 窗做频谱分析，按音量、底噪和各频段能量估算开口、圆唇、展唇，每秒保存 60 个采样点。[speech.js](02_Source/speech.js) 以音频实际播放时间插值，[expressions.js](02_Source/expressions.js) 将结果混入表情。切到舞蹈、拖动人物或隐藏页面会中断台词。试听只由点击触发，每点一次播放一句。停止或播放结束后，不会自动续播。

[查看语音与字幕画面](00_Start/Voice.jpg)。口型由声学特征估算，逐字对齐仍需试听确认。

</details>

## 9 结论与局限

**要点**

1. 部件质量决定角色能否动起来：第一版里头饰、刘海和侧发都保留了隐藏的底层，单独掀起任何一件都不会露洞。
2. 补画应只限于缺口，并严格通过遮罩合成；每条线归哪一层，要和颈部、身体一起核对。
3. 斜角姿态必须单独采样，斜向透视无法由水平与竖直位移相加得到。

**局限**　第一版没有保留可复现的 Codex 提示词或随机种子。换新角色时，眼部区域和配准都要重新测量，这些数值不能沿用。单个摄像头只能估计深度和接触，手悬在脸前也可能被判为贴脸。当前流程没有导出 Cubism 模型（`.moc3`）的步骤。

## 复现与验证

**离线使用**　[下载单文件 HTML](https://github.com/Furinaaa-Cancan/remlab-live2d-studio/releases/download/v1.0.0/Sandrone-Live2D-v1.0.0.html)（约 17 MB），用支持 WebGL 2 的浏览器打开。模型和声音已内嵌。[v1.0.0 发布说明与校验文件](https://github.com/Furinaaa-Cancan/remlab-live2d-studio/releases/tag/v1.0.0) · [私有 npm 包说明](01_Player/README.md)

**从源码构建**　在仓库根目录使用 Python 3.13 和 FFmpeg。以下命令适用于 macOS 和 Linux。

```sh
ffmpeg -version
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r 02_Source/requirements.txt
python3 02_Source/dance.py
python3 02_Source/portal.py
```

两条脚本会依次覆盖 [Motion.html](01_Player/Motion.html)、[index.html](01_Player/index.html) 和 [Lookbook.html](01_Player/Lookbook.html)。只改页面布局时，编辑[模板](01_Player/templates/)后单跑最后一条。换角色时，分件编号、头部位移、肩点和遮罩都需要重新校准。

### 实测结果

| 检查 | 本次结果 |
| --- | --- |
| [分件与合成](03_Assets/Layers/) | 103 个编号连续，94 件默认可见。960 × 1200 透明合成图的像素校验值与记录一致。 |
| [页面交互](02_Source/verify_interaction.py) | Studio 和 Lookbook 在 1440 px 鼠标、390 px 模拟触摸下，4 组测试均通过。 |
| [双臂连通性](02_Source/verify_dance.py) | 635 帧 × 左右两侧，共 1,270 次检查，未检出肩到掌断开。 |

连通性测试只检查图像中各关节能否连到手掌。袖口穿插和肩胸重影仍要慢放检查，模拟触摸也无法覆盖所有真机。[运行验证命令](00_Start/Build.md)

<details>
<summary>用 Pillow 复核 103 张图的尺寸、层序与默认透明合成</summary>

安装上面的打包依赖后，从仓库根目录运行。末行校验值只适用于仓库原始分件，指向不含背景的 RGBA 像素。

```sh
python3 - <<'PY'
import hashlib, json
from pathlib import Path
from PIL import Image

root = Path("03_Assets/Layers")
doc = json.loads((root / "图层与坐标.json").read_text(encoding="utf-8"))
layers = doc["layers"]
assert [p["num"] for p in layers] == list(range(1, 104))
assert sum(p["visible"] for p in layers) == 94
canvas = Image.new("RGBA", (doc["width"], doc["height"]))
for p in reversed(layers):
    with Image.open(root / p["file"]) as part:
        assert list(part.size) == p["size"]
        if p["visible"]:
            canvas.alpha_composite(part.convert("RGBA"), (p["x"], p["y"]))
digest = hashlib.sha256(canvas.tobytes()).hexdigest()
assert digest == "fe08fc9f0f156dc8e0eb90e66f852eef267c6475e30c7e731d5052a3ed5a2c46"
print(canvas.size, digest)
PY
```

</details>

<details>
<summary>换图要改哪些文件</summary>

修改 [05_Artwork](05_Artwork/) 中的 PSD 后，先将分件和坐标更新到 [03_Assets](03_Assets/)。[dance.py](02_Source/dance.py) 把下表前四行的结果写入 `Motion.html`。

| 项目文件 | 生成物 | 换图时要改什么 |
| --- | --- | --- |
| [分件 PNG 和坐标清单](03_Assets/Layers/) | 纹理与分组 | 画布为 960 × 1200。裁边后更新 `x`、`y` 和 `size`。重新编号时，同步改 [Assets](02_Source/motion.py)、`dance.py` 的 `package()` 及表情、衣袖中的编号。 |
| [九向配准与后脑补画](03_Assets/Rig/) | 九向网格、动态后发 | 换脸后重新校准[配准与位移](02_Source/transfer.py)、[眼口位置](02_Source/expressions.js)、[下颌](02_Source/jaw.py)和[头饰](02_Source/headband.py)。动画跳过分件 101–103，后发用 `Rig/后脑补画.png`。 |
| [关节与手套](03_Assets/Motion/) | 635 帧动作和手型 | 身形变动时，重定 [arm_parts.py](02_Source/arm_parts.py) 的 `ANCHORS` 和衣缘遮罩，校准 `dance.py` 的 `retarget()`。关节与手套要逐帧对应。 |
| [台词清单与录音](03_Assets/Voice/) · [舞曲](03_Assets/Audio/) | 字幕、口型轨与音频 | 只换图可保留。换台词时配对 `file` 和 `text`，重跑打包以重新分析录音。 |
| `Motion.html` 和[两份模板](01_Player/templates/) | `index.html`、`Lookbook.html` | 只改布局，编辑模板后单跑 [portal.py](02_Source/portal.py)。改素材或运行时代码则按顺序跑两条脚本。 |

</details>

<details>
<summary>怎样判断重建成功</summary>

1. **检查输出。** 两个脚本依次打印三个 HTML 的文件名和字节数，并覆盖 [01_Player](01_Player/) 下对应文件。把新生成的 `index.html` 单独复制到空目录，断网打开，应停在 2.20 秒的「比 V」。
2. **跑[验证命令](00_Start/Build.md)。** [交互测试](02_Source/verify_interaction.py) 应输出一条面板 `OK` 和四条页面 `OK`，覆盖两页的鼠标与模拟触摸。[双臂测试](02_Source/verify_dance.py) 应报告 `iteration = 1270`、`misses = 0`，即左右臂各 635 帧从肩到掌都连通。
3. **看接缝，听停顿。** 慢放 0.85–1.50 秒看肩胸，5.28 秒看屈肘，9.35 秒看指尖。调风时吊坠应贴住领口。试拖脸、固定和复位双手、调节并重置 13 项参数。逐句点播三次，确认字幕、停顿收口和结束后静音，再试播放舞蹈打断台词。

</details>

<details>
<summary>常见问题</summary>

| 现象 | 先查这里 |
| --- | --- |
| 页面一直在加载 | 在浏览器控制台运行 `!!document.createElement('canvas').getContext('webgl2')`。若为 `false`，检查浏览器图形加速设置或换支持 WebGL 2 的浏览器。若为 `true`，查控制台首条报错并对照 [init()](02_Source/dance.js)。 |
| 换台词后口型没变 | 用主页「听语音」点播，底部扬声器只管舞曲。核对 `lines.json` 指向的 M4A，检查 FFmpeg 是否可用，再依次运行两个脚本。[sample()](02_Source/speech.js) 读取录音播放时间，改字幕不会改变口型。 |
| 抬头后颈上有两条下巴线 | 暂时隐藏脸底，检查颈肩和衣身是否还留着旧 V 线。保留随脸移动的轮廓，按新图调整 [Assets](02_Source/motion.py) 的颈部补色范围。 |
| 抬臂后肩胸出现第二道肤色边线 | 单看 096–098 合层中的旧臂线，再对照 082 衣缘。按新图调整 [`_skin()` 和 `_bodice()`](02_Source/arm_parts.py) 的修补范围。 |
| 拖手变成转头，或一松手就回位 | 选「比 V」，从白手套掌心起拖。要定格，先开「松手保留位置」。换图后仍抓偏，检查 [pick()](02_Source/hands_drag.js) 使用的腕点和[手套命中区域](02_Source/gloves.js)。 |

</details>

[完整验证命令、在线版构建与录屏](00_Start/Build.md)　·　[操作说明](00_Start/Controls.md)　·　[宣传片素材](07_Promo/README.md)

<details>
<summary>做法细节 · 发布可直接打开的互动页</summary>

[Studio 模板](01_Player/templates/Studio.html)与动作页合成离线版。把 [index.html](01_Player/index.html) 保存到本机，用支持 WebGL 2 的浏览器打开即可。模型、动作和声音已内嵌，无需安装 Cubism。[画册版](01_Player/Lookbook.html)可收起面板，[动作预览](01_Player/Motion.html)适合逐段慢放。

网页版使用 [site_capture.py](02_Source/site_capture.py) 从 [Live.html](01_Player/Live.html) 打包。首页提供面部、手指、手臂和上半身实时跟随，识别资源从本站加载。页面下方是制作流程海报，识别算法组图见图 17。按[构建说明](00_Start/Build.md)在本机核对后，手动运行 [Pages 发布工作流](.github/workflows/pages.yml)。

网页会把运行时的图层、几何、台词录音发给浏览器，访客可以保存这些内容。站点不包含原始 PSD、工程脚本和历史试稿。更换素材后，发布前请确认对应的使用权限。

</details>

## 关于 REM Lab

REM Lab 是一个独立研究实验室，聚焦 Live2D 角色建模与动态表达、AI 语音合成、AI 翻唱及 3D 角色建模四个方向，开展素材构建、实验验证与作品制作。本仓库属于 Live2D 角色建模与动态表达方向。

目前，REM Lab 的研究协作者（Collaborators）来自国内外多所高校，另有一名在多伦多工作的工程师，共同推进课题探索与工程实践。

- **国内**：清华大学、北京大学、中国科学院大学、上海交通大学、浙江大学、南京大学、北京航空航天大学、香港科技大学、武汉大学、天津大学、西安交通大学、华东师范大学等
- **海外**：英国帝国理工学院、英国剑桥大学、瑞士苏黎世联邦理工大学、英国伦敦大学学院、新加坡南洋理工大学、澳大利亚墨尔本大学、德国慕尼黑工业大学、澳大利亚国立大学、加拿大多伦多大学、英国格拉斯哥大学、美国波士顿大学等

## 使用许可

**禁止商用。** 原创代码采用 [PolyForm Noncommercial 1.0.0](LICENSES/PolyForm-Noncommercial-1.0.0.txt)。角色、原画、分件、动作数据、录音、音乐及含素材的成品不在代码许可范围内。公开下载不授予素材或成品再分发权。详见[许可范围与署名要求](LICENSE.md)。
