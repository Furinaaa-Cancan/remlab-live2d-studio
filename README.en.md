<p align="center"><a href="README.md">简体中文</a> · <strong>English</strong></p>

<h1 align="center">Sandrone · Interactive Live2D portrait</h1>

<p align="center">One portrait · <strong>103</strong> character parts + 1 background · <strong>9</strong> head poses · <strong>13</strong> live controls · <a href="LICENSE.md"><strong>Noncommercial use only</strong></a></p>

<p align="center"><a href="https://furinaaa-cancan.github.io/sandrone-live2d/">Try it live ↗</a>　·　<a href="07_Promo/03_Preview/Feature-tour.mp4">60 s feature tour</a>　·　<a href="https://github.com/Furinaaa-Cancan/sandrone-live2d/releases/tag/v1.0.0">Offline v1.0.0</a>　·　<a href="#making-the-portrait">Methods</a>　·　<a href="#rebuild-and-verify">Build and verify</a></p>

<p align="center">
  <a href="https://furinaaa-cancan.github.io/sandrone-live2d/"><img src="00_Start/Studio.jpg" width="100%" alt="Sandrone Portal with a draggable portrait and controls for wind, head, face, poses and expressions"></a>
</p>

**Portal**　Click the image to open the player. Drag the face to turn the head or a glove to pose an arm. Enable 松手保留位置 to pose both hands in sequence. The controls sit on the right on desktop and below the portrait on a phone in portrait mode.

[Controls](00_Start/Controls.md)　·　[Panel recording](04_Media/Studio.mp4)　·　[Layer viewer](05_Artwork/Layers.html)　·　[Private npm package](01_Player/README.md)

## From one portrait to a 104-layer PSD

[![Six stages from the portrait through 5, 12, 15 and 28 layers to 103 character parts plus the background](00_Start/Figures/Layers.jpg)](00_Start/Figures/Layers.jpg)

**Fig. 1　Layer separation.** Google Flow split the [portrait](05_Artwork/Portrait.png) into five layers. Seven more splits produced [12 layers](05_Artwork/Flow-12.psd). Replacing one eye layer with four gave a 15-layer reference. Separating left and right and filling occluded regions produced the [28-layer working file](05_Artwork/Refined-28.psd). The [final PSD](05_Artwork/Sandrone.psd) contains 104 pixel layers.

### All 103 character parts

| Parts | IDs | Total | Initially visible |
| --- | :---: | ---: | ---: |
| Hair and headdress | 001–035 | 35 | 35 |
| Face and features | 036–068 | 33 | 24 |
| Shoulders, sleeves and clothing | 069–099 | 31 | 31 |
| Neck and back hair | 100–103 | 4 | 4 |
| **Character** | **001–103** | **103** | **94** |

[![All parts numbered 001 to 103, with nine expression replacements underlined in red](00_Start/Figures/Atlas.jpg)](00_Start/Figures/Atlas.jpg)

**Fig. 2　Part atlas.** Click to enlarge and match IDs to the [PNG manifest](03_Assets/Layers/图层与坐标.json). The nine underlined parts start hidden, four for closed eyes (036–039) and five for an open mouth (058–062). The ivory background brings the visible PSD count to 95.

### Eye separation and chin repair

[![Four eye layers recomposed, followed by a 20 px chin lift to check gaps and doubled outlines](00_Start/Figures/Repair.jpg)](00_Start/Figures/Repair.jpg)

**Fig. 3　A 20 px lift exposes hidden edges.** The top row separates and recomposes the lashes, highlights, irises and eye whites. Below, the neck and clothing stay fixed. Filling the gap reveals a second chin line. Moving that outline to the face leaves a faint shading transition.

## Motion and interaction

The [one-minute rough cut](07_Promo/03_Preview/Feature-tour.mp4) shows head turns at 12–20 s, hand placement at 20–29 s and wind at 29–38 s. The timestamps on the plates refer to their individual source clips.

### Head turns across nine poses

[![Three yaw samples by three pitch samples](00_Start/Figures/Nine.jpg)](00_Start/Figures/Nine.jpg)

**Fig. 4　From center to corner.** Yaw and pitch each sample −30°, 0° and +30°. Within each quadrant the player interpolates between the center, horizontal, vertical and diagonal poses. Follow the far eye, headdress and jaw around the perimeter. [Watch the 8 s capture](07_Promo/03_Preview/Nine.mp4)

### Placing both hands

