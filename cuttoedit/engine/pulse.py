# Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
# Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
# copy, redistribute, sell or publish modified versions of this code without written permission.
"""Ears for the prompt box: beats and the first beat of every bar, heard by Beat This! (CPJKU, MIT licence; the small model, 10 MB, comes with Cut To Edit).

The older beat finder lays one steady grid over the whole song. This one hears every beat, so it also follows songs that speed up, slow down or pause."""
import subprocess

import cv2
import numpy as np

from cuttoedit import env

MODEL = env.ENGINE / "models" / "beat_this_small.onnx"
SR, SIZE, HOP, FPS, CHUNK, EDGE = 22050, 1024, 441, 50, 1500, 6
_BANK = []


def _bank(bands=128, low=30.0, high=11000.0):
    """Slaney mel filters, as in the training of the model."""
    if not _BANK:
        mel = lambda h: np.where(h < 1000, h * 3 / 200, 15 + np.log(np.maximum(h, 1e-9) / 1000) * 27 / np.log(6.4)); hertz = lambda m: np.where(m < 15, m * 200 / 3, 1000 * np.exp((m - 15) * np.log(6.4) / 27))
        p = hertz(np.linspace(mel(np.float64(low)), mel(np.float64(high)), bands + 2)); s = p[:, None] - np.linspace(0, SR // 2, SIZE // 2 + 1); d = np.diff(p)[:, None]
        _BANK.append(np.maximum(0, np.minimum(-s[:-2] / d[:-1], s[2:] / d[1:])))
    return _BANK[0]


def _picture(x):
    y = np.pad(x, SIZE // 2, mode="reflect"); frames = np.lib.stride_tricks.sliding_window_view(y, SIZE)[::HOP]; w = np.hanning(SIZE + 1)[:-1]; out = []
    for i in range(0, len(frames), 2000): out.append(np.log1p(1000 * (np.abs(np.fft.rfft(frames[i:i + 2000] * w)) / SIZE ** .5) @ _bank().T))
    return np.concatenate(out).astype(np.float32)


def _peaks(v):
    """Local maxima within 70 ms that are more likely a beat than not."""
    wide = np.lib.stride_tricks.sliding_window_view(np.pad(v, 3, constant_values=-1e9), 7).max(1); i = np.flatnonzero((v == wide) & (v > 0)); return i[np.r_[True, np.diff(i) > 1]] if len(i) else i


def hear(path, seconds=480):
    """-> (beats, first beats of the bars) in seconds. Raises when the model can't run here; the caller then uses the older way."""
    raw = subprocess.run([env.ffmpeg(), "-v", "error", "-t", str(seconds), "-i", str(path), "-vn", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True).stdout
    x = np.frombuffer(raw, np.float32)
    if len(x) < SR * 4: raise ValueError("that song is too short")
    spect = _picture(x); n = len(spect); beat, bar = np.full(n, -1000.0, np.float32), np.full(n, -1000.0, np.float32); net = cv2.dnn.readNetFromONNX(str(MODEL)); starts = list(range(-EDGE, max(1, n - EDGE), CHUNK - 2 * EDGE))
    if n > CHUNK - 2 * EDGE: starts[-1] = n - (CHUNK - EDGE)
    for s in reversed(starts):                                                                  # earlier parts win where two overlap, as in the original
        part = np.zeros((CHUNK, spect.shape[1]), np.float32); a, b = max(0, s), min(n, s + CHUNK); part[a - s:b - s] = spect[a:b]; net.setInput(part[None]); o = net.forward(["beat", "downbeat"])
        c, d = s + EDGE, min(n, s + CHUNK - EDGE)
        for target, v in zip((beat, bar), o): target[c:d] = np.asarray(v).reshape(-1)[c - s:d - s]
    beats, bars = _peaks(beat) / FPS, _peaks(bar) / FPS
    if len(beats) < 8: raise ValueError("no clear beat")
    return beats, np.unique([beats[np.abs(beats - t).argmin()] for t in bars]) if len(bars) else beats[::4]
