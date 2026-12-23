"""The parts of the poster that describe the whole system.

site_workflow.py documents how one drawing becomes 103 parts. This module adds
the overview, the four part dividers, tracking, the adaptive face and emotion
algorithm, scripted acting, the second character, the desktop app and the
batch workshop. Pictures and recorded readings come from workflow_system.py.
"""

import json
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "03_Assets/Workflow"
REPO = "https://github.com/Furinaaa-Cancan/remlab-live2d-studio"

PARTS = (
    ("I", "Parts", "From drawing to parts", "red",
     "A drawing hides whatever lies behind the front layer. We cut the illustration apart in the cloud, paint in the hidden areas, and refine the result until every part can move without leaving a hole.",
     (("wf-s1", "1 Source"), ("wf-s2", "2 Extraction"), ("wf-s3", "3 Eyes"), ("wf-s4", "4 Neck"), ("wf-s5", "5 Hidden areas"), ("wf-s6", "6 Refinement"))),
    ("II", "Motion", "From parts to motion", "hair",
     "The head turns between nine sampled poses. Hair, ribbons and cloth follow on springs. Each hand is a skinned mesh carried by a two-segment arm.",
     (("wf-s7", "7 Nine views"), ("wf-s8", "8 Hair and cloth"), ("wf-hands", "9 Hands and arms"))),
    ("III", "Performance", "From person to performance", "flow",
     "The performance can come from a webcam, a recorded clip or a written script. All three end in the same numbers, and those numbers move the drawing.",
     (("vision", "10 Tracking"), ("wf-face", "11 Face and emotion"), ("wf-results", "12 Evaluation"), ("wf-script", "13 Script"))),
    ("IV", "Delivery", "From one character to a studio", "cos",
     "A second character runs on the same rig and the same control panel. The player opens in a browser or stands on the desktop, and a batch workshop prepares the next drawing.",
     (("wf-two", "14 Two characters"), ("wf-desktop", "15 Desktop"), ("wf-batch", "16 Batch workshop"))),
)


class Assets:
    """Publish each picture once and hand out its address."""

    def __init__(self, write):
        self.write, self.seen = write, {}

    def __call__(self, name, extension="webp"):
        key = (name, extension)
        if key not in self.seen:
            self.seen[key] = self.write("sys-" + name.removeprefix("sys-"), (DATA / f"{name}.{extension}").read_bytes(), extension)
        return self.seen[key]


def image(asset, name, width, height, alt, cls="wf-img wf-frame"):
    return (f'<img class="{cls}" loading="lazy" decoding="async" width="{width}" height="{height}" '
            f'data-src="{asset(name)}" alt="{escape(alt)}">')


def navigation():
    items = "".join(f'<a href="#wf-part-{i}"><b>{no}</b>{short}</a>' for i, (no, short, *_) in enumerate(PARTS, 1))
    return (f'<nav class="wf-nav" aria-label="Poster parts"><a href="#wf-overview"><b>◆</b>Overview</a>{items}'
            f'<a href="#wf-findings"><b>◇</b>Findings</a></nav>')


def divider(index):
    no, _, title, tone, lead, links = PARTS[index - 1]
    items = "".join(f'<a href="#{anchor}">{label}</a>' for anchor, label in links)
    return f"""<header class="wf-part" id="wf-part-{index}" style="--tone:var(--t-{tone})">
  <span class="rn" aria-hidden="true">{no}</span>
  <div><h3><span class="wf-sr">Part {no}. </span>{title}</h3><p>{lead}</p></div>
  <nav aria-label="Sections in part {no}">{items}</nav>
 </header>"""


def overview(asset):
    """Figure 1: the whole route from the drawing to the desktop."""
    stages = (
        ("1", "Drawing", "One front view, 1122 × 1402", "1", "image", "red",
         "The source illustration of Sandrone"),
        ("1", "Parts", "Cut in the cloud, painted where hidden, refined in Python", "103", "parts + background", "red",
         "The same illustration pulled apart into layers in depth"),
        ("2", "Motion", "Nine head poses, springs for hair and cloth, skinned hands", "9", "sampled views", "hair",
         "Nine renders of the head looking in nine directions"),
        ("3", "Performance", "A camera, a clip or a script drives the face, body and hands", "22", "face readings", "flow",
         "Half a rendered test head under a landmark mesh, half Sandrone, both laughing"),
        ("4", "Delivery", "Two characters in the browser and on the desktop", "2", "characters", "cos",
         "Sandrone standing on a macOS desktop beside her toolbar"),
    )
    cards = "".join(f"""
   <li style="--tone:var(--t-{tone})"><a href="#wf-part-{part}">
    <img decoding="async" width="640" height="640" data-src="{asset('sys-' + str(n))}" alt="{alt}">
    <span class="txt"><b>{title}</b><small>{text}</small></span><span class="num">{number}<i>{unit}</i></span></a></li>"""
                    for n, (part, title, text, number, unit, tone, alt) in enumerate(stages, 1))
    return f"""<section class="wf-sec" id="wf-overview" aria-label="Figure 1, system overview">
  <ol class="wf-route">{cards}
  </ol>
  <p class="wf-cap"><b>Figure 1.</b>The system from left to right. Every picture is output of the project. The fourth card joins one frame of the face algorithm’s input, a rendered test head with 478 landmarks, to the frame of Sandrone it produced. Select a stage to jump to its part of the poster.</p>
 </section>"""