[![Two press, lift and release sequences with the pointer marked in red](00_Start/Figures/VideoHands.jpg)](00_Start/Figures/VideoHands.jpg)

**Fig. 5　Press, lift, release.** The red ring marks a held pointer. Lift the hand on screen right, release it and move the other hand. Both hands keep their poses after the cursor moves away. [Watch the 9 s capture](07_Promo/03_Preview/Hands.mp4)

### Wind at matching frames

[![Matching frames at 0% and 150% wind show hair and ribbon movement](00_Start/Figures/VideoWind.jpg)](00_Start/Figures/VideoWind.jpg)

**Fig. 6　No wind above, 150% below.** Each column shows the same frame. The hair tips and ribbons near the waist sweep left, draw back and swing right. Rebound stays at the same setting in both rows. [Watch the comparison](04_Media/Wind.mp4)

### The hand dance

[![V signs, hands near the face, fists and open palms](00_Start/Figures/VideoDance.jpg)](00_Start/Figures/VideoDance.jpg)

**Fig. 7　Four moments in the dance.** Follow the shoulders, elbows, wrists and belt through V signs, hands by the cheeks, clenched fists and open palms. The motion spans 635 frames at 60 fps, about 10.58 seconds. [Watch the full dance](04_Media/Sandrone.mp4)

**Voice and lip sync**　Click 听语音 to hear one line and 停止 to interrupt. The player stays silent when idle. The preview uses two recorded lines for the opening and tea invitation. Seventeen new lines are currently subtitled. [Storyboard, script and edit notes](07_Promo/README.md)

## Making the portrait

Start with the [approved v04 portrait](05_Artwork/Portrait.png) to follow the artwork stages. To rebuild the player, start with the [PNG crops and coordinates](03_Assets/Layers/). The repository includes intermediate PSDs and final parts. The build scripts use prepared assets. A new character needs its own extraction, retouching and rig.

<details>
<summary>1. Open Google Flow through Tabbit</summary>

We used Tabbit to operate Google Flow in the browser. **Image Extract** separated the portrait. **Nano Banana 3 (NB3)** in the image editor supplied local reference art. Coordinates start at the top left of the working canvas. Left and right refer to the viewer. Record your own canvas size when working with another image.

1. Upload the approved portrait to Image Extract. Save the five initial RGBA crops for the headdress, hair, face and neck, dressed body, and background. For each crop keep the filename, top-left x and y, dimensions, scale, opacity and front-to-back order. A tightly cropped ribbon needs its original offset.
2. Select the face and neck and use the scissors to separate the features from the blank face and neck. Isolate the eyes from the features, then split the remainder into blush and a combined brow, nose and mouth layer. Split the blank base into the face with ears and the neck with shoulders. That makes four splits.
3. Split the hair, then split the layer that still contains the main hair mass. This yielded short hair with bangs, both long locks, and ribbons with stray hairs. Split the headdress to isolate its two red ribbons. Choose each next layer by its thumbnail. After seven splits in this session the tool displayed “Maximum of 12 layers reached”.
4. Composite the crops in place. Inspect highlights, duplicate ribbons, the black choker and gold pendant. Moving the clothing forward one step, between the face and neck, restored the jewelry. The 12-layer PSD preserves this corrected order.

</details>

<details>
<summary>2. Extract both eyes again, then separate left and right locally</summary>

In the same project we chose 更多选项 → 改编工具 to create a separate copy of Image Extract. Opening the original tool in a new tab restored the same 12 layers. Upload the transparent eye pair from layer 06. Keep its original rectangle at **(333, 378), 299 × 72 px**.

Align all four returned images to that rectangle. Stack the lash and liner layer, highlights, irises with pupils, and whites from front to back. Each still contains both eyes. Hide the original pair to get **12 − 1 + 4 = 15 layers**. Inspect iris color and edges, which changed slightly during the second extraction.

Locally, cut along transparent gaps to separate the two eyes, upper and lower lines, brows, blush, long locks and ribbons. Isolate the nose tip and closed mouth. Assign faint edge pixels to the nearest part. Recompose each group and compare all alpha values and the RGBA of visible pixels with its source to catch lost eyelashes.

</details>

<details>
<summary>3. Fill the neck with NB3 and move the chin line with the face</summary>

Hiding the face revealed a V-shaped gap at the top of the neck. These steps summarize the editing instructions used for that patch.

