# 互动立绘批量制模

单图可直接生成带九向转头、拖脸、眨眼、张口、发束及衣料风动的 WebGL 2 网页。需要完整遮挡细节时，先核对 Flow 拆出的局部，再接入 Gemini Nano Banana 3 补画。精修路径仍需人工确认。输出包括可编辑 PSD 和独立 HTML，未导出 Cubism 文件，也未加入舞蹈或视觉动捕。

## 从一张图起步

在仓库根目录运行。以下版本在 macOS 和 Python 3.13 上验证过。先按模型的授权条款将 `facebook/sam3` 的权重与处理器放入本机 Hugging Face 缓存。`segment.py` 只读本地缓存。仓库不分发权重。

```bash
cd 08_Batch
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 -m playwright install chromium
python3 server.py --root Workshop --watch --no-open
```

打开 [本地工作台](http://127.0.0.1:8786/)，拖入正面单人图，或将素材放进 `Workshop/Inbox`。端口被占用时加 `--port 0`，以终端显示的网址为准。macOS 可运行 `./启动批处理.command --watch`。省略 `--watch` 可手动启动。工作台只监听本机，监控目录不会自动向 Google 提交生成。

无需工作台也可运行一次。

```bash
python3 batch.py Workshop/Inbox -o Workshop/Output
```

- 收件箱可混放单帧 PNG、JPEG、WebP、PSD、PSB 和带位置清单的分层目录。单图按比例缩至最多 960 × 1200。每个任务单独记录结果，一项失败可继续处理其余项目。
- 在 `Workshop/Output/report.json` 查看任务、耗时、警告和实际输出目录。输入与生成代码签名一致且文件完整时复用成果。新版本写入新目录。
- 已知的桑多涅定稿有专用的文件指纹校验。新图复现实验需确认 `binding` 为 `automatic` 且 `sourceMatch` 为 `null`，避免把旧母版的复用计入独立制模。

## 从单图预览到精修

| 阶段 | 复现 01 的实测结果 | 换图时复核 |
| --- | --- | --- |
| Codex 原画 | 1122 × 1402，工作画布 960 × 1200 | 正面、背景、构图、遮挡 |
| Tabbit 操作 Google Flow Image Extract | 首次 5 层，7 次二分后 12 层 | 按实际五官、发束、衣料选层 |
| 局部再拆 | 第 4 层脸图提取 5 层，再拆两次得到 7 层 | 用 7 层替换原来 1 层，共 18 层，保留位置 |
| Gemini Nano Banana 3 | 补后脑短发、下巴后上颈，另画闭眼张口参考 | 保持画幅，检查颜色、下颌线和眼口对齐 |
| 本地重组 | 109 层，含背景及 9 个默认隐藏的表情层 | 正面像素、转头露底、风动接缝 |

上表记录一个案例，层数由画面和分件质量决定。单图直接运行只生成预览，复现 01 在这个阶段得到 35 层。详细操作见 [Tabbit 与 Flow](Flow批处理.md)。只导入已有主图与双眼分件可使用 `flow_bridge.py`。带补画的复现任务使用下列命令，目录示意与层号仅适用于本例。

```bash
python3 reproduction.py --source Workshop/Inbox/新画.png \
  --actor Workshop/Flow/08 --detail Workshop/Flow/11 \
  --patches Workshop/补画 --plane 4 --name 复现01 \
  --roles '{"bands":2,"bang":3,"brow":4,"lash":5,"iris":6,"sclera":7,"lip":8,"cheek":9,"face":10,"hair":14,"dress":15,"torso":16}' \
  --inbox Workshop/精修/Inbox
python3 batch.py Workshop/精修/Inbox -o Workshop/精修/Output
```

`--plane` 是主图中被替换的层号，`--roles` 按替换后的前到后顺序编号，两者均从 1 开始。局部画布必须和被替换层同尺寸。任务目录已存在时需改用新名称。对已登记素材再次制模，直接运行第二条命令。

补画采用 Google Flow 图像编辑器中的 Nano Banana 3。以下输入需要提前生成和校准。可以省略 `--patches` 先检查基础分件。

- `后发/NB3_后发底_2K.jpg` 保持整幅构图，用纯绿背景隔离头后的发束。见 [后发配准](nb_nape.py)。
- `表情/闭眼张口_NB3.jpg` 配合同目录 `reference.json`。填写 `model` 为 `Nano Banana 3`、参考图文件摘要 `sha256`、原画文件摘要 `sourceSha256`、正面画布 RGBA 字节摘要 `workingRgbaSha256`，均使用 SHA-256。见 [表情配准](nb_expressions.py)。
- `颈底/NB3_上颈_2K.jpg` 的 `reference.json` 除上述字段外还需记录图片尺寸 `size`、原位补片 `box`、补片透明通道摘要 `alphaSha256`、导图宽度 `guideWidth` 及按导图测得的取样范围 `skinSpan`、`skinDepth`。参见 [颈部配准](nb_neck.py)。校准坐标随画面变化。

## 验收和复测

每个成品目录内，`index.html` 可单独离线打开。`layers.html` 依赖旁边的 `layers/` 和预览图。`input.psd` 保存导入的分层，`artwork.psd` 保存制模后的分件。`QA.jpg` 是九向对照，`browser-check.json` 记录浏览器检查，`complete.json` 记录产物哈希。核对正面之后，还需观察转头、闭眼和强风时露出的区域。

```bash
# 将路径替换为 report.json 中相应的实际输出目录
python3 check_repeat.py Workshop/精修/Inbox/复现01 Workshop/精修/Output/成品目录
python3 compare.py 旧成品目录 新成品目录 -o Workshop/同步对照.html
PORTRAIT_SLOW=1 PORTRAIT_PLAYER=Workshop/精修/Output/成品目录/index.html python3 -m unittest discover -v
```

`check_repeat.py` 在新进程与空目录中重新识别、制模和浏览器验收，再对比清单内每个文件的 SHA-256。退出码 0 表示一致，1 表示有差异，2 表示输入、基准或重建失败。它固定已有分件和补画，不会发起云端请求。

复现 01 在同一台机器上重复本地重建三次，每次 118 个文件与基准完全一致。该结果只覆盖这张图、已确认的上游素材和相同软件环境。验证批量能力还需跨角色记录首次拆层成功率、需要人工纠正的层、补画返工和极端姿态下的接缝。