ABSTRACT = """<section class="wf-sec wf-s7 wf-rise" aria-label="Abstract">
  <div class="wf-abs"><h4>ABSTRACT</h4>
   <p>We turn one front-facing illustration into a character that performs with the person in front of a webcam. The drawing is separated into <b>103 parts and a background</b>. Google Flow cuts the layers, Nano Banana 3 paints the areas that only appear once a part moves, and Python refines the parts while checking the frontal view against the source. Nine sampled head poses, spring-driven hair and cloth, and skinned hands give the parts their motion. The <b>adaptive face and emotion algorithm</b> records the resting face, reads 22 displacements in millimetres, matches them with actions on a 3D head, weighs four cues for the emotion, and moves the drawing through one spring per feature. Calibration on photographs with reconstructed 3D faces lowered its mean error from 2.14 to 1.21 mm on people held out from training. Two characters share the hand rig, the arm solver and the control panel. The player runs in a browser and as a desktop app, and recognition stays on the device.</p></div>
 </section>"""

CONTRIBUTIONS = """<section class="wf-sec wf-s5 wf-rise" aria-label="Contributions">
  <div class="wf-key wf-contrib"><h4>CONTRIBUTIONS</h4><ol>
   <li><b>Parts that survive motion.</b> Generated pixels are kept only inside the gaps that motion exposes, and each replacement is checked against the frontal view.</li>
   <li><b>Sampled corners.</b> Diagonal head poses are measured and blended. Adding a horizontal and a vertical turn does not reproduce them.</li>
   <li><b>A face algorithm that adapts to the person.</b> It learns the resting face, the range of each movement and the trigger thresholds while in use.</li>
   <li><b>One rig, two characters.</b> Gloves and bare hands share the same joints, solver and panel, on the web and on the desktop.</li></ol></div>
 </section>"""

KPIS = """<section class="wf-sec wf-kpis wf-rise" aria-label="Key numbers">
  <div class="wf-stats" role="list">
   <div role="listitem"><b>103<small style="font-size:.5em">+1</small></b><span>layers per character, 94 parts visible at rest</span></div>
   <div role="listitem"><b>9</b><span>sampled head poses with corner correction</span></div>
   <div role="listitem"><b>2,847</b><span>skinned vertices in each hand</span></div>
   <div role="listitem"><b>22</b><span>face readings in millimetres, from the brows to the jaw</span></div>
   <div role="listitem"><b>1.21<small style="font-size:.5em"> mm</small></b><span>mean error of the motion sent to Sandrone, 2.14 mm before calibration</span></div>
   <div role="listitem"><b>2,756</b><span>photographs with measured 3D faces in the test, people held out</span></div>
  </div>
 </section>"""


def timeline():
    entries = (
        ("27 Nov", "Hand motion", "21 landmarks per hand estimated again with WiLoR", "wf-hands", "§9"),
        ("12 Dec", "Sandrone", "103 parts, nine views and the browser player", "wf-part-1", "§1–8"),
        ("13 Dec", "Live tracking", "Face, hands and upper body from one camera", "vision", "§10"),
        ("15 Dec", "Columbina", "Second character on the same hand rig", "wf-two", "§14"),
        ("16 Dec", "One panel", "Shared controls, elbow jumps removed", "wf-hands", "§9"),
        ("20 Dec", "macOS app", "The character stands on the desktop", "wf-desktop", "§15"),
        ("21 Dec", "Windows build", "Same source, tested with real mouse input", "wf-desktop", "§15"),
        ("22 Dec", "Face and emotion", "Adaptive algorithm, scripted acting, batch workshop", "wf-face", "§11–16"),
    )
    items = "".join(f'<li><a href="#{anchor}"><time>{day}</time><b>{title}</b><span>{text}</span><i>{ref}</i></a></li>'
                    for day, title, text, anchor, ref in entries)
    return f"""<section class="wf-sec wf-rise wf-timeline" aria-label="Development timeline, 2026">
  <div class="wf-sub"><b>2026</b>Development<i>27 November to 22 December</i></div>
  <ol>{items}</ol>
 </section>"""


def cloth(asset, section):
    return section("8", "Hair, ribbons and cloth", "SPRING CHAINS · WIND", ["JavaScript", "WebGL 2"], "neck", f"""
  <p class="wf-p">Every strand, ribbon and hem is a chain of damped oscillators in head space, and each joint hangs from the one before it. The solver advances at a fixed <b>120 Hz</b>, so the same drag gives the same swing at any frame rate. Wind crosses the body as travelling gusts whose phase changes with depth, which keeps neighbouring strands from moving together. The brooch and the pendant stay with the torso.</p>
  <figure class="wf-fig"><div class="wf-twin wf-frame"><video class="wf-img wf-loop" data-src="{asset('wind', 'mp4')}" data-poster="{asset('wind-0')}" width="1500" height="600" muted loop playsinline preload="none" aria-label="The same dance frames without wind on the left and at 150 percent wind on the right"></video>
    <span class="l">Wind 0%</span><span class="r">Wind 150%</span></div>
   <figcaption class="wf-cap"><b>Figure 17.</b>One recorded dance, rendered twice. Both halves show the same frame with the same rebound setting. Sliders in the player set the wind, the rebound and the swing of hair, ribbons and cloth.</figcaption></figure>""", "wf-s7", "wf-s8")


