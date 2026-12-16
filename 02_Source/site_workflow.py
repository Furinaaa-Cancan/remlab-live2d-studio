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


def heading(no, title, en, tools=()):
    """Section number; above the title, an eyebrow label with the tool chips on its right."""
    tags = "".join(f"<span>{t}</span>" for t in tools)
    chips = f'<div class="tools">{tags}</div>' if tags else ""
    return (f'<header class="wf-sh"><span class="no">{no}</span><div class="wf-sh-t">'
            f'<div class="wf-sh-k"><span class="en">{en}</span>{chips}</div><h3 id="wf-h{no}">{title}</h3></div></header>')


def section(no, title, en, tools, tone, body, span="", anchor=""):
    ident = f' id="{anchor}"' if anchor else ""
    return f"""<section class="wf-sec {span} wf-rise"{ident} style="--tone:var(--t-{tone})" aria-labelledby="wf-h{no}">
 {heading(no, title, en, tools)}
{body}
</section>"""


def figure_images(write):
    """The nine-way renders (relabelled in English by workflow_assets.py) and
    the vision figure, as WebP; the nine-way loop (workflow_nine_video.py)
    as MP4."""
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
            **({"video": write(key, (DATA / "nine.mp4").read_bytes(), "mp4")} if key == "nine" else {}),
            "full": write(key, full, "jpg"),
            "w": width,
            "h": small.height,
        }
    return out


