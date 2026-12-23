"""从单人本地视频生成 30 fps 的 mp / OpenXR / GNM / 角色表情缓存。

python3 -B 工程/from_video.py 本地视频 _运行/新片验证 [--seconds 3]
"""
import shared  # 先限定临时文件位置，并加载相邻 v01 的本地依赖。
import argparse
import base64
import json
import math
from pathlib import Path
import re
import subprocess
import time

import numpy as np
from scipy.ndimage import gaussian_filter1d
import sample
import pixels
import predict
import retarget


def images(video, limit):
    # FFmpeg 处理旋转、像素比例和时间戳。逐帧走管道，长片也不落盘存图片。
    scale = "scale=w='min(1280,iw)':h='min(1280,ih)':force_original_aspect_ratio=decrease:reset_sar=1"
    cmd = ['ffmpeg', '-v', 'error', '-xerror', '-nostdin', '-protocol_whitelist', 'file,pipe',
           '-i', str(video), '-map', '0:V:0', '-vf', 'fps=30,' + scale]
    if limit is not None:
        cmd += ['-frames:v', str(limit)]
    cmd += ['-pix_fmt', 'bgr24', '-c:v', 'bmp', '-f', 'image2pipe', 'pipe:1']
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as proc:
        try:
            while header := proc.stdout.read(6):
                size = int.from_bytes(header[2:], 'little')
                if header[:2] != b'BM' or not 54 <= size <= 1280 * 1280 * 4:
                    raise ValueError('视频解码帧头异常')
                bmp = header + proc.stdout.read(size - 6)
                if len(bmp) != size:
                    raise ValueError('视频解码帧不完整')
                yield bmp
            if proc.wait():
                raise RuntimeError(f'FFmpeg 解码失败 {video}')
        finally:
            if proc.poll() is None:
                proc.terminate()


# 同一张检测结果既给 GMR 定位，也交给原角色的 Tracking。先收集有效样本校准，
# 再按时间顺序送回跟踪器，以保留片头。缓存限于校准期间的关键点，不保留像素。
CAPTURE = """async () => {
  const bytes = id => Uint8Array.from(atob(document.getElementById('mp-'+id).textContent.trim()), c => c.charCodeAt(0));
  const url = (id,type) => URL.createObjectURL(new Blob([bytes(id)],{type}));
  const vision = await import(url('bundle','text/javascript'));
  const files = {wasmLoaderPath:url('loader','text/javascript'),wasmBinaryPath:url('wasm','application/wasm')};
  const task = await vision.FaceLandmarker.createFromOptions(files, {
    baseOptions:{modelAssetBuffer:bytes('face'),delegate:'CPU'}, runningMode:'VIDEO',
    numFaces:1,outputFaceBlendshapes:true,outputFacialTransformationMatrixes:true
  });
  const pending = [], warm = [], step = 1000/30;
  let tr, width, height, seen = false;
  function row(result,i) {
    const pts = result?.faceLandmarks[0];
    const a = tr.update(result,3000+i*step);
    let rect = null, key = null, mat = null, look = null, pts2 = null;
    if (pts) {
      seen = true;
      const x=pts.map(p=>p.x*width), y=pts.map(p=>p.y*height);
      rect=[Math.min(...x),Math.min(...y),Math.max(...x),Math.max(...y)];
      key=[61,291,168,33,263].map(k=>[pts[k].x*width,pts[k].y*height,pts[k].z*width]);
      mat=[...result.facialTransformationMatrixes[0].data];
      const s=Object.fromEntries((result.faceBlendshapes?.[0]?.categories||[]).map(c=>[c.categoryName,c.score]));
      look=s; pts2=pts.flatMap(p=>[+(p.x*width).toFixed(2),+(p.y*height).toFixed(2)]);
    }
    const face = seen ? a.face : Object.fromEntries(Object.keys(a.face).map(k=>[k,0]));
    return {i,rect,key,mat,look,pts2,ready:tr.calibrated,face,angle:seen?[a.yaw,a.pitch,a.roll]:[0,0,0]};
  }
  window.flush = () => {
    if (tr || !warm.length) return [];
    tr = Tracking.create({aspect:width/height,calibrateMs:(warm.length-1)*step-.001});
    warm.forEach((r,j)=>tr.update(r,j*step));
    warm.length=0;
    return pending.splice(0).map(row);
  };
  window.capture = async ([i,src]) => {
    const img = new Image();
    img.src='data:image/bmp;base64,'+src;
    await img.decode();
    if (!i) {width=img.width; height=img.height;}
    if (img.width!==width || img.height!==height) throw Error('视频中途改变尺寸');
    const r=task.detectForVideo(img,i*step);
    if (tr) return [row(r,i)];
    pending.push(r.faceLandmarks.length ? r : null);
    if (r.faceLandmarks.length) warm.push(r);
    return warm.length===46 ? window.flush() : [];
  };
}"""


