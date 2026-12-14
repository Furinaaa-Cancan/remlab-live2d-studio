"""The workflow poster under the live player on the Pages homepage.

Laid out like a conference poster. Interactive figures are drawn by
workflow.js from the packed first-version snapshots in 03_Assets/Workflow,
made by workflow_assets.py. Every number on the poster comes from those
snapshots or from the production record they were checked against.
"""

import io
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "03_Assets/Workflow"
HERE = Path(__file__).resolve().parent
REPO = "https://github.com/Furinaaa-Cancan/remlab-live2d-studio"

VISION_NOTES = (
    ("a", "Tracking pipeline", "Face, hand and pose models run in the browser and, after per-user calibration and One Euro filtering, drive the character."),
    ("b", "Face", "The 478 landmarks are reduced to seven channels (each eye, each brow, both mouth corners and lip opening), and 70 corresponding points on the character anchor the feature layers."),
    ("c", "Fingers", "Each hand is described by 21 points, and joint flexion is measured relative to the palm plane. In the example, the middle joint of the index finger flexes from 26.6° to 90.1° and relaxes again."),
    ("d", "Contact and occlusion", "A fingertip touching the cheek narrows the corresponding eye and intensifies the blush; a hand behind the head is drawn behind the bangs and face; pressed palms are aligned along their edges."),
    ("e", "Upper body", "The left side of the body remains fixed, while the right side follows both shoulders and the hips in translation, tilt and scale."),
    ("f", "Sleeves and long hair", "When an arm is raised, lowered or swung, the stacking order of sleeves and long hair is updated according to elbow height and wrist direction."),
)


def section(no, title, en, tools, tone, body, span="", anchor=""):
    tags = "".join(f"<span>{t}</span>" for t in tools)
    ident = f' id="{anchor}"' if anchor else ""
    return f"""<section class="wf-sec {span} wf-rise"{ident} style="--tone:var(--t-{tone})" aria-labelledby="wf-h{no}">
 <header class="wf-sh"><span class="no">{no}</span><h3 id="wf-h{no}">{title}</h3>
  <div class="en">{en}<div class="tools">{tags}</div></div></header>
{body}
</section>"""


def figure_images(write):
    """The nine-way renders (relabelled in English by workflow_assets.py) and
    the vision figure, as WebP."""
    from PIL import Image

    out = {}
    for key, path, width in (
        ("nine", DATA / "nine.jpg", 1600),
        ("vision", ROOT / "00_Start/Figures/Vision.jpg", 1504),
    ):
        full = path.read_bytes()
        with Image.open(io.BytesIO(full)) as im:
            w, h = im.size
            small = im.convert("RGB").resize((width, round(h * width / w)), Image.LANCZOS)
            buf = io.BytesIO()
            small.save(buf, "WEBP", quality=86, method=6)
        out[key] = {
            "web": write(key, buf.getvalue(), "webp"),
            "full": write(key, full, "jpg"),
            "w": width,
            "h": small.height,
        }
    return out