def hand_study(write):
    """Expand section 6 with the hand and arm experiments in the same poster."""
    src = ROOT / '03_Assets/Hands'
    def asset(name):
        return write('study-' + name, (src / (name + '.webp')).read_bytes(), 'webp')

    def portrait(key, name, href):
        images = ''.join(
            f'<img loading="lazy" data-src="{asset(key + str(frame))}" alt="{name}, frame {frame}"'
            f'{" hidden" if frame != 132 else ""}>'
            for frame in (132, 441, 496)
        )
        return f'<a class="wf-cast" href="{href}" data-player-link>{images}<strong>{name} ↗</strong></a>'

    movie = write('study-joint', (ROOT / '04_Media/HandJointCheck.mp4').read_bytes(), 'mp4')
    trajectory = (src / 'projection.json').read_text(encoding='utf-8').strip()
    assert len(json.loads(trajectory)['points']) == 635
    # The standalone poster embeds its media as data URLs and must work on file://.
    track_attr = ''
    if not movie.startswith('data:'):
        url = write('study-track', trajectory.encode('utf-8'), 'json')
        track_attr = f' data-src="{url}"'
        trajectory = ''
    return section('6c', 'Hand and arm motion across two characters', 'HAND RESEARCH · 2026',
                   ['21 landmarks', 'WebGL 2'], 'flow', f"""
  <div class="wf-hgrid">
   <figure class="wf-fig">
    <div class="wf-sub"><b>a</b>Shared hand rig<i>select a pose</i></div>
    <div class="wf-pair wf-frame">
     {portrait('s', 'Sandrone', './')}
     {portrait('c', 'Columbina', './columbina/')}
    </div>
    <div class="wf-hand-controls" id="wf-hand-poses" role="group" aria-label="Compare the same frame">
     <button type="button" class="wf-btn" aria-pressed="true" data-frame="132">V sign · 132</button>
     <button type="button" class="wf-btn" aria-pressed="false" data-frame="441">Fists · 441</button>
     <button type="button" class="wf-btn" aria-pressed="false" data-frame="496">Open palms · 496</button>
    </div>
    <figcaption class="wf-cap"><b>Figure 14a.</b>Compare Sandrone’s gloves with Columbina’s bare hands and wrist ribbons. Select a pose to update both portraits and Figure 14c, or a portrait to open that player.</figcaption>
   </figure>
   <div>
    <div class="wf-sub"><b>b</b>Research timeline<i>27 Nov – 15 Dec</i></div>
    <table class="wf-table wf-history">
     <thead><tr><th>2026</th><th>Observed problem and change</th></tr></thead>
     <tbody>
      <tr><td>27 Nov</td><td><strong>Finger blur.</strong> We re-estimated 21 landmarks per hand with WiLoR and screened each frame for wrist alignment and hand identity. Both hands passed in 196 of 635 frames.</td></tr>
      <tr><td>12 Dec</td><td><strong>Elbow flips.</strong> We switched to sampling every drawing unit along the drag path. The solver uses the grip point and two arm lengths to place the elbow and wrist.</td></tr>
      <tr><td>12 Dec</td><td><strong>Closed fists.</strong> A library of 24 views skipped intermediate angles. We posed a 3D hand per frame and projected selected clips into vector gloves.</td></tr>
      <tr><td>13 Dec</td><td><strong>Finger bends.</strong> A skinned mesh supports continuous motion between poses. WebGL depth testing resolves overlap between fingers.</td></tr>
      <tr><td>14 Dec</td><td><strong>Occlusion.</strong> Wrist tracks preserve the last palm pose during short gaps. Arm identity keeps a fist attached to its own elbow.</td></tr>
      <tr><td>15 Dec</td><td><strong>Wrist and sleeve.</strong> We realigned the bare palm and made the cuff and shoulder trim rotate around the same upper arm.</td></tr>
     </tbody>
    </table>
    <div class="wf-key wf-hand-check"><h4>REPRODUCIBILITY</h4>
     <p>Frame numbers start at zero. The hand projections come from the recorded sequence. The player also accepts live input. The wrist and sleeve comparisons hold the pose fixed while changing the binding.</p>
     <p><a href="{REPO}/blob/main/00_Start/HandPrecision.md">Drag tests ↗</a> · <a href="{REPO}/blob/main/00_Start/HandFix.md">Glove comparisons ↗</a> · <a href="{REPO}/blob/main/00_Start/HandTracking.md">Live tracking ↗</a></p>
    </div>
   </div>
   <figure class="wf-fig">
    <div class="wf-sub"><b>c</b>Finger motion<i>scrub 635 frames</i></div>
    <script type="application/json" id="wf-hand-track"{track_attr}>{trajectory}</script>
    <div class="wf-box wf-recapture">
     <div class="wf-hand-key"><span>Before</span><span>After recapture</span></div>
     <svg viewBox="0 0 820 292" id="wf-hand-svg" role="img" aria-label="The same hand before and after motion recapture"><path stroke="#415365" d="M410 0v292"/></svg>
     <div class="wf-hand-controls">
      <button class="wf-btn" type="button" id="wf-hand-side" aria-label="Switch hand track">Track A</button>
      <input type="range" min="0" max="634" value="132" id="wf-hand-frame" aria-label="Motion frame">
      <output for="wf-hand-frame">132 / 634</output>
     </div>
    </div>
    <figcaption class="wf-cap"><b>Figure 14c.</b>Each pair shows two character projections aligned at the wrist. Missing detections use nearby poses or a same-hand reference. On accepted frames, median finger-bone deviation from WiLoR fell from 58.88° to 9.26°. This measures agreement with an estimate.</figcaption>
   </figure>
   <figure class="wf-fig">
    <div class="wf-sub"><b>d</b>From vector gloves to live skinning</div>
    <div class="wf-skinning">
     <video class="wf-img wf-frame" muted playsinline controls preload="none" data-poster="{asset('finger')}" data-src="{movie}" aria-label="Controlled index finger flexion"></video>
     <p class="wf-p">The palm and 15 finger segments supply <b>16 transforms</b> per hand. They drive 2,847 vertices and 5,552 triangles. The test bends the index finger through a continuous arc.</p>
    </div>
    <img class="wf-img wf-frame" loading="lazy" width="788" height="260" data-src="{asset('fist')}" alt="Frame R419, original glove, repaired glove and selected 3D projection">
    <figcaption class="wf-cap"><b>Figure 14d.</b>Offline trial, frame R419. Left to right, the original glove, the 2D repair and the 3D projection converted to vector outlines. All three share a wrist point and scale.</figcaption>
   </figure>
   <figure class="wf-fig">
    <div class="wf-sub"><b>e</b>Wrist rotation and palm contour</div>
    <div class="wf-wrist-strip">
     <img class="wf-img wf-frame" loading="lazy" width="1016" height="638" data-src="{asset('poses')}" alt="Columbina opening and closing individual fingers">
     <div class="wf-hand-key"><span>Before</span><span>After</span></div>
     <div class="wf-down">
      <img loading="lazy" data-src="{asset('down0')}" alt="Resting hand before alignment">
      <img loading="lazy" data-src="{asset('down1')}" alt="Resting hand after alignment">
     </div>
    </div>
    <figcaption class="wf-cap"><b>Figure 14e.</b>Columbina’s fingers share Sandrone’s joint binding. Forearm twist follows the palm. Adjusting the palm axis, length and wrist contour reduced resting tilt on screen right from 30.57° to 6°. Wrist coordinates matched across all 329 comparison frames.</figcaption>
   </figure>
   <figure class="wf-fig">
    <div class="wf-sub"><b>f</b>Shoulder, elbow and sleeve<i>drag to compare</i></div>
    <div class="wf-overhead wf-frame">
     <img loading="lazy" data-src="{asset('lift0')}" alt="Arm raised before sleeve alignment">
     <img loading="lazy" data-src="{asset('lift1')}" alt="Arm raised after sleeve alignment">
     <div class="wf-hand-key"><span>Before</span><span>After</span></div>
     <input aria-label="Before and after shoulder alignment" type="range" value="33" min="0" max="100">
     <span aria-hidden="true">↔</span>
    </div>
    <figcaption class="wf-cap"><b>Figure 14f.</b>The clasp and blue trim follow the upper arm about one third of the way from shoulder to elbow. A spring lets the long sleeve settle later. We found a full-width cuff section in 98 of 98 straight-arm poses sampled every 5° from 0° to 240° on both sides.</figcaption>
   </figure>
   <figure class="wf-fig">
    <div class="wf-sub"><b>g</b>Rendering the wrist, elbow and underarm</div>
    <img class="wf-img wf-frame" loading="lazy" width="998" height="505" data-src="{asset('arm')}" alt="Wrist bend, inner elbow, horizontal arm and raised arm before and after rebuilding the surface">
    <figcaption class="wf-cap"><b>Figure 14g.</b>Columbina before (top) and after (bottom). From left, inspect the wrist, inner elbow, horizontal arm and raised arm. Each column uses the same pose in both rows.</figcaption>
   </figure>
   <div>
    <div class="wf-sub"><b>h</b>How the arm follows the hand</div>
    <p class="wf-p"><b>Elbow.</b> We constrain the shoulder-to-elbow and elbow-to-wrist lengths, then limit manual flexion to 150°. The forearm shortens on screen as it points toward the camera.</p>
    <p class="wf-p"><b>Wrist.</b> Two cross-sections at the base of the 3D palm determine the width of the 2D forearm. The wrist ribbon turns with the forearm.</p>
    <p class="wf-p"><b>Occlusion.</b> A shared skin surface blends the two arm segments at the elbow. Where the forearm passes in front of hair, both passes use the same boundary to avoid a ghost edge.</p>
    <div class="wf-hand-results">
    <div class="wf-sub"><b>i</b>Arm solver and hand tracking</div>
    <table class="wf-table">
     <thead><tr><th>Test</th><th>Measurement</th><th class="r">Before</th><th class="r">After</th></tr></thead>
     <tbody>
      <tr><td>Straight drag</td><td>Paths over the elbow error threshold</td><td class="r">23 / 288</td><td class="r"><b>0 / 288</b></td></tr>
      <tr><td>Palms together</td><td>Simulated frames showing both hands</td><td class="r">73%</td><td class="r"><b>97%</b></td></tr>
      <tr><td>Hand on chest</td><td>Fingertip travel per frame at rest</td><td class="r">1.74 px</td><td class="r"><b>0.49 px</b></td></tr>
      <tr><td>Two fists held for 8 s</td><td>Track ID switches</td><td class="r">16</td><td class="r"><b>3</b></td></tr>
     </tbody>
    </table>
    <p class="wf-cap"><b>Table 2.</b>Separate tests on Sandrone. For dragging, we sent one move event and counted final elbow positions more than 10 drawing units from a dense replay of the same path. Finger smoothing added up to 125 ms of lag during very slow bends.</p>
    </div>
   </div>
  </div>""", anchor='wf-hands')



