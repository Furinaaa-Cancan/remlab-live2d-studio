# 精细面捕模块

`face-tracking.mjs` 可在浏览器或 Node.js 中直接导入，无需安装运行库。它接收已经识别的五官数据，校准后输出可驱动不同角色的表情。摄像头、人脸模型、角色立绘、个人数据和 Cubism SDK 均由调用方提供。包内没有图片或录音。

## 从联动页复用到另一个角色

1. 在联动版或面捕版点「面部定位」，打开摄像头后点「开始精细校准」。完成正脸、闭眼、张嘴、抬眉、微笑，按需要继续做五点视线校准。
2. 点「导出个人档案」，保存 `face-calibration.json`。在另一个支持同一协议的页面点「导入档案」。相机或屏幕位置改变后，再做一次正脸对中和视线校准。
3. 独立使用时，在项目中导入模块。每个人和每路摄像头各创建一个 tracker。相机输入须为未镜像的 [MediaPipe Face Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker) 单人结果，包含 478 个点、表情系数和面部变换矩阵。时间戳用毫秒，随帧严格递增。预览镜像放在显示端。

```js
import {Tracking, FaceCalibration, FaceProfile} from './face-tracking.mjs';

export function createDriver(width, height, saved = null) {
  const aspect = width / height;
  const tracker = Tracking.create({aspect});
  if (saved) {
    const profile = FaceProfile.clean(saved);
    if (!profile) throw new Error('个人档案无效');
    tracker.setCalibration(profile);
    tracker.setGazeMap(FaceProfile.gazeMap(profile.gaze));
    tracker.calibrate(); // 重测当前坐姿，保留个人眼嘴范围
  }
  return function drive(result, timestampMs) {
    const sample = tracker.update(result, timestampMs);
    return tracker.calibrated ? FaceProfile.parameters(sample) : null;
  };
}
```

`drive` 每帧返回一组参数。按 ID 写入已有的对应参数，并遵守目标模型的最小值与最大值。模型缺少某个 ID 时可跳过。需要保留原始左右嘴角时，可在映射之前读取 `sample.face.smileLeft` 和 `sample.face.smileRight`。页面中可直接调用 `Facecap.last()` 和 `Facecap.parameters()`。

## 个人档案与标定过程

- `FaceCalibration.create({aspect, extended:true})` 创建独立的五步采集。调用 `session.update(result, timestampMs)` 取得 `stage`、`reason`、`hint`、`progress` 和 `profile`。只有拿到非空的完整 profile 才调用 `tracker.setCalibration(profile)`。停在抬眉或微笑阶段时可用 `session.finishBasic().profile` 保存前三步。取消时丢弃 session 即可。
- `FaceProfile.sight()` 创建五点视线采集。在增强模式下，正脸对中后，依次在屏幕中心、左、右、上、下显示目标。每帧调用 `sight.update(tracker.debug(), sample?.present, timestampMs)`。按返回的 `index` 移动目标，按 `hint` 提示用户，完成时将 `points` 存为档案的 `gaze`。以 `tracker.setGazeMap(FaceProfile.gazeMap(points))` 应用。关闭增强算法会暂时停用该映射。切换表演者或清除档案时也要调用 `tracker.setGazeMap(null)`。
- 档案版本为 1。基础数据有 `neutral`、`base`、`closed` 和 `open`，扩展数据有 `brow`、`smile`，可选 `gaze`。通过 `FaceProfile.clean(input)` 校验并复制白名单数值，失败返回 `null`。不要保存原始帧或完整人脸点阵。

## 对接角色

按 [Cubism 标准参数列表](https://docs.live2d.com/en/cubism-editor-manual/standard-parameter-list/) 采用下列名称和方向。这里的 L、R 按角色自身区分。镜像显示时，本人左眼落在画面左侧，对应角色右眼。头部和视线已经处理镜像，请勿再翻转一次。

| 参数 | 范围与含义 |
| --- | --- |
| `ParamAngleX`、`ParamAngleY`、`ParamAngleZ` | 角度制，向画面右、向上、顺时针为正，标准上限 ±30°。当前追踪器默认歪头上限 ±15° |
| `ParamEyeBallX`、`ParamEyeBallY` | −1 至 1，右和上为正 |
| `ParamEyeLOpen`、`ParamEyeROpen` | 0 闭合，1 睁开 |
| `ParamBrowLY`、`ParamBrowRY` | 独立抬眉，当前输出使用 0 至 1 |
| `ParamMouthOpenY`、`ParamMouthForm` | 开合 0 至 1，嘴形为微笑减去嘟嘴，范围 −1 至 1 |
| `ParamCheek` | 脸颊响应 0 至 1 |

## 本项目的九向网格

只使用标准参数的角色无需 `FaceSurface`。自绘角色如沿用本项目的九向网格，可用 `FaceSurface.create(layers, {pivot:[cx,cy], marks})`。每层包含 `name`、`nx`、`ny` 和 `poses`，后者是按九向顺序排布的 Float32 顶点 XY 的 Base64。中间姿态是规则网格。

`marks` 按图层名分组，每行是 `[相机点编号, 原画坐标x, 原画坐标y, 可选的动态部位名]`。新角色必须按原画重新标眼角、鼻梁、嘴角等位置。调用 `surface.project(yaw,pitch,roll,tx,ty,paint)` 时，前两个角度为度，roll 为局部弧度。可为每张动态贴图传入 `paint[layerName]`，函数接收 `role, u, v`，返回该点在变化后贴图上的局部坐标。省略 paint 可得到不受表情反馈影响的触碰基准。可从 `FaceSurface.sandrone` 查看配置示例。

这套映射没有直接加载或修改 Cubism 模型文件。真实镜像方向、相机视野与角色参数范围仍需逐个项目核对。