def tracking(asset, section, notes):
    text = {key: (title, body) for key, title, body in notes}

    def strip(key, height, alt):
        title, body = text[key]
        return (f'<figure class="wf-fig"><div class="wf-sub"><b>{key}</b>{title}</div>'
                f'{image(asset, "track-" + key, 1400, height, alt)}<figcaption class="wf-cap">{body}</figcaption></figure>')

    chart = """<figure class="wf-fig"><div class="wf-sub"><b>a</b>Tracking pipeline<i>all on the device</i></div>
    <div class="wf-pipeline" role="img" aria-label="The camera feeds a face, a hand and a pose model. Each result is calibrated or retargeted, and all three drive the WebGL 2 character.">
     <div class="end"><b>Camera</b><span>frames stay in the browser</span></div>
     <div class="mid">
      <div><b>Face Landmarker</b><span>478 points · 30 Hz</span></div><i></i><div><b>Calibration, filtering</b><span>personal range, One Euro</span></div>
      <div><b>Hand Landmarker</b><span>21 points per hand · 30 Hz</span></div><i></i><div><b>Retargeting</b><span>arm and finger joints</span></div>
      <div><b>Pose Landmarker</b><span>upper body · 29 Hz</span></div><i></i><div><b>Layering, contact</b><span>hair, sleeves, cheek</span></div>
     </div>
     <div class="end"><b>WebGL 2</b><span>103 parts · 60 fps</span></div></div>
    <figcaption class="wf-cap">Rates were measured on an M4 Pro with a simulated 720p camera at 30 fps.</figcaption></figure>"""
    return section("10", "One camera for the face, hands and body", "TRACKING · ON DEVICE", ["MediaPipe", "WebGL 2"], "flow", f"""
  <p class="wf-p">The public player runs three MediaPipe models in the browser. After a short calibration, the landmarks drive the same parts that the control panel moves. Camera frames never leave the device.</p>
  <div class="wf-hgrid">
   {chart}
   {strip('b', 276, 'Four expressions replayed from recorded landmarks: mapped points, open mouth, closed eyes and a smile')}
   {strip('c', 283, 'The glove while the index finger bends and releases')}
   {strip('d', 311, 'A fingertip on the cheek, a tap on the nose, a hand behind the head and palms together')}
   {strip('e', 307, 'The upper body fixed and following, in two poses')}
   {strip('f', 338, 'Arm over the head, arms down and arm lowering, with sleeves and hair changing order')}
  </div>
  <p class="wf-cap"><b>Figure 19.</b>From camera landmarks to the character. Panels b to f replay recorded landmarks through the player, with no real person on screen. <a href="{REPO}/blob/main/00_Start/HandTracking.md" target="_blank" rel="noopener">Tracking notes ↗</a></p>""", "", "vision")


RUN = (("Angry", 45), ("Furious", 98), ("Crying", 172), ("Shocked", 206), ("Tongue out", 313),
       ("Grimace", 371), ("Smug", 424), ("Disgust", 470), ("Shy", 516), ("Laughing", 565))


