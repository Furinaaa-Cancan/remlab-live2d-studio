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
    ("a", "Tracking pipeline", "Face, hand and pose models run in the browser and drive the character after personal calibration and One Euro filtering."),
    ("b", "Face", "478 landmarks become 7 channels: each eye, each brow, both mouth corners and lip opening. 70 matching points on the character hold the feature layers."),
    ("c", "Fingers", "21 points per hand; each finger joint bends against the palm plane. Here the index finger's middle joint goes from 26.6° to 90.1° and relaxes again."),
    ("d", "Contact and occlusion", "A fingertip on the cheek narrows that eye and deepens the blush; a hand behind the head is drawn behind the bangs and face; joined palms align along their edges."),
    ("e", "Upper body", "The left side of the body stays put; the right follows both shoulders and the hips, moving, tilting and scaling together."),
    ("f", "Sleeves and long hair", "Raising, lowering or swinging an arm reorders sleeves and long hair front to back by elbow height and wrist direction."),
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
   <h2 id="workflow-title">From One Illustration to a 104-Layer Live Character<small>Tabbit drives Google Flow layer extraction · Nano Banana 3 inpaints what is hidden · Python refines and rebuilds · nine-way mesh with corner blending</small></h2>
   <p class="wf-authors">REM Lab<sup>1</sup> · Sandrone v1 production record<sup>2</sup></p>
   <p class="wf-affil"><sup>1</sup> remlab-live2d-studio&ensp;<sup>2</sup> Every image, coordinate and pixel count on this poster comes from the first version's layer snapshots and re-measured records</p>
  </div>
  <a class="wf-qr" href="{REPO}" target="_blank" rel="noopener" aria-label="Open the project on GitHub">{qr}<span>GitHub</span></a>
 </header>"""

    teaser = """<section class="wf-sec wf-rise" aria-label="Figure 1, teardown">
  <div class="wf-box wf-stage" id="wf-hero" data-mode="flat">
   <div class="corner tl wf-hero-t"><span class="big" id="wf-hero-n">1</span><div><b id="wf-hero-name">Codex illustration</b><p id="wf-hero-d"></p></div></div>
   <button class="wf-btn wf-play" type="button" id="wf-hero-play" aria-pressed="true">Autoplay</button>
   <div class="corner tr wf-legend" id="wf-legend"></div>
   <div class="corner br wf-above" id="wf-hero-note">Drag to orbit · hover a part to name it</div>
   <div class="wf-scrub" id="wf-hero-scrub" role="group" aria-label="Stage"></div>
  </div>
  <p class="wf-cap"><b>Figure 1.</b>Teardown of the character, rendered live with WebGL 2. Every quad is a real first-version layer placed by its canvas coordinates. The stages run in order: the source, Flow's first 5 layers, seven scissor cuts to 12, the second eye split to 15, Python refinement to 28, the 103 parts pulled apart by group, every part laid out in PSD order with a leader line back to where it sits, and all 104 layers put back together. A gold line sweeps across each layer as it is cut from its parent.</p>
 </section>"""

    abstract = """<section class="wf-sec wf-s5 wf-rise" aria-label="Abstract">
  <div class="wf-abs"><h4>ABSTRACT</h4>
   <p>We take one front-facing illustration generated with Codex and split it into <b>103 independently moving parts</b> and one background, then drive it live in the browser with WebGL 2. The splitting happens in the cloud: Tabbit operates Google Flow's Image Extract step by step, cutting exactly one layer per round and saving the transparent parts, their coordinates and their order. What is hidden — the neck, the back of the head, closed eyes and an open mouth — is continued by Nano Banana 3 and pasted back only through masks. Local Python starts only once those results exist: it refines the parts, checks what is revealed when they move, and builds the nine-way, corner-blended mesh.</p></div>
  <div class="wf-stats" role="list">
   <div role="listitem"><b>7</b><span>Flow scissor cuts, 5 → 12 layers</span></div>
   <div role="listitem"><b>15</b><span>reference layers; eyes split into 4</span></div>
   <div role="listitem"><b>3</b><span>NB3 repairs: neck, back of head, eyes &amp; mouth</span></div>
   <div role="listitem"><b>103<small style="font-size:.5em">+1</small></b><span>PSD layers, 94 shown from the front</span></div>
   <div role="listitem"><b>9</b><span>sampled directions, 9 same-topology vertex sets per part</span></div>
   <div role="listitem"><b>0</b><span>px front-view difference, 15 → 28 → 104</span></div>
  </div>
  <div class="wf-key"><h4>CONTRIBUTIONS</h4><ul>
   <li><b>Split in the cloud, refine locally.</b> Flow returns parts with material under occlusions; NB3 paints only the pixels that are truly missing once a part moves.</li>
   <li><b>Every step can be re-checked.</b> Each cut keeps an in-place manifest; each replacement is checked against the front-view composite.</li>
   <li><b>Nine directions plus corners.</b> Diagonals are sampled and corrected, not made by adding the horizontal and vertical offsets.</li></ul></div>
 </section>"""

    overview = """<section class="wf-sec wf-s7 wf-rise wf-ov" aria-labelledby="wf-h0" style="--tone:var(--t-flow)">
  <header class="wf-sh"><span class="no">0</span><h3 id="wf-h0">Method overview</h3><div class="en">PIPELINE<div class="tools"><span>8 steps</span></div></div></header>
  <ol class="wf-pipe" id="wf-pipe"></ol>
  <p class="wf-cap">Click a step to send Figure 1 to that stage; the § link jumps to the section that documents it.</p>
 </section>"""

    s1 = section("1", "Source and working canvas", "SOURCE", ["Codex"], "red", """
  <figure class="wf-fig"><div class="wf-box wf-src" id="wf-src"><div class="pic"></div><svg viewBox="0 0 960 1200" aria-hidden="true" id="wf-src-grid"></svg></div>
   <figcaption class="wf-cap"><b>Figure 2.</b>The chosen v04 streamer illustration over Flow's working-canvas coordinates. Origin at top left, x to the right, y down; every later mask, offset and registration uses this frame.</figcaption></figure>
  <dl class="wf-kv"><dt>Source</dt><dd>1122 × 1402 PNG</dd><dt>SHA-256</dt><dd class="wf-mono">ee2dddad54e8…</dd>
   <dt>Canvas</dt><dd>960 × 1200, as returned by Flow</dd><dt>Left / right</dt><dd>As seen by the viewer: “Left” is the character's right side</dd></dl>""", "wf-s4", "wf-s1")

    s2 = section("2", "Tabbit × Google Flow: seven scissor cuts, 5 → 12 layers", "IMAGE EXTRACT", ["Tabbit", "Google Flow"], "flow", """
  <p class="wf-p">Tabbit uploads the illustration into a fresh Image Extract tool and Flow first returns <b>5 layers</b>. Each round then selects <b>exactly one</b> layer and presses the scissors, waits for generation to end, exports the in-place images and checks “two added, one removed”. After round 7 there are 12 layers and the scissors are disabled. Every paid action is confirmed on its own.</p>
  <div class="wf-flow">
   <figure class="wf-fig"><div class="wf-box" id="wf-flow">
     <div class="corner tl"><span class="big" id="wf-flow-n">5</span><span id="wf-flow-sel">First extract</span></div>
     <div class="corner br">Drag to orbit · red = selected this round</div></div></figure>
   <div class="wf-term"><header><i></i><i></i><i></i><span>tabbit · flow image extract</span></header>
     <div class="wf-log" id="wf-log" aria-live="polite"></div>
     <div class="wf-ctl"><button class="wf-btn" type="button" id="wf-prev" aria-label="Previous round">◀</button><button class="wf-btn" type="button" id="wf-next">Next ▶</button>
      <button class="wf-btn" type="button" id="wf-auto" aria-pressed="true">Auto</button><div class="wf-rounds" id="wf-rounds"></div></div></div>
  </div>
  <p class="wf-cap"><b>Figure 3.</b>Round-by-round replay of the seven cuts. Left: the current Flow layers pulled apart front to back. Right: each round's action and receipt. “Front” and “Back” in layer names are Flow's names for the two new children.</p>""", "wf-s8", "wf-s2")

    tree = """<section class="wf-sec wf-rise wf-cont" style="--tone:var(--t-flow)" aria-label="Split tree">
  <div class="wf-tree-row">
   <figure class="wf-fig"><div class="wf-sub"><b>2</b>Split tree<i>5 → 12 layers · intermediate layers dashed</i></div><div class="wf-tree" id="wf-tree"></div>
    <figcaption class="wf-cap"><b>Figure 4.</b>Split tree. Each thumbnail shows the layer in place on the full canvas; the ✂ numbers are the actual order of operations. Intermediate layers (dashed) are drawn from their two children.</figcaption></figure>
   <div class="wf-side">
    <div class="wf-key" style="--tone:var(--t-flow)"><h4>OPERATING RULES · TABBIT</h4><ul>
     <li>Select <b>one</b> layer, then press the scissors.</li>
     <li>Wait until generation has fully ended, then export in place.</li>
     <li>Check “two added, one removed”; stop if not.</li>
     <li>Confirm each paid action on its own.</li></ul></div>
    <div class="wf-key" style="--tone:var(--t-red)"><h4>MANUAL FIX · 12 LAYERS</h4>Flow's native order ends 09 face base → 10 neck &amp; shoulders → 11 body → 12 background, so the neck hid the costume's black choker and gold pendant. We changed it to <b>09 → 11 → 10 → 12</b>: 20,856 px changed, 0 px from the 12-layer PSD. Flow's own manifest is kept as returned.</div>
   </div>
  </div>
 </section>"""

    s3 = section("3", "Second eye split", "EYE SPLIT", ["Google Flow"], "face", """
  <p class="wf-p">In the same project, an independent copy of the tool receives only the transparent eyes (original layer 06, origin (333,378), 299 × 72). Flow returns four transparent images that still hold both eyes; they are resized back with Lanczos and pasted at the eyes' origin.</p>
  <figure class="wf-fig wf-eyes"><div class="wf-box" id="wf-eyes"><div class="corner tl wf-mono">Layer 2 · Front · Front → 4 layers</div></div>
   <figcaption class="wf-cap"><b>Figure 5.</b>The four eye layers pull apart and close up again. Labels give Flow's native crop sizes.</figcaption></figure>
  <table class="wf-table wf-gap"><caption class="wf-cap" style="caption-side:top;text-align:left;margin:0 0 6px"><b>Table 1.</b>Size and paste-back position of the four eye layers</caption>
   <thead><tr><th>Front → back</th><th class="r">Flow native</th><th class="r">Pasted</th><th class="r">Top left</th></tr></thead><tbody id="wf-eyes-t"></tbody></table>
  <div class="wf-eq"><b>12 − 1 + 4 = 15</b><span>The eye swap changes 8,810 px; front-view consistency is measured from this draft on</span></div>""", "wf-s4", "wf-s3")

    s4 = section("4", "Nano Banana 3 inpainting: reveal first, then fill the neck", "OCCLUSION REPAIR · NECK", ["Google Flow", "Nano Banana 3"], "face", f"""
  <p class="wf-p">The face base stops at the chin, so when the head lifts, the top of the neck is transparent. We first move the whole head group away to see the gap, then let Nano Banana 3 <b>continue only the gap</b>: the full generated image is never used, only the pixels inside a mask, placed behind the original neck base.</p>
  <div class="wf-row wf-c57">
   <figure class="wf-fig"><div class="wf-sub"><b>a</b>Drag the head to see the gap<i>Flow layers 1–9 move together</i></div>
    <div class="wf-reveal">
     <figure><div class="wf-box" data-side="0"><canvas width="380" height="380"></canvas><span class="wf-hint">Drag to move the head</span></div>
      <figcaption><span>Flow neck only</span><span>exposed <b id="wf-hole0">0</b> px</span></figcaption></figure>
     <figure class="after"><div class="wf-box" data-side="1"><canvas width="380" height="380"></canvas></div>
      <figcaption><span>After NB3</span><span>exposed <b id="wf-hole1">0</b> px</span></figcaption></figure>
    </div>
    <div class="wf-presets"><span>Offset</span><button class="wf-btn" type="button" data-p="0,0">Reset</button><button class="wf-btn" type="button" data-p="0,-20">Up 20</button>
     <button class="wf-btn" type="button" data-p="-16,0">Left 16</button><button class="wf-btn" type="button" data-p="16,0">Right 16</button><span id="wf-off">(0, 0)</span></div>
    <figcaption class="wf-cap"><b>Figure 6.</b>Magenta marks pixels inside the neck that turn fully transparent, and would show the background, once the head moves; counted live on this page. The original record, swapping the neck only, newly covered <b>{up:,}</b> px for up 20 px, <b>{left:,}</b> for left 16 px and <b>{right:,}</b> for right 16 px.</figcaption>
   </figure>
   <div>
    <figure class="wf-fig"><div class="wf-sub"><b>b</b>Filling the neck in four steps<i>960 × 1200 working canvas</i></div>
     <div class="wf-steps4">
      <figure><span class="wf-sprite" data-fig="g:plate"></span><figcaption><b>Reveal the gap</b>320 px square cut over the original neck</figcaption></figure>
      <figure><span class="wf-sprite" data-fig="g:guide"></span><figcaption><b>Mark what was hidden</b>green: upper neck and V gap fully covered by the face base</figcaption></figure>
      <figure><span class="wf-sprite" data-fig="g:nb3"></span><figcaption><b>NB3 continues</b>skin tone, shading and neck lines; 2048 px original</figcaption></figure>
      <figure><span class="wf-sprite" data-fig="g:paste"></span><figcaption><b>Keep only the gap</b>pasted inside the mask (green); the neck layer changes by 4,313 px</figcaption></figure>
     </div>
     <figcaption class="wf-cap"><b>Figure 7.</b>From reveal to paste-back. NB3's output is only a source of colour inside the gap; the collarbones and the neck's width stay as drawn.</figcaption></figure>
    <figure class="wf-fig wf-gap"><div class="wf-sub"><b>c</b>The jaw line follows the face<i>top: neck only · bottom: three layers as a set</i></div>
     <div class="wf-jaw"><div class="cols"><span>Rest</span><span>Up 20 px</span><span>Left 16 px</span><span>Right 16 px</span></div>
      <div class="pic"><span class="wf-sprite wf-frame" data-fig="g:jaw"></span><span class="row r1">Neck only</span><span class="row r2">Neck + face + body</span></div></div>
     <figcaption class="wf-cap"><b>Figure 8.</b>Swapping only the neck leaves the old V line pinned in place, and a dark stretch of jaw line turned up on the body layer too. After returning 487 body pixels to the face base and replacing face base, neck and body together, the front view differs by 0 px and the jaw line moves with the face.</figcaption></figure>
   </div>
  </div>""", "wf-s8", "wf-s4")

    s5 = section("5", "NB3 inpainting: back of the head and expressions", "BACK · BLINK · MOUTH", ["Google Flow", "Nano Banana 3"], "neck", """
  <p class="wf-p">With the face masked off, the middle of the back of the head used to be background. Flow's inner-hair texture is mapped through a mask into three layers, #101–103. Closed eyes and an open mouth each get one NB3 reference: scaled to 720 px with the changed areas excluded, matched with SIFT and RANSAC, registered at 1440 px, and kept only between the eye corners or lip corners.</p>
  <figure class="wf-fig"><div class="wf-sub"><b>a</b>Remove the face, see the back of the head<i>drag to compare</i></div>
   <div class="wf-wipe" id="wf-wipe"><div class="bot" data-fig="g:back0"></div><div class="top" data-fig="g:back1"></div><span class="bar"></span><span class="l">No back-hair base</span><span class="r">With #101–103</span></div>
   <div class="wf-mini wf-gap"><div><span class="wf-sprite" data-fig="g:backtex"></span><span>Flow inner-hair original</span></div><div><span class="wf-sprite" data-fig="g:matte"></span><span>Mask from the hairstyle</span></div></div>
   <figcaption class="wf-cap"><b>Figure 9.</b>Hair and headdress layers only. In the original record, with the face group moved 32 px left, 32 px right and 20 px up, the back hair covers 1,675, 1,619 and 2,093 pixels that were nearly transparent before.</figcaption></figure>
  <figure class="wf-fig wf-gap"><div class="wf-sub"><b>b</b>Closed eyes and open mouth<i>NB3 reference → extracted swap parts</i></div>
   <div class="wf-expr"><div><span class="wf-sprite wf-frame" data-fig="g:blinkref"></span><span class="lbl">NB3 closed-eye reference</span></div><div class="arrow">register<br>&amp; crop</div>
    <div><div class="fade" data-fade="g:eye-open,g:eye-shut"><div></div><div class="alt"></div></div><span class="lbl">#036–039 replace #040–053</span></div></div>
   <div class="wf-expr"><div><span class="wf-sprite wf-frame" data-fig="g:mouthref"></span><span class="lbl">NB3 open-mouth reference</span></div><div class="arrow">register<br>&amp; crop</div>
    <div><div class="fade" data-fade="g:mouth-closed,g:mouth-open"><div></div><div class="alt"></div></div><span class="lbl">#058–062 replace #057</span></div></div>
   <figcaption class="wf-cap"><b>Figure 10.</b>Right: composited from this page's 103 parts, switching between the default and the swap parts. Areas that used to be covered get extra skin, iris base or mouth-interior colour.</figcaption></figure>""", "wf-s4", "wf-s5")

    s6 = section("6", "Python refinement and rebuild: 15 → 28 → 103 + 1", "REFINEMENT", ["Python", "NumPy", "Pillow", "OpenCV"], "cos", """
  <p class="wf-p"><b>15 → 28:</b> transparent connected components separate left from right and top from bottom; small semi-transparent pixels join the nearest body by distance; canvas coordinates are kept. Over all 1,152,000 pixels the difference is 0. <b>28 → 103:</b> split curves follow partings, curls and overlap edges; hair roots stay fixed; the crown and the area behind the ears, covered by upper layers, are extended so that lifting a strand still shows matching texture below. After merging, every part's name, visibility, position, size and RGBA are read back and checked.</p>
  <figure class="wf-fig wf-sankey"><div id="wf-sankey"></div>
   <figcaption class="wf-cap"><b>Figure 11.</b>Where the layers go. Band width follows part count; colours are the final four groups. Face &amp; features grows from 10 eye parts and 7 other feature parts (17) to 33.</figcaption></figure>
  <figure class="wf-fig wf-gap"><div class="wf-sub"><b>a</b>All 103 parts<i>hover or click · opens it in Figure 13</i></div>
   <div class="wf-filter" id="wf-filter" role="group" aria-label="Filter by group"></div>
   <div class="wf-ptable" id="wf-ptable"></div>
   <p class="wf-pinfo" id="wf-pinfo" aria-live="polite">Hover a tile to name the part.</p>
   <figcaption class="wf-cap"><b>Figure 12.</b>Every part of the PSD in layer order. Hatched tiles are swap parts hidden by default (4 closed-eye, 5 open-mouth): 94 parts are shown from the front, plus one background.</figcaption></figure>""", "wf-s8", "wf-s6")

    explorer = """<section class="wf-sec wf-rise wf-cont" id="wf-s6b" style="--tone:var(--t-cos)" aria-label="Split explorer">
  <div class="wf-split-row">
   <div class="wf-split-side">
    <div class="wf-sub"><b>6b</b>28 → 103, layer by layer<i>pick a refined layer</i></div>
    <ol class="wf-srcs" id="wf-chips" aria-label="Refined layers"></ol>
   </div>
   <figure class="wf-fig">
    <div class="wf-box wf-stage" id="wf-split">
     <div class="corner tl wf-hero-t"><span class="big" id="wf-split-n">31</span><div><b id="wf-split-name"></b><p id="wf-split-d"></p></div></div>
     <div class="corner br">Gold = the refined layer · lines lead each part home · drag to orbit</div></div>
    <div class="wf-info" id="wf-info"><p>Hover a part to read where it sits and where it came from.</p></div>
    <figcaption class="wf-cap"><b>Figure 13.</b>Each of the 27 refined layers split live into the parts cut from it; “+” holds the 12 parts that were repainted by NB3 or Flow instead of cut. The refined layer stays in gold on the faint character; every part is numbered, framed and tied back to its place. The tour plays the costume (31 parts), the bangs (12), the headdress (11), the repainted parts, the face base and a back ribbon until you pick one.</figcaption></figure>
  </div>
 </section>"""

    s7 = section("7", "Nine-way mesh and corner blending", "NINE-WAY MESH · CORNER BLEND", ["Python", "WebGL 2"], "hair", f"""
  <p class="wf-p">Geometry is migrated from Rem v34: X and Y each take −30, 0 and +30, nine poses in all. Offsets are taken from the front view and fitted in each feature's local frame (the nose tip moves as a whole; brows, eyes and mouth add a first-order deformation; the ears a second-order term). Every running part gets <b>9 same-topology XY vertex sets</b>; UVs still come from Sandrone's parts.</p>
  <figure class="wf-fig"><a href="{images['nine']['full']}" target="_blank" rel="noopener"><img class="wf-img wf-frame" src="{images['nine']['web']}" width="{images['nine']['w']}" height="{images['nine']['h']}" loading="lazy" decoding="async" alt="The finished head turned in nine directions: up-left, up, up-right, left, front, right, down-left, down, down-right"></a>
   <figcaption class="wf-cap"><b>Figure 14.</b>Actual renders in the nine sampled directions. X and Y are model parameters; positive X turns toward image right, positive Y looks up.</figcaption></figure>
  <div class="wf-row wf-c64 wf-gap">
   <div><p class="wf-formula">P = C + <span class="x">a</span>(H − C) + <span class="x">b</span>(V − C) + <span class="c">ab</span>(D − H − V + C)</p>
    <p class="wf-cap">In the current quadrant take the front C, the side end H, the up/down end V and the sampled diagonal D; a and b are the two parameters' absolute values over 30. The last term only acts on diagonals: it is zero for a pure turn, a pure tilt or the front, and reaches the sampled D when both axes are fully on.</p>
    <table class="wf-table wf-gap"><caption class="wf-cap" style="caption-side:top;text-align:left;margin:0 0 6px"><b>Table 2.</b>Offsets at the top-right corner (px, image y down)</caption>
     <thead><tr><th>Mid-mesh vertex</th><th class="r">Horiz.</th><th class="r">Vert.</th><th class="r">Beyond sum</th></tr></thead><tbody>
     <tr><td>Face outline</td><td class="r">+24.63</td><td class="r">−20.11</td><td class="r">+0.70</td></tr>
     <tr><td>Left eye (R)</td><td class="r">+34.21</td><td class="r">−25.76</td><td class="r"><b>−3.60</b></td></tr>
     <tr><td>Right eye (L)</td><td class="r">+26.38</td><td class="r">−16.55</td><td class="r"><b>+5.45</b></td></tr>
     <tr><td>Nose tip</td><td class="r">+41.67</td><td class="r">−30.67</td><td class="r">+0.71</td></tr>
     <tr><td>Smile</td><td class="r">+39.08</td><td class="r">−29.58</td><td class="r">+0.97</td></tr></tbody></table></div>
   <figure class="wf-fig wf-bil"><div id="wf-bil"></div>
    <div class="wf-sliders"><span>a</span><input type="range" min="0" max="1" step="0.01" value="0.7" id="wf-a" aria-label="a"><span id="wf-av">0.70</span>
     <span>b</span><input type="range" min="0" max="1" step="0.01" value="0.6" id="wf-b" aria-label="b"><span id="wf-bv">0.60</span></div>
    <figcaption class="wf-cap"><b>Figure 15.</b>Corner blending, schematic coordinates. Grey: horizontal plus vertical; red: corner blend; the red line is the ab term. At the top-right corner the two eyes differ by about 9.21 px of lift, and this term is what supplies it.</figcaption></figure>
  </div>""", "wf-s8", "wf-s7")

    s8 = section("8", "Physics, expressions and live driving", "LIVE · WEBGL 2", ["MediaPipe", "WebGL 2"], "flow", f"""
  <p class="wf-p">Hair physics, expressions, mouth shapes and bone motion all act on these 103 parts, drawn live by WebGL 2 in the browser and packed into a single HTML file. The control panel above is the finished result: tracking runs entirely on this device and camera frames are never uploaded.</p>
  <figure class="wf-fig"><a class="wf-frame" href="{images['vision']['full']}" target="_blank" rel="noopener" style="display:block">
    <img class="wf-img" src="{images['vision']['web']}" width="{images['vision']['w']}" height="{images['vision']['h']}" loading="lazy" decoding="async"
     alt="Live tracking figure: pipeline, the seven face channels, index-finger joint angle, cheek contact and behind-head occlusion, upper-body follow, sleeve and long-hair ordering"></a>
   <figcaption class="wf-cap"><b>Figure 16.</b>From camera landmarks to the character. Each panel is taken from the project's check videos, replayed from recorded landmarks with no real person on screen. Click for full size.</figcaption></figure>
  <ol class="wf-notes">
{notes}
  </ol>
  <p class="wf-cap">On an M4 Pro with simulated 720p, 30 fps input: face and hand tracking run about 30 times a second, pose about 29, and drawing about 60 fps.</p>""", "wf-s4 wf-tall", "vision")

    foot = f"""<footer class="wf-sec wf-s8 wf-foot wf-rise" style="--tone:var(--t-red)" aria-labelledby="wf-h9">
  <header class="wf-sh"><span class="no">9</span><h3 id="wf-h9">Conclusion and limitations</h3><div class="en">CONCLUSION</div></header>
  <div class="wf-foot-cols">
   <div><h4>TAKEAWAYS</h4><ol>
    <li>Part quality decides whether a character can move: in the first version the headdress, bangs and side hair all keep a hidden underlayer, so lifting a single part never shows a hole.</li>
    <li>Inpaint only the gap and paste back strictly through masks; check which layer owns each line together with the neck and body.</li>
    <li>Sample the corners: diagonal perspective cannot be had by adding horizontal and vertical offsets.</li></ol></div>
   <div><h4>LIMITATIONS</h4><p>The first version kept no replayable Codex prompt or seed. A new character's eye boxes and registration must be measured again; these numbers do not carry over. A single camera can only estimate depth and contact, so a hand hovering in front of the face may be read as touching it.</p></div>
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
