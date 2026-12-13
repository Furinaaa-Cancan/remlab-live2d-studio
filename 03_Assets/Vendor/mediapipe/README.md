# MediaPipe Tasks Vision（面部与手部识别）

`01_Player/Facecap.html`、`FaceTest.html`、`HandTest.html` 和 `Handcap.html` 共用下面的运行库。打包时各自只内嵌需要的模型，页面可以离线使用。

| 文件 | 来源 | SHA-256 |
| --- | --- | --- |
| `vision_bundle.mjs` | npm `@mediapipe/tasks-vision@0.10.35` | `55d7ab62…66bc0fe` |
| `vision_wasm_internal.js` | 同上 `wasm/` | `e7fd9858…34274f8c` |
| `vision_wasm_internal.wasm` | 同上 `wasm/` | `6a5c6458…f646bc` |
| `face_landmarker.task` | Google MediaPipe Face Landmarker 官方模型（本机已有副本） | `64184e22…0bc9ff` |
| `hand_landmarker.task` | [Google MediaPipe Hand Landmarker FP16 v1](https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task) | `fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1` |
| `pose_landmarker_full.task` | [Google MediaPipe Pose Landmarker Full FP16 v1](https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_full/float16/1/pose_landmarker_full.task)，由手捕和身体跟随共用 | `5134a3aad27a58b93da0088d431f366da362b44e3ccfbe3462b3827a839011b1` |

Google LLC 提供的识别组件沿用 [Apache-2.0](../../../LICENSES/Apache-2.0.txt) 许可。人脸模型输出 478 个面部点、52 个表情系数和头部变换矩阵。手部模型每只手输出 21 个图像坐标、21 个三维坐标及左右手分类。手捕页用姿态模型的双侧肩、肘、腕点复核手性。摄像头画面只在浏览器里处理，不上传。