def face(asset, section, readings):
    """Section 11. `readings` is the address of the recorded values, or the
    values themselves when the poster is exported as one file."""
    chips = "".join(f'<button type="button" class="wf-btn" data-frame="{f}">{name}</button>' for name, f in RUN)
    inline = "" if readings["url"] else readings["text"]
    return section("11", "Adaptive face and emotion", "478 POINTS · 22 READINGS · FOUR CUES", ["MediaPipe", "GLR-Small", "GNM Head", "EmotiEffLib", "WebGL 2"], "flow", f"""
  <p class="wf-p wf-lead">The seven channels of Section 10 follow the eyes, brows and mouth. They cannot tell crying from a squint. This algorithm reads the whole face and has <b>no stored poses for anger or surprise</b>. It measures how far the brows, eyelids, mouth, nose, cheeks and jaw have moved from the person’s own resting face, as <b>22 readings in millimetres</b>. It finds the actions on a 3D head that produce the same readings, and draws that movement on Sandrone. In her player it is a trial option, off by default and without the emotion network, whose licence allows research only.</p>
  <script type="application/json" id="wf-readings" data-src="{readings['url']}">{inline}</script>
  <figure class="wf-fig wf-run" id="wf-run" data-take="{asset('face', 'mp4')}">
   <div class="wf-box">
    <div class="views">
     <figure><img data-src="{asset('face-1')}" width="520" height="520" alt="A rendered test head laughing under a mesh of 478 landmarks"><canvas width="520" height="520"></canvas><figcaption><b>1</b>Find the face<i>478 landmarks</i></figcaption></figure>
     <figure><img data-src="{asset('face-2')}" width="520" height="520" alt="The 3D head rebuilt from the solved actions"><canvas width="520" height="520"></canvas><figcaption><b>2</b>Solve the actions<i>on a 3D head</i></figcaption></figure>
     <figure><img data-src="{asset('face-3')}" width="520" height="520" alt="Sandrone laughing with the same expression"><canvas width="520" height="520"></canvas><figcaption><b>4</b>Draw the movement<i>one spring per feature</i></figcaption></figure>
    </div>
    <div class="reads">
     <div class="mms"><h4>2 · Readings to match<i>mm from the resting face</i></h4><div class="rows"></div></div>
     <div class="emos"><h4><span>3 · Weigh the emotion</span><i>accepted reading</i></h4><div class="rows"></div></div>
    </div>
    <div class="ctl"><button type="button" class="wf-btn play" aria-pressed="false">Play</button><input type="range" min="0" max="619" value="545" aria-label="Recorded frame"><output>0.0 s</output></div>
   </div>
   <div class="wf-hand-controls chips" role="group" aria-label="Jump to an expression">{chips}</div>
   <figcaption class="wf-cap"><b>Figure 20.</b>One recorded run of 21 seconds with the version measured in Section 12. The performer is a rendered head that acts out a list of expressions, so the input is known and no photograph is shown. View 1 is that head with the landmarks MediaPipe found on it. View 2 is a head rebuilt from the solved actions alone. View 4 is Sandrone. The bars on the left are the 22 readings on that frame, with left and right averaged and each row scaled to its largest value in the run. Every listed expression is drawn, and the tears start about half a second into the crying. The emotion labels are less certain. The eye roll at 8 s counts as sadness, and the squeezed eyes at the end count as disgust. A rendered head shows how the parts work together. Accuracy on people is measured in Section 12.</figcaption>
  </figure>
  <figure class="wf-fig wf-gap"><div class="wf-sub"><b>a</b>Reading the face twice<i>fast for timing, slow for accuracy</i></div>
   <div class="wf-pipeline wf-reading" role="img" aria-label="Every frame, MediaPipe gives a first estimate. About ten times a second, GLR-Small and the emotion network take a close look and correct it. The result is 22 readings in millimetres, which are matched by actions on a 3D head and then drawn on Sandrone.">
    <div class="end"><b>Camera frame</b><span>compared with the resting face</span></div>
    <div class="mid">
     <div><b>MediaPipe</b><span>478 points, 52 readings</span></div><i></i><div><b>First estimate, every frame</b><span>follows quick movement</span></div>
     <div><b>GLR-Small and EmotiEffLib</b><span>269 points, 1,280 whole-face features</span></div><i></i><div><b>Close look, about 10 per second</b><span>corrects the estimate step by step</span></div>
    </div>
    <div class="end"><b>22 readings in mm</b><span>4 brows, 4 eyelids, 8 mouth, 2 nose, 2 cheeks, 2 jaw</span></div>
    <div class="end"><b>3D head</b><span>actions that show the same readings</span></div>
    <div class="end"><b>Sandrone</b><span>emotion from four cues, one spring per feature</span></div>
   </div>
   <figcaption class="wf-cap"><b>Figure 21.</b>How a frame becomes a measurement. Head turn is removed first, and a difference between left and right counts only when it is larger than a turned head could cause. The eyelids follow the share of closure, measured against the person’s own resting opening, so narrow eyes can also close fully. The first half of GLR-Small runs in WebGPU code written for this project. Without a GPU this model is skipped, and the close look uses the whole-face features alone.</figcaption></figure>
  <div class="wf-hgrid wf-gap">
   <figure class="wf-fig" id="wf-solve"><div class="wf-sub"><b>b</b>Solving for the actions<i>42 real solver steps</i></div>
    <div class="wf-solve wf-frame"><svg viewBox="0 0 330 330" role="img" aria-label="Target face outline and current solution"></svg>
     <div><p class="wf-formula">min ‖<span class="c">P w</span> − <span class="x">d</span>‖² + λ‖w‖², &nbsp;w ≥ 0</p>
      <div class="err"><b>13.8</b><span>mm from the landmarks around the mouth</span></div><div class="err"><b>5.6</b><span>mm from the 22 readings</span></div><div class="mix"></div></div></div>
    <div class="wf-hand-controls"><button type="button" class="wf-btn">Replay</button><input type="range" min="0" max="41" value="41" aria-label="Solver step"><output>41 / 41</output></div>
    <figcaption class="wf-cap"><b>Figure 22.</b><span class="wf-dot" style="--c:var(--gold)"></span>d is the measured displacement in millimetres after head turn and distance are removed. <span class="wf-dot" style="--c:var(--red)"></span>P w is the face the current actions produce. Actions change one at a time and never run backwards, and λ favours small answers. The first 35 steps fit the landmarks, and their error around the mouth falls from 13.8 to 1.5 mm. The last seven solve again so that the 3D head shows the 22 calibrated readings. The difference from the readings falls from 2.3 to 0.5 mm, while the distance from the landmarks rises to 3.6 mm. This second solve has 43 actions. Six movements of the lips and jaw were added to the first 26, together with eleven small corrections that may run in either direction. The frame is the shout at 3 s in Figure 20.</figcaption></figure>
   <div>
    <div class="wf-sub"><b>c</b>What adapts to the person</div>
    <table class="wf-table wf-roomy"><thead><tr><th>Learned</th><th>When</th><th>Effect</th></tr></thead><tbody>
     <tr><td><strong>Resting face</strong></td><td>First 1.5 s, then slowly</td><td>Subtracted from every frame, so naturally raised corners or wide eyes are not read as an expression</td></tr>
     <tr><td><strong>Range</strong></td><td>While in use, with a cap</td><td>A small smile and a broad one can both reach the full pose. Noise at rest is not amplified</td></tr>
     <tr><td><strong>Threshold</strong></td><td>While in use</td><td>A face that moves a lot in conversation needs a clearer signal before a symbol appears</td></tr></tbody></table>
    <p class="wf-cap"><b>Table 4.</b>Quantities that change during use. The network weights and the rules for combining the emotion cues stay fixed.</p>
    <div class="wf-key" style="--tone:var(--t-flow)"><h4>FOUR CUES, ONE EMOTION</h4>
     <ul><li><b>Face shape.</b> How far the brows, lower lids, nose and mouth corners moved, as a share of the strongest movement ten people made.</li>
     <li><b>Whole face.</b> EmotiEffLib scores eight emotions from the image, minus the person’s usual scores.</li>
     <li><b>Voice.</b> Loudness, pitch and brightness, only when the microphone is on.</li>
     <li><b>Taught examples.</b> The user can record up to three of their own per emotion.</li></ul></div>
   </div>
   <figure class="wf-fig"><div class="wf-sub"><b>d</b>A flash is ignored, a held expression counts</div>
    <div class="wf-chart wf-frame" id="wf-hold"></div>
    <figcaption class="wf-cap"><b>Figure 23.</b>Accepted anger when one scowl from Figure 20 is shown for 0.2 s and when it is held. The flash reaches 0.47, stays below the 0.5 needed to count, and falls back. The held scowl passes 0.5 after about 0.3 s, and the anger mark begins to appear about 0.7 s after the scowl starts.</figcaption></figure>
   <figure class="wf-fig"><div class="wf-sub"><b>e</b>One spring per feature</div>
    <div class="wf-chart wf-frame" id="wf-springs"></div>
    <figcaption class="wf-cap"><b>Figure 24.</b>Step responses computed from the parameters in use. The mouth settles at once, the eyelid overshoots slightly, and the cheek wobbles twice. All features use the same equation with their own frequency and damping.</figcaption></figure>
  </div>""", "", "wf-face")


