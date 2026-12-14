<p align="center"><a href="README.md">简体中文</a> · <strong>English</strong> · <a href="LICENSE.md">Noncommercial use only</a></p>

<h1 align="center">REM Lab · Live2D</h1>

<p align="center"><a href="https://furinaaa-cancan.github.io/remlab-live2d-studio/#workflow"><img src="00_Start/Poster/Banner.jpg" width="100%" alt="Poster title: From a Single Illustration to a 104-Layer Real-Time Character, © 2026 REM Lab"></a></p>

<p align="center"><b>From a Single Illustration to a 104-Layer Real-Time Character</b><br>Layer extraction in Google Flow operated by Tabbit · occlusion inpainting with Nano Banana 3 · refinement and reconstruction in Python · nine-view mesh with corner blending</p>

<p align="center"><a href="https://furinaaa-cancan.github.io/remlab-live2d-studio/"><strong>Live tracking ↗</strong></a> &nbsp;·&nbsp; <a href="https://furinaaa-cancan.github.io/remlab-live2d-studio/#workflow">Poster ↗</a> &nbsp;·&nbsp; <a href="https://furinaaa-cancan.github.io/remlab-live2d-studio/layers/">Explore layers ↗</a> &nbsp;·&nbsp; <a href="https://github.com/Furinaaa-Cancan/remlab-live2d-studio/raw/refs/heads/main/01_Player/Live.html">Download the offline tracker</a></p>

<p align="center"><a href="#abstract">Abstract</a> &nbsp;·&nbsp; <a href="#0-method-overview">Method</a> &nbsp;·&nbsp; <a href="#2-tabbit--google-flow-seven-scissor-operations-5--12-layers">Extraction</a> &nbsp;·&nbsp; <a href="#4-nano-banana-3-inpainting-the-neck">Inpainting</a> &nbsp;·&nbsp; <a href="#6-python-refinement-and-reconstruction-15--28--103--1">Refinement</a> &nbsp;·&nbsp; <a href="#7-nine-view-mesh-and-corner-blending">Nine views</a> &nbsp;·&nbsp; <a href="#8-physics-expressions-and-real-time-driving">Real time</a> &nbsp;·&nbsp; <a href="#reproduction-and-verification">Build</a> &nbsp;·&nbsp; <a href="#about-rem-lab">REM Lab</a></p>

<p align="center"><a href="00_Start/Poster/Fig01_Overview.jpg"><img src="00_Start/Poster/Fig01_Overview.jpg" width="100%" alt="Exploded view of the character in eight stages: source, initial Flow extraction of 5 layers, 12 layers after seven scissor operations, 15 layers after the second eye split, 28 refined layers, 103 parts separated by group, all parts in PSD order, and the recomposited 104 layers"></a></p>

**Fig. 1　Exploded view of the character.** Captured from the online poster, where it is rendered in real time with WebGL 2; each textured quad is an original first-version layer positioned by its canvas coordinates. **a** Source image; **b** the five layers of the initial Flow extraction; **c** twelve layers after seven scissor operations; **d** fifteen layers after the second eye split; **e** twenty-eight refined layers; **f** the 103 parts separated by group; **g** all parts arranged in PSD order, each linked to its position on the character; **h** the recomposited 104 layers.

## Abstract

We present a pipeline that converts a single front-facing illustration, generated with Codex, into **103 independently articulated parts** and one background layer, rendered in real time in the browser with WebGL 2. Layer separation is performed in the cloud: Tabbit operates the Image Extract tool of Google Flow step by step, separating exactly one layer per round and recording each transparent part together with its coordinates and stacking order. Regions occluded in the source, namely the neck, the back of the head, the closed eyes and the open mouth, are synthesised with Nano Banana 3 and composited back exclusively through masks. Local Python processing begins only once these results are available; it refines the parts, verifies the regions exposed under motion, and constructs a nine-view mesh with corner blending.

| **7** | **15** | **3** | **103 + 1** | **9** | **0** |
| :---: | :---: | :---: | :---: | :---: | :---: |
| Flow scissor operations<br>5 → 12 layers | reference layers<br>eyes split into 4 | NB3 syntheses<br>neck, back of head, eyes and mouth | PSD layers<br>94 visible in the frontal view | sampled directions<br>9 same-topology vertex sets per part | px difference in the frontal composite<br>15 → 28 → 104 |

**Contributions**

- **Cloud separation, local refinement.** Flow returns parts that retain material beneath occlusions; NB3 synthesises only the pixels that become exposed when a part moves.
- **Verifiability at every step.** Each scissor operation is accompanied by an in-place manifest, and each replacement is checked against the frontal composite.
- **Nine views with corner correction.** Diagonal poses are sampled and corrected rather than approximated by summing horizontal and vertical offsets.

## 0 Method overview