1. Crop the neck and shoulders. Mark the hidden upper neck and gap in green, leaving the surrounding skin, outline and collarbones visible. Ask NB3 to replace the green with continuous warm skin, extend the fine outlines on both sides and retain the neck width, alignment, collarbones and soft shadow under the jaw.
2. Align the 2048 × 2048 result. Keep only the missing pixels behind the original neck, masked to the fully opaque area of the neutral face. Replacement layer 10 measures 279 × 187 px at (343, 510).
3. Keep the body, neck and background still. Moving the head up 20 px revealed 1,495 newly covered pixels but also a stationary dark V on the clothing. Transfer the old chin line from clothing layer 11 to face layer 09. Replace all three layers together and move the head 16 px in each horizontal direction to check for a second edge.

The production check reopened the 28-layer PSD and composited it in 8-bit RGBA. In the neutral pose, zero of 1,152,000 pixels differed from the 15-layer reference with the replacement eyes. This comparison uses the Flow canvas. The original portrait has a different resolution and some brushwork changed during extraction.

</details>

<details>
<summary>4. Separate moving parts and paint what they uncover</summary>

- **Eyes and mouth.** Generate separate closed-eye and open-mouth references with NB3. Register the corners and keep only the local patches. The four closed-eye parts are a lash line and lid crease per side. The five open-mouth parts are the upper edge, lower edge, upper teeth, tongue and cavity. Toggle each pair of states in the PSD.
- **Hair and clothing.** Cut along strand direction, seams and overlaps. Organize overlapping ribbons into main strips and forked tails. The first Flow result supplied inner-hair texture. Refit it to the silhouette and fill the area between the ears and jaw. A second rear-view request failed. Lift the white bow, pendant and waist cords and extend the adjacent garment colors underneath.
- **Check coverage.** Move the face 32 px left and right and 20 px up to inspect behind the ears and neck. Move hair and headdress parts 2, 4 and 6 px in four directions to expose cracks. Production checks covered 372 small shifts. The default composite with background matched the 28-layer working file pixel for pixel. Check large motions separately.

The [manifest](03_Assets/Layers/图层与坐标.json) lists 103 cropped PNGs. Hair and headwear account for 35, face and features 33, sleeves and clothing 31, neck and back hair 4. The neutral pose shows 94 parts. Closed-eye parts 036–039 and open-mouth parts 058–062 start hidden. The PSD counts the background separately. The manifest starts at the front, so composite in reverse order.

</details>

<details>
<summary>Check dimensions, layer order and the default transparent composite with Pillow</summary>

After installing the build dependencies below, run this at the repository root. The expected hash covers the original RGBA pixels without the background.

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
<summary>5. Build the nine head poses and wind response</summary>

After testing blinks and turns on the front view, we adapted geometric displacements from an earlier Rem rig, revision 34, to Sandrone’s face width and feature centers. The textures come from Sandrone’s layers. [registration.json](03_Assets/Rig/registration.json) and [face.npz](03_Assets/Rig/face.npz) contain the fitted data.

- [transfer.py](02_Source/transfer.py) builds meshes at all combinations of −30, 0 and +30 for X and Y. Positive X turns toward screen right and positive Y looks up. [dance.js](02_Source/dance.js) interpolates between the center, horizontal, vertical and diagonal poses in each quadrant. Check all nine positions and drag between them, watching the far eye narrow and the eyes change relative height.
- [jaw.py](02_Source/jaw.py) follows the transparent face boundary to shape the jaw during pitch. [headband.py](02_Source/headband.py) projects the curved band and keeps the hairline, temples and ribbon roots attached. Look up to check the neck shadow and back hair.
- [wind.py](02_Source/wind.py) assigns vertex weights, [springs.js](02_Source/springs.js) updates motion at 120 Hz and [airflow.js](02_Source/airflow.js) applies offsets to strands, ribbons and cloth. Turn the wind down to zero to isolate rebound after a drag. Restore the wind and check that the red brooch stays with the torso.

</details>

<details>
<summary>6. Retarget the dance and repair the chest edges</summary>

The [joint and glove data](03_Assets/Motion/) come from the original 《头好痒》 performance, 635 frames at 60 fps, about 10.58 seconds. [dance.py](02_Source/dance.py) uses projected neck, shoulder, chest, waist and hip tracks to calculate movement and bending before attaching the arms to the moving torso. Watch the belt follow a sweeping gesture.

