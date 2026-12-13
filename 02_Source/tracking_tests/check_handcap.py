"""Run the face controls and a real-pixel, fake-webcam hand test in Handcap."""

import tempfile
from pathlib import Path

import cv2
from playwright.sync_api import sync_playwright

from check_curves import check as check_settings
from check_hands import REFERENCE
from check_head_pose import check as check_head
from face_browser import PLAYER, launch, ready


def open_player(browser, height):
    page = browser.new_page(viewport={"width": 1440, "height": height})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)[:180]))
    page.on(
        "request",
        lambda r: errors.append(r.url[:80]) if r.url.startswith("http") else None,
    )
    page.goto((PLAYER / "Handcap.html").as_uri())
    ready(page, "Facecap")
    assert not page.evaluate("Handcap.ready")
    return page, errors


def test_face(pw):
    with launch(pw) as browser:
        page, errors = open_player(browser, 1550)
        check_head(page, 634, 4.05)
        check_head(page, 132, 2.55)
        check_settings(page, "Facecap")
        assert not errors, errors


def check_wide_shot(page):
    # Deliberately request more reach than either shoulder allows. The wide
    # view must include all fingers without feeding the crop back to IK.
    page.evaluate("""()=>{
        const goals=Sand.handRest().map((rest,i)=>{
          const sign=i?-1:1;
          return {x:483+sign*1050,y:680,direction:i?Math.PI:0,size:90,trackId:1+i,
            joints:rest.map(([x,y,z])=>[-sign*y,sign*x,z])};
        });
        Sand.track({yaw:0,pitch:0,roll:0,gazeX:0,gazeY:0,face:{}});
        window.feedArms=setInterval(()=>Sand.trackHands(goals),25);
    }""")
    try:
        page.wait_for_function("Sand.wrists()[0][0]>1 && Sand.wrists()[1][0]<0")
        page.click("#hand-wide")
        page.wait_for_function("""()=>{
            const [r,l]=Sand.wrists();
            return r[0]>.87 && r[0]<.91 && l[0]>.08 && l[0]<.12;
        }""")
        assert page.evaluate("""()=>{
            const gl=document.querySelector('#stage canvas').getContext('webgl2');
            const program=gl.getParameter(gl.CURRENT_PROGRAM);
            const uniform=name=>gl.getUniform(program,gl.getUniformLocation(program,name));
            const m=uniform('root'),[, ,w,h]=uniform('crop');
            return Sand.wrists().every(([x,y],i)=>Sand.handJoints(i).every(([a,b])=>{
              const u=x+(a*m[0]+b*m[3])/w,v=y+(a*m[1]+b*m[4])/h;
              return u>0&&u<1&&v>0&&v<1;
            }))&&gl.getError()===0;
        }""")
        page.click("#b-zoom")
        assert page.get_attribute("#hand-wide", "aria-pressed") == "false"
        page.click("#hand-wide")
        assert not page.evaluate("Sand.state().close")
        page.click("#hand-wide")
    finally:
        page.evaluate("clearInterval(feedArms); Sand.trackHands(null); Sand.track(null)")
    print("Full extension, all 42 joints in wide view and close-up switching passed")


def test_live(pw):
    with tempfile.TemporaryDirectory() as temp:
        # Repeat an open-palm frame so assertions do not depend on startup time.
        clip = Path(temp) / "open.mjpeg"
        cap = cv2.VideoCapture(str(REFERENCE))
        cap.set(cv2.CAP_PROP_POS_FRAMES, 495)
        ok, image = cap.read()
        cap.release()
        assert ok
        ok, jpg = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 96])
        assert ok
        clip.write_bytes(jpg.tobytes() * 30)
        with pw.chromium.launch(
            args=[
                "--use-angle=metal",
                "--enable-gpu",
                "--use-fake-device-for-media-stream",
                "--use-fake-ui-for-media-stream",
                f"--use-file-for-fake-video-capture={clip}",
            ]
        ) as browser:
            page, errors = open_player(browser, 920)
            page.evaluate("""()=>{window.streams=[];
                const devices=navigator.mediaDevices,get=devices.getUserMedia.bind(devices);
                devices.getUserMedia=async args=>{const s=await get(args);streams.push(s);return s}
            }""")
            page.click("#cam-toggle")
            page.wait_for_function(
                """Facecap.last()?.present && Handcap.ready &&
                Handcap.last()?.goals.every(g=>g?.joints?.length===21) &&
                [0,1].every(s=>Sand.handJoints(s)?.length===21) &&
                Handcap.stats.fps>0 && Facecap.stats.fps>0""",
                timeout=18000,
            )
            page.wait_for_timeout(600)
            snapshot = page.evaluate("""()=>({wrists:Sand.wrists(),targets:Handcap.last().goals,
                joints:[Sand.handJoints(0),Sand.handJoints(1)],
                error:document.querySelector("#stage canvas").getContext("webgl2").getError(),
                face:Facecap.stats.fps,hands:Handcap.stats.fps, streams:streams.length,
                mic:Facecap.mic.running,frame:Sand.state().frame})""")
            right, left = snapshot["wrists"]
            assert (
                snapshot["streams"] == 1
                and not snapshot["mic"]
                and snapshot["frame"] == 634
            )
            assert (
                right[0] > 0.55 and left[0] < 0.45 and max(right[1], left[1]) < 0.95
            ), snapshot
            assert snapshot["error"] == 0
            for goal, points in zip(snapshot["targets"], snapshot["joints"]):
                assert "cel" not in goal and "shape" not in goal
                assert all(
                    len(p) == 3 and all(isinstance(v, (float, int)) for v in p)
                    for p in points
                )
                assert all(
                    abs(q[2] - p[2]) < 1e-4 for q, p in zip(goal["joints"], points)
                )
            page.click("#hand-correct")
            page.click("#assign-left")
            assert "一只手" in page.inner_text("#assign-tip")
            page.click("#hand-correct")
            print(
                "One camera, face and both arms active",
                snapshot["face"],
                snapshot["hands"],
                "fps",
            )
            page.locator("#hand-gain").fill("60")
            page.wait_for_function("Sand.wrists()[0][0]<.69", timeout=5000)
            page.click("#hand-toggle")
            page.wait_for_function("!Handcap.ready && Sand.wrists().every(p=>p[1]>1)")
            assert page.evaluate("Facecap.running && Sand.state().tracking")
            page.click("#hand-toggle")
            page.wait_for_function(
                "Handcap.ready && Handcap.last()?.goals.every(Boolean)"
            )
            page.click("#cam-toggle")
            assert page.evaluate("""streams.length===1 && streams[0].getTracks().every(t=>t.readyState==='ended')
                && !Handcap.ready && !Facecap.running && !Sand.state().tracking""")
            check_wide_shot(page)
            for w, h in [(390, 844), (360, 730), (1030, 730)]:
                page.set_viewport_size({"width": w, "height": h})
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
            assert not errors, errors
            print(
                "Gain, independent disable/re-enable, device release and narrow layouts passed"
            )


if __name__ == "__main__":
    with sync_playwright() as pw:
        test_live(pw)
        test_face(pw)