| Step | Method | Tool | Result | Section |
| :---: | --- | --- | ---: | :---: |
| 01 | **Codex illustration**: v04 streamer version, 1122 × 1402 | Codex | 1 image | [§1](#1-source-and-working-canvas) |
| 02 | **Google Flow Image Extract**: operated by Tabbit; seven scissor operations | Tabbit | 12 layers | [§2](#2-tabbit--google-flow-seven-scissor-operations-5--12-layers) |
| 03 | **Second eye split**: transparent eye layer only, 12 − 1 + 4 | Flow | 15 layers | [§3](#3-second-eye-split-12--15-layers) |
| 04 | **Nano Banana 3 inpainting**: neck, back of head, eyes and mouth; masked compositing | NB3 | 3 syntheses | [§4](#4-nano-banana-3-inpainting-the-neck) [§5](#5-nano-banana-3-inpainting-back-of-the-head-and-expressions) |
| 05 | **Python refinement**: 15 → 28 → 103 parts + background | Python | 104 layers | [§6](#6-python-refinement-and-reconstruction-15--28--103--1) |
| 06 | **Nine-view mesh + corner blend**: Rem v34 geometry with sampled diagonals | Python | 9 directions | [§7](#7-nine-view-mesh-and-corner-blending) |
| 07 | **Physics · expression · skeleton**: applied to the same 103 parts | WebGL 2 | 9 replacement parts | [§8](#8-physics-expressions-and-real-time-driving) |
| 08 | **Real-time render · single HTML**: on-device face and hand tracking | WebGL 2 | 60 fps | [§8](#8-physics-expressions-and-real-time-driving) |

To adapt the method to another character, follow steps 01 to 08 in order. The build starts with [prepared parts and coordinates](03_Assets/Layers/). A new portrait needs its own layer separation, paint repairs and mesh registration. This workflow has no Cubism model export (`.moc3`). Each section ends with an expandable list of the detailed steps.

## 1 Source and working canvas

<p align="center"><a href="00_Start/Poster/Fig02_Canvas.jpg"><img src="00_Start/Poster/Fig02_Canvas.jpg" width="440" alt="The v04 illustration with the Flow working-canvas coordinate grid"></a></p>

**Fig. 2　The selected v04 illustration overlaid with the coordinate system of the Flow working canvas.** The origin lies at the top left, with x increasing to the right and y downward; all subsequent masks, offsets and registrations are expressed in this frame.

| Source | SHA-256 | Canvas | Left / right |
| --- | --- | --- | --- |
| 1122 × 1402 PNG | `ee2dddad54e8…` | 960 × 1200, as returned by Flow | Defined from the viewer's perspective; “Left” denotes the character's right side |

## 2 Tabbit × Google Flow: seven scissor operations, 5 → 12 layers

Tabbit uploads the illustration to a previously unused Image Extract tool, and Flow initially returns **five layers**. In each subsequent round **exactly one** layer is selected and the scissor tool is applied; once generation has completed, the in-place images are exported and the result is verified as two layers added and one removed. After the seventh round twelve layers remain and the scissor tool is disabled. Each paid operation is confirmed individually.

<p align="center"><a href="00_Start/Poster/Fig03_FlowRounds.jpg"><img src="00_Start/Poster/Fig03_FlowRounds.jpg" width="100%" alt="Round 3: Flow layers separated front to back on the left, the Tabbit log on the right"></a></p>

**Fig. 3　Round-by-round replay of the seven scissor operations (round 3 shown).** Left: the current Flow layers, separated from front to back, with the layer selected in this round in red. Right: the action and response of each round. “Front” and “Back” in layer names are the names Flow assigns to the two new child layers.

<p align="center"><a href="00_Start/Poster/Fig04_SplitTree.jpg"><img src="00_Start/Poster/Fig04_SplitTree.jpg" width="100%" alt="Split tree from 5 to 12 layers"></a></p>

**Fig. 4　Split tree.** Each thumbnail shows the layer at its position on the full canvas, and the numbered markers give the actual order of the scissor operations. Intermediate layers (dashed) are rendered from their two children; red marks round 3.

> **Operating rules**　Select exactly one layer before applying the scissor tool · export in place only after generation has fully completed · verify that two layers were added and one removed, otherwise stop · confirm each paid operation individually
>
> **Manual fix (12 layers)**　The native Flow order ends with 09 face base, 10 neck and shoulders, 11 body and 12 background, so that the neck occludes the black choker and gold pendant of the costume. The order was changed to **09 → 11 → 10 → 12**, which alters 20,856 px and matches the 12-layer PSD exactly (0 px). The original Flow manifest is retained unchanged.

<details>
<summary>Details · Open Google Flow through Tabbit</summary>

We used Tabbit to operate Google Flow in the browser. **Image Extract** separated the portrait. **Nano Banana 3 (NB3)** in the image editor supplied local reference art. Coordinates start at the top left of the working canvas. Left and right refer to the viewer. Record your own canvas size when working with another image.

1. Upload the approved portrait to Image Extract. Save the five initial RGBA crops for the headdress, hair, face and neck, dressed body, and background. For each crop keep the filename, top-left x and y, dimensions, scale, opacity and front-to-back order. A tightly cropped ribbon needs its original offset.
2. Select the face and neck and use the scissors to separate the features from the blank face and neck. Isolate the eyes from the features, then split the remainder into blush and a combined brow, nose and mouth layer. Split the blank base into the face with ears and the neck with shoulders. That makes four splits.
3. Split the hair, then split the layer that still contains the main hair mass. This yielded short hair with bangs, both long locks, and ribbons with stray hairs. Split the headdress to isolate its two red ribbons. Choose each next layer by its thumbnail. After seven splits in this session the tool displayed “Maximum of 12 layers reached”.
4. Composite the crops in place. Inspect highlights, duplicate ribbons, the black choker and gold pendant. Moving the clothing forward one step, between the face and neck, restored the jewelry. The 12-layer PSD preserves this corrected order.

</details>

## 3 Second eye split: 12 → 15 layers

Within the same project, an independent copy of the tool receives only the transparent eye layer (original layer 06, origin (333, 378), 299 × 72). Flow returns four transparent images, each still containing both eyes; these are resampled with a Lanczos filter and placed at the original origin of the eyes.

<p align="center"><a href="00_Start/Poster/Fig05_Eyes.jpg"><img src="00_Start/Poster/Fig05_Eyes.jpg" width="720" alt="The four eye layers separated front to back: lash lines, highlights, iris and pupil, eye whites"></a></p>

**Fig. 5　The four eye layers, shown separated.** Labels give the native crop sizes returned by Flow.

**Table 1　Dimensions and placement of the four eye layers**

| Front → back | Flow native | Placed | Origin |
| --- | ---: | ---: | ---: |
| Lash lines | 1023 × 234 | 293 × 67 | (336, 380) |
| Highlights | 669 × 145 | 192 × 41 | (385, 401) |
| Iris & pupil | 705 × 193 | 202 × 55 | (382, 390) |
| Eye whites | 1044 × 252 | 299 × 72 | (333, 378) |

Replacing the eyes alters 8,810 px; frontal consistency is measured from this stage onward.

<details>
<summary>Details · Extract both eyes again, then separate left and right locally</summary>

In the same project we chose 更多选项 → 改编工具 to create a separate copy of Image Extract. Opening the original tool in a new tab restored the same 12 layers. Upload the transparent eye pair from layer 06. Keep its original rectangle at **(333, 378), 299 × 72 px**.

Align all four returned images to that rectangle. Stack the lash and liner layer, highlights, irises with pupils, and whites from front to back. Each still contains both eyes. Hide the original pair to get **12 − 1 + 4 = 15 layers**. Inspect iris color and edges, which changed slightly during the second extraction.

Locally, cut along transparent gaps to separate the two eyes, upper and lower lines, brows, blush, long locks and ribbons. Isolate the nose tip and closed mouth. Assign faint edge pixels to the nearest part. Recompose each group and compare all alpha values and the RGBA of visible pixels with its source to catch lost eyelashes.

</details>

## 4 Nano Banana 3 inpainting: the neck

The face base ends at the chin, so that raising the head exposes a transparent region at the top of the neck. The head group is first displaced to reveal this gap, and Nano Banana 3 is then asked to **continue the image only within it**. The generated image is never used as a whole: only the pixels inside a mask are retained and placed behind the original neck base.

<table>
<tr>
<td width="38%" valign="top"><a href="00_Start/Poster/Fig06_NeckGap.jpg"><img src="00_Start/Poster/Fig06_NeckGap.jpg" width="100%" alt="Head raised 20 px: Flow neck only on the left, after NB3 on the right"></a></td>
<td width="62%" valign="top"><a href="00_Start/Poster/Fig07_NeckSteps.jpg"><img src="00_Start/Poster/Fig07_NeckSteps.jpg" width="100%" alt="Neck completion in four steps"></a><br><a href="00_Start/Poster/Fig08_Jaw.jpg"><img src="00_Start/Poster/Fig08_Jaw.jpg" width="100%" alt="The jaw line follows the face"></a></td>
</tr>
</table>

**Fig. 6　The gap exposed when the head is raised by 20 px.** Magenta marks pixels within the neck that become fully transparent, and would therefore reveal the background: 1,494 px with the Flow neck alone and 0 after NB3. In the original record, replacing the neck alone covered an additional 1,495, 105 and 77 px for shifts of 20 px up, 16 px left and 16 px right, respectively.

**Fig. 7　Neck completion in four steps.** (1) A 320 px square crop over the original neck; (2) the upper neck and V-shaped gap fully covered by the face base are marked green; (3) NB3 synthesises skin tone, shading and neck contours, with a 2048 px output; (4) only the masked region is kept, changing the neck layer by 4,313 px. The NB3 output serves only as a colour source within the gap; the collarbones and the width of the neck remain as drawn.

**Fig. 8　The jaw line follows the face.** When only the neck is replaced, the former V-shaped line remains fixed in place, and a dark segment of the jaw line was also found on the body layer. After 487 body pixels were reassigned to the face base and the face base, neck and body were replaced together, the frontal composite differs by 0 px and the jaw line moves with the face.

<details>
<summary>Details · Fill the neck with NB3 and move the chin line with the face</summary>

Hiding the face revealed a V-shaped gap at the top of the neck. These steps summarize the editing instructions used for that patch.

1. Crop the neck and shoulders. Mark the hidden upper neck and gap in green, leaving the surrounding skin, outline and collarbones visible. Ask NB3 to replace the green with continuous warm skin, extend the fine outlines on both sides and retain the neck width, alignment, collarbones and soft shadow under the jaw.
2. Align the 2048 × 2048 result. Keep only the missing pixels behind the original neck, masked to the fully opaque area of the neutral face. Replacement layer 10 measures 279 × 187 px at (343, 510).
3. Keep the body, neck and background still. Moving the head up 20 px revealed 1,495 newly covered pixels but also a stationary dark V on the clothing. Transfer the old chin line from clothing layer 11 to face layer 09. Replace all three layers together and move the head 16 px in each horizontal direction to check for a second edge.

The production check reopened the 28-layer PSD and composited it in 8-bit RGBA. In the neutral pose, zero of 1,152,000 pixels differed from the 15-layer reference with the replacement eyes. This comparison uses the Flow canvas. The original portrait has a different resolution and some brushwork changed during extraction.

</details>

## 5 Nano Banana 3 inpainting: back of the head and expressions

With the face masked out, the central region of the back of the head originally showed the background. The inner-hair texture returned by Flow is mapped through a mask into three layers, #101–103. For the closed eyes and the open mouth, one NB3 reference each is downscaled to 720 px with the altered regions excluded, matched using SIFT features and RANSAC, registered at 1440 px, and cropped to the region between the eye corners or the lip corners.

<p align="center"><a href="00_Start/Poster/Fig09_BackHair.jpg"><img src="00_Start/Poster/Fig09_BackHair.jpg" width="520" alt="Back of the head with the face removed, without and with parts 101 to 103"></a></p>

**Fig. 9　Back of the head with the face removed (hair and headdress layers only).** Left half without the back-hair base, right half with #101–103; below, the Flow inner-hair texture and the mask derived from the hairstyle. In the original record, displacing the face group by 32 px to the left, 32 px to the right and 20 px upward, the back hair covers 1,675, 1,619 and 2,093 previously near-transparent pixels, respectively.

<p align="center"><a href="00_Start/Poster/Fig10_Expressions.jpg"><img src="00_Start/Poster/Fig10_Expressions.jpg" width="720" alt="NB3 closed-eye and open-mouth references registered and cropped into replacement parts"></a></p>

**Fig. 10　Closed eyes and open mouth.** The NB3 references are registered and cropped into replacement parts: closed eyes #036–039 replace the open eyes #040–053, and the open mouth #058–062 replaces #057. Previously occluded regions are filled with additional skin, iris base or mouth-interior colour.

## 6 Python refinement and reconstruction: 15 → 28 → 103 + 1

**15 → 28:** Transparent connected components separate left from right and upper from lower parts; small semi-transparent pixels are assigned to the nearest component by distance, and canvas coordinates are preserved. The difference over all 1,152,000 pixels is 0. **28 → 103:** Split curves follow partings, curls and overlap boundaries; hair roots remain fixed; the crown and the area behind the ears, which are covered by upper layers, are extended so that a lifted strand still reveals matching texture beneath it. After merging, the name, visibility, position, size and RGBA data of every part are read back and verified.

<p align="center"><a href="00_Start/Poster/Fig11_Sankey.jpg"><img src="00_Start/Poster/Fig11_Sankey.jpg" width="100%" alt="Where the layers go from 15 to 28 to 103 parts"></a></p>

**Fig. 11　Distribution of layers across stages.** Band widths are proportional to part counts, and colours denote the four final groups. The face and features group grows from 17 parts (10 eye parts and 7 other features) to 33.

<p align="center"><a href="00_Start/Figures/Atlas.jpg"><img src="00_Start/Figures/Atlas.jpg" width="100%" alt="All parts numbered 001 to 103, with nine expression replacements underlined in red"></a></p>

**Fig. 12　All 103 parts in PSD order.** Red underlines mark the 9 replacement parts hidden by default (closed eyes 036–039, open mouth 058–062); 94 parts are visible in the frontal view, together with one background layer. See the [IDs and coordinates](03_Assets/Layers/图层与坐标.json).

| Parts | IDs | Total | Initially visible |
| --- | :---: | ---: | ---: |
| Hair and headdress | 001–035 | 35 | 35 |
| Face and features | 036–068 | 33 | 24 |
| Shoulders, sleeves and clothing | 069–099 | 31 | 31 |
| Neck and back hair | 100–103 | 4 | 4 |
| **Character** | **001–103** | **103** | **94** |

<p align="center"><a href="00_Start/Poster/Fig13_Explorer.jpg"><img src="00_Start/Poster/Fig13_Explorer.jpg" width="100%" alt="28 to 103, layer by layer: the costume and body split into 31 parts"></a></p>

**Fig. 13　28 → 103, layer by layer (costume and body, 31 parts, shown).** In the online poster any of the 27 refined layers can be selected: it is highlighted in gold on a faint silhouette of the character, and each part derived from it is numbered, framed and linked to its position. “+” collects the 12 parts that were synthesised by NB3 or Flow rather than cut.

[Open the layer viewer ↗](https://furinaaa-cancan.github.io/remlab-live2d-studio/layers/)　Try 闭眼 (close eyes), 张口 (open mouth) or 查看后发 (back hair). Search for 刘海 (fringe) and select 单看 to isolate a strand.

<details>
<summary>Details · Separate moving parts and paint what they uncover</summary>

- **Eyes and mouth.** Generate separate closed-eye and open-mouth references with NB3. Register the corners and keep only the local patches. The four closed-eye parts are a lash line and lid crease per side. The five open-mouth parts are the upper edge, lower edge, upper teeth, tongue and cavity. Toggle each pair of states in the PSD.
- **Hair and clothing.** Cut along strand direction, seams and overlaps. Organize overlapping ribbons into main strips and forked tails. The first Flow result supplied inner-hair texture. Refit it to the silhouette and fill the area between the ears and jaw. A second rear-view request failed. Lift the white bow, pendant and waist cords and extend the adjacent garment colors underneath.
- **Check coverage.** Move the face 32 px left and right and 20 px up to inspect behind the ears and neck. Move hair and headdress parts 2, 4 and 6 px in four directions to expose cracks. Production checks covered 372 small shifts. The default composite with background matched the 28-layer working file pixel for pixel. Check large motions separately.

The [manifest](03_Assets/Layers/图层与坐标.json) lists 103 cropped PNGs. Hair and headwear account for 35, face and features 33, sleeves and clothing 31, neck and back hair 4. The neutral pose shows 94 parts. Closed-eye parts 036–039 and open-mouth parts 058–062 start hidden. The PSD counts the background separately. The manifest starts at the front, so composite in reverse order.

</details>

## 7 Nine-view mesh and corner blending

The geometry is transferred from Rem v34: X and Y each take the values −30, 0 and +30, giving nine poses. Offsets are measured relative to the frontal view and fitted in the local frame of each feature (a rigid translation for the nose tip, an additional first-order deformation for the brows, eyes and mouth, and a second-order term for the ears). Each active part thus receives **nine XY vertex sets of identical topology**, while UV coordinates continue to come from the Sandrone parts.

<p align="center"><a href="03_Assets/Workflow/nine.jpg"><img src="03_Assets/Workflow/nine.jpg" width="100%" alt="The finished head turned in nine directions: up-left, up, up-right, left, front, right, down-left, down, down-right"></a></p>

**Fig. 14　Renders at the nine sampled directions.** X and Y are model parameters; positive X turns the head towards the right of the image, and positive Y raises it. Dragging up and to the right blends the frontal, right, up and upper-right poses. [Watch the 8 s capture](07_Promo/03_Preview/Nine.mp4)

```math
P = C + a\,(H - C) + b\,(V - C) + ab\,(D - H - V + C)
```

Within the current quadrant, C denotes the frontal pose, H the horizontal extreme, V the vertical extreme and D the sampled diagonal; a and b are the absolute parameter values divided by 30. The final term contributes only along diagonals: it vanishes for a pure horizontal turn, a pure vertical tilt and the frontal pose, and reaches the sampled D when both axes are at their extremes.

<table>
<tr>
<td width="58%" valign="top">

**Table 2　Offsets at the upper-right corner** (px; image y axis pointing down)

| Mid-mesh vertex | Horiz. | Vert. | Deviation from sum |
| --- | ---: | ---: | ---: |
| Face outline | +24.63 | −20.11 | +0.70 |
| Left eye (R) | +34.21 | −25.76 | **−3.60** |
| Right eye (L) | +26.38 | −16.55 | **+5.45** |
| Nose tip | +41.67 | −30.67 | +0.71 |
| Smile | +39.08 | −29.58 | +0.97 |

</td>
<td width="42%" valign="top"><a href="00_Start/Poster/Fig15_CornerBlend.jpg"><img src="00_Start/Poster/Fig15_CornerBlend.jpg" width="100%" alt="Corner blending diagram"></a></td>
</tr>
</table>

**Fig. 15　Corner blending with schematic coordinates (a = 0.70, b = 0.60).** Grey: sum of the horizontal and vertical offsets; red: corner blend; the red segment corresponds to the ab term. At the upper-right corner the vertical offsets of the two eyes differ by approximately 9.21 px, and this term accounts for the difference.

<details>
<summary>Details · Build the nine head poses and wind response</summary>

After testing blinks and turns on the front view, we adapted geometric displacements from an earlier Rem rig, revision 34, to Sandrone’s face width and feature centers. The textures come from Sandrone’s layers. [registration.json](03_Assets/Rig/registration.json) and [face.npz](03_Assets/Rig/face.npz) contain the fitted data.

- [transfer.py](02_Source/transfer.py) builds meshes at all combinations of −30, 0 and +30 for X and Y. Positive X turns toward screen right and positive Y looks up. [dance.js](02_Source/dance.js) interpolates between the center, horizontal, vertical and diagonal poses in each quadrant. Check all nine positions and drag between them, watching the far eye narrow and the eyes change relative height.
- [jaw.py](02_Source/jaw.py) follows the transparent face boundary to shape the jaw during pitch. [headband.py](02_Source/headband.py) projects the curved band and keeps the hairline, temples and ribbon roots attached. Look up to check the neck shadow and back hair.
- [wind.py](02_Source/wind.py) assigns vertex weights, [springs.js](02_Source/springs.js) updates motion at 120 Hz and [airflow.js](02_Source/airflow.js) applies offsets to strands, ribbons and cloth. Turn the wind down to zero to isolate rebound after a drag. Restore the wind and check that the red brooch stays with the torso.

</details>

## 8 Physics, expressions and real-time driving

Hair physics, expressions, mouth shapes and skeletal motion all operate on these 103 parts, which are rendered in real time by WebGL 2 in the browser and packaged as a single HTML file. The control panel at the top of the online page is the resulting application: tracking runs entirely on the local device, and camera frames are never uploaded.

<p align="center"><a href="00_Start/Studio.jpg"><img src="00_Start/Studio.jpg" width="100%" alt="The online control panel: a draggable portrait with controls for wind, head, face, poses and expressions"></a></p>

**Fig. 16　The online control panel.** A draggable portrait on the left, with panels for wind, head, face, poses and expressions on the right; on phones in portrait mode the controls sit below the character.

**Live tracking**　Choose 开启摄像头, face forward and keep both shoulders in view for about 1.5 seconds. The preview shows outlines and joints. Tracking runs locally in your browser. Camera frames stay on your device and the microphone starts off. [Hands and body](00_Start/HandTracking.md) · [Face calibration](00_Start/Tracking.md)

**Drag the face to turn the head, or a glove to pose an arm.** Enable 松手保留位置 (hold pose) to position both hands. On phones in portrait mode, the controls sit below the character. [Controls](00_Start/Controls.md) · [Panel video](04_Media/Studio.mp4)

<p align="center"><a href="00_Start/Figures/Vision.jpg"><img src="00_Start/Figures/Vision.jpg" width="100%" alt="Tracking figure: the pipeline, seven face channels, index finger joint angles, touching the face and reaching behind the head, upper body follow, and sleeve and hair layering"></a></p>

**Fig. 17　From camera landmarks to the character.** **a** The MediaPipe face, hand and pose models all run in the browser. Frames are not uploaded. **b** The 478 face landmarks become 7 channels: each eye, each brow, both mouth corners and the lips. Seventy matching points are bound to the face layers and move with the nine-way mesh and expressions. **c** Each hand gives 21 points. Finger bends are measured against the palm plane. Here the index finger's middle joint goes from 26.6° to 90.1° and back. **d** A fingertip on the face is corrected to the fingertip as drawn, and the eye on that side squints as the blush deepens. A hand behind the head moves the whole arm behind the front hair and face. Palms pressed together line up along their edges. **e** The left body is fixed. The right one follows the shoulders and hips. **f** As the arms rise, drop and swing, the sleeves and long hair re-sort front to back by elbow height and wrist direction. Every tile is taken from the [check videos](04_Media/), replaying recorded landmarks with no camera footage.

| Stage | Method | Code |
| --- | --- | --- |
| Face | Face Landmarker returns 478 points. A five-step calibration records your eye, mouth, brow and smile range, and a five-point gaze pass sets how far the eyes travel. Profiles store numbers only. | [face_engine.js](02_Source/face_engine.js) · [face_calibration.js](02_Source/face_calibration.js) · [face_profile.js](02_Source/face_profile.js) |
| Hands | Hand Landmarker returns 21 points per hand. Missed hands are retried on a brightened copy of the same frame. Palm base, wrist speed and knuckle layout keep left and right apart. A One Euro filter scales speed by palm size. | [hand_engine.js](02_Source/hand_engine.js) · [hand_tracking.js](02_Source/hand_tracking.js) · [hand_capture.js](02_Source/hand_capture.js) |
| Arms and body | Pose Landmarker Full supplies shoulders, elbows, wrists and hips. Elbows are solved from shoulder-to-wrist distance and projected bone lengths. The torso moves, tilts and scales around the collar. | [hands_drag.js](02_Source/hands_drag.js) · [torso_tracking.js](02_Source/torso_tracking.js) |
| Contact and layering | Face touches, palms on the chest, pressed palms and hands behind the head are checked separately. Each lock of long hair gets a center line from its transparency and bends around the sleeve. | [face_surface.js](02_Source/face_surface.js) · [palm_contact.js](02_Source/palm_contact.js) · [hair_contact.js](02_Source/hair_contact.js) · [elbow.js](02_Source/elbow.js) |

On an M4 Pro with simulated 720p input at 30 fps, face and hand tracking ran about 30 times a second, pose about 29, and drawing about 60 frames a second. A single camera can only estimate depth and contact, so a hand hovering in front of the face may count as touching it. See [Hands and body](00_Start/HandTracking.md) and [Face calibration](00_Start/Tracking.md) for details.

### Interaction recordings

Jump to [head turns](07_Promo/03_Preview/Feature-tour.mp4#t=12), [hand placement](07_Promo/03_Preview/Feature-tour.mp4#t=20) or [wind comparison](07_Promo/03_Preview/Feature-tour.mp4#t=35) in the tour. The timestamps on each plate refer to the individual clips.

[![Two press, lift and release sequences with the pointer marked in red](00_Start/Figures/VideoHands.jpg)](00_Start/Figures/VideoHands.jpg)

**Fig. 18　Press, lift, release.** The red ring marks a held pointer. Lift the hand on screen right, release it and move the other hand. Both hands keep their poses after the cursor moves away. [Watch the 9 s capture](07_Promo/03_Preview/Hands.mp4)

[![Matching frames at 0% and 150% wind show hair and ribbon movement](00_Start/Figures/VideoWind.jpg)](00_Start/Figures/VideoWind.jpg)

**Fig. 19　No wind above, 150% below.** Each column shows the same frame. The hair tips and ribbons near the waist sweep left, draw back and swing right. Rebound stays at the same setting in both rows. [Watch the comparison](04_Media/Wind.mp4)

[![V signs, hands near the face, fists and open palms](00_Start/Figures/VideoDance.jpg)](00_Start/Figures/VideoDance.jpg)

**Fig. 20　Four moments in the dance.** Follow the shoulders, elbows, wrists and belt through V signs, hands by the cheeks, clenched fists and open palms. The motion spans 635 frames at 60 fps, about 10.58 seconds. [Watch the full dance](04_Media/Sandrone.mp4)

**Voice and lip sync**　Click 听语音 to hear one line and 停止 to interrupt. The player stays silent when idle. The preview uses two recorded lines for the opening and tea invitation. Seventeen new lines are currently subtitled. [Storyboard, script and edit notes](07_Promo/README.md)

<details>
<summary>Details · Retarget the dance and repair the chest edges</summary>

The [joint and glove data](03_Assets/Motion/) come from the Trackmaker hand dance, 635 frames at 60 fps, about 10.58 seconds. [dance.py](02_Source/dance.py) uses projected neck, shoulder, chest, waist and hip tracks to calculate movement and bending before attaching the arms to the moving torso. Watch the belt follow a sweeping gesture.

Raising the arms exposed old outlines and garment edges hidden by the sleeves. At build time [arm_parts.py](02_Source/arm_parts.py) merges skin layers 096, 097 and 098, cleans up the outlines and separates shoulder and torso surfaces with about 28 px of overlap under the bodice. It reconstructs both side seams from the alpha edge of layer 082. [elbow.js](02_Source/elbow.js) joins the sleeves during bends. The PSD retains the original parts.

[wrist_stabilize.py](02_Source/wrist_stabilize.py) corrects isolated wrist flips. [glove_pack.py](02_Source/glove_pack.py) solves visibility offline and traces 2D gloves. [hands_drag.js](02_Source/hands_drag.js) solves the elbow and wrist from the shoulder, reach and drag target, preserving the finger pose for that frame. Fast drags use intermediate steps and rotate the wrist around the point caught on the palm or fingertip, within the arm’s reach. The glove outline keeps open finger gaps separate while sealing tiny holes inside a fist. See the [drag demo](04_Media/Drag.mp4) and [wind comparison](04_Media/Wind.mp4).

</details>

<details>
<summary>Details · Sync dialogue to mouth shapes</summary>

The [dialogue manifest](03_Assets/Voice/lines.json) lists three Mandarin character voice clips cut from a local copy of [Bilibili compilation BV1nJTB6bEhs](https://www.bilibili.com/video/BV1nJTB6bEhs/). Each `file` points to an M4A in that folder and `text` supplies the subtitle. Update both when replacing recordings, then rebuild.

[spoken.py](02_Source/spoken.py) embeds the clips. [visemes.py](02_Source/visemes.py) calls FFmpeg to decode 16 kHz mono audio. It analyzes 40 ms windows, using level, noise and frequency-band energy to estimate mouth opening, rounding and spreading at 60 samples per second. [speech.js](02_Source/speech.js) interpolates these tracks at the audio playback time and [expressions.js](02_Source/expressions.js) blends them into the face. Dancing, dragging or hiding the page interrupts speech. Each click plays one line. The player never starts another line on its own.

[View the dialogue and caption sample](00_Start/Voice.jpg). The mouth shapes are acoustic estimates. Listen to the results when judging precise syllable timing.

</details>

## 9 Conclusion and limitations

**Takeaways**

1. Part quality determines whether a character can be animated: in the first version, the headdress, bangs and side hair each retain a hidden underlayer, so that lifting an individual part never exposes a hole.
2. Inpainting should be confined to the gap and composited strictly through masks; the assignment of each line to a layer should be checked jointly with the neck and body.
3. Corner poses must be sampled, since diagonal perspective cannot be obtained by summing horizontal and vertical offsets.

**Limitations**　The first version did not retain a reproducible Codex prompt or random seed. For a new character, the eye regions and the registration must be measured anew, as these values do not transfer. A single camera provides only an estimate of depth and contact, so a hand hovering in front of the face may be interpreted as touching it. This workflow has no Cubism model export (`.moc3`).

## Reproduction and verification

**Offline use**　[Download the HTML file](https://github.com/Furinaaa-Cancan/remlab-live2d-studio/releases/download/v1.0.0/Sandrone-Live2D-v1.0.0.html) (about 17 MB) and open it in a browser with WebGL 2. It includes the model and audio. [Release notes and checksums](https://github.com/Furinaaa-Cancan/remlab-live2d-studio/releases/tag/v1.0.0) · [Private npm package](01_Player/README.md)

**Build from source**　Use Python 3.13 and FFmpeg. Run these commands from the repository root on macOS or Linux.

```sh
ffmpeg -version
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r 02_Source/requirements.txt
python3 02_Source/dance.py
python3 02_Source/portal.py
```

These scripts replace [Motion.html](01_Player/Motion.html), [index.html](01_Player/index.html) and [Lookbook.html](01_Player/Lookbook.html). For layout edits, change the [templates](01_Player/templates/) and run the last command. New characters require fresh part mappings, head offsets, shoulder anchors and masks.

### Verification results

| Check | Observed result |
| --- | --- |
| [Parts and composite](03_Assets/Layers/) | 103 sequential IDs, 94 initially visible. The 960 × 1200 RGBA composite matched the recorded pixel checksum. |
| [Interaction](02_Source/verify_interaction.py) | All four combinations passed on Studio and Lookbook with a mouse at 1440 px and emulated touch at 390 px. |
| [Arm continuity](02_Source/verify_dance.py) | 635 frames × two arms gave 1,270 checks with no detected gaps from shoulder to palm. |

The continuity test checks pixel connectivity. Sleeve overlap and doubled outlines still need slow-motion review. Touch emulation covers a limited set of devices. [Run the checks](00_Start/Build.md)

<details>
<summary>Check dimensions, layer order and the default transparent composite with Pillow</summary>

After installing the build dependencies above, run this at the repository root. The expected hash covers the original RGBA pixels without the background.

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
<summary>Which files change with new artwork?</summary>

After editing a PSD in [05_Artwork](05_Artwork/), update the parts and coordinates in [03_Assets](03_Assets/). [dance.py](02_Source/dance.py) packs the first four rows below into `Motion.html`.

| Project files | Output | What to update |
| --- | --- | --- |
| [PNG parts and manifest](03_Assets/Layers/) | Textures and groups | Keep the 960 × 1200 canvas. Update `x`, `y` and `size` after trimming. Renumbered parts need matching IDs in [Assets](02_Source/motion.py), `dance.py`’s `package()`, expressions and sleeves. |
| [Face registration and back hair](03_Assets/Rig/) | Nine pose meshes and animated back hair | Refit the [face and offsets](02_Source/transfer.py), [eye and mouth regions](02_Source/expressions.js), [jaw](02_Source/jaw.py) and [headband](02_Source/headband.py). Animation skips parts 101–103 and uses `Rig/后脑补画.png`. |
| [Joints and gloves](03_Assets/Motion/) | 635 frames of motion and hand shapes | For new proportions, adjust `ANCHORS` and garment masks in [arm_parts.py](02_Source/arm_parts.py), then recalibrate `retarget()` in `dance.py`. Keep joint and glove frames aligned. |
| [Dialogue and recordings](03_Assets/Voice/) · [Music](03_Assets/Audio/) | Captions, lip tracks and audio | For new lines, pair each `file` with its `text` and rebuild. Visual edits need no audio changes. |
| `Motion.html` and [two templates](01_Player/templates/) | `index.html`, `Lookbook.html` | Layout only? Edit the templates and rerun [portal.py](02_Source/portal.py). Asset or runtime changes need both scripts in order. |

</details>

<details>
<summary>How to verify a fresh build</summary>

1. **Check the outputs.** The scripts overwrite three HTML files in [01_Player](01_Player/) and print their names and byte counts. Open `index.html` alone in an empty folder offline. Expect a paused V sign at 2.20 s.
2. **Run the [checks](00_Start/Build.md).** The [interaction test](02_Source/verify_interaction.py) should print one panel `OK` and four page `OK` results for mouse and emulated touch on both layouts. The [arm test](02_Source/verify_dance.py) should report `iteration = 1270` and `misses = 0` for shoulder-to-palm continuity across 635 frames per arm.
3. **Inspect seams and listen for pauses.** In slow motion, check shoulders at 0.85–1.50 s, elbow at 5.28 s and fingertips at 9.35 s. Vary wind and watch the pendant stay anchored. Drag the face, pin and reset both hands, then adjust and reset all 13 controls. Play the three lines individually. Check captions, mouth closure in pauses and silence after each line. Start the dance mid-line to check interruption.

</details>

<details>
<summary>Troubleshooting</summary>

| Symptom | First check |
| --- | --- |
| The loading screen stays up | Run `!!document.createElement('canvas').getContext('webgl2')` in the browser console. If false, check graphics acceleration or try a browser with WebGL 2. If true, compare the first console error with [init()](02_Source/dance.js). |
| Lip movement stays the same after a dialogue edit | Click 听语音 in Studio. The lower speaker controls music only. Check M4A paths in `lines.json` and FFmpeg, then rerun both scripts. [sample()](02_Source/speech.js) follows playback time. Caption edits leave lips unchanged. |
| A second chin line appears when looking up | Hide the face base and look for an old V on the neck or clothing. Keep the contour on the moving face and refit the neck repair in [Assets](02_Source/motion.py). |
| A second skin outline appears when the arm rises | Inspect parts 096–098 together for a resting arm outline and compare the garment edge on 082. Refit the repair regions in [`_skin()` and `_bodice()`](02_Source/arm_parts.py). |
| Dragging turns the head or the hand springs back | Select 比 V and start on the white palm. Enable 松手保留位置 to hold the pose. If a new rig still misses, check the wrist coordinates in [pick()](02_Source/hands_drag.js) and the [glove hit region](02_Source/gloves.js). |

</details>

[Tests, web build and recording](00_Start/Build.md)　·　[Controls](00_Start/Controls.md)　·　[Feature tour assets](07_Promo/README.md)

<details>
<summary>Details · Publish the interactive page</summary>

The [Studio template](01_Player/templates/Studio.html) wraps the motion player. Save [index.html](01_Player/index.html) and open it in a browser with WebGL 2. It includes the model, motion and audio and runs without Cubism. [Lookbook](01_Player/Lookbook.html) has a collapsible panel. [Motion](01_Player/Motion.html) supports slow playback.

The [web build](02_Source/site_capture.py) turns [Live.html](01_Player/Live.html) into a live face, finger, arm and torso tracker. All tracking assets load from this site. The workflow poster sits below the tracker; the tracking figure is Fig. 17. Follow the [build notes](00_Start/Build.md) to test locally, then run the [Pages workflow](.github/workflows/pages.yml) on main.

The browser receives the runtime layers, geometry, and voice clips. Visitors can save those assets. The original PSDs, build scripts and earlier drafts stay out of the public deployment. Check permissions for replacement assets before publishing.

</details>

## About REM Lab

REM Lab is an independent research lab working in four areas: Live2D character modelling and motion, AI speech synthesis, AI song covers, and 3D character modelling. Its work covers asset construction, experimental validation and finished pieces. This repository belongs to the Live2D character modelling and motion area.

REM Lab's research collaborators currently come from universities in China and abroad, together with an engineer based in Toronto, and work jointly on research questions and engineering practice.

- **China:** Tsinghua University, Peking University, University of Chinese Academy of Sciences, Shanghai Jiao Tong University, Zhejiang University, Nanjing University, Beihang University, The Hong Kong University of Science and Technology, Wuhan University, Tianjin University, Xi'an Jiaotong University, East China Normal University and others
- **Overseas:** Imperial College London, University of Cambridge, ETH Zurich, University College London, Nanyang Technological University, University of Melbourne, Technical University of Munich, Australian National University, University of Toronto, University of Glasgow, Boston University and others

## License

**Noncommercial use only.** Original code is available under [PolyForm Noncommercial 1.0.0](LICENSES/PolyForm-Noncommercial-1.0.0.txt). Characters, artwork, layers, motion data, recordings, music and bundles containing these assets are excluded. Public downloads grant no right to redistribute the assets or bundles. See the [scope and required notice](LICENSE.md).