# Table 1 and Table 2 of 09_Face/真人标准_20261223/README.md.
READING = (
    ("MediaPipe, 52 readings", "runs in the browser", 1.46, 1.52),
    ("MediaPipe, 478 points", "runs in the browser", 1.12, 1.27),
    ("Google GMR", "1.87 GB", 1.06, 1.10),
    ("Google GLR-Small", "runs in the browser", 1.02, 1.15),
    ("This version", "runs in the browser", 0.91, 1.03),
    ("Google GLR-Large", "1.59 GB", 0.84, 0.98),
    ("This version with GLR-Large", "1.6 GB", 0.76, 0.88),
)
# The last value says which column is better.
DRAWN = (
    ("Mean error over the 22 readings\u00a0↓", "2.14 mm", "1.21 mm", 1),
    ("Mean error, head turned\u00a0↓", "2.22 mm", "1.27 mm", 1),
    ("Mean error without a GPU\u00a0↓", "n/a", "1.31 mm", None),
    ("Mouth clearly pulled to one side, drawn on that side\u00a0↑", "24%", "56%", 1),
    ("The same, drawn on the wrong side, in 374 photographs\u00a0↓", "5", "0", 1),
    ("Half-closed eyes, error in the share of closure\u00a0↓", "0.36", "0.17", 1),
    ("Closed eyes, drawn at least 80% closed\u00a0↑", "93%", "97%", 1),
    ("False anger, tear or shock mark while speaking, in 369 photographs\u00a0↓", "92", "19", 1),
    ("Puffed cheeks recognised\u00a0↑", "90%", "94%", 1),
    ("Other expression taken for puffed cheeks, in 2,489 photographs\u00a0↓", "75", "68", 1),
    ("Tongue put out to one side and drawn, in 57 photographs\u00a0↑", "16%", "84%", 1),
)


def bar(error, ours=False):
    """An error in millimetres on a scale that ends at 1.6 mm."""
    return (f'<span class="wf-share{" ours" if ours else ""}"><i style="width:{100 * error / 1.6:.0f}%"></i></span>'
            f'<span class="wf-n">{error:.2f}</span>')


