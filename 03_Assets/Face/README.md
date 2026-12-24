# 新表情的数据 · Data for the optional expressions

[02_Source/live_face.py](../../02_Source/live_face.py) 用这些文件和 [09_Face](../../09_Face/README.md) 的算法，拼成两位角色网页里「新表情（试用）」和「三维脸」要下载的两个包。都由 [site_data.py](../../09_Face/工程/site_data.py) 导出，不手改。

| 文件 | 内容 | 来源和许可 |
| --- | --- | --- |
| `head.json` | 47 个脸部动作各做满时，面部 70 个点、嘴唇、牙齿和舌头怎么动 | 从 [Google GNM](https://github.com/google/GNM) 三维头量出，[Apache-2.0](../../LICENSES/Apache-2.0.txt)，已改成小表 |
| `flesh.json` | 鼓腮、笑、张嘴时脸上的肉怎么鼓、往哪移 | 同上 |
| `head3d.bin.gz` | 三维头的网格：16,282 个顶点、中性脸和 32 个表情主方向，左上角「三维脸」用 | 同上，只留表情方向，减了精度 |
| `head3d.webp` | 开启摄像头之前卡片里放的三维头静止图 | 用上面的网格画的 |
| `marks/` | 怒筋、眼泪、汗滴等 13 张漫画符号小图 | REM Lab 的角色素材，[PolyForm Noncommercial](../../LICENSES/PolyForm-Noncommercial-1.0.0.txt) |

Google 的原始权重、真人照片和情绪模型都不在这里。

**English.** Small tables measured from Google's GNM head (Apache-2.0, modified) and 13 hand-drawn symbols (REM Lab artwork, noncommercial). `head3d.bin.gz` is the GNM head mesh with a neutral face and 32 expression directions, reduced in precision, for the live 3D head in the camera card. They are packed into the downloads behind the 新表情 and 三维脸 switches of both players. Exported by `site_data.py`; do not edit by hand.
