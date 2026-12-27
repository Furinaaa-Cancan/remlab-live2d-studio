"""Exercise a Pages build locally, including delayed, shared and retried assets."""

import argparse
from collections import Counter
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Event, Thread

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError, sync_playwright
from face_browser import launch


def check_poster_links(page, url):
    current = "columbina" if page.url == url + "columbina/" else "sandrone"
    layer_paths = {"sandrone": "layers/", "columbina": "layers/Columbina.html"}
    assert page.locator(".live-links a[href*='layers/']").evaluate("a => a.href") == url + layer_paths[current]
    assert page.locator("aside .panel-head h2").inner_text() == "模型参数"
    assert page.locator("aside .scroll > details > summary").all_text_contents() == [
        "风动与衣料", "头部姿态", "面部细节", "表情", "手部与动作"
    ]
    assert page.locator("aside .scroll > details").evaluate_all("els=>els.map(el=>el.open)") == [
        True, True, False, True, True
    ]
    page.locator("#workflow").scroll_into_view_if_needed()
    poster = page.locator("#workflow")
    assert poster.get_attribute("data-character") == current
    for name in ("columbina" if current == "sandrone" else "sandrone", current):
        selector = "#wf-split-tree" if name == current else ".wf-banner"
        page.locator(f"{selector} button[data-character='{name}']").click()
        page.wait_for_selector(f"#workflow[data-character='{name}'] #wf-hero:not([aria-busy])")
        assert name in page.locator("#wf-hero-name").inner_text().lower()
        assert page.locator("#wf-browse").evaluate("a => a.href") == url + layer_paths[name]
        assert page.locator("#wf-ptable .wf-tile").count() == 103
        assert page.locator("#wf-tree .card.leaf").count() == 12
        assert page.locator("#wf-tree .cut").count() == (8 if name == "columbina" else 7)
        assert page.locator("#wf-tree .card[data-key='3FFBFFFF']").count() == int(name == "columbina")
        page.locator("#wf-tree .cut").last.click()
        assert page.locator("#wf-flow-n").inner_text() == "12"
        assert page.locator("#wf-tree .cut.hot").text_content() == ("8" if name == "columbina" else "7")
        assert page.locator("#wf-hero-scrub button").count() == (9 if name == "columbina" else 8)
        assert page.locator("#wf-chips button").count() == (22 if name == "columbina" else 28)
    assert page.locator(".live-links a[href='#wf-hands']").count() == 1
    study = page.locator("#wf-hands")
    assert study.locator(".wf-cast").evaluate_all("es => es.map(a => a.href)") == [
        url, url + "columbina/"
    ]
    assert study.locator("#wf-hand-svg circle").count() == 42
    study.locator("button[data-frame='441']").click()
    assert study.locator("#wf-hand-frame").input_value() == "441"
    assert study.locator(".wf-cast img[alt$='441']:visible").count() == 2


# Everything that waits for the camera, the 3D head and 新表情 included.
CAMERA = ("bundle", "loader", "wasm", "face", "hand", "pose", "expression", "head3d")

# Both characters: the same camera card, hand bar and 手部与动作 rows, in
# the same order. Only the 哥伦比娅专属 block and a few expressions differ.
PANEL = """()=>{
  const text=sel=>[...document.querySelectorAll(sel)].map(e=>e.textContent.trim());
  const ids=sel=>[...document.querySelectorAll(sel)].map(e=>e.id||e.className);
  return {
    card:text('.cam-tag, .cam-chips button, #cam > .row button, .cam-line label, #cam-tune > summary'),
    bar:ids('.preview #hand-bar > *'),
    utility:text('.utility #fit-open, .utility #b-zoom b'),
    rows:ids('#b-pose-group .inside > *').filter(id=>id!=='own-block'),
    head:text('#b-poses button'),presets:text('#arm-select button'),
    gestures:text('#hand-options button'),fingers:text('#finger-side button, #finger-rows label'),
    readouts:[...document.querySelectorAll('.cap-grid > div')].map(e=>e.firstChild.textContent.trim()),
    arms:text('#arm-select [aria-pressed=true]'),
    faces:text('#b-faces button').filter(f=>!['嘟嘴','果冻眼','闭眼','说话'].includes(f)),
    defaultFace:text('#b-faces [aria-pressed=true]'),
    hidden:[...document.querySelectorAll('#cap-launch, .preview .player')].every(e=>!e.getClientRects().length)};
}"""