def corner(key, mat):
    """两侧嘴角高差（毫米，正值为画面右侧更高），以及当时的偏航、俯仰。"""
    if key is None:
        return None
    m = np.array(mat, float).reshape(4, 4).T[:3, :3]
    m /= np.cbrt(np.linalg.det(m))
    q = (np.array(key) * [1, -1, -1])
    q = (q - q[2]) @ m
    q *= 90 / np.linalg.norm(q[3] - q[4])
    yaw, pitch = math.atan2(m[0, 2], m[2, 2]), math.asin(np.clip(-m[1, 2], -1, 1))
    return [round(float(v), 4) for v in (q[0, 1] - q[1, 1], math.degrees(yaw), math.degrees(pitch))]


LOOK = ('eyeLookInLeft', 'eyeLookOutLeft', 'eyeLookInRight', 'eyeLookOutRight', 'eyeLookUpLeft', 'eyeLookDownLeft',
        'eyeLookUpRight', 'eyeLookDownRight', 'eyeBlinkLeft', 'eyeBlinkRight')


def gaze(rows):
    """眼神，度。GNM 这条线不输出视线，这里用 MediaPipe 的八个视线读数。
    第一维画面左、右眼（镜像后），第二维向画面右、向上。闭眼时读数不可信，用前后帧补。"""
    ok = np.array([r['look'] is not None for r in rows])
    v = np.array([[(r['look'] or {}).get(k, 0) for k in LOOK] for r in rows], float)
    ok &= v[:, 8:].max(1) < .55
    if ok.sum() < 20:
        return np.zeros((len(rows), 2, 2))
    left, right = v[:, 0]-v[:, 1], v[:, 3]-v[:, 2]
    up = (v[:, 4]+v[:, 6]-v[:, 5]-v[:, 7])/2
    mean, cross = (left+right)/2, (left-right)/2
    cross = np.sign(cross)*np.maximum(0, abs(cross)-.22)         # 小的左右眼差异是噪声，明显对眼才保留
    t = np.arange(len(rows))
    def clean(x, dead):
        x = np.interp(t, t[ok], x[ok]-np.median(x[ok]))
        x = gaussian_filter1d(x, 1.1, mode='nearest')*34
        return np.sign(x)*np.maximum(0, abs(x)-dead)
    m, c, u = clean(mean, 2.), clean(cross, 0.), clean(up, 2.5)
    return np.stack([np.stack([m+c, u], 1), np.stack([m-c, u], 1)], 1)


def detect(video, limit):
    html = sample.PLAYER.read_text()
    scripts = re.findall(r'<script id="mp-(?:bundle|loader|wasm|face)"[^>]*>.*?</script>', html, re.S)
    if len(scripts) != 4:
        raise ValueError('原角色缺少离线 MediaPipe 资源')
    rows = []
    with sample.sync_playwright() as pw:
        browser = pw.chromium.launch(args=['--disable-gpu', '--disable-background-networking',
            '--disable-gpu-shader-disk-cache', f'--disk-cache-dir={shared.RUN}/cache/sample'])
        page = browser.new_page(offline=True)
        page.set_content(''.join(scripts))
        page.add_script_tag(content=sample.TRACK.read_text())
        page.evaluate(CAPTURE)
        for i, bmp in enumerate(images(video, limit)):
            rows.extend(page.evaluate('capture', [i, base64.b64encode(bmp).decode('ascii')]))
        rows.extend(page.evaluate('flush'))
        browser.close()
    for r in rows:
        r['corner'] = corner(r.pop('key'), r.pop('mat'))
    good = sum(r['rect'] is not None for r in rows)
    if good < 20 or good <= .75 * len(rows):
        raise ValueError(f'人脸检测不足（有效 {good}/{len(rows)}，需至少 20 帧且超过 75%）')
    if not rows[0]['ready']:
        raise ValueError('未完成角色校准')
    print(f'人脸检测 {good}/{len(rows)} 帧，已从第 0 帧校准', flush=True)
    return rows


