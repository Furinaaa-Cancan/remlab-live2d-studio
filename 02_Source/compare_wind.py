"""Same motion and framing on both sides, only the wind changes."""

import base64
import subprocess
from playwright.sync_api import sync_playwright
from dance import TARGET, MEDIA, SOUND

SETUP = """
()=>{
 live=false;setPlaying(false);
 canvas.width=950;canvas.height=760;
 const flows=[0,1.5].map(v=>{breeze=v;return dynamics()});
 const sheet=document.createElement('canvas');
 sheet.width=1900;sheet.height=822;
 const ctx=sheet.getContext('2d');
 ctx.fillStyle='#fbf6ef';ctx.fillRect(0,0,1900,822);
 ctx.font='500 25px "PingFang SC",sans-serif';ctx.textAlign='center';
 ctx.fillStyle='#876e64';ctx.fillText('无风 · 0%',475,52);
 ctx.fillStyle='#972e3a';ctx.fillText('强风 · 150%',1425,52);
 window.sampleWind=n=>{
    for(let i=0;i<2;i++){
      flow=flows[i];
      render(n);
      if(gl.getError())throw Error('WebGL error at '+n);
      ctx.drawImage(canvas,i*950,62);
    }
    ctx.fillStyle='#dfcbbb';ctx.fillRect(949,0,2,822);
    return sheet.toDataURL('image/jpeg',.979).split(',')[1];
 }
}
"""
if __name__ == "__main__":
    MEDIA.mkdir(exist_ok=True)
    result = MEDIA / "Wind.mp4"
    with (
        sync_playwright() as pw,
        pw.chromium.launch(args=["--enable-unsafe-swiftshader"]) as b,
    ):
        page = b.new_page()
        page.goto(TARGET.as_uri())
        page.wait_for_function("ready")
        page.evaluate(SETUP)
        args = [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-y",
            "-f",
            "image2pipe",
            "-framerate",
            "30",
            "-vcodec",
            "mjpeg",
            "-i",
            "pipe:0",
            "-i",
            str(SOUND),
            "-map",
            "0:v",
            "-map",
            "1:a",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-t",
            "10.58",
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
            "-threads",
            "4",
            "-crf",
            "15",
            "-preset",
            "veryfast",
            "-movflags",
            "+faststart",
            str(result),
        ]
        with subprocess.Popen(args, stdin=subprocess.PIPE) as ff:
            for n in range(0, 635, 2):
                ff.stdin.write(base64.b64decode(page.evaluate("n=>sampleWind(n)", n)))
            ff.stdin.close()
            assert ff.wait() == 0
    print(result.name, result.stat().st_size)
