# 桑多涅互动面板 · Studio controls

[返回中文首页](../README.md)　·　[English home](../README.en.md)　·　[Studio](../01_Player/index.html)

下载并打开 `01_Player/index.html`。首帧停在 2.20 秒的「比 V」，声音默认关闭。桌面用右侧面板，手机竖屏用下方的五个分组。页面按钮为中文。

Download and open `01_Player/index.html`. The first pose is the V sign at 2.20 seconds with sound off. Use the panel on the right, or the five groups below the portrait on a phone in portrait mode. The interface is in Chinese.

## 听语音 · Dialogue

点左上角「听语音」试听一句并查看字幕。再点「停止」会立即停下。每次手动播放一条，三句轮换。空闲时不会自动说话。播放舞蹈、拖动人物或切到后台也会中断台词。下方喇叭单独控制舞曲。

Click 听语音 in the upper left to hear one line and see its caption. Press 停止 to stop. The three lines cycle on successive clicks. Idle time never starts another line. Starting the dance, dragging or hiding the page interrupts playback. The speaker below the stage controls the music independently.

## 对比风动 · Compare wind

把进度拉到开头并播放，设「风力」为 150%。看脸旁的刘海、两侧长发和红缎带。按住「按住无风」时，转头和手臂仍会带动头发。松开后，风力恢复到选定值。选「横扫」定格也能看风动。增大「回弹」可以观察急停后的摆动。

Start playback at the beginning and set 风力 to 150%. Watch the fringe, long strands and ribbons. Hold 按住无风 to remove the wind while preserving motion from the head and arms. Release to restore your setting. Choose 横扫 to keep the pose still while the air continues to move. Increase 回弹 to see the overshoot after braking.

| 控件 · Control | 范围 · Range | 用途 · Effect |
| --- | --- | --- |
| 风力 · Wind | 0–150% | 同时影响头发、缎带和衣料 · Airflow across hair, ribbons and fabric |
| 回弹 · Rebound | 0–160% | 急停时的惯性和衰减 · Inertia and damping after a stop |
| 发丝摆幅 · Hair | 0–140% | 刘海、脸侧发束和长发 · Fringe, cheek locks and long strands |
| 缎带摆幅 · Ribbons | 0–130% | 两侧红缎带 · Hanging red ribbons |
| 衣料摆幅 · Fabric | 0–140% | 衣袖、蝴蝶结和裙褶 · Sleeves, bows and pleats |
| 左右转头 / 抬头低头 / 歪头 · Yaw / pitch / roll | ±30° / ±30° / ±15° | 叠加到动作上的角度 · Offsets applied to the pose |
| 视线左右 / 视线上下 · Gaze | ±100% | 水平和竖直视线 · Horizontal and vertical gaze |
| 闭眼 · Eyelids | 0–100% | 增加闭合程度 · Additional eye closure |
| 嘴巴开合 · Mouth | ±100% | 调整嘴部开合 · Adjust mouth opening |
| 果冻眼 · Eye shimmer | 0–150% | 调节眼部动效 · Eye animation strength |

## 摆姿与微调 · Posing and fine control

- 点动作会暂停在对应帧。拖动白手套摆手，打开「松手保留位置」可逐只调整。点「双手复位」回到原姿势。拖动脸部可转头。
- 直接拉滑杆，或左右拖参数名称微调。数值框支持输入，Enter 确认，Esc 撤回当前输入。双击参数名称恢复这一项。「重置参数」恢复全部 13 个数值。
- 选「随舞蹈」恢复动作自带的表情。底部可切换 1×、0.5× 和 0.25×。右上角可切换特写、纯享和全屏。按 Esc 退出纯享。

- Choose a pose to pause at that frame. Drag a white glove. Enable 松手保留位置 to pose the hands one at a time. 双手复位 releases both. Drag the face to turn the head.
- Drag a slider or scrub its label for fine control. Type a value and press Enter to commit or Esc to undo the edit. Double-click a label to reset that control. 重置参数 restores all 13 defaults.
- Choose 随舞蹈 to follow the recorded expressions. Switch between 1×, 0.5× and 0.25× below the stage. The upper-right controls toggle close-up, clean view and full screen. Esc exits clean view.
