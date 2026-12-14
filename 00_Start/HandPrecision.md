# 手部实验 · 拖动与指缝

[打开播放器源码包](../01_Player/) · [复测脚本](../02_Source/verify_hands.py) · [对照版本 688d31c](https://github.com/Furinaaa-Cancan/remlab-live2d-studio/commit/688d31c6ff09a449d6de9785665b1034966b6931)

## 抓住同一根手指，手肘会弯向哪边？

暂停在「比 V」的第 132 帧，抓住画面左侧手套的指尖，沿直线拖到同侧肩膀。原来鼠标上报位置的次数会影响手肘方向。在相同起点、终点下，Chromium 分别发送 1 次和 103 次移动事件，得到以下终点距离。数值采用模型画稿坐标，帧号从 0 开始。

| 比较位置 | 原版 | 本分支 |
| --- | ---: | ---: |
| 肘 | 564.58237 | 0.00007 |
| 腕 | 403.37238 | 0.00006 |

[拖动求解器](../02_Source/hands_drag.js)保留双骨骼逆向运动学和腕部转角限制。原版把每个事件单独等分，长距离拖动最多分 32 步。指尖离腕部很远时，采样位置稍变就可能让手肘走到另一侧。现在沿拖动方向每走 1 个画稿单位保存一次姿态。剩下不足一步的距离当场显示，下一次从上个完整步继续。单次超出 1,920 单位时加大步长，限制计算量。可对照 [Godot 双骨骼约束](https://github.com/godotengine/godot/blob/master/scene/resources/2d/skeleton/skeleton_modification_2d_twoboneik.cpp#L133-L175) 和 [ozz-animation 的弯曲方向计算](https://github.com/guillaumeblanc/ozz-animation/blob/master/src/animation/runtime/ik_two_bone_job.cc#L104-L235)。

**288 条直线测试。** 9 个姿势 × 双手 × 掌心和远端两个抓点 × 8 个目标。每条路径用同一版求解器、步长不超过 3.7 的密集采样作参照。表中统计终点肘差超过 10 个画稿单位的路径数。

| 版本 | 1 次移动 | 2 次 | 4 次 | 8 次 |
| --- | ---: | ---: | ---: | ---: |
| 原版 | 23 | 16 | 11 | 10 |
| 只把上限改为 384 步 | 7 | 8 | 8 | 10 |
| 本分支 | 0 | 0 | 0 | 0 |

测试衡量同一路径的可重复性。折返、绕肩和低端手机的连续渲染仍需单独评估。第 132 帧单次大幅拖动在本机 Chromium 的求解耗时 P95 从约 0.1 ms 增至 0.5 ms，预热 10 次后取 70 次样本，不含绘制。

## 手套描边保留哪些开口？

![七个手套画面，A 为原版，B 为本分支。R165 和 L429 可看到指尖间的开口。](Figures/HandPrecision.jpg)

**上排 A 为原版，下排 B 为本分支。** R、L 沿用分件编号。各格按手套边界取景。

[离线打包器](../02_Source/glove_pack.py)用 [OpenCV floodFill](https://github.com/opencv/opencv/blob/4.x/modules/imgproc/src/floodfill.cpp) 比较原始投影与平滑轮廓的外部背景。发现原本与外界相通、处理后被封在手指间的区域时，尝试跳过第一轮闭运算，再按[实际描边](../02_Source/gloves.js)半宽扩张，检查缝隙能否保留。面积阈值为 50 个手套局部平方单位。

- 635 帧 × 双手共 1,270 个画面，初筛 24 个候选。7 个通过描边检查，其余 17 个沿用原画。
- Chromium 在裁切袖口之后、上传 WebGL 纹理之前读取透明通道。7 个画面的封闭面积均降至 1 以内，R91 的拇指接触孔保持在 3,032.70。
- 三份播放器逐帧对比，1,263 个手套画面、所有袖口遮罩和其他模型数据均与原版一致。

## 动捕缺失与手势还原

原动捕流程已经用到 [MediaPipe](https://ai.google.dev/edge/mediapipe/solutions/vision/hand_landmarker) 和 [WiLoR-MLX](https://github.com/lyonsno/wilor-mlx)。贴脸动作的第 310–335 帧，两只手都缺少通过筛选的观测。另在 4 帧跨度内试了 [OpenCV 双向光流](https://github.com/opencv/opencv/blob/4.x/samples/python/lk_track.py)，930 个留出的指尖样本中只有 91 个通过一致性检查。全部样本的中位误差仅从 14.48 降到 14.42 像素。本次保留原动捕和手势时间轴，未引入新模型、权重或运行依赖。贴脸时被遮挡的指节仍需逐段核对。

## 复测

按[构建说明](Build.md)准备 Python 环境和 Chromium，在仓库根目录运行以下命令。手部测试读取已打包的播放器，在临时副本中观察拖动状态和手套纹理。

```sh
python3 02_Source/dance.py
python3 02_Source/portal.py
python3 02_Source/verify_hands.py
python3 02_Source/verify_interaction.py
python3 02_Source/verify_dance.py
```
