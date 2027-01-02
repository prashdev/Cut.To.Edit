# Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
# Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
# copy, redistribute, sell or publish modified versions of this code without written permission.
"""The camera operator and the colourist for videos made without an AI: follow faces, take out small shakes, and even out light and colour per shot.
Every correction is small and limited. When a measurement is unsure the shot stays as it was filmed."""
import cv2
import numpy as np

from cuttoedit.engine import direct as dr

MARGIN = .035                            # the most a frame may be moved to take out a shake, as a share of its size


def _smooth(x, sigma):
    if len(x) < 3 or sigma <= 0: return np.asarray(x, float)
    n = max(1, int(3 * sigma)); k = np.exp(-.5 * (np.arange(-n, n + 1) / sigma) ** 2); k /= k.sum(); x = np.asarray(x, float)
    pad = np.concatenate([2 * x[0] - x[1:n + 1][::-1], x, 2 * x[-1] - x[-n - 1:-1][::-1]]) if len(x) > n else np.pad(x, n, mode="edge"); return np.convolve(pad, k, "valid")


def shake(frames, fps):
    """-> (offsets [(x, y)] per frame as a share of the size, extra zoom), or None when there is nothing to take out or the scene itself moves too much.
    frames: small pictures of the shot. Slow moves of the hand stay, only what is quicker than about half a second goes."""
    if len(frames) < 8: return None
    g = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in frames]; h, w = g[0].shape; way, sure = [(0.0, 0.0)], []
    for a, b in zip(g, g[1:]):
        p = cv2.goodFeaturesToTrack(a, 160, .01, 7)
        if p is None or len(p) < 12: return None
        q, ok, _ = cv2.calcOpticalFlowPyrLK(a, b, p, None, winSize=(21, 21), maxLevel=3); keep = ok.ravel() == 1
        if keep.sum() < 10: return None
        m, good = cv2.estimateAffinePartial2D(p[keep], q[keep], ransacReprojThreshold=1.2)
        if m is None: return None
        sure.append(float(good.mean())); c = m @ np.array([w / 2, h / 2, 1]); way.append((way[-1][0] + c[0] - w / 2, way[-1][1] + c[1] - h / 2))
    if np.median(sure) < .55: return None                                  # no single movement explains the picture: trees rushing past, a crowd
    way = np.array(way) / (w, h); off = np.stack([_smooth(way[:, i], .28 * fps) - way[:, i] for i in (0, 1)], 1); size = float(np.percentile(np.abs(off), 95))
    if size < .0025 or size > MARGIN * 1.3: return None
    off = np.clip(off, -MARGIN, MARGIN); return off, 1 / (1 - 2 * float(np.abs(off).max()))


def follow(person, a, b, ratio, target, step=.2):
    """-> [x] of a 9:16 window that stays with somebody who moves through a wide picture, one value every `step` seconds, or None."""
    room = target / ratio
    if room > .9: return None
    xs = [dr.where(person, t, t + step)[0] for t in np.arange(a, b, step)]
    if len(xs) < 4 or max(xs) - min(xs) < room * .22: return None          # inside the window anyway: a still camera looks calmer
    return np.clip(_smooth(xs, 2.2), room / 2, 1 - room / 2)


def tone(frames, face=None):
    """-> a 256 x 1 x 3 table that brings light and white to a natural place. face = (x, y, w, h) as shares: a dark face counts more than the sky behind it."""
    im = frames[len(frames) // 2].astype(np.float32) / 255; h, w = im.shape[:2]; grey = im @ np.float32([.114, .587, .299]); low, mid, high = np.percentile(grey, (2, 50, 98))
    power, goal = 1.0, .44
    if face is not None:
        x, y, fw, fh = face; part = grey[int(max(0, y) * h):int((y + fh) * h), int(max(0, x) * w):int((x + fw) * w)]
        if part.size > 20: mid, goal = float(np.median(part)), .46
    if .02 < mid < .98: power = float(np.clip((np.log(goal) / np.log(mid)) ** .6, .74, 1.05))                       # brighten a dark shot, hardly ever darken one
    if high > .97 and power < 1 and face is None: power = 1 - (1 - power) * .4                         # the sky is already bright
    # white comes only from pictures parts that are nearly grey: a blue sky and green hills must stay blue and green
    ok = (grey > .15) & (grey < .95) & (im.max(2) - im.min(2) < .16 * np.maximum(im.max(2), .01)); gain = np.ones(3)
    if ok.mean() > .06: white = im[ok].mean(0); gain = np.clip((white.mean() / white) ** .5, .97, 1.03)
    c = np.arange(256) / 255.0; c = np.clip((c - min(low, .05) * .5) / (1 - min(low, .05) * .5), 0, 1) ** power; return np.clip(c[:, None] * gain * 255, 0, 255), (round(power, 2), [round(float(g), 3) for g in gain])