Raising the arms exposed old outlines and garment edges hidden by the sleeves. At build time [arm_parts.py](02_Source/arm_parts.py) merges skin layers 096, 097 and 098, cleans up the outlines and separates shoulder and torso surfaces with about 28 px of overlap under the bodice. It reconstructs both side seams from the alpha edge of layer 082. [elbow.js](02_Source/elbow.js) joins the sleeves during bends. The PSD retains the original parts.

[wrist_stabilize.py](02_Source/wrist_stabilize.py) corrects isolated wrist flips. [glove_pack.py](02_Source/glove_pack.py) solves visibility offline and traces 2D gloves. [hands_drag.js](02_Source/hands_drag.js) solves the elbow and wrist from the shoulder, reach and drag target, preserving the finger pose for that frame. Fast drags use intermediate steps and rotate the wrist around the point caught on the palm or fingertip, within the arm’s reach. The glove outline keeps open finger gaps separate while sealing tiny holes inside a fist. See the [drag demo](04_Media/Drag.mp4) and [wind comparison](04_Media/Wind.mp4).

</details>

<details>
<summary>7. Sync dialogue to mouth shapes</summary>

The [dialogue manifest](03_Assets/Voice/lines.json) lists three Mandarin character voice clips cut from a local copy of [Bilibili compilation BV1nJTB6bEhs](https://www.bilibili.com/video/BV1nJTB6bEhs/). Each `file` points to an M4A in that folder and `text` supplies the subtitle. Update both when replacing recordings, then rebuild.

[spoken.py](02_Source/spoken.py) embeds the clips. [visemes.py](02_Source/visemes.py) calls FFmpeg to decode 16 kHz mono audio. It analyzes 40 ms windows, using level, noise and frequency-band energy to estimate mouth opening, rounding and spreading at 60 samples per second. [speech.js](02_Source/speech.js) interpolates these tracks at the audio playback time and [expressions.js](02_Source/expressions.js) blends them into the face. Dancing, dragging or hiding the page interrupts speech. Each click plays one line. The player never starts another line on its own.

[View the dialogue and caption sample](00_Start/Voice.jpg). The mouth shapes are acoustic estimates. Listen to the results when judging precise syllable timing.

</details>

<details>
<summary>8. Publish the interactive page</summary>

The [Studio template](01_Player/templates/Studio.html) wraps the motion player. Save [index.html](01_Player/index.html) and open it in a browser with WebGL 2. It includes the model, motion and audio and runs without Cubism. [Lookbook](01_Player/Lookbook.html) has a collapsible panel. [Motion](01_Player/Motion.html) supports slow playback.

For the web build, [site_build.py](02_Source/site_build.py) packs the compressed model separately. The page displays the initial pose while the [loader](02_Source/site_boot.js) restores the meshes and gloves. The controls appear when the model is ready. The music and three voice clips load on demand. Follow the [build notes](00_Start/Build.md) to test locally. Run the [Pages workflow](.github/workflows/pages.yml) manually to publish from the main branch.

The browser receives the runtime layers, geometry, voice and music. Visitors can save those assets. The original PSDs, build scripts and earlier drafts stay out of the public deployment. Check permissions for replacement assets before publishing.

</details>

## Rebuild and verify

To use the player, download the [v1.0.0 offline HTML](https://github.com/Furinaaa-Cancan/sandrone-live2d/releases/tag/v1.0.0) and open it in a browser with WebGL 2. Users with access to the private package can also preview it through [GitHub Packages](01_Player/README.md).

Use Python 3.13 and make sure **FFmpeg** is on your system path. Packaging uses it for voice analysis. The prebuilt HTML needs only a browser. Run from the repository root.

```sh
ffmpeg -version
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r 02_Source/requirements.txt
python3 02_Source/dance.py
python3 02_Source/portal.py
```

These scripts replace [Motion.html](01_Player/Motion.html), [index.html](01_Player/index.html) and [Lookbook.html](01_Player/Lookbook.html). For layout edits, change the [templates](01_Player/templates/) and run the last command. New characters require fresh part mappings, head offsets, shoulder anchors and masks.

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

## License

**Noncommercial use only.** Original code is available under [PolyForm Noncommercial 1.0.0](LICENSES/PolyForm-Noncommercial-1.0.0.txt). Characters, artwork, layers, motion data, recordings, music and bundles containing these assets are excluded. Public downloads grant no right to redistribute the assets or bundles. See the [scope and required notice](LICENSE.md).
