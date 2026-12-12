"""从短语音离线提取每秒 60 帧的 [开口、圆唇、展唇]。"""

import subprocess

import numpy as np
from scipy.ndimage import gaussian_filter1d, grey_opening


def _ramp(x, lo, hi):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def analyze(path):
    rate, fps, size = 16000, 60, 640
    pcm = subprocess.check_output([
        "ffmpeg", "-nostdin", "-v", "error", "-i", str(path),
        "-vn", "-ac", "1", "-ar", str(rate), "-f", "f32le", "-",
    ])
    samples = np.frombuffer(pcm, dtype="<f4")
    if not samples.size:
        return []

    # 40 ms 窗，直接按帧定位以免非整数步长积累误差。唇形提前一帧准备。
    count = (len(samples) * fps + rate - 1) // rate
    centers = np.rint(np.arange(1, count + 1) * rate / fps).astype(int)
    windows = np.lib.stride_tricks.sliding_window_view(np.pad(samples, size), size)
    hann = np.hanning(size)
    spectrum = np.fft.rfft(windows[centers + size // 2] * hann)
    power = np.abs(spectrum) ** 2 * (2 / (size * (hann @ hann)))

    def db(lo, hi):
        band = power[:, lo * size // rate : hi * size // rate]
        return 10 * np.log10(band.sum(axis=1) + 1e-16)

    # 用录音自身的底声和强音定门限。单个脉冲在重叠窗内可占三帧。
    total = db(100, 4100)
    level = grey_opening(total, size=4, mode="constant", cval=-160)
    active = level[level > -55]
    if not active.size:
        return [[0, 0, 0] for _ in level]
    peak = np.percentile(active, 95)
    floor = max(-59, np.clip(np.percentile(level, 10) + 4, peak - 33, peak - 20))
    volume = _ramp(level, floor, floor + 10) * (.52 + .48 * _ramp(level, floor, peak))
    # 频谱平坦的底噪不应使嘴巴持续张开。
    band = power[:, 100 * size // rate : 4100 * size // rate] + 1e-16
    flatness = np.exp(np.log(band).mean(axis=1)) / band.mean(axis=1)
    volume *= 1 - _ramp(flatness, .22, .42)

    # 第一共振峰越高通常开口越大。用第二共振峰的能量分布区分 o/u 和 i/e。
    # 频带比值只估计连续唇形，避免把带气声的辅音硬分成某个元音。
    low = db(100, 1450) - total
    first = db(425, 1450) - total
    jaw = _ramp(first, -20, -7)
    aperture = _ramp(db(775, 1450) - total, -24, -5)
    middle = db(1450, 2050) - total
    front = db(2050, 4100) - total
    # 双唇闭合的 m 音仍有响亮的基频，此时中、高频同时衰减。
    volume *= 1 - _ramp(-first, 11, 17) * _ramp(-front, 31, 40)
    voiced = _ramp(low, -13, -2)
    wide = _ramp(front - middle, -1, 15) * _ramp(front, -36, -17)
    rounded = (1 - wide) * _ramp(-middle, 16, 33) * (.35 + .65 * jaw)
    opened = .14 + voiced * (
        .15 * jaw + .24 * aperture + .23 * _ramp(middle, -23, -7) + .13 * wide
    )

    # 在平方根域平滑，保留短促闭唇。横向唇形比下颌开合更平缓。
    track = np.column_stack([
        gaussian_filter1d(np.sqrt(volume * opened), 1.5) ** 2,
        gaussian_filter1d(volume * voiced * rounded, 2.0),
        gaussian_filter1d(volume * wide, 2.0),
    ])
    track[:, 1:] *= _ramp(track[:, :1], .025, .16)
    return track.round(3).tolist()
