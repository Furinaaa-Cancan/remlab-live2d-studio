# 新表情的数据 · Data for the optional expressions

[02_Source/live_face.py](../../02_Source/live_face.py) 用这些文件和 [09_Face](../../09_Face/README.md) 的算法，拼成桑多涅网页里「新表情（试用）」要下载的那一个包。都由 [site_data.py](../../09_Face/工程/site_data.py) 导出，不手改。

| 文件 | 内容 | 来源和许可 |
| --- | --- | --- |
| `head.json` | 47 个脸部动作各做满时，面部 70 个点、嘴唇、牙齿和舌头怎么动 | 从 [Google GNM](https://github.com/google/GNM) 三维头量出，[Apache-2.0](../../LICENSES/Apache-2.0.txt)，已改成小表 |
| `flesh.json` | 鼓腮、笑、张嘴时脸上的肉怎么鼓、往哪移 | 同上 |
| `marks/` | 怒筋、眼泪、汗滴等 13 张漫画符号小图 | REM Lab 的角色素材，[PolyForm Noncommercial](../../LICENSES/PolyForm-Noncommercial-1.0.0.txt) |

Google 的原始权重、真人照片和情绪模型都不在这里。

**English.** Small tables measured from Google's GNM head (Apache-2.0, modified) and 13 hand-drawn symbols (REM Lab artwork, noncommercial). They are packed into the optional download behind Sandrone's 新表情 switch. Exported by `site_data.py`; do not edit by hand.