def check_panel(page, seen):
    panel = page.evaluate(PANEL)
    assert panel["hidden"], "Columbina's own launcher or demo bar is visible"
    assert panel["rows"] == ["hand-opt", "head-block", "arm-demo", "cap-motion", "gesture-block", "hint"], panel["rows"]
    assert len(panel["readouts"]) == 10, panel["readouts"]
    assert panel["arms"] == ["垂手"], panel["arms"]
    assert panel["defaultFace"] == ["自动"], panel["defaultFace"]
    if seen:
        assert panel == seen[0], (panel, seen[0])
    seen.append(panel)


def wait_for_frames(page, condition):
    # The tracking worker alone has a 45 s startup budget. Software WebGL
    # and the first video inferences also share CPU time on hosted runners.
    try:
        page.wait_for_function(condition, timeout=90_000, polling=250)
    except PlaywrightTimeoutError as exc:
        state = page.evaluate("""() => {
          const c = window.Columbina?.capture();
          return {status: document.querySelector('#cam-status')?.textContent,
                  visible: LiveAssets.stageVisible, draws: window.draws,
                  trial: window.FaceTrial?.state, note: document.querySelector('#trial-note')?.textContent,
                  face: c?.faceFrames ?? window.Facecap?.stats.frames,
                  pose: c?.poseFrames ?? window.Facecap?.bodyStats.frames};
        }""")
        raise AssertionError(f"Capture timed out waiting for {condition}: {state}") from exc


def check_scroll_pause(page, camera):
    # Camera and canvas resume in place. Do not infer stage visibility
    # from the document's visibility alone when reading the poster.
    read = ("Columbina.capture().faceFrames" if camera == "columbina"
            else "Facecap.stats.frames")
    page.evaluate("document.querySelector('#wf-hero').scrollIntoView({block:'center',behavior:'instant'})")
    page.wait_for_function("!LiveAssets.stageVisible")
    page.wait_for_function("document.querySelector('#wf-hero .wf-gl')?.width>1")
    page.wait_for_timeout(450)  # Let one already submitted frame finish.
    before = page.evaluate("[window.draws, " + read + "]")
    page.wait_for_timeout(350)
    assert page.evaluate("[window.draws, " + read + "]") == before
    page.evaluate("scrollTo({top:0,behavior:'instant'})")
    page.wait_for_function("LiveAssets.stageVisible && [...document.querySelectorAll('#workflow .wf-gl')].every(c=>c.width===1 && c.height===1)")
    page.wait_for_function("a=>window.draws>a[0]&&" + read + ">a[1]", arg=before)


def check_head(page):
    """The 3D head in the card: drawn, or given up on a machine too slow for it."""
    page.wait_for_function(
        "document.querySelector('#cam-screen').classList.contains('live') || !FaceTrial.head", timeout=90_000, polling=250)
    if not page.evaluate("FaceTrial.head"):
        assert page.evaluate("FaceTrial.trouble").startswith("这台设备跑不动"), page.evaluate("FaceTrial.trouble")