def workflow_section(write):
    meta = json.loads((DATA / "workflow.json").read_text(encoding="utf-8"))
    atlas = write("wf-layers", (DATA / "layers.webp").read_bytes(), "webp")
    figs = write("wf-figures", (DATA / "figures.webp").read_bytes(), "webp")
    qr = (DATA / "qr.svg").read_text(encoding="utf-8") if (DATA / "qr.svg").exists() else ""
    images = figure_images(write)
    record = meta["neck"]["record"]
    up, left, right = (record[k]["newlyOpaqueNeckPixelsFullyExposed"] for k in ("向上 20 px", "向左 16 px", "向右 16 px"))
    notes = "\n".join(
        f"   <li><b>{k}</b><strong>{title}</strong>{text}</li>" for k, title, text in VISION_NOTES
    )
    css = (HERE / "workflow.css").read_text(encoding="utf-8")
    js = (HERE / "workflow.js").read_text(encoding="utf-8")
    gljs = (HERE / "workflow_gl.js").read_text(encoding="utf-8")
    payload = json.dumps(meta, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

    banner = f"""<header class="wf-banner">
  <div class="wf-seal" aria-hidden="true">REM<b>LAB</b>2026</div>
  <div>
   <h2 id="workflow-title">From a Single Illustration to a 104-Layer Real-Time Character<small>Layer extraction in Google Flow operated by Tabbit · occlusion inpainting with Nano Banana 3 · refinement and reconstruction in Python · nine-view mesh with corner blending</small></h2>
   <p class="wf-authors">REM Lab<sup>1</sup> · Sandrone v1 production record<sup>2</sup></p>
   <p class="wf-affil"><sup>1</sup> remlab-live2d-studio&ensp;<sup>2</sup> All images, coordinates and pixel counts are taken from the layer snapshots and re-measured records of the first version</p>
  </div>
  <a class="wf-qr" href="{REPO}" target="_blank" rel="noopener" aria-label="Open the project on GitHub">{qr}<span>GitHub</span></a>
 </header>"""

    teaser = """<section class="wf-sec wf-rise" aria-label="Figure 1, exploded view">
  <div class="wf-box wf-stage" id="wf-hero" data-mode="flat">
   <div class="corner tl wf-hero-t"><span class="big" id="wf-hero-n">1</span><div><b id="wf-hero-name">Source illustration</b><p id="wf-hero-d"></p></div></div>
   <button class="wf-btn wf-play" type="button" id="wf-hero-play" aria-pressed="true">Autoplay</button>
   <div class="corner tr wf-legend" id="wf-legend"></div>
   <div class="corner br wf-above" id="wf-hero-note">Drag to rotate · hover over a part to identify it</div>
   <div class="wf-scrub" id="wf-hero-scrub" role="group" aria-label="Stage"></div>
  </div>
  <p class="wf-cap"><b>Figure 1.</b>Exploded view of the character, rendered in real time with WebGL 2. Each textured quad is an original first-version layer positioned by its canvas coordinates. The eight stages show the source image; the five layers of the initial Flow extraction; twelve layers after seven scissor operations; fifteen layers after the second eye split; twenty-eight refined layers; the 103 parts separated by group; all parts arranged in PSD order, each linked to its position on the character; and the recomposited 104 layers. A gold scan line marks each layer at the moment it is separated from its parent.</p>
 </section>"""

    abstract = """<section class="wf-sec wf-s5 wf-rise" aria-label="Abstract">
  <div class="wf-abs"><h4>ABSTRACT</h4>
   <p>We present a pipeline that converts a single front-facing illustration, generated with Codex, into <b>103 independently articulated parts</b> and one background layer, rendered in real time in the browser with WebGL 2. Layer separation is performed in the cloud: Tabbit operates the Image Extract tool of Google Flow step by step, separating exactly one layer per round and recording each transparent part together with its coordinates and stacking order. Regions occluded in the source, namely the neck, the back of the head, the closed eyes and the open mouth, are synthesised with Nano Banana 3 and composited back exclusively through masks. Local Python processing begins only once these results are available; it refines the parts, verifies the regions exposed under motion, and constructs a nine-view mesh with corner blending.</p></div>
  <div class="wf-stats" role="list">
   <div role="listitem"><b>7</b><span>Flow scissor operations, 5 → 12 layers</span></div>
   <div role="listitem"><b>15</b><span>reference layers; eyes split into 4</span></div>
   <div role="listitem"><b>3</b><span>NB3 syntheses: neck, back of head, eyes and mouth</span></div>
   <div role="listitem"><b>103<small style="font-size:.5em">+1</small></b><span>PSD layers, 94 visible in the frontal view</span></div>
   <div role="listitem"><b>9</b><span>sampled directions, 9 same-topology vertex sets per part</span></div>
   <div role="listitem"><b>0</b><span>px difference in the frontal composite, 15 → 28 → 104</span></div>
  </div>
  <div class="wf-key"><h4>CONTRIBUTIONS</h4><ul>
   <li><b>Cloud separation, local refinement.</b> Flow returns parts that retain material beneath occlusions; NB3 synthesises only the pixels that become exposed when a part moves.</li>
   <li><b>Verifiability at every step.</b> Each scissor operation is accompanied by an in-place manifest, and each replacement is checked against the frontal composite.</li>
   <li><b>Nine views with corner correction.</b> Diagonal poses are sampled and corrected rather than approximated by summing horizontal and vertical offsets.</li></ul></div>
 </section>"""

    overview = """<section class="wf-sec wf-s7 wf-rise wf-ov" aria-labelledby="wf-h0" style="--tone:var(--t-flow)">
  <header class="wf-sh"><span class="no">0</span><h3 id="wf-h0">Method overview</h3><div class="en">PIPELINE<div class="tools"><span>8 steps</span></div></div></header>
  <ol class="wf-pipe" id="wf-pipe"></ol>
  <p class="wf-cap">Selecting a step moves Figure 1 to the corresponding stage; the § link refers to the section that documents it.</p>
 </section>"""

    s1 = section("1", "Source and working canvas", "SOURCE", ["Codex"], "red", """
  <figure class="wf-fig"><div class="wf-box wf-src" id="wf-src"><div class="pic"></div><svg viewBox="0 0 960 1200" aria-hidden="true" id="wf-src-grid"></svg></div>
   <figcaption class="wf-cap"><b>Figure 2.</b>The selected v04 illustration overlaid with the coordinate system of the Flow working canvas. The origin lies at the top left, with x increasing to the right and y downward; all subsequent masks, offsets and registrations are expressed in this frame.</figcaption></figure>
  <dl class="wf-kv"><dt>Source</dt><dd>1122 × 1402 PNG</dd><dt>SHA-256</dt><dd class="wf-mono">ee2dddad54e8…</dd>
   <dt>Canvas</dt><dd>960 × 1200, as returned by Flow</dd><dt>Left / right</dt><dd>Defined from the viewer's perspective; “Left” denotes the character's right side</dd></dl>""", "wf-s4", "wf-s1")

    s2 = section("2", "Tabbit × Google Flow: seven scissor cuts, 5 → 12 layers", "IMAGE EXTRACT", ["Tabbit", "Google Flow"], "flow", """
  <p class="wf-p">Tabbit uploads the illustration to a previously unused Image Extract tool, and Flow initially returns <b>five layers</b>. In each subsequent round <b>exactly one</b> layer is selected and the scissor tool is applied; once generation has completed, the in-place images are exported and the result is verified as two layers added and one removed. After the seventh round twelve layers remain and the scissor tool is disabled. Each paid operation is confirmed individually.</p>
  <div class="wf-flow">
   <figure class="wf-fig"><div class="wf-box" id="wf-flow">
     <div class="corner tl"><span class="big" id="wf-flow-n">5</span><span id="wf-flow-sel">First extract</span></div>
     <div class="corner br">Drag to rotate · red marks the layer selected in this round</div></div></figure>
   <div class="wf-term"><header><i></i><i></i><i></i><span>tabbit · flow image extract</span></header>
     <div class="wf-log" id="wf-log" aria-live="polite"></div>
     <div class="wf-ctl"><button class="wf-btn" type="button" id="wf-prev" aria-label="Previous round">◀</button><button class="wf-btn" type="button" id="wf-next">Next ▶</button>
      <button class="wf-btn" type="button" id="wf-auto" aria-pressed="true">Auto</button><div class="wf-rounds" id="wf-rounds"></div></div></div>
  </div>
  <p class="wf-cap"><b>Figure 3.</b>Round-by-round replay of the seven scissor operations. Left: the current Flow layers, separated from front to back. Right: the action and response of each round. “Front” and “Back” in layer names are the names Flow assigns to the two new child layers.</p>""", "wf-s8", "wf-s2")

    tree = """<section class="wf-sec wf-rise wf-cont" style="--tone:var(--t-flow)" aria-label="Split tree">
  <div class="wf-tree-row">
   <figure class="wf-fig"><div class="wf-sub"><b>2</b>Split tree<i>5 → 12 layers · intermediate layers dashed</i></div><div class="wf-tree" id="wf-tree"></div>
    <figcaption class="wf-cap"><b>Figure 4.</b>Split tree. Each thumbnail shows the layer at its position on the full canvas, and the numbered markers give the actual order of the scissor operations. Intermediate layers (dashed) are rendered from their two children.</figcaption></figure>
   <div class="wf-side">
    <div class="wf-key" style="--tone:var(--t-flow)"><h4>OPERATING RULES · TABBIT</h4><ul>
     <li>Select exactly <b>one</b> layer before applying the scissor tool.</li>
     <li>Export in place only after generation has fully completed.</li>
     <li>Verify that two layers were added and one removed; otherwise stop.</li>
     <li>Confirm each paid operation individually.</li></ul></div>
    <div class="wf-key" style="--tone:var(--t-red)"><h4>MANUAL FIX · 12 LAYERS</h4>The native Flow order ends with 09 face base, 10 neck and shoulders, 11 body and 12 background, so that the neck occludes the black choker and gold pendant of the costume. The order was changed to <b>09 → 11 → 10 → 12</b>, which alters 20,856 px and matches the 12-layer PSD exactly (0 px). The original Flow manifest is retained unchanged.</div>
   </div>
  </div>
 </section>"""

    s3 = section("3", "Second eye split", "EYE SPLIT", ["Google Flow"], "face", """
  <p class="wf-p">Within the same project, an independent copy of the tool receives only the transparent eye layer (original layer 06, origin (333, 378), 299 × 72). Flow returns four transparent images, each still containing both eyes; these are resampled with a Lanczos filter and placed at the original origin of the eyes.</p>
  <figure class="wf-fig wf-eyes"><div class="wf-box" id="wf-eyes"><div class="corner tl wf-mono">Layer 2 · Front · Front → 4 layers</div></div>
   <figcaption class="wf-cap"><b>Figure 5.</b>The four eye layers, shown separating and recombining. Labels give the native crop sizes returned by Flow.</figcaption></figure>
  <table class="wf-table wf-gap"><caption class="wf-cap" style="caption-side:top;text-align:left;margin:0 0 6px"><b>Table 1.</b>Dimensions and placement of the four eye layers</caption>
   <thead><tr><th>Front → back</th><th class="r">Flow native</th><th class="r">Placed</th><th class="r">Origin</th></tr></thead><tbody id="wf-eyes-t"></tbody></table>
  <div class="wf-eq"><b>12 − 1 + 4 = 15</b><span>Replacing the eyes alters 8,810 px; frontal consistency is measured from this stage onward</span></div>""", "wf-s4", "wf-s3")

    s4 = section("4", "Nano Banana 3 inpainting: exposing and completing the neck", "OCCLUSION REPAIR · NECK", ["Google Flow", "Nano Banana 3"], "face", f"""
  <p class="wf-p">The face base ends at the chin, so that raising the head exposes a transparent region at the top of the neck. The head group is first displaced to reveal this gap, and Nano Banana 3 is then asked to <b>continue the image only within it</b>. The generated image is never used as a whole: only the pixels inside a mask are retained and placed behind the original neck base.</p>
  <div class="wf-row wf-c57">
   <figure class="wf-fig"><div class="wf-sub"><b>a</b>Displacing the head reveals the gap<i>Flow layers 1–9 move together</i></div>
    <div class="wf-reveal">
     <figure><div class="wf-box" data-side="0"><canvas width="380" height="380"></canvas><span class="wf-hint">Drag to move the head</span></div>
      <figcaption><span>Flow neck only</span><span>exposed <b id="wf-hole0">0</b> px</span></figcaption></figure>
     <figure class="after"><div class="wf-box" data-side="1"><canvas width="380" height="380"></canvas></div>
      <figcaption><span>After NB3</span><span>exposed <b id="wf-hole1">0</b> px</span></figcaption></figure>
    </div>
    <div class="wf-presets"><span>Offset</span><button class="wf-btn" type="button" data-p="0,0">Reset</button><button class="wf-btn" type="button" data-p="0,-20">Up 20</button>
     <button class="wf-btn" type="button" data-p="-16,0">Left 16</button><button class="wf-btn" type="button" data-p="16,0">Right 16</button><span id="wf-off">(0, 0)</span></div>
    <figcaption class="wf-cap"><b>Figure 6.</b>Magenta marks pixels within the neck that become fully transparent, and would therefore reveal the background, when the head is displaced; the counts are computed live on this page. In the original record, replacing the neck alone covered an additional <b>{up:,}</b> px for an upward shift of 20 px, <b>{left:,}</b> px for a leftward shift of 16 px and <b>{right:,}</b> px for a rightward shift of 16 px.</figcaption>
   </figure>
   <div>
    <figure class="wf-fig"><div class="wf-sub"><b>b</b>Neck completion in four steps<i>960 × 1200 working canvas</i></div>
     <div class="wf-steps4">
      <figure><span class="wf-sprite" data-fig="g:plate"></span><figcaption><b>Exposure</b>320 px square crop over the original neck</figcaption></figure>
      <figure><span class="wf-sprite" data-fig="g:guide"></span><figcaption><b>Occlusion mask</b>green: upper neck and V-shaped gap fully covered by the face base</figcaption></figure>
      <figure><span class="wf-sprite" data-fig="g:nb3"></span><figcaption><b>Synthesis</b>skin tone, shading and neck contours from NB3; 2048 px output</figcaption></figure>
      <figure><span class="wf-sprite" data-fig="g:paste"></span><figcaption><b>Masked compositing</b>only the masked region (green) is kept; the neck layer changes by 4,313 px</figcaption></figure>
     </div>
     <figcaption class="wf-cap"><b>Figure 7.</b>From exposure to compositing. The NB3 output serves only as a colour source within the gap; the collarbones and the width of the neck remain as drawn.</figcaption></figure>
    <figure class="wf-fig wf-gap"><div class="wf-sub"><b>c</b>The jaw line follows the face<i>top: neck only · bottom: three layers replaced together</i></div>
     <div class="wf-jaw"><div class="cols"><span>Rest</span><span>Up 20 px</span><span>Left 16 px</span><span>Right 16 px</span></div>
      <div class="pic"><span class="wf-sprite wf-frame" data-fig="g:jaw"></span><span class="row r1">Neck only</span><span class="row r2">Neck + face + body</span></div></div>
     <figcaption class="wf-cap"><b>Figure 8.</b>When only the neck is replaced, the former V-shaped line remains fixed in place, and a dark segment of the jaw line was also found on the body layer. After 487 body pixels were reassigned to the face base and the face base, neck and body were replaced together, the frontal composite differs by 0 px and the jaw line moves with the face.</figcaption></figure>
   </div>
  </div>""", "wf-s8", "wf-s4")

    s5 = section("5", "NB3 inpainting: back of the head and expressions", "BACK · BLINK · MOUTH", ["Google Flow", "Nano Banana 3"], "neck", """
  <p class="wf-p">With the face masked out, the central region of the back of the head originally showed the background. The inner-hair texture returned by Flow is mapped through a mask into three layers, #101–103. For the closed eyes and the open mouth, one NB3 reference each is downscaled to 720 px with the altered regions excluded, matched using SIFT features and RANSAC, registered at 1440 px, and cropped to the region between the eye corners or the lip corners.</p>
  <figure class="wf-fig"><div class="wf-sub"><b>a</b>Back of the head with the face removed<i>drag to compare</i></div>
   <div class="wf-wipe" id="wf-wipe"><div class="bot" data-fig="g:back0"></div><div class="top" data-fig="g:back1"></div><span class="bar"></span><span class="l">No back-hair base</span><span class="r">With #101–103</span></div>
   <div class="wf-mini wf-gap"><div><span class="wf-sprite" data-fig="g:backtex"></span><span>Flow inner-hair texture</span></div><div><span class="wf-sprite" data-fig="g:matte"></span><span>Mask derived from the hairstyle</span></div></div>
   <figcaption class="wf-cap"><b>Figure 9.</b>Hair and headdress layers only. In the original record, displacing the face group by 32 px to the left, 32 px to the right and 20 px upward, the back hair covers 1,675, 1,619 and 2,093 previously near-transparent pixels, respectively.</figcaption></figure>
  <figure class="wf-fig wf-gap"><div class="wf-sub"><b>b</b>Closed eyes and open mouth<i>NB3 reference → extracted replacement parts</i></div>
   <div class="wf-expr"><div><span class="wf-sprite wf-frame" data-fig="g:blinkref"></span><span class="lbl">NB3 closed-eye reference</span></div><div class="arrow">register<br>&amp; crop</div>
    <div><div class="fade" data-fade="g:eye-open,g:eye-shut"><div></div><div class="alt"></div></div><span class="lbl">#036–039 replace #040–053</span></div></div>
   <div class="wf-expr"><div><span class="wf-sprite wf-frame" data-fig="g:mouthref"></span><span class="lbl">NB3 open-mouth reference</span></div><div class="arrow">register<br>&amp; crop</div>
    <div><div class="fade" data-fade="g:mouth-closed,g:mouth-open"><div></div><div class="alt"></div></div><span class="lbl">#058–062 replace #057</span></div></div>
   <figcaption class="wf-cap"><b>Figure 10.</b>Right: composited from the 103 parts on this page, alternating between the default and the replacement parts. Previously occluded regions are filled with additional skin, iris base or mouth-interior colour.</figcaption></figure>""", "wf-s4", "wf-s5")

    s6 = section("6", "Python refinement and rebuild: 15 → 28 → 103 + 1", "REFINEMENT", ["Python", "NumPy", "Pillow", "OpenCV"], "cos", """
  <p class="wf-p"><b>15 → 28:</b> Transparent connected components separate left from right and upper from lower parts; small semi-transparent pixels are assigned to the nearest component by distance, and canvas coordinates are preserved. The difference over all 1,152,000 pixels is 0. <b>28 → 103:</b> Split curves follow partings, curls and overlap boundaries; hair roots remain fixed; the crown and the area behind the ears, which are covered by upper layers, are extended so that a lifted strand still reveals matching texture beneath it. After merging, the name, visibility, position, size and RGBA data of every part are read back and verified.</p>
  <figure class="wf-fig wf-sankey"><div id="wf-sankey"></div>
   <figcaption class="wf-cap"><b>Figure 11.</b>Distribution of layers across stages. Band widths are proportional to part counts, and colours denote the four final groups. The face and features group grows from 17 parts (10 eye parts and 7 other features) to 33.</figcaption></figure>
  <figure class="wf-fig wf-gap"><div class="wf-sub"><b>a</b>All 103 parts<i>hover or select to open in Figure 13</i></div>
   <div class="wf-filter" id="wf-filter" role="group" aria-label="Filter by group"></div>
   <div class="wf-ptable" id="wf-ptable"></div>
   <p class="wf-pinfo" id="wf-pinfo" aria-live="polite">Hover over a tile to identify the part.</p>
   <figcaption class="wf-cap"><b>Figure 12.</b>All parts of the PSD in layer order. Hatched tiles denote replacement parts that are hidden by default (4 for the closed eyes, 5 for the open mouth); 94 parts are visible in the frontal view, together with one background layer.</figcaption></figure>""", "wf-s8", "wf-s6")

    explorer = """<section class="wf-sec wf-rise wf-cont" id="wf-s6b" style="--tone:var(--t-cos)" aria-label="Split explorer">
  <div class="wf-split-row">
   <div class="wf-split-side">
    <div class="wf-sub"><b>6b</b>28 → 103, layer by layer<i>select a refined layer</i></div>
    <ol class="wf-srcs" id="wf-chips" aria-label="Refined layers"></ol>
   </div>
   <figure class="wf-fig">
    <div class="wf-box wf-stage" id="wf-split">
     <div class="corner tl wf-hero-t"><span class="big" id="wf-split-n">31</span><div><b id="wf-split-name"></b><p id="wf-split-d"></p></div></div>
     <div class="corner br">Gold: refined layer · lines link each part to its position · drag to rotate</div></div>
    <div class="wf-info" id="wf-info"><p>Hover over a part to see its position and origin.</p></div>
    <figcaption class="wf-cap"><b>Figure 13.</b>Decomposition of each of the 27 refined layers into the parts derived from it; “+” collects the 12 parts that were synthesised by NB3 or Flow rather than cut. The refined layer is highlighted in gold on a faint silhouette of the character, and each part is numbered, framed and linked to its position. Without user input, the view cycles through the costume (31 parts), the bangs (12), the headdress (11), the synthesised parts, the face base and a back ribbon.</figcaption></figure>
  </div>
 </section>"""

    s7 = section("7", "Nine-view mesh and corner blending", "NINE-VIEW MESH · CORNER BLEND", ["Python", "WebGL 2"], "hair", f"""
  <p class="wf-p">The geometry is transferred from Rem v34: X and Y each take the values −30, 0 and +30, giving nine poses. Offsets are measured relative to the frontal view and fitted in the local frame of each feature (a rigid translation for the nose tip, an additional first-order deformation for the brows, eyes and mouth, and a second-order term for the ears). Each active part thus receives <b>nine XY vertex sets of identical topology</b>, while UV coordinates continue to come from the Sandrone parts.</p>
  <figure class="wf-fig"><a href="{images['nine']['full']}" target="_blank" rel="noopener"><img class="wf-img wf-frame" src="{images['nine']['web']}" width="{images['nine']['w']}" height="{images['nine']['h']}" loading="lazy" decoding="async" alt="The finished head turned in nine directions: up-left, up, up-right, left, front, right, down-left, down, down-right"></a>
   <figcaption class="wf-cap"><b>Figure 14.</b>Renders at the nine sampled directions. X and Y are model parameters; positive X turns the head towards the right of the image, and positive Y raises it.</figcaption></figure>
  <div class="wf-row wf-c64 wf-gap">
   <div><p class="wf-formula">P = C + <span class="x">a</span>(H − C) + <span class="x">b</span>(V − C) + <span class="c">ab</span>(D − H − V + C)</p>
    <p class="wf-cap">Within the current quadrant, C denotes the frontal pose, H the horizontal extreme, V the vertical extreme and D the sampled diagonal; a and b are the absolute parameter values divided by 30. The final term contributes only along diagonals: it vanishes for a pure horizontal turn, a pure vertical tilt and the frontal pose, and reaches the sampled D when both axes are at their extremes.</p>
    <table class="wf-table wf-gap"><caption class="wf-cap" style="caption-side:top;text-align:left;margin:0 0 6px"><b>Table 2.</b>Offsets at the upper-right corner (px; image y axis pointing down)</caption>
     <thead><tr><th>Mid-mesh vertex</th><th class="r">Horiz.</th><th class="r">Vert.</th><th class="r">Deviation from sum</th></tr></thead><tbody>
     <tr><td>Face outline</td><td class="r">+24.63</td><td class="r">−20.11</td><td class="r">+0.70</td></tr>
     <tr><td>Left eye (R)</td><td class="r">+34.21</td><td class="r">−25.76</td><td class="r"><b>−3.60</b></td></tr>
     <tr><td>Right eye (L)</td><td class="r">+26.38</td><td class="r">−16.55</td><td class="r"><b>+5.45</b></td></tr>
     <tr><td>Nose tip</td><td class="r">+41.67</td><td class="r">−30.67</td><td class="r">+0.71</td></tr>
     <tr><td>Smile</td><td class="r">+39.08</td><td class="r">−29.58</td><td class="r">+0.97</td></tr></tbody></table></div>
   <figure class="wf-fig wf-bil"><div id="wf-bil"></div>
    <div class="wf-sliders"><span>a</span><input type="range" min="0" max="1" step="0.01" value="0.7" id="wf-a" aria-label="a"><span id="wf-av">0.70</span>
     <span>b</span><input type="range" min="0" max="1" step="0.01" value="0.6" id="wf-b" aria-label="b"><span id="wf-bv">0.60</span></div>
    <figcaption class="wf-cap"><b>Figure 15.</b>Corner blending with schematic coordinates. Grey: sum of the horizontal and vertical offsets; red: corner blend; the red segment corresponds to the ab term. At the upper-right corner the vertical offsets of the two eyes differ by approximately 9.21 px, and this term accounts for the difference.</figcaption></figure>
  </div>""", "wf-s8", "wf-s7")

    s8 = section("8", "Physics, expressions and real-time driving", "REAL TIME · WEBGL 2", ["MediaPipe", "WebGL 2"], "flow", f"""
  <p class="wf-p">Hair physics, expressions, mouth shapes and skeletal motion all operate on these 103 parts, which are rendered in real time by WebGL 2 in the browser and packaged as a single HTML file. The control panel above is the resulting application: tracking runs entirely on the local device, and camera frames are never uploaded.</p>
  <figure class="wf-fig"><a class="wf-frame" href="{images['vision']['full']}" target="_blank" rel="noopener" style="display:block">
    <img class="wf-img" src="{images['vision']['web']}" width="{images['vision']['w']}" height="{images['vision']['h']}" loading="lazy" decoding="async"
     alt="Live tracking figure: pipeline, the seven face channels, index-finger joint angle, cheek contact and behind-head occlusion, upper-body follow, sleeve and long-hair ordering"></a>
   <figcaption class="wf-cap"><b>Figure 16.</b>From camera landmarks to the character. Each panel is taken from the validation videos of the project and replayed from recorded landmarks, with no real person on screen. Select the figure to view it at full size.</figcaption></figure>
  <ol class="wf-notes">
{notes}
  </ol>
  <p class="wf-cap">On an M4 Pro with simulated 720p input at 30 fps, face and hand tracking run at approximately 30 Hz, pose estimation at approximately 29 Hz, and rendering at approximately 60 fps.</p>""", "wf-s4 wf-tall", "vision")

    foot = f"""<footer class="wf-sec wf-s8 wf-foot wf-rise" style="--tone:var(--t-red)" aria-labelledby="wf-h9">
  <header class="wf-sh"><span class="no">9</span><h3 id="wf-h9">Conclusion and limitations</h3><div class="en">CONCLUSION</div></header>
  <div class="wf-foot-cols">
   <div><h4>TAKEAWAYS</h4><ol>
    <li>Part quality determines whether a character can be animated: in the first version, the headdress, bangs and side hair each retain a hidden underlayer, so that lifting an individual part never exposes a hole.</li>
    <li>Inpainting should be confined to the gap and composited strictly through masks; the assignment of each line to a layer should be checked jointly with the neck and body.</li>
    <li>Corner poses must be sampled, since diagonal perspective cannot be obtained by summing horizontal and vertical offsets.</li></ol></div>
   <div><h4>LIMITATIONS</h4><p>The first version did not retain a reproducible Codex prompt or random seed. For a new character, the eye regions and the registration must be measured anew, as these values do not transfer. A single camera provides only an estimate of depth and contact, so a hand hovering in front of the face may be interpreted as touching it.</p></div>
  </div>
  <nav aria-label="Continue"><a class="wf-cta" href="#">Back to the control panel ↑</a><a class="wf-cta" href="./layers/" target="_blank" rel="noopener">Browse all 103 + 1 layers ↗</a>
   <a href="{REPO}" target="_blank" rel="noopener">Full write-up on GitHub ↗</a><a href="{REPO}/blob/main/LICENSE.md" target="_blank" rel="noopener">Non-commercial use only ↗</a></nav>
 </footer>"""

    return f"""<style>{css}</style>
<section id="workflow" class="wf-wait" lang="en" aria-labelledby="workflow-title" data-atlas="{atlas}" data-figures="{figs}">
 <script type="application/json" id="wf-meta">{payload}</script>
 <div class="wf-sheet">
 {banner}
 <div class="wf-body"><div class="wf-grid">
 {teaser}
 {abstract}
 {overview}
 {s1}
 {s2}
 {tree}
 {s3}
 {s4}
 {s5}
 {s6}
 {explorer}
 {s7}
 {s8}
 {foot}
 </div>
 </div></div>
</section>
<script>{gljs}
{js}</script>"""