def regress(video, limit, rows, out):
    # 与 v01 共用模型校验、裁剪与边界填充。第二次按同样的时间戳读取，
    # 避免将整段源视频的像素留在内存里。
    predict.W = shared.ORIGINAL/'weights'
    info = json.loads((predict.W/'gmr.json').read_text())
    names = json.loads((predict.W/'mapper.json').read_text())['output_expression_names']
    core = predict.Interpreter(model_path=predict.check('gmr'), num_threads=5)
    infer = core.get_signature_runner(info['default_signature'])
    mapper = predict.Interpreter(model_path=predict.check('mapper'), num_threads=1)
    mapper.allocate_tensors()
    ix, ox = mapper.get_input_details()[0]['index'], mapper.get_output_details()[0]['index']
    idx, rect = zip(*[(r['i'], r['rect']) for r in rows if r['rect']])
    boxes = np.stack([np.interp(np.arange(len(rows)), idx, side) for side in zip(*rect)], axis=1)
    pca = np.empty((len(rows), 383), np.float32)
    px = np.zeros((len(rows), len(pixels.KEYS)))
    timings = np.empty((len(rows), 2))
    xr = []
    for i, (bmp, box) in enumerate(zip(images(video, limit), boxes, strict=True)):
        frame = sample.cv2.imdecode(np.frombuffer(bmp, np.uint8), sample.cv2.IMREAD_COLOR)
        patch = predict.extract(frame, box, info['roi_info'])
        points = rows[i].pop('pts2')
        if points:
            px[i] = pixels.measure(frame, np.reshape(points, (-1, 2)))
        start = time.perf_counter()
        coef = infer(color_image=patch)['expression.coefficients']
        mid = time.perf_counter()
        mapper.set_tensor(ix, coef)
        mapper.invoke()
        values = mapper.get_tensor(ox)[0]
        timings[i] = (mid-start)*1000, (time.perf_counter()-mid)*1000
        if not (np.isfinite(coef).all() and len(values)==68 and values.min()>=-1e-5 and values.max()<=1.00001):
            raise ValueError(f'第 {i} 帧模型输出异常')
        pca[i] = coef[0]
        xr.append(dict(zip(names, map(float, values), strict=True)))
        if (i+1) % 60 == 0:
            print(f'GNM {i+1}/{len(rows)}', flush=True)
    np.savez_compressed(out/'expression.npz', pca=pca, timing_ms=timings)
    np.savez_compressed(out/'pixels.npz', px=px)
    (out/'openxr.json').write_text(json.dumps(xr, allow_nan=False))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('video', type=Path)
    ap.add_argument('output', type=Path)
    ap.add_argument('--seconds', type=float)
    args = ap.parse_args()
    video, out = args.video.resolve(), args.output.resolve()
    if not video.is_file():
        ap.error(f'找不到本地视频 {video}')
    if shared.RUN not in out.parents:
        ap.error(f'输出目录须位于 {shared.RUN} 内')
    if args.seconds is not None and (not math.isfinite(args.seconds) or args.seconds <= 0):
        ap.error('--seconds 应为正数')
    limit = max(1, round(args.seconds*30)) if args.seconds is not None else None
    out.mkdir(parents=True, exist_ok=True)
    for name in ('mp.json', 'openxr.json', 'expression.npz', 'poses.json', 'eyes.npz', 'pixels.npz'):
        if (out/name).is_symlink() or out/name == video:
            ap.error(f'输出路径冲突 {out/name}')
    rows = detect(video, limit)
    regress(video, limit, rows, out)
    np.savez_compressed(out/'eyes.npz', gaze=gaze(rows))
    (out/'blend.json').write_text(json.dumps([r.pop('look') for r in rows], allow_nan=False))
    print(pixels.refine(out), flush=True)
    (out/'mp.json').write_text(json.dumps(rows, allow_nan=False))
    retarget.RUNTIME, retarget.FIRST, retarget.END = out, 0, len(rows)
    retarget.retarget()
    print(f'已保存 {len(rows)} 帧，30 fps，{out}')


if __name__ == '__main__':
    main()