def check_face_trial(page, camera, synthetic):
    """新表情 and 三维脸 on either page: on, off, and the camera unaffected."""
    running, frames = (("Columbina.capture().running", "Columbina.capture().faceFrames")
                       if camera == "columbina" else ("Facecap.running", "Facecap.stats.frames"))
    # 新表情 is off until asked for: the capture above must not have worn it.
    assert page.get_attribute("#trial-toggle", "aria-pressed") == "false"
    assert not page.evaluate("FaceTrial.on") and page.evaluate("document.querySelector('#face-marks')===null")
    page.click("#trial-toggle")
    page.click("#cam-toggle")
    # The test pattern has no face to learn, so it stops at the resting face.
    wait_for_frames(page, "['learning','on','failed'].includes(FaceTrial.state)")
    if not synthetic:
        page.wait_for_function("FaceTrial.state==='on'", timeout=30_000)
        page.wait_for_function("FaceTrial.kit.view")
    assert page.evaluate("FaceTrial.state") != "failed", page.inner_text("#trial-note")
    check_head(page)
    if page.evaluate("FaceTrial.head"):
        # The head goes away on its own switch and leaves 新表情 as it was.
        page.click("#head-toggle")
        assert page.evaluate("[FaceTrial.view.running, FaceTrial.on]") == [False, True]
        assert page.is_hidden("#cam-head") and page.is_hidden("#cam-still")
        page.click("#head-toggle")
    page.click("#trial-toggle")
    assert page.evaluate("[FaceTrial.state, document.querySelector('#face-marks').hidden]") == ["off", True]
    before = page.evaluate(frames)
    page.wait_for_function("n=>" + frames + ">n+2", arg=before, timeout=30_000)
    assert page.evaluate("document.querySelector('#stage canvas').getContext('webgl2').getError()") == 0
    page.click("#cam-toggle")
    page.wait_for_function("!" + running)
    assert not page.evaluate("FaceTrial.view.running")


