# Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
# Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
# copy, redistribute, sell or publish modified versions of this code without written permission.
"""Beat grid of a music file (wav/mp3/m4a) and snapping of edit points to it.
Onset envelope (spectral flux) -> tempo by autocorrelation (70-180 BPM) -> phase that best fits the onsets."""
import numpy as np, subprocess
from cuttoedit.env import ffmpeg as _ff

SR, HOP, NFFT = 22050, 512, 2048


def _load(path, seconds=None):
    cmd = [_ff(), "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(SR)] + (["-t", str(seconds)] if seconds else []) + ["-f", "f32le", "-"]
    return np.frombuffer(subprocess.run(cmd, capture_output=True, check=True).stdout, np.float32)


def beat_times(path, duration=None):
    x = _load(path, duration)
    if len(x) < SR: return []
    n = 1 + (len(x) - NFFT) // HOP
    frames = np.lib.stride_tricks.as_strided(x, (n, NFFT), (x.strides[0] * HOP, x.strides[0])) * np.hanning(NFFT)
    mag = np.log1p(np.abs(np.fft.rfft(frames, axis=1)))
    flux = np.maximum(0, np.diff(mag, axis=0)).sum(1); flux = np.concatenate([[0], flux])
    flux = (flux - np.convolve(flux, np.ones(16) / 16, "same")).clip(0)
    fps = SR / HOP
    ac = np.correlate(flux, flux, "full")[len(flux) - 1:]
    lags = np.arange(len(ac)); lo, hi = int(fps * 60 / 180), int(fps * 60 / 70)
    if hi >= len(ac): return []
    lag = lo + int(np.argmax(ac[lo:hi]))
    a, b, c = ac[lag - 1], ac[lag], ac[lag + 1]                           # sub-frame peak (parabola)
    frac = 0.5 * (a - c) / (a - 2 * b + c) if (a - 2 * b + c) else 0.0
    period = (lag + float(np.clip(frac, -.5, .5))) / fps
    for m in (4, 8):                                                       # refine on a multiple of the period
        L = int(round(period * m * fps))
        if L + 2 < len(ac):
            j = L - 2 + int(np.argmax(ac[L - 2:L + 3])); a, b, c = ac[j - 1], ac[j], ac[j + 1]
            fr2 = 0.5 * (a - c) / (a - 2 * b + c) if (a - 2 * b + c) else 0.0
            period = (j + float(np.clip(fr2, -.5, .5))) / fps / m
    best, bp = -1, 0.0
    for ph in np.linspace(0, period, 48, endpoint=False):
        idx = ((np.arange(ph, len(flux) / fps, period)) * fps).astype(int); idx = idx[idx < len(flux)]
        sc = flux[idx].sum()
        if sc > best: best, bp = sc, ph
    return [round(float(t), 3) for t in np.arange(bp, len(x) / SR, period)]


def snap(plan, beats, window=0.15):
    """Move cut points (b-roll, panels, cards, transitions, freeze starts) onto the nearest beat within +-window s."""
    if not beats: return plan
    B = np.array(beats)
    def near(t):
        if not isinstance(t, (int, float)): return t
        i = int(np.argmin(np.abs(B - t))); return round(float(B[i]), 3) if abs(B[i] - t) <= window else t
    for key in ("broll", "panels", "cards"):
        for it in plan.get(key, []):
            if it.get("no_snap"): continue
            a, b = near(it.get("t0")), near(it.get("t1"))
            if isinstance(a, (int, float)) and isinstance(b, (int, float)) and b - a >= 0.4: it["t0"], it["t1"] = a, b
    for tr in plan.get("transitions", []): tr["t"] = near(tr["t"])
    for fz in plan.get("freeze", []):
        a = near(fz["t0"]); fz["t1"] += a - fz["t0"]; fz["t0"] = a
    for f in plan.get("fx", []):
        if f.get("type") in ("flash", "rgb"): d = f.get("t1", f["t0"] + .12) - f["t0"]; f["t0"] = near(f["t0"]); f["t1"] = f["t0"] + d
    return plan
