"""Exercise the actual player's pointer handlers on a fixed clock and record the canvas."""

import base64
import math
import subprocess

from playwright.sync_api import sync_playwright
from dance import TARGET, MEDIA

INIT = """
() => {
 const raf=window.requestAnimationFrame;
 window.requestAnimationFrame=f=>f===tick?0:raf(f);
 window.millis=100;
 performance.now=()=>millis;
 jump(132);
 document.querySelector('#cue').hidden=true;
 canvas.width=1350;canvas.height=1080;
 const r=canvas.getBoundingClientRect();
 window.view=r;
 window.screenAt=(x,y)=>{
   const m=model.root[index];
   return [r.left+(m[0]*x+m[3]*y+m[6]-crop[0])*r.width/crop[2],
           r.top+(m[1]*x+m[4]*y+m[7]-crop[1])*r.height/crop[3]];
 };
 window.handAt=s=>{
   const [,,x,y,k]=model.arms[index][s];let u=0,v=0,j=0;
   for(let a=-130;a<=130;a+=5)for(let b=-130;b<=130;b+=5)
     if(hands.hit(s,index,a,b)){u+=a;v+=b;j++}
   return screenAt(x+k*u/j,y+k*v/j);
 };
 window.output=document.createElement('canvas');output.width=canvas.width;output.height=canvas.height;
}
"""
FRAME = """
([num,cursor,label])=>{
 const start=100+1000*num/30;
 millis=start;
 tick(start);
 if(gl.getError())throw Error('render error at '+num);
 const ctx=output.getContext('2d');
 ctx.drawImage(canvas,0,0);
 ctx.fillStyle='#98514c';ctx.font='500 24px "PingFang SC",sans-serif';
 ctx.fillText(label,54,73);
 if(cursor){
   const [x,y]=cursor;
   const u=(x-view.left)*canvas.width/view.width,v=(y-view.top)*canvas.height/view.height;
   ctx.fillStyle='#a83c42';ctx.strokeStyle='#fffbf0';ctx.lineWidth=3;
   ctx.beginPath();ctx.arc(u,v,9,0,2*Math.PI);ctx.fill();ctx.stroke();
   ctx.strokeStyle='#b34047';ctx.lineWidth=2.3;
   ctx.beginPath();ctx.arc(u,v,22,0,2*Math.PI);ctx.stroke();
 }
 return output.toDataURL('image/jpeg',.98).split(',')[1];
}
"""


def capture(browser):
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(TARGET.as_uri())
    page.wait_for_function("ready")
    page.evaluate(INIT)
    page.check("#pin")
    path = MEDIA / "Drag.mp4"
    cmd = [
        "ffmpeg",
        "-loglevel",
        "error",
        "-y",
        "-nostdin",
        "-f",
        "image2pipe",
        "-framerate",
        "30",
        "-vcodec",
        "mjpeg",
        "-i",
        "pipe:0",
        "-an",
        "-vf",
        "scale=in_range=pc:out_range=tv:in_color_matrix=bt601:out_color_matrix=bt709,format=yuv420p",
        "-colorspace",
        "bt709",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        "-c:v",
        "libx264",
        "-crf",
        "15",
        "-preset",
        "veryfast",
        "-movflags",
        "+faststart",
        str(path),
    ]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as ff:
        for n in range(264):
            cursor = None
            label = (
                "拖动手套"
                if n < 64
                else "松手保留位置"
                if n < 126
                else "拖动转头"
                if n < 176
                else "双手复位"
                if n < 203
                else "继续播放"
            )
            for start, end, side, goal in [
                (12, 53, 0, (787, 389)),
                (66, 107, 1, (173, 392)),
                (128, 161, -1, (717, 376)),
            ]:
                if n == start:
                    origin = page.evaluate(
                        f"handAt({side})"
                        if side != -1
                        else "[view.left+view.width/2,view.top+view.height/2]"
                    )
                    dest = page.evaluate("v=>screenAt(...v)", goal)
                    page.mouse.move(*origin)
                    page.mouse.down()
                    assert page.evaluate("armDrag.front") == side or side < 0
                if start <= n <= end:
                    f = (n - start) / (end - start)
                    u = f * f * (3 - 2 * f)
                    bump = math.sin(math.pi * u)
                    cursor = [a + (b - a) * u for a, b in zip(origin, dest)]
                    cursor[0] += (85 if side == 0 else -60 if side == 1 else 0) * bump
                    page.mouse.move(*cursor)
                    if n == end:
                        page.mouse.up()
            if n == 118:
                assert page.evaluate("!armDrag.held&&armDrag.active&&!playing")
            if n == 180:
                page.click("#reset")
            if n == 203:
                assert page.evaluate("!armDrag.active")
                page.click("#play")
            image = page.evaluate(FRAME, [n, cursor, label])
            ff.stdin.write(base64.b64decode(image))
        ff.stdin.close()
        assert ff.wait() == 0 and not errors, errors
        assert page.evaluate("index>235&&playing")
    print(path.name, path.stat().st_size)


if __name__ == "__main__":
    MEDIA.mkdir(exist_ok=True)
    with (
        sync_playwright() as pw,
        pw.chromium.launch(args=["--enable-unsafe-swiftshader"]) as browser,
    ):
        capture(browser)