def check(dist, *, synthetic=False):
    requests, parts = Counter(), Counter()
    panels = []
    # Fail one middle block after its neighbours have started downloading.
    broken = sorted(dist.glob("wasm-*.bin"))[1].name
    expected = {f.name: 2 if f.name == broken or f.name.startswith("face-") else 1
                for f in dist.glob("*.bin") if not f.name.startswith("columbina-")}
    portrait, face, hand, body = Event(), Event(), Event(), Event()

    class Handler(SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            # Only count model and runtime binaries, never the player URL or poster figures.
            if not self.path.endswith(".bin"):
                return super().do_GET()
            filename = Path(self.path).name
            parts[filename] += 1
            key = filename.split("-", 1)[0]
            if filename == broken and parts[filename] == 1:
                self.send_error(503)
                return
            requests[key] += 1
            # The assertions below release these requests, even on failure.
            if key == "scene":
                portrait.wait()
            if key == "pose":
                body.wait()
            if key == "hand":
                hand.set()
            if key == "face":
                if requests[key] == 1:
                    self.send_error(503)
                    return
                face.wait()
            super().do_GET()

    with ThreadingHTTPServer(
        ("127.0.0.1", 0), partial(Handler, directory=str(dist))
    ) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}/"
        try:
            with sync_playwright() as pw, launch(pw, synthetic=synthetic) as browser:
                page = browser.new_page(viewport={"width": 1440, "height": 930})
                page.add_init_script("""window.draws=0;
                    const p=WebGL2RenderingContext.prototype,draw=p.drawElements;
                    p.drawElements=function(...args){
                      if (this.canvas.closest('#stage')) window.draws++;
                      return draw.apply(this,args)
                    }""")
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.on(
                    "request",
                    lambda r: errors.append(r.url[:64])
                    if r.url.startswith("http") and not r.url.startswith(url)
                    else None,
                )
                page.goto(url, wait_until="domcontentloaded")
                page.wait_for_function(
                    "document.querySelector('#live-poster')?.naturalWidth>0"
                )
                assert not page.evaluate("!!window.Sand")
                assert "秒" in page.inner_text("#live-meter")
                assert not any(requests[key] for key in CAMERA)
                assert not page.evaluate(r"""performance.getEntriesByType('resource').some(
                    r=>/\/(study-|wf-|nine-|vision-)/.test(r.name))""")
                portrait.set()
                page.wait_for_function(
                    "window.Facecap&&!document.querySelector('#cam-toggle').disabled"
                )
                assert page.evaluate("""()=>{
                  const gl=document.querySelector('#stage canvas').getContext('webgl2');
                  const u=k=>gl.getUniform(gl.getParameter(gl.CURRENT_PROGRAM),
                    gl.getUniformLocation(gl.getParameter(gl.CURRENT_PROGRAM),k));
                  const r=u('root'), h=u('head');
                  return !document.getElementById('live-poster') && Sand.state().face==='auto' &&
                    !Facecap.running && !Facecap.mic.running && !document.querySelector('#cam-video').srcObject &&
                    r[1]===0 && r[3]===0 && h[0]===1 && h[1]===0 && h[2]===0 && h[3]===0 &&
                    u('turn')===0 && u('factor').every(n=>n===0) && gl.getError()===0;
                }""")
                assert not any(requests[key] for key in CAMERA)
                page.click("#cam-toggle")
                # A stalled face retry must not block unused download slots.
                assert hand.wait(15), "Hand download waited for the face response"
                face.set()
                # The synthetic feed has no person. Both modes must process
                # real frames, but only the local recording can yield a pose.
                wait_for_frames(page, "Facecap.stats.frames>=4")
                if not synthetic:
                    page.wait_for_function("Facecap.last()?.present")
                # Hold every pose chunk until the hand worker has returned a
                # frame. No hands in the test pattern is a valid detection.
                wait_for_frames(page, "Handcap.ready && !!Handcap.last()")
                assert not page.evaluate("!!Facecap.bodyStats.frames")
                body.set()
                wait_for_frames(page, "Handcap.ready && Facecap.bodyStats.frames>5")
                if not synthetic:
                    page.wait_for_function("Sand.bodyPose()?.confidence>.3")
                check_head(page)
                assert not page.evaluate("FaceTrial.on"), "新表情 must stay off until asked for"
                check_scroll_pause(page, "sandrone")
                page.click("#cam-toggle")
                page.wait_for_function(
                    "!Facecap.running&&!Handcap.ready&&!document.querySelector('#cam-video').srcObject"
                )
                assert dict(parts) == expected, parts
                check_face_trial(page, "sandrone", synthetic)
                assert dict(parts) == expected, parts
                assert not errors, errors
                check_poster_links(page, url)
                check_panel(page, panels)
                page.locator("#roster a").click()
                page.wait_for_url(url + "columbina/")
                page.wait_for_function("window.Columbina && document.querySelector('#stage').dataset.ready==='1'")
                assert requests["columbina"] == 1
                # Her canvas fills the stage, as Sandrone's does, at its own
                # ratio, so a hand reaching past the portrait is not cut off.
                assert page.evaluate("""()=>{
                  const c=document.getElementById('character'),a=c.getBoundingClientRect(),
                    b=document.getElementById('stage').getBoundingClientRect();
                  return Math.abs(a.left-b.left)<1&&Math.abs(a.width-b.width)<1&&Math.abs(a.height-b.height)<1&&
                    Math.abs(c.width/c.height-a.width/a.height)<.01&&a.width>a.height*47/62+50
                }""")
                assert not page.evaluate("Columbina.capture().running")
                assert not page.evaluate(r"""performance.getEntriesByType('resource').some(
                    r=>/\/(study-|wf-|nine-|vision-|pose-|wasm-|face-|hand-|bundle-|loader-|expression-|head3d-)/.test(r.name))""")
                page.click("#cam-toggle")
                wait_for_frames(page, "Columbina.capture().faceFrames>=4 && Columbina.capture().poseFrames>5")
                if not synthetic:
                    page.wait_for_function("Columbina.capture().face")
                page.wait_for_function("document.querySelector('#live-meter').hidden")
                check_scroll_pause(page, "columbina")
                page.click("#cam-toggle")
                page.wait_for_function("!Columbina.capture().running&&!document.querySelector('#cap-video').srcObject")
                check_face_trial(page, "columbina", synthetic)
                check_poster_links(page, url)
                check_panel(page, panels)
                page.locator("#roster a").click()
                page.wait_for_url(url)
                page.wait_for_function("!!window.Sand")
                assert not errors, errors
                print("Capture, retry, shared assets, offscreen pause and resume, both players and hand figures passed.")
        finally:
            portrait.set()
            face.set()
            body.set()
            server.shutdown()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dist", type=Path)
    parser.add_argument("--synthetic", action="store_true", help="Use Chromium's test pattern without local recordings")
    args = parser.parse_args()
    check(args.dist.resolve(strict=True), synthetic=args.synthetic)