def evaluation(section):
    reading = "".join(f'<tr{" class=ours" if name == "This version" else ""}><td><strong>{name}</strong></td><td>{size}</td><td>{bar(same, name == "This version")}</td><td>{bar(turned, name == "This version")}</td></tr>'
                      for name, size, same, turned in READING)
    drawn = "".join(f'<tr><td>{measure}</td>' + "".join(f'<td class="r">{f"<b>{v}</b>" if n == better else v}</td>' for n, v in enumerate((before, now))) + '</tr>'
                    for measure, before, now, better in DRAWN)
    return section("12", "Evaluation", "HELD-OUT PEOPLE · MEASURED 3D FACES", ["Multiface", "MediaPipe", "GLR", "GMR"], "flow", f"""
  <p class="wf-p">Multiface pairs every photograph with a 3D face reconstructed from many cameras. We measured the 22 displacements on those reconstructions and used them as the reference. The test covers <b>2,756 photographs of ten people in 65 expressions</b>. Each person was tested with weights trained on the other nine.</p>
  <div class="wf-hgrid">
   <div><div class="wf-sub"><b>a</b>Reading a single photograph</div>
    <table class="wf-table wf-roomy wf-held"><thead><tr><th>Method</th><th>Model file</th><th>Same view, mm\u00a0↓</th><th>Head turned, mm\u00a0↓</th></tr></thead><tbody>{reading}</tbody></table>
    <p class="wf-cap"><b>Table 5.</b>Mean error over the 22 readings. Every method was calibrated on the same photographs with the same procedure. In the last column the resting face comes from a second camera about 21° away, which is equivalent to turning the head after calibration. GLR-Large is more accurate than this version and too large for the browser. None of these results come from a public benchmark.</p>
    <div class="wf-key" style="--tone:var(--t-flow)"><h4>WHAT REMAINS WEAK</h4>
     <ul><li><b>One side of the face.</b> A mouth or jaw pulled sideways and the cheeks have the largest errors relative to the movement. A raised corner that is missed is mostly drawn too weakly.</li>
     <li><b>False marks.</b> All 19 that remain are the shocked look on one person with narrow eyes. Raised brows with a stretched neck bring tears in 7 of 40 photographs.</li>
     <li><b>Inner brows.</b> They tremble more than the real ones.</li>
     <li><b>Rendered test faces.</b> In an older test on rendered heads, none of 23 puffed cheeks and none of 6 single winks were recognised. Real cheeks move differently, and the rules follow the real ones.</li></ul></div></div>
   <div><div class="wf-sub"><b>b</b>What reaches Sandrone</div>
    <table class="wf-table wf-roomy wf-drawn"><thead><tr><th>Measure</th><th class="r">Before</th><th class="r">Now</th></tr></thead><tbody>{drawn}</tbody></table>
    <p class="wf-cap"><b>Table 6.</b>The code of the web page, with the emotion layer active, before and after calibration on the 3D faces. Errors are measured on the final actions that drive her, converted back to millimetres. Arrows give the better direction, and the better value is red. The mean error fell for 62 of the 65 expressions and for all ten people. The other three are puffed cheeks, which are recognised more often now but drawn rounder than the real ones. Some thresholds were chosen on these ten people in studio light, so live use may score lower.</p></div>
  </div>
  <div class="wf-gap"><div class="wf-sub"><b>c</b>Data and models</div>
   <div class="wf-scroll"><table class="wf-table wf-roomy wf-sources"><thead><tr><th>Source</th><th>Provider</th><th>Size or training data</th><th>Use here</th><th>Licence</th></tr></thead><tbody>
    <tr><td><strong>Rendered mouth patches</strong></td><td>REM Lab, from GNM Head</td><td>78 faces, about 20,000 images</td><td>Train the tongue network</td><td>Own work</td></tr>
    <tr><td><strong>Rendered expression clips</strong></td><td>REM Lab, from GNM Head</td><td>37 clips, about 39,000 frames with known motion</td><td>Train and test mouth corners and cheeks</td><td>Own work</td></tr>
    <tr><td><strong>Multiface photographs and 3D faces</strong></td><td>Meta</td><td>10 of 13 people, 2,756 photographs</td><td>Train and test the 22 readings, cheeks, pressed lips, tongue</td><td>CC BY-NC 4.0</td></tr>
    <tr class="sep"><td><strong>MediaPipe Face Landmarker</strong></td><td>Google</td><td>Phone photographs, scanned heads</td><td>478 points, 52 readings, every frame</td><td>Apache-2.0</td></tr>
    <tr><td><strong>GLR-Small</strong></td><td>Google</td><td>Trained with Google’s 3D head</td><td>269 points in the close look, 29 of them on the tongue</td><td>Apache-2.0</td></tr>
    <tr><td><strong>EmotiEffLib, EfficientNet-B0</strong></td><td>Savchenko et al.</td><td>VGGFace2, AffectNet</td><td>Eight emotions, 1,280 features</td><td>Apache-2.0, AffectNet for research only</td></tr>
    <tr><td><strong>GNM Head v4</strong></td><td>Google</td><td>High-resolution 3D head scans</td><td>3D head, 43 actions defined by us</td><td>Apache-2.0</td></tr>
    <tr><td><strong>Our own weights</strong></td><td>REM Lab</td><td>The first three rows</td><td>22 readings, tongue, puffed cheeks, pressed lips</td><td>Noncommercial</td></tr></tbody></table></div>
   <p class="wf-cap"><b>Table 7.</b>Everything the face algorithm was trained on or calls at run time. GMR and GLR-Large appear only in the comparison of Table 5. The photographs were used on one computer only. They are neither shown here nor included in the repository. <a href="{REPO}/tree/main/09_Face" target="_blank" rel="noopener">Source code and tests ↗</a></p></div>""", "", "wf-results")


SCRIPT = (
    (0.0, "Opening", (("emotion", "smile 0.7"), ("line", "No one has to stand in front of the camera. Give me a script and I will act it out."), ("emotion", "smirk 0.8"))),
    (4.25, "Not interested", (("emotion", "cold 1"), ("gaze", "up left 15°"), ("line", "A gift? Not interested."))),
    (6.45, "A sideways look", (("gaze", "down right 25°"), ("action", "raise right brow 1.1"), ("gaze", "up left 15°, blink"))),
    (8.25, "Delight", (("emotion", "delight 1"), ("head", "turn 8°, pitch −2°, roll 5°"), ("line", "For me?"))),
    (10.05, "Reading the name", (("emotion", "frozen 0.7, eyes and brows only"), ("line", "For… Columbina."), ("emotion", "let down 1.1, mouth last"))),
    (12.15, "Holding it in", (("emotion", "hurt 1, eyes and brows only"), ("emotion", "forced smile 0.9, mouth only"), ("line", "I, I did not want it anyway!"), ("symbol", "tears 0.4"))),
    (14.75, "Writing on the back", (("gaze", "down right 24°, blink twice"), ("line", "Eh?"))),
    (16.35, "Shy", (("emotion", "shy 1.1"), ("gaze", "down left 32°"), ("line", "…Hmph."))),
    (18.05, "Smug", (("emotion", "smug 1"), ("head", "turn 4°, pitch 11°, roll −6°"), ("line", "You do have good taste."))),
)

LINES = ((0.35, 4.2, "No one has to stand in front of the camera. Give me a script and I will act it out."),
         (4.6, 6.6, "A gift? Not interested."), (8.9, 10.0, "For me?"), (10.45, 12.15, "For… Columbina."),
         (12.7, 14.7, "I, I did not want it anyway!"), (15.7, 16.3, "Eh?"), (16.95, 18.0, "…Hmph."),
         (18.5, 20.7, "You do have good taste."))


