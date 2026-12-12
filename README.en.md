# Sandrone · Interactive Live2D portrait

**[Open the live player](https://sandrone-live2d.beefyyarrow64.chatgpt.site/)** · **[Download the standalone player](01_Player/index.html?raw=1)** · [简体中文](README.md) · [Controls](00_Start/Controls.md) · [Studio demo](04_Media/Studio.mp4) · [Making the portrait](#making-the-portrait)

Save just [01_Player/index.html](01_Player/index.html). If GitHub opens its file view, choose **Download raw file** at the top right. Open the saved HTML in a browser with WebGL 2. The model, animation and audio are embedded. You can pose Sandrone, play the dance and hear her dialogue offline without a server or Cubism.

[![Sandrone on the left and the persistent control panel on the right](00_Start/Studio.jpg)](01_Player/index.html)

## Try it

1. Click 听语音 in the upper left for one line of Mandarin dialogue with captions and synchronized mouth movement. Click 停止 to stop. The player stays quiet until the next request. The speaker below the stage controls the music.
2. Choose 比 V and drag a white glove. Enable 松手保留位置 to place each hand separately. 双手复位 returns both to the recorded pose. Drag the face to turn the head.
3. Play the [dance](04_Media/Sandrone.mp4), set 风力 to 150% and hold 按住无风 to compare hair and fabric movement. On narrow screens the panel moves below the character.

Studio has **13 parameters**. Wind and fabric controls adjust wind, rebound, hair, ribbons and cloth. Head controls adjust yaw, pitch and roll. Face controls adjust horizontal and vertical gaze, eyelid closure, mouth opening and the jelly-eye effect.

The [lookbook](01_Player/Lookbook.html) opens its panel from the upper right. Use the [motion player](01_Player/Motion.html) for poses and slow playback or the [layer viewer](05_Artwork/Layers.html) to isolate parts. Each page works independently. The one-line voice preview is in Studio.

## Making the portrait

Start with the [approved v04 portrait](05_Artwork/Portrait.png) to follow the artwork stages. To rebuild the player, start with the [PNG crops and coordinates](03_Assets/Layers/). The repository includes intermediate PSDs and final parts. The build scripts use prepared assets. A new character needs its own extraction, retouching and rig.

| Stage | Result | Inspect |
| --- | --- | --- |
| Portrait to Flow | 1122 × 1402 original, 960 × 1200 working canvas, 5 layers split into 12 | [Flow-12.psd](05_Artwork/Flow-12.psd) |
| Eye extraction and repairs | 15-layer reference split locally into 28 layers, both including the background | [Refined-28.psd](05_Artwork/Refined-28.psd) |
| Parts for animation | 103 character parts plus an ivory background, 104 pixel layers in the PSD | [Sandrone.psd](05_Artwork/Sandrone.psd) · [Overview](05_Artwork/Layer-Overview.jpg) · [Expressions and back hair](05_Artwork/Expressions.jpg) |
| Rig and playback | Nine poses, 635 frames of motion, 2D gloves, wind and dialogue | [Assets](03_Assets/) · [Source](02_Source/) · [Players](01_Player/) |

### 1. Open Google Flow through Tabbit

We used Tabbit to operate Google Flow in the browser. **Image Extract** separated the portrait. **Nano Banana 3 (NB3)** in the image editor supplied local reference art. Coordinates start at the top left of the working canvas. Left and right refer to the viewer. Record your own canvas size when working with another image.

1. Upload the approved portrait to Image Extract. Save the five initial RGBA crops for the headdress, hair, face and neck, dressed body, and background. For each crop keep the filename, top-left x and y, dimensions, scale, opacity and front-to-back order. A tightly cropped ribbon needs its original offset.
2. Select the face and neck and use the scissors to separate the features from the blank face and neck. Isolate the eyes from the features, then split the remainder into blush and a combined brow, nose and mouth layer. Split the blank base into the face with ears and the neck with shoulders. That makes four splits.
3. Split the hair, then split the layer that still contains the main hair mass. This yielded short hair with bangs, both long locks, and ribbons with stray hairs. Split the headdress to isolate its two red ribbons. Choose each next layer by its thumbnail. After seven splits in this session the tool displayed “Maximum of 12 layers reached”.
4. Composite the crops in place. Inspect highlights, duplicate ribbons, the black choker and gold pendant. Moving the clothing forward one step, between the face and neck, restored the jewelry. The 12-layer PSD preserves this corrected order.

### 2. Extract both eyes again, then separate left and right locally

In the same project we chose 更多选项 → 改编工具 to create a separate copy of Image Extract. Opening the original tool in a new tab restored the same 12 layers. Upload the transparent eye pair from layer 06. Keep its original rectangle at **(333, 378), 299 × 72 px**.

Align all four returned images to that rectangle. Stack the lash and liner layer, highlights, irises with pupils, and whites from front to back. Each still contains both eyes. Hide the original pair to get **12 − 1 + 4 = 15 layers**. Inspect iris color and edges, which changed slightly during the second extraction.

Locally, cut along transparent gaps to separate the two eyes, upper and lower lines, brows, blush, long locks and ribbons. Isolate the nose tip and closed mouth. Assign faint edge pixels to the nearest part. Recompose each group and compare all alpha values and the RGBA of visible pixels with its source to catch lost eyelashes.

### 3. Fill the neck with NB3 and move the chin line with the face

Hiding the face revealed a V-shaped gap at the top of the neck. These steps summarize the editing instructions used for that patch.

1. Crop the neck and shoulders. Mark the hidden upper neck and gap in green, leaving the surrounding skin, outline and collarbones visible. Ask NB3 to replace the green with continuous warm skin, extend the fine outlines on both sides and retain the neck width, alignment, collarbones and soft shadow under the jaw.
2. Align the 2048 × 2048 result. Keep only the missing pixels behind the original neck, masked to the fully opaque area of the neutral face. Replacement layer 10 measures 279 × 187 px at (343, 510).
3. Keep the body, neck and background still. Moving the head up 20 px revealed 1,495 newly covered pixels but also a stationary dark V on the clothing. Transfer the old chin line from clothing layer 11 to face layer 09. Replace all three layers together and move the head 16 px in each horizontal direction to check for a second edge.

The production check reopened the 28-layer PSD and composited it in 8-bit RGBA. In the neutral pose, zero of 1,152,000 pixels differed from the 15-layer reference with the replacement eyes. This comparison uses the Flow canvas. The original portrait has a different resolution and some brushwork changed during extraction.

### 4. Separate moving parts and paint what they uncover

- **Eyes and mouth.** Generate separate closed-eye and open-mouth references with NB3. Register the corners and keep only the local patches. The four closed-eye parts are a lash line and lid crease per side. The five open-mouth parts are the upper edge, lower edge, upper teeth, tongue and cavity. Toggle each pair of states in the PSD.
- **Hair and clothing.** Cut along strand direction, seams and overlaps. Organize overlapping ribbons into main strips and forked tails. The first Flow result supplied inner-hair texture. Refit it to the silhouette and fill the area between the ears and jaw. A second rear-view request failed. Lift the white bow, pendant and waist cords and extend the adjacent garment colors underneath.
- **Check coverage.** Move the face 32 px left and right and 20 px up to inspect behind the ears and neck. Move hair and headdress parts 2, 4 and 6 px in four directions to expose cracks. Production checks covered 372 small shifts. The default composite with background matched the 28-layer working file pixel for pixel. Check large motions separately.

The [manifest](03_Assets/Layers/图层与坐标.json) lists 103 cropped PNGs. Hair and headwear account for 35, face and features 33, sleeves and clothing 31, neck and back hair 4. The neutral pose shows 94 parts. Closed-eye parts 036–039 and open-mouth parts 058–062 start hidden. The PSD counts the background separately. The manifest starts at the front, so composite in reverse order.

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

### 5. Build the nine head poses and wind response

After testing blinks and turns on the front view, we adapted geometric displacements from an earlier Rem rig, revision 34, to Sandrone’s face width and feature centers. The textures come from Sandrone’s layers. [registration.json](03_Assets/Rig/registration.json) and [face.npz](03_Assets/Rig/face.npz) contain the fitted data.

- [transfer.py](02_Source/transfer.py) builds meshes at all combinations of −30, 0 and +30 for X and Y. Positive X turns toward screen right and positive Y looks up. [dance.js](02_Source/dance.js) interpolates between the center, horizontal, vertical and diagonal poses in each quadrant. Check all nine positions and drag between them, watching the far eye narrow and the eyes change relative height.
- [jaw.py](02_Source/jaw.py) follows the transparent face boundary to shape the jaw during pitch. [headband.py](02_Source/headband.py) projects the curved band and keeps the hairline, temples and ribbon roots attached. Look up to check the neck shadow and back hair.
- [wind.py](02_Source/wind.py) assigns vertex weights, [springs.js](02_Source/springs.js) updates motion at 120 Hz and [airflow.js](02_Source/airflow.js) applies offsets to strands, ribbons and cloth. Turn the wind down to zero to isolate rebound after a drag. Restore the wind and check that the red brooch stays with the torso.

### 6. Retarget the dance and repair the chest edges

The [joint and glove data](03_Assets/Motion/) come from the original 《头好痒》 performance, 635 frames at 60 fps, about 10.58 seconds. [dance.py](02_Source/dance.py) uses projected neck, shoulder, chest, waist and hip tracks to calculate movement and bending before attaching the arms to the moving torso. Watch the belt follow a sweeping gesture.

Raising the arms exposed old outlines and garment edges hidden by the sleeves. At build time [arm_parts.py](02_Source/arm_parts.py) merges skin layers 096, 097 and 098, cleans up the outlines and separates shoulder and torso surfaces with about 28 px of overlap under the bodice. It reconstructs both side seams from the alpha edge of layer 082. [elbow.js](02_Source/elbow.js) joins the sleeves during bends. The PSD retains the original parts.

[wrist_stabilize.py](02_Source/wrist_stabilize.py) corrects isolated wrist flips. [glove_pack.py](02_Source/glove_pack.py) solves visibility offline and traces 2D gloves. [hands_drag.js](02_Source/hands_drag.js) solves the elbow and wrist from the shoulder, reach and drag target, preserving the finger pose for that frame. Fast drags use intermediate steps and rotate the wrist around the point caught on the palm or fingertip, within the arm’s reach. The glove outline keeps open finger gaps separate while sealing tiny holes inside a fist. See the [drag demo](04_Media/Drag.mp4) and [wind comparison](04_Media/Wind.mp4).

### 7. Sync dialogue to mouth shapes

The [dialogue manifest](03_Assets/Voice/lines.json) lists three Mandarin character voice clips cut from a local copy of [Bilibili compilation BV1nJTB6bEhs](https://www.bilibili.com/video/BV1nJTB6bEhs/). Each `file` points to an M4A in that folder and `text` supplies the subtitle. Update both when replacing recordings, then rebuild.

[spoken.py](02_Source/spoken.py) embeds the clips. [visemes.py](02_Source/visemes.py) calls FFmpeg to decode 16 kHz mono audio. It analyzes 40 ms windows, using level, noise and frequency-band energy to estimate mouth opening, rounding and spreading at 60 samples per second. [speech.js](02_Source/speech.js) interpolates these tracks at the audio playback time and [expressions.js](02_Source/expressions.js) blends them into the face. Dancing, dragging or hiding the page interrupts speech. Each click plays one line. The player never starts another line on its own.

[View the dialogue and caption sample](00_Start/Voice.jpg). The mouth shapes are acoustic estimates. Listen to the results when judging precise syllable timing.

### 8. Publish the interactive page

Build `01_Player/index.html` from the [Studio template](01_Player/templates/Studio.html) and the motion player. Check playback, hand dragging, speech and WebGL over local HTTP. Copy just that HTML into a separate site as `dist/index.html`. For this Site, `.openai/hosting.json` contains `{"static":{"directory":"dist","not_found_handling":"none"}}`. We deployed privately first, then granted access to anyone with the link. Rebuild and check the live page in a signed-out browser for each release. Pushing this private GitHub repository does not automatically update the Site.

The browser receives the runtime layers, geometry, voice and music. Visitors can save those assets. The original PSDs, build scripts and earlier drafts stay out of the public deployment. Check permissions for replacement assets before publishing.

## Rebuild and verify

Use Python 3.13 and make sure **FFmpeg** is on your system path. Packaging uses it for voice analysis. The prebuilt HTML needs only a browser. Run from the repository root.

```sh
ffmpeg -version
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r 02_Source/requirements.txt
python3 02_Source/dance.py
python3 02_Source/portal.py
```

`dance.py` packages the model, movement, gloves, music, dialogue and lip tracks from [03_Assets](03_Assets/) into `Motion.html`. Then `portal.py` embeds the same runtime in [two templates](01_Player/templates/) to produce `index.html` and `Lookbook.html`. The build overwrites all three generated pages. For outer-page edits alone, change the templates and rerun the last command.

For another character, rebuild the part manifest and ID mapping, then refit facial displacements, headband, jaw, shoulders and garment masks. These coordinates and bindings are specific to Sandrone. Replacing the reference PNG alone leaves the model unchanged.

- Open the newly built Studio file offline. Check head dragging, hand placement and reset, all 13 parameters, three subtitles and mouth closure during pauses. Playing the dance should interrupt speech.
- Slow down the sweep at 0.85–1.50 s to inspect the chest and shoulder seams. Check elbow thickness at 5.28 s and fingertips at 9.35 s. Vary the wind and watch the pendant stay anchored.
- [Checks and video export](00_Start/Build.md) lists optional dependencies and commands. `verify_interaction.py` checks mouse and emulated touch. `verify_dance.py` checks both arms for continuity frame by frame. Review lip sync and seam quality visually.

## Asset use

The character, artwork, music and voice recordings have their respective rights holders. Access to this repository does not grant redistribution rights.
