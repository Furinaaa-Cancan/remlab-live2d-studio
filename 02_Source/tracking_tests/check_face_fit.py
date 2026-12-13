"""Exercise the packed pages. Only file-backed devices and stored landmarks."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

from face_browser import PLAYER, launch, ready

HERE = Path(__file__).resolve().parent
PROFILE = "live-face-calibration-v1"


def open_model(browser, name, errors):
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.on("pageerror", lambda err: errors.append(str(err)[:160]))
    page.on(
        "request",
        lambda req: errors.append(req.url[:100])
        if req.url.startswith("http")
        else None,
    )
    page.goto((PLAYER / name).as_uri())
    ready(page, "Facecap")
    page.click("#fit-open")
    return page


def panel(page):
    for w, h in [(1440, 900), (390, 844), (320, 580), (900, 540), (1440, 900)]:
        page.set_viewport_size({"width": w, "height": h})
        page.wait_for_timeout(80)
        page.evaluate("""()=>{
          const el=q=>document.querySelector(q);
          const bounds=q=>el(q).getBoundingClientRect();
          const a=bounds('aside'),b=bounds('#fit-panel');
          if(['x','y','width','height'].some(k=>Math.abs(a[k]-b[k])>1))
            throw Error(JSON.stringify({w:innerWidth,a,b}));
          if(el('.fit-body').scrollWidth>el('.fit-body').clientWidth+1||
             document.documentElement.scrollWidth>innerWidth+1)
            throw Error('overflow at '+innerWidth);
          if(bounds('#fit-open').left<bounds('.identity').right)
            throw Error('tools overlap at '+innerWidth);
        }""")


def markers(page):
    page.click("#b-zoom")
    page.click("#fit-points")
    page.evaluate("""()=>{
      Sand.track({yaw:22,pitch:9,roll:-9,gazeX:-40,gazeY:4,face:{blinkLeft:1,blinkRight:0}});
      Sand.close(true);
      const p=Sand.faceSurface();
      if(Object.keys(p).length!==70)throw Error('missing markers');
      const eye=(a,b)=>Math.hypot(p[a][0]-p[b][0],p[a][1]-p[b][1]);
      if(eye(386,374)>.1||eye(159,145)<20)throw Error('left blink not mirrored');
    }""")
    for zone in ["eyes", "nose", "lips", "face", "all"]:
        page.click(f'[data-zone="{zone}"]')
        assert page.evaluate("""()=>{
          const overlay=document.querySelector('#fit-dots');
          const gl=document.querySelector('#stage canvas').getContext('webgl2');
          return !overlay.hidden && gl.getError()===0 &&
            overlay.getContext('2d').getImageData(0,0,overlay.width,overlay.height).data.some(v=>v);
        }""")
    page.keyboard.press("Escape")
    assert page.evaluate("""()=>document.getElementById('fit-panel').hidden &&
      getComputedStyle(document.getElementById('fit-dots')).display==='none'""")
    page.evaluate("Sand.track(null)")
    page.click("#fit-open")


def gaze(page):
    page.click("#fit-gaze")
    page.wait_for_selector("#gaze-stage[open]")
    page.keyboard.press("Escape")
    page.wait_for_selector("#gaze-stage[open]", state="hidden")
    assert page.is_visible("#fit-panel")
    # Test the real gaze recorder and indicator with known gaze excursions.
    # No need to infer what the recorded performer was looking at.
    page.evaluate("""()=>{
      const capture=FaceProfile.sight;
      FaceProfile.sight=()=>{
        const session=capture(),update=session.update;
        let frame=0,i=0;
        session.update=()=>{
          const [x,y]=[[1,2],[-32,0],[35,1],[4,24],[2,-28]][i];
          const pose={yaw:0,pitch:0,roll:0};
          const result=update({raw:{...pose,gazeX:x,gazeY:y,earL:.3,earR:.31},
            off:{...pose,gazeX:0,gazeY:0},bs:{eyeBlinkLeft:0,eyeBlinkRight:0},
            geo:{iris:true,ear:true}},true,++frame*33);
          i=result.index;
          return result;
        };
        return session;
      };
    }""")
    page.click("#fit-gaze")
    page.wait_for_function(
        "document.getElementById('fit-message').textContent.includes('五点视线校准完成')",
        timeout=15500,
    )
    assert page.evaluate(
        "()=>!document.getElementById('gaze-stage').open && Object.keys(Facecap.parameters()).length===12"
    )


def calibrate(page, target):
    # The recordings did not include sustained poses. Hold five measured
    # expressions for the requested time while the normal fake camera runs.
    data = json.loads((HERE / "raw2.json").read_text())
    frames = [data["frames"][i] for i in (196, 198, 19, 402, 299)]
    page.evaluate(
        """frames=>{
      const create=FaceCalibration.create;
      const poses=frames.map(f=>({
        faceLandmarks:[Array.from({length:f.lm.length/3},(_,j)=>({
          x:f.lm[3*j],y:f.lm[3*j+1],z:f.lm[3*j+2]}))],
        faceBlendshapes:[{categories:f.bs.map(([categoryName,score])=>({categoryName,score}))}],
        facialTransformationMatrixes:[{data:f.m}]
      }));
      FaceCalibration.create=options=>{
        const s=create({...options,aspect:4/3}),sample=s.update;
        let i=0;
        s.update=()=>sample(poses[Math.min(4,Math.floor(i/40))],33*++i);
        return s;
      };
    }""",
        frames,
    )
    page.click("#fit-start")
    page.wait_for_function("Facecap.running && Facecap.last()?.present")
    page.click("#fit-start")
    page.wait_for_function(
        "document.querySelector('#fit-scale').hidden===false", timeout=15000
    )
    assert page.evaluate(
        "document.querySelector('#fit-badge').textContent==='五官已校准'"
    )
    gaze(page)
    with page.expect_download() as info:
        page.click("#fit-save")
    info.value.save_as(target)
    profile = json.loads(target.read_text())
    assert set(profile) == {
        "version",
        "neutral",
        "closed",
        "open",
        "base",
        "brow",
        "smile",
        "gaze",
    }
    assert page.evaluate("p=>!!FaceProfile.clean(p)", profile)
    page.click("#fit-start")
    page.click("#fit-close")
    assert page.evaluate("k=>JSON.parse(localStorage.getItem(k))", PROFILE) == profile
    page.click("#cam-toggle")
    assert page.evaluate(
        "!Facecap.running && !document.querySelector('#cam-video').srcObject"
    )
    return profile


def transfer(page, target, profile):
    file = page.locator("#fit-file")
    file.set_input_files(str(target))
    page.wait_for_function(
        "document.querySelector('#fit-message').textContent.includes('已导入')"
    )
    file.set_input_files(
        {"name": "bad.json", "mimeType": "application/json", "buffer": b'{"version":1}'}
    )
    page.wait_for_function(
        "document.querySelector('#fit-message').textContent.includes('无效')"
    )
    assert page.evaluate("k=>JSON.parse(localStorage.getItem(k))", PROFILE) == profile
    page.click("#fit-start")
    page.wait_for_function(
        "Facecap.running && Facecap.last()?.present && Facecap.stats.frames>65"
    )
    assert page.evaluate("Facecap.debug().off.earL") == profile["neutral"]["earL"]
    page.click("#fit-clear")
    assert page.evaluate("k=>!localStorage.getItem(k)", PROFILE)
    page.click("#cam-toggle")
    assert page.evaluate("!Facecap.running")


def main():
    errors = []
    with sync_playwright() as pw, launch(pw) as browser, TemporaryDirectory() as temp:
        target = Path(temp) / "fit.json"
        page = open_model(browser, "Handcap.html", errors)
        panel(page)
        markers(page)
        print("Panel sizes, independent blink, regional overlays and closing passed.")
        profile = calibrate(page, target)
        page.close()
        print("Five measured poses, five gaze targets, export and cancellation passed.")
        page = open_model(browser, "Facecap.html", errors)
        transfer(page, target, profile)
        page.close()
    assert not errors, errors
    print("Cross-player import, corrupt profile rejection and release passed.")


if __name__ == "__main__":
    main()