def script(asset, section):
    beats = "".join(
        f'<li data-at="{at}"><button type="button"><time>{at:05.2f}</time><b>{name}</b></button><dl>'
        + "".join(f"<dt>{k}</dt><dd>{escape(v)}</dd>" for k, v in lines) + "</dl></li>"
        for at, name, lines in SCRIPT)
    return section("13", "Acting from a script", "NO CAMERA · TIMED BEATS", ["Python", "GNM Head"], "flow", f"""
  <div class="wf-act" id="wf-act" data-take="{asset('story', 'mp4')}">
   <ol class="wf-beats" tabindex="0" aria-label="Script, translated from the Chinese source">{beats}</ol>
   <figure class="wf-fig"><div class="stage wf-frame"><img data-src="{asset('story-0')}" width="1100" height="550" alt="The 3D head and Sandrone acting the same moment of the script"><video width="1100" height="550" muted playsinline loop preload="none" aria-label="The scripted scene, 3D head on the left and Sandrone on the right"></video><p data-lines='{escape(json.dumps(LINES), quote=False).replace("'", "&#39;")}'></p></div>
    <div class="wf-hand-controls"><button type="button" class="wf-btn play" aria-pressed="false">Play</button><input type="range" min="0" max="20.7" step="0.01" value="0" aria-label="Scene time"><output>0.0 s</output></div>
    <figcaption class="wf-cap"><b>Figure 25.</b>A 21-second scene written as text. Each line sets an emotion, a gaze, a head angle or a spoken sentence. The compiler turns it into motion on the 3D head, and the mapping of Section 11 draws Sandrone. The script never sets a parameter of the character. Mouth shapes are timed to the voice track.</figcaption></figure>
   <div>
    <table class="wf-table wf-roomy"><thead><tr><th>Written control</th><th class="r">Asked</th><th class="r">Measured</th></tr></thead><tbody>
     <tr><td>Mouth later than the brows</td><td class="r">0.30 s</td><td class="r">0.30 s</td></tr>
     <tr><td>Mouth earlier than the brows</td><td class="r">0.30 s</td><td class="r">0.29 s</td></tr></tbody></table>
    <table class="wf-table wf-roomy wf-gap"><thead><tr><th>Largest error in strength</th><th class="r">Written directly</th><th class="r">Calibrated</th></tr></thead><tbody>
     <tr><td>Puffed cheeks</td><td class="r">65%</td><td class="r"><b>4%</b></td></tr>
     <tr><td>Tongue out</td><td class="r">51%</td><td class="r"><b>1%</b></td></tr>
     <tr><td>Eyes closed</td><td class="r">30%</td><td class="r"><b>8%</b></td></tr></tbody></table>
    <p class="wf-cap"><b>Table 8.</b>Control measured on the drawing. Some actions behave like switches, so a written 50% did not look like half. A lookup table corrects this. It was checked at five strengths that were not used to build it.</p></div>
  </div>""", "", "wf-script")


def characters(asset, section):
    return section("14", "Two characters, one control panel", "SANDRONE · COLUMBINA", ["WebGL 2"], "cos", f"""
  <div class="wf-hgrid">
   <figure class="wf-fig">{image(asset, 'panel-sandrone', 1400, 875, 'Live page of Sandrone showing a V sign with both hands beside the control panel')}</figure>
   <figure class="wf-fig">{image(asset, 'panel-columbina', 1400, 875, 'Live page of Columbina in the same pose with the same control panel')}</figure>
  </div>
  <p class="wf-cap"><b>Figure 26.</b>The two public pages with the same button pressed. Camera card, sliders, hand controls and status text sit in the same places.</p>
  <div class="wf-scroll wf-gap"><table class="wf-table wf-roomy"><thead><tr><th></th><th>Shared by both</th><th>Sandrone</th><th>Columbina</th></tr></thead><tbody>
   <tr><td><strong>Hands and arms</strong></td><td>21 joints per hand, two-segment arm solver, 6 arm poses, 8 hand shapes, control of each finger</td><td>White gloves, wide cuffs</td><td>Bare hands, wrist ribbons, removable sleeves</td></tr>
   <tr><td><strong>Head and face</strong></td><td>9 directions, dragging, automatic blinking, 8 expression buttons</td><td>Adaptive face algorithm as a trial option</td><td>Feathered wings on the head that beat when she nods</td></tr>
   <tr><td><strong>Camera</strong></td><td>Face, body and hands, live readings, sliders that add to the camera</td><td>Three voice lines</td><td>Skeleton view, scripted demonstration</td></tr></tbody></table></div>
  <p class="wf-cap"><b>Table 9.</b>What the characters share and where they differ.</p>""", "", "wf-two")


