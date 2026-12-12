# Sandrone · Interactive Live2D portrait

[简体中文](README.md)　·　[Controls](00_Start/Controls.md)　·　[Studio demo](04_Media/Studio.mp4)　·　[Dance clip](04_Media/Sandrone.mp4)

[![Sandrone on the left and a persistent control panel on the right](00_Start/Studio.jpg)](01_Player/index.html)

## Open the player

Download the raw [01_Player/index.html](01_Player/index.html) file and open it in a browser with WebGL 2 enabled. It contains the model, choreography and audio. It runs offline. The controls sit to the right of the character on desktop and below her on narrow screens.

1. Choose the V pose (比 V) and drag a white glove. Enable 松手保留位置 to place each hand separately. Use 双手复位 to release both hands.
2. Drag the face to turn the head. The three head sliders adjust yaw, pitch and roll. Expand 面部细节 to adjust gaze, eyelids, mouth and eye highlights.
3. Seek to the beginning and play. Set 风力 to 150%. Hold 按住无风 to compare the same dance without wind, then release to restore the setting. Sound starts muted.

The [lookbook](01_Player/Lookbook.html) opens its controls from the upper right. Use the [motion player](01_Player/Motion.html) for pose selection and slow playback. The [layer viewer](05_Artwork/Layers.html) isolates individual pieces of the artwork. Each page works as a standalone download.

## Files

| Directory | Contents |
| --- | --- |
| [00_Start](00_Start/) | Bilingual controls, build notes and screenshots |
| [01_Player](01_Player/) | Studio, lookbook, motion player and editable page templates |
| [02_Source](02_Source/) | Pose interpolation, expressions, arm and hand rig, wind simulation, packaging, recording and tests |
| [03_Assets](03_Assets/) | Layer images and coordinates, nine-direction deformation data, motion, gloves and audio |
| [04_Media](04_Media/) | [Studio demo](04_Media/Studio.mp4), [60 fps dance](04_Media/Sandrone.mp4), [hand dragging](04_Media/Drag.mp4) and [wind comparison](04_Media/Wind.mp4) |
| [05_Artwork](05_Artwork/) | Approved portrait, intermediate 12- and 28-layer documents, the [103-part character PSD](05_Artwork/Sandrone.psd) and layer viewer |

## Build from source

Run the following from the repository root. The build was tested with Python 3.13. It regenerates the three HTML files in `01_Player`. Edit the templates in `01_Player/templates` and the source in `02_Source` to keep your changes across builds.

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r 02_Source/requirements.txt
python3 02_Source/dance.py
python3 02_Source/portal.py
```

See [checks and video export](00_Start/Build.md) for optional tools. The player renders the layered artwork with WebGL 2 and Canvas 2D. It runs without Cubism. The glove outlines are projected offline from the recorded hand performance. Dragging a hand preserves the finger pose for that frame. The red brooch follows the torso and stays anchored in the wind.

## Asset use

This repository contains a private character prototype. Access to the repository does not grant redistribution rights for the character, artwork or music.