def workflow_section(write):
    meta = json.loads((DATA / "workflow.json").read_text(encoding="utf-8"))
    columbina = json.loads((DATA / "columbina.json").read_text(encoding="utf-8"))
    columbina_atlas = write("wf-columbina", (DATA / "columbina.webp").read_bytes(), "webp")
    if meta["canvas"] != columbina["canvas"] or len(columbina["parts"]) != 103:
        raise ValueError("The two poster figures need complete 103-part sheets on the same canvas")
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

    other = json.dumps(columbina, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

    def character_button(key, name, label):
        photo = write("study-" + key, (ROOT / "03_Assets/Hands" / (key + ".webp")).read_bytes(), "webp")
        return (f'<button type="button" data-character="{name.lower()}" aria-pressed="{str(name=="Sandrone").lower()}">'
                f'<img data-src="{photo}" width="38" height="38" alt=""><span>{name}<small lang="zh-Hans">{label}</small></span></button>')

    switch = f"""<div class="wf-switch" role="group" aria-label="Switch poster character">
    {character_button("s132", "Sandrone", "桑多涅")}{character_button("c132", "Columbina", "哥伦比娅")}
   </div>"""

    mini = switch.replace('class="wf-switch"', 'class="wf-switch wf-switch-mini"', 1)

    banner = f"""<header class="wf-banner">
  <div>
   <h2 id="workflow-title">From a Single Illustration to a 104-Layer <span style="white-space:nowrap">Real-Time Character</span><small>Layer extraction in Google Flow operated by Tabbit · occlusion inpainting with Nano Banana 3 · refinement and reconstruction in Python · nine-view mesh with corner blending</small></h2>
   <div class="wf-authors"><span>© 2026 REM Lab</span>
    {switch}
    <a id="wf-open-player" data-player-link href="./">Open player ↗</a>
    <a href="#wf-hands">Hand and arm research ↓</a></div>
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
  <p class="wf-cap" id="wf-hero-caption"><b>Figure 1.</b>Exploded view of Sandrone, rendered in real time with WebGL 2. Each textured quad is an original first-version layer positioned by its canvas coordinates. The eight stages show the source image; the five layers of the initial Flow extraction; twelve layers after seven scissor operations; fifteen layers after the second eye split; twenty-eight refined layers; the 103 parts separated by group; all parts arranged in PSD order, each linked to its position on the character; and the recomposited 104 layers. A gold scan line marks each layer at the moment it is separated from its parent.</p>
 </section>"""

    abstract = """<section class="wf-sec wf-s5 wf-rise" aria-label="Abstract">
  <div class="wf-abs" data-for="sandrone"><h4>ABSTRACT · SANDRONE</h4>
   <p>For Sandrone, we separated a single front-facing illustration generated with Codex into <b>103 independently articulated parts</b> and one background layer, rendered in real time in the browser with WebGL 2. Layer separation is performed in the cloud: Tabbit operates the Image Extract tool of Google Flow step by step, separating exactly one layer per round and recording each transparent part together with its coordinates and stacking order. Regions occluded in the source, namely the neck, the back of the head, the closed eyes and the open mouth, are synthesised with Nano Banana 3 and composited back exclusively through masks. Local Python processing begins only once these results are available; it refines the parts, verifies the regions exposed under motion, and constructs a nine-view mesh with corner blending.</p></div>
  <div class="wf-abs" data-for="columbina"><h4>ABSTRACT · COLUMBINA</h4>
   <p>Columbina’s feathered sleeves, long hair and bare wrists make it easy to see where the arm meets the costume. We started with four layers from Google Flow. Eight cuts and a separate pass on the eyes brought the count to 15. Further extraction produced 20 layers. Nano Banana 3 supplied the missing neck and hair, and we divided the composite into <b>103 character parts and one background</b>. Figures 12 and 13 show where each part belongs. In the player, the wrist ribbon follows the palm as the forearm turns. The shoulder trim follows the upper arm while the long sleeve settles behind it. Section 6c compares these changes with Sandrone’s gloved hands. Figures 6–11 document the neck, hair and expression work on Sandrone.</p></div>
  <div class="wf-key"><h4>CONTRIBUTIONS</h4><ul>
   <li><b>Cloud separation, local refinement.</b> Flow returns parts that retain material beneath occlusions; NB3 synthesises only the pixels that become exposed when a part moves.</li>
   <li><b>Verifiability at every step.</b> Each scissor operation is accompanied by an in-place manifest, and each replacement is checked against the frontal composite.</li>
   <li><b>Nine views with corner correction.</b> Diagonal poses are sampled and corrected rather than approximated by summing horizontal and vertical offsets.</li></ul></div>
 </section>"""

    kpis = """<section class="wf-sec wf-kpis wf-rise" aria-label="Key numbers">
  <div class="wf-stats" data-for="sandrone" role="list">
   <div role="listitem"><b>7</b><span>Flow scissor operations, 5 → 12 layers</span></div>
   <div role="listitem"><b>15</b><span>reference layers; eyes split into 4</span></div>
   <div role="listitem"><b>3</b><span>NB3 syntheses: neck, back of head, eyes and mouth</span></div>
   <div role="listitem"><b>103<small style="font-size:.5em">+1</small></b><span>PSD layers, 94 visible in the frontal view</span></div>
   <div role="listitem"><b>9</b><span>sampled directions, 9 same-topology vertex sets per part</span></div>
   <div role="listitem"><b>0</b><span>px difference in the frontal composite, 15 → 28 → 104</span></div>
  </div>
  <div class="wf-stats" data-for="columbina" role="list">
   <div role="listitem"><b>8</b><span>Flow cuts, 4 → 12 layers</span></div>
   <div role="listitem"><b>15</b><span>layers after the eye split</span></div>
   <div role="listitem"><b>22</b><span>20 Flow layers and 2 NB3 repairs</span></div>
   <div role="listitem"><b>103<small style="font-size:.5em">+1</small></b><span>PSD parts and background</span></div>
   <div role="listitem"><b>94</b><span>visible parts in the resting pose</span></div>
   <div role="listitem"><b>9</b><span>eye and mouth replacements</span></div>
  </div>
 </section>"""

    overview = """<section class="wf-sec wf-s7 wf-rise wf-ov" aria-labelledby="wf-h0" style="--tone:var(--t-flow)">
  """ + heading("0", "Method overview", "PIPELINE", ["8 steps"]) + """
  <ol class="wf-pipe" id="wf-pipe"></ol>
  <p class="wf-cap">Selecting a step moves Figure 1 to the corresponding stage; the § link refers to the section that documents it.</p>
 </section>"""

    s1 = section("1", "Source and working canvas", "SOURCE", ["Codex"], "red", """
  <figure class="wf-fig"><div class="wf-box wf-src" id="wf-src"><div class="pic"></div><svg viewBox="0 0 960 1200" aria-hidden="true" id="wf-src-grid"></svg></div>
   <figcaption class="wf-cap"><b>Figure 2.</b><span id="wf-src-name">The selected v04 illustration</span> overlaid with the coordinate system of the Flow working canvas. The origin lies at the top left, with x increasing to the right and y downward; all subsequent masks, offsets and registrations are expressed in this frame.</figcaption></figure>""", "wf-s4", "wf-s1")

    s2 = section("2", "Tabbit × Google Flow: seven scissor cuts, 5 → 12 layers", "IMAGE EXTRACT", ["Tabbit", "Google Flow"], "flow", """
  <p class="wf-p" data-for="sandrone">Tabbit sends the illustration to Google Flow. The first extraction returns five layers. Each cut replaces one selected layer with two new ones. Seven cuts bring the total to twelve. We then move the body in front of the neck so the choker and pendant stay visible.</p>
  <p class="wf-p" data-for="columbina">The first extraction returns the head and hair, costume and shoulders, feather headdress and background. Seven cuts separate the hair and facial features. The eighth divides the costume into outer and inner layers. The feathers and background retain their original positions.</p>
  <div class="wf-flow">
   <figure class="wf-fig"><div class="wf-box" id="wf-flow">
     <div class="corner tl"><span class="big" id="wf-flow-n">5</span><span id="wf-flow-sel">First extract</span></div>
     <div class="corner br">Drag to rotate · red marks the layer selected in this round</div></div></figure>
   <div class="wf-term"><header><i></i><i></i><i></i><span>tabbit · flow image extract</span></header>
     <div class="wf-log" id="wf-log" aria-live="polite"></div>
     <div class="wf-ctl"><button class="wf-btn" type="button" id="wf-prev" aria-label="Previous round">◀</button><button class="wf-btn" type="button" id="wf-next">Next ▶</button>
      <button class="wf-btn" type="button" id="wf-auto" aria-pressed="true">Auto</button><div class="wf-rounds" id="wf-rounds"></div></div></div>
  </div>
  <p class="wf-cap"><b>Figure 3.</b>Choose a round to see the selected layer and its two children. The log gives the crop origin of each new layer in the source canvas.</p>""", "wf-s8", "wf-s2")

    tree = f"""<section id="wf-split-tree" class="wf-sec wf-rise wf-cont" style="--tone:var(--t-flow)" aria-label="Split tree">
  <div class="wf-tree-head">
   <div class="wf-sub"><b>2</b>Split tree<i id="wf-tree-count">5 → 12 layers</i></div>
   {mini}
  </div>
  <div id="wf-cut-status" aria-live="polite"></div>
  <div class="wf-tree-row">
   <figure class="wf-fig"><div class="wf-tree" id="wf-tree"></div>
    <figcaption class="wf-cap"><b>Figure 4.</b>Each thumbnail shows a part at its original position on the canvas. Select a numbered cut to highlight both children and show the same round in Figure 3. <span data-for="sandrone">Dashed boxes mark intermediate layers reconstructed from their children.</span></figcaption></figure>
   <div class="wf-side">
    <div class="wf-key" style="--tone:var(--t-flow)"><h4>OPERATING RULES · TABBIT</h4><ul>
     <li>Select exactly <b>one</b> layer before applying the scissor tool.</li>
     <li>Export in place only after generation has fully completed.</li>
     <li>Verify that two layers were added and one removed; otherwise stop.</li>
     <li>Confirm each paid operation individually.</li></ul></div>
    <div class="wf-key" data-for="columbina" style="--tone:var(--t-red)"><h4>COLUMBINA · CUTS 1–8</h4>Trace L3 down to the eyes (3FFBFFFF) and the brows, mouth, nose and blush (3FFBFFFB). The final cut starts a separate branch at L2 and yields 2F and 2B. The next pass uses only the transparent eye layer.</div>
    <div class="wf-key" data-for="sandrone" style="--tone:var(--t-red)"><h4>MANUAL FIX · 12 LAYERS</h4>The native Flow order ends with 09 face base, 10 neck and shoulders, 11 body and 12 background, so that the neck occludes the black choker and gold pendant of the costume. The order was changed to <b>09 → 11 → 10 → 12</b>, which alters 20,856 px and matches the 12-layer PSD exactly (0 px). The original Flow manifest is retained unchanged.</div>
   </div>
  </div>
 </section>"""

    s3 = section("3", "Second eye split", "EYE SPLIT", ["Google Flow"], "face", """
  <p class="wf-p">A second extraction uses only the transparent eye layer <span id="wf-eye-source"></span>. Flow returns four transparent images containing both eyes. We resample them and place each one at its recorded origin.</p>
  <figure class="wf-fig wf-eyes"><div class="wf-box" id="wf-eyes"><div class="corner tl wf-mono">Layer 2 · Front · Front → 4 layers</div></div>
   <figcaption class="wf-cap"><b>Figure 5.</b>The four eye layers, shown separating and recombining. Labels give the native crop sizes returned by Flow.</figcaption></figure>
  <table class="wf-table wf-gap"><caption class="wf-cap" style="caption-side:top;text-align:left;margin:0 0 6px"><b>Table 1.</b>Dimensions and placement of the four eye layers</caption>
   <thead><tr><th>Front → back</th><th class="r">Flow native</th><th class="r">Placed</th><th class="r">Origin</th></tr></thead><tbody id="wf-eyes-t"></tbody></table>
  <div class="wf-eq"><b>12 − 1 + 4 = 15</b><span data-for="sandrone">Replacing the eyes alters 8,810 px. We measure frontal consistency from this stage onward.</span><span data-for="columbina">The four eye layers replace the original eye layer from cut 7.</span></div>""", "wf-s4", "wf-s3")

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

    s6 = section("6", "Sandrone’s refinement and rebuild · 15 → 28 → 103 + 1", "REFINEMENT", ["Python", "NumPy", "Pillow", "OpenCV"], "cos", """
  <p class="wf-p"><b>15 → 28:</b> Transparent connected components separate left from right and upper from lower parts; small semi-transparent pixels are assigned to the nearest component by distance, and canvas coordinates are preserved. The difference over all 1,152,000 pixels is 0. <b>28 → 103:</b> Split curves follow partings, curls and overlap boundaries; hair roots remain fixed; the crown and the area behind the ears, which are covered by upper layers, are extended so that a lifted strand still reveals matching texture beneath it. After merging, the name, visibility, position, size and RGBA data of every part are read back and verified.</p>
  <figure class="wf-fig wf-sankey"><div id="wf-sankey"></div>
   <figcaption class="wf-cap"><b>Figure 11.</b>Distribution of Sandrone’s layers across stages. Band widths are proportional to part counts, and colours denote the four final groups. The face and features group grows from 17 parts (10 eye parts and 7 other features) to 33.</figcaption></figure>
  <figure class="wf-fig wf-gap"><div class="wf-sub"><b>a</b><span id="wf-parts-title">All 103 parts</span><i>hover or select to open in Figure 13</i></div>
   <div class="wf-ptools"><div class="wf-filter" id="wf-filter" role="group" aria-label="Filter by group"></div>""" + mini + """</div>
   <div class="wf-ptable" id="wf-ptable"></div>
   <p class="wf-pinfo" id="wf-pinfo" aria-live="polite">Hover over a tile to identify the part.</p>
   <figcaption class="wf-cap"><b>Figure 12.</b>All parts of the PSD in layer order. Hatched tiles denote replacement parts that are hidden by default (4 for the closed eyes, 5 for the open mouth); 94 parts are visible in the frontal view, together with one background layer.</figcaption></figure>""", "wf-s8", "wf-s6")

    explorer = """<section class="wf-sec wf-rise wf-cont" id="wf-s6b" style="--tone:var(--t-cos)" aria-label="Split explorer">
  <div class="wf-split-row">
   <div class="wf-split-side">
    <div class="wf-sub"><b>6b</b><span id="wf-split-title">28 → 103, layer by layer</span><i>select a layer</i></div>
    <ol class="wf-srcs" id="wf-chips" aria-label="Refined layers"></ol>
   </div>
   <figure class="wf-fig">
    <div class="wf-box wf-stage" id="wf-split">
     <div class="corner tl wf-hero-t"><span class="big" id="wf-split-n">31</span><div><b id="wf-split-name"></b><p id="wf-split-d"></p></div></div>
     <div class="corner br">Gold: refined layer · lines link each part to its position · drag to rotate</div></div>
    <div class="wf-info" id="wf-info"><p>Hover over a part to see its position and origin.</p></div>
    <figcaption class="wf-cap" id="wf-split-caption"><b>Figure 13.</b>Decomposition of each of the 27 refined layers into the parts derived from it; “+” collects the 12 parts that were synthesised by NB3 or Flow rather than cut. The refined layer is highlighted in gold on a faint silhouette of the character, and each part is numbered, framed and linked to its position. Without user input, the view cycles through the costume (31 parts), the bangs (12), the headdress (11), the synthesised parts, the face base and a back ribbon.</figcaption></figure>
  </div>
 </section>"""

    s7 = section("7", "Nine-view mesh and corner blending", "NINE-VIEW MESH · CORNER BLEND", ["Python", "WebGL 2"], "hair", f"""
  <p class="wf-p">The geometry is transferred from Rem v34: X and Y each take the values −30, 0 and +30, giving nine poses. Offsets are measured relative to the frontal view and fitted in the local frame of each feature (a rigid translation for the nose tip, an additional first-order deformation for the brows, eyes and mouth, and a second-order term for the ears). Each active part thus receives <b>nine XY vertex sets of identical topology</b>, while UV coordinates continue to come from the Sandrone parts.</p>
  <figure class="wf-fig"><video class="wf-img wf-frame wf-nine" data-src="{images['nine']['video']}" data-poster="{images['nine']['web']}" width="1600" height="900" muted loop playsinline preload="none" aria-label="The finished head turning through the nine sampled directions: front, right, up-right, up, up-left, left, down-left, down, down-right and back"></video>
   <figcaption class="wf-cap"><b>Figure 15.</b>The head turning through the nine sampled directions, rendered by the live player (12.5 s loop). The label gives the nearest sample and the current X and Y; the pad marks the position among the nine samples, and between samples the pose is blended as described below. X and Y are model parameters; positive X turns the head towards the right of the image, and positive Y raises it. <a href="{images['nine']['full']}" target="_blank" rel="noopener">Still renders of the nine samples</a>.</figcaption></figure>
  <div class="wf-row wf-c64 wf-gap">
   <div><p class="wf-formula">P = C + <span class="x">a</span>(H − C) + <span class="x">b</span>(V − C) + <span class="c">ab</span>(D − H − V + C)</p>
    <p class="wf-cap">Within the current quadrant, C denotes the frontal pose, H the horizontal extreme, V the vertical extreme and D the sampled diagonal; a and b are the absolute parameter values divided by 30. The final term contributes only along diagonals: it vanishes for a pure horizontal turn, a pure vertical tilt and the frontal pose, and reaches the sampled D when both axes are at their extremes.</p>
    <table class="wf-table wf-gap"><caption class="wf-cap" style="caption-side:top;text-align:left;margin:0 0 6px"><b>Table 3.</b>Offsets at the upper-right corner (px; image y axis pointing down)</caption>
     <thead><tr><th>Mid-mesh vertex</th><th class="r">Horiz.</th><th class="r">Vert.</th><th class="r">Deviation from sum</th></tr></thead><tbody>
     <tr><td>Face outline</td><td class="r">+24.63</td><td class="r">−20.11</td><td class="r">+0.70</td></tr>
     <tr><td>Left eye (R)</td><td class="r">+34.21</td><td class="r">−25.76</td><td class="r"><b>−3.60</b></td></tr>
     <tr><td>Right eye (L)</td><td class="r">+26.38</td><td class="r">−16.55</td><td class="r"><b>+5.45</b></td></tr>
     <tr><td>Nose tip</td><td class="r">+41.67</td><td class="r">−30.67</td><td class="r">+0.71</td></tr>
     <tr><td>Smile</td><td class="r">+39.08</td><td class="r">−29.58</td><td class="r">+0.97</td></tr></tbody></table></div>
   <figure class="wf-fig wf-bil"><div id="wf-bil"></div>
    <div class="wf-sliders"><span>a</span><input type="range" min="0" max="1" step="0.01" value="0.7" id="wf-a" aria-label="a"><span id="wf-av">0.70</span>
     <span>b</span><input type="range" min="0" max="1" step="0.01" value="0.6" id="wf-b" aria-label="b"><span id="wf-bv">0.60</span></div>
    <figcaption class="wf-cap"><b>Figure 16.</b>Corner blending with schematic coordinates. Grey: sum of the horizontal and vertical offsets; red: corner blend; the red segment corresponds to the ab term. At the upper-right corner the vertical offsets of the two eyes differ by approximately 9.21 px, and this term accounts for the difference.</figcaption></figure>
  </div>""", "wf-s8", "wf-s7")

    s8 = section("8", "Physics, expressions and real-time driving", "REAL TIME · WEBGL 2", ["MediaPipe", "WebGL 2"], "flow", f"""
  <p class="wf-p">Hair physics, expressions, mouth shapes and skeletal motion all operate on these 103 parts, which are rendered in real time by WebGL 2 in the browser and packaged as a single HTML file. Both players run tracking locally in the browser. Camera frames stay on the device.</p>
  <figure class="wf-fig"><a class="wf-frame" href="{images['vision']['full']}" target="_blank" rel="noopener" style="display:block">
    <img class="wf-img" data-src="{images['vision']['web']}" width="{images['vision']['w']}" height="{images['vision']['h']}" loading="lazy" decoding="async"
     alt="Live tracking figure: pipeline, the seven face channels, index-finger joint angle, cheek contact and behind-head occlusion, upper-body follow, sleeve and long-hair ordering"></a>
   <figcaption class="wf-cap"><b>Figure 17.</b>From camera landmarks to the character. Each panel is taken from the validation videos of the project and replayed from recorded landmarks, with no real person on screen. Select the figure to view it at full size.</figcaption></figure>
  <ol class="wf-notes">
{notes}
  </ol>
  <p class="wf-cap">On an M4 Pro with simulated 720p input at 30 fps, face and hand tracking run at approximately 30 Hz, pose estimation at approximately 29 Hz, and rendering at approximately 60 fps.</p>""", "wf-s4 wf-tall", "vision")

    foot = f"""<footer class="wf-sec wf-s8 wf-foot wf-rise" style="--tone:var(--t-red)" aria-labelledby="wf-h9">
  {heading("9", "Conclusion and limitations", "CONCLUSION")}
  <div class="wf-foot-cols">
   <div><h4>TAKEAWAYS</h4><ol>
    <li>Part quality determines whether a character can be animated: in the first version, the headdress, bangs and side hair each retain a hidden underlayer, so that lifting an individual part never exposes a hole.</li>
    <li>Inpainting should be confined to the gap and composited strictly through masks; the assignment of each line to a layer should be checked jointly with the neck and body.</li>
    <li>Corner poses must be sampled, since diagonal perspective cannot be obtained by summing horizontal and vertical offsets.</li></ol></div>
   <div><h4>LIMITATIONS</h4><p>The first version did not retain a reproducible Codex prompt or random seed. For a new character, the eye regions and the registration must be measured anew, as these values do not transfer. A single camera provides only an estimate of depth and contact, so a hand hovering in front of the face may be interpreted as touching it.</p></div>
  </div>
  <nav aria-label="Continue"><a class="wf-cta" href="#">Back to the control panel ↑</a><a id="wf-browse" class="wf-cta" href="./layers/" target="_blank" rel="noopener">Browse all 103 + 1 layers ↗</a>
   <a href="{REPO}/blob/main/00_Start/Writeup.en.md" target="_blank" rel="noopener">Full write-up on GitHub ↗</a><a href="{REPO}/blob/main/LICENSE.md" target="_blank" rel="noopener">Non-commercial use only ↗</a></nav>
 </footer>"""

    return f"""<style>{css}</style>
<section id="workflow" class="wf-wait" lang="en" aria-labelledby="workflow-title" data-atlas="{atlas}" data-columbina="{columbina_atlas}" data-figures="{figs}">
 <script type="application/json" id="wf-columbina">{other}</script>
 <script type="application/json" id="wf-meta">{payload}</script>
 <div class="wf-sheet">
 {banner}
 <div class="wf-body"><div class="wf-grid">
 {teaser}
 {abstract}
 {overview}
 {kpis}
 {s1}
 {s2}
 {tree}
 {s3}
 {s4}
 {s5}
 {s6}
 {explorer}
 {hand_study(write)}
 {s7}
 {s8}
 {foot}
 </div>
 </div></div>
</section>
<script>{gljs}
{js}</script>"""