def desktop(asset, section):
    return section("15", "REM Lab Studio on the desktop", "MAC 0.3.1 · WINDOWS IN TESTING", ["Electron", "WebGL 2"], "cos", f"""
  <figure class="wf-fig wf-desk"><div>{image(asset, 'desk-panel', 1400, 677, 'Sandrone standing on a macOS desktop beside the toolbar and the character list')}
    {image(asset, 'desk-columbina', 1000, 654, 'Columbina on the desktop while the camera calibrates')}
    {image(asset, 'desk-corner', 1200, 675, 'Sandrone waving in the corner of an empty desktop')}</div>
   <figcaption class="wf-cap"><b>Figure 27.</b>The macOS app. The large picture shows the character list opened from the toolbar. The small ones show Columbina while the camera calibrates and Sandrone resting in a corner of the screen.</figcaption></figure>
  <div class="wf-row wf-c3 wf-gap wf-facts">
   <div><h4>On the desktop</h4><p>The window is transparent. Clicks beside the character reach the program underneath. Drag her by the head or the body, and hover to open the toolbar. The camera follows the face, body and hands with the player’s own code.</p></div>
   <div><h4>macOS</h4><p>Version 0.3.1 is released for Apple silicon and macOS 12 or later. It has no Apple developer signature, so the first launch has to be approved in System Settings. <a href="{REPO}/releases" target="_blank" rel="noopener">Releases ↗</a></p></div>
   <div><h4>Windows</h4><p>Windows 10 and 11 builds come from the same source. A hosted Windows machine tests installation, transparency, click-through, dragging and menus with real mouse input at 100, 125 and 150% scaling. Camera and frame rate still need a physical PC, so there is no public release yet.</p></div>
  </div>""", "wf-s8", "wf-desktop")


def batch(asset, section):
    return section("16", "Batch workshop", "NEXT DRAWING", ["Python", "WebGL 2"], "cos", f"""
  <p class="wf-p">A local workshop takes a new front-facing drawing and returns a PSD and a web page with head turns, blinking, wind and draggable head. One drawing alone gives a preview. Flow layers and repairs give a finer model.</p>
  <figure class="wf-fig">{image(asset, 'batch-sheet', 1008, 756, 'Check sheet of an automatic job: nine head poses of an early Sandrone drawing')}
   <figcaption class="wf-cap"><b>Figure 28.</b>Check sheet of an automatic job, from up left to down right. An early drawing became 33 layers in 35 seconds. The turn is smaller than in the finished model.</figcaption></figure>
  <table class="wf-table wf-gap"><thead><tr><th>Reproduction 01</th><th class="r">Layers</th></tr></thead><tbody>
   <tr><td>First extraction, then seven cuts</td><td class="r">5 → 12</td></tr><tr><td>Head separated again</td><td class="r">18</td></tr>
   <tr><td>Hair, neck, eyes and mouth painted in, parts refined</td><td class="r"><b>109</b></td></tr></tbody></table>
  <p class="wf-cap"><b>Table 10.</b>The full route repeated on a new drawing. Three rebuilds gave the same 118 files.</p>""", "wf-s4", "wf-batch")


def findings(heading):
    return f"""<footer class="wf-sec wf-foot wf-rise" id="wf-findings" style="--tone:var(--t-red)" aria-labelledby="wf-h17">
  {heading("17", "Findings and limitations", "CONCLUSION")}
  <div class="wf-foot-cols">
   <div><h4>FINDINGS</h4><ol>
    <li>Part quality decides whether a character can move. The headdress, bangs and side hair each keep a hidden underlayer, so lifting one part never exposes a hole.</li>
    <li>Generated pixels belong inside the gap and nowhere else. The layer that owns a line has to be checked together with its neighbours.</li>
    <li>Corner poses have to be sampled. Horizontal and vertical offsets do not add up to a diagonal view.</li>
    <li>A face reader has to be calibrated on real faces with known geometry. Photographs paired with reconstructed 3D faces lowered the mean error of the motion sent to Sandrone from 2.14 to 1.21 mm.</li></ol></div>
   <div><h4>LIMITATIONS</h4><ul>
    <li>The face algorithm has run on one character. It has not been tested with live volunteers, and sadness can still be read as anger, or fear as surprise.</li>
    <li>A mouth pulled to one side is drawn on that side in 56% of the photographs. The jaw and the cheeks are weak as well, and GLR-Large still reads single photographs more accurately.</li>
    <li>The evaluation covers ten people in studio light and is not a public benchmark. Strong side views, dim light and hair over the brows lower the quality.</li>
    <li>A single camera only estimates depth, so a hand in front of the face may count as touching it.</li>
    <li>The first version kept no reproducible prompt or random seed for the illustration.</li>
    <li>The characters run in our own WebGL 2 player. No Cubism file is exported.</li></ul></div>
   <div><h4>IN PROGRESS</h4><p>Nine views derived from a single face without manual measurement, a public player with the adaptive face algorithm, a Windows release, and the same algorithm on Columbina.</p>
    <h4 class="wf-gap">USE</h4><p>Code, artwork and weights are for noncommercial use. The weights trained on Multiface follow CC BY-NC 4.0, and the emotion network was trained on AffectNet, which allows research only.</p></div>
  </div>
  <nav aria-label="Continue"><a class="wf-cta" href="#">Back to the control panel ↑</a><a id="wf-browse" class="wf-cta" href="./layers/" target="_blank" rel="noopener">Browse all 103 + 1 layers ↗</a>
   <a href="{REPO}/blob/main/00_Start/Writeup.en.md" target="_blank" rel="noopener">Full write-up on GitHub ↗</a><a href="{REPO}/blob/main/LICENSE.md" target="_blank" rel="noopener">Noncommercial use only ↗</a></nav>
 </footer>"""


def readings_asset(write):
    """Address of the recorded values, or the values when `write` embeds media."""
    text = (DATA / "readings.json").read_text(encoding="utf-8").strip()
    json.loads(text)
    probe = write("sys-readings", text.encode("utf-8"), "json") if not getattr(write, "embeds", False) else ""
    return {"url": probe, "text": "" if probe else text}
