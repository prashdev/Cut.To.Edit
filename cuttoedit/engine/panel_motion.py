"""Opt-in two-panel comparisons. Track appearance separately from screen order."""
from bisect import bisect_right
import math

import cv2
import numpy as np


def signature(im, rect):
    x, y, w, h = rect
    crop = im[y+h//10:y+h-h//10, x+w//10:x+w-w//10]
    hist = cv2.calcHist([crop], [0, 1, 2], None, [8]*3, [0, 256]*3)
    return np.sqrt(hist / max(1, hist.sum())).ravel()


def separate(a, b):
    return any(a[i]+a[i+2] <= b[i] or b[i]+b[i+2] <= a[i] for i in (0, 1))


def measure(frames, detect):
    """Find persistent states and retain observed motion between them."""
    rows = []
    for t, im in frames:
        boxes = detect(im)
        if (len(boxes) != 2 or not separate(*boxes)
                or sum(w*h for x,y,w,h in boxes) < im.size/10):
            raise ValueError("Moving comparisons need two visible panels with dark gutters throughout")
        features = np.stack([signature(im, r) for r in boxes])
        if rows:
            scores = features @ anchor.T
            direct, reverse = scores.trace(), scores[::-1].trace()
            if abs(float(direct-reverse)) < .18 or min(np.max(scores, axis=0)) < .42:
                raise ValueError("Ambiguous panel appearance. Review sources or use static composition.")
            if reverse > direct:
                boxes.reverse()
        else:
            anchor = features
        rows.append((t, np.array(boxes, dtype=int)))

    runs = []
    for i, (_, boxes) in enumerate(rows):
        if not runs or np.abs(boxes - rows[runs[-1][0]][1]).max() > 4:
            runs.append([i])
        else:
            runs[-1].append(i)
    settled = [run for run in runs if len(run) >= 3]
    if not settled or settled[0][0] != 0 or settled[-1][-1] != len(rows)-1:
        raise ValueError("Need settled comparison panels at both ends")
    fixed = {i: rows[run[len(run)//2]][1] for run in settled for i in run}
    tracks = [[], []]
    prev = None
    for i, (t, raw) in enumerate(rows):
        boxes = fixed.get(i, raw)
        if i in fixed and i and i+1 in fixed and fixed.get(i-1) is boxes and fixed[i+1] is boxes:
            continue
        # A swap across a cut must never interpolate through the other panel.
        snap = prev is not None and not any(
            prev[j,k]+prev[j,k+2] <= prev[1-j,k] and
            boxes[j,k]+boxes[j,k+2] <= boxes[1-j,k]
            for j in (0,1) for k in (0,1))
        for track, box in zip(tracks, boxes):
            track.append(dict(t=t, rect=(box*3).tolist(), cut=snap, settled=i in fixed))
        prev = boxes
    return tracks


def validate(panels):
    if not any("rect_track" in p for p in panels):
        return
    if len(panels) != 2:
        raise ValueError("Expected two tracked panels")
    for i, p in enumerate(panels):
        keys = p.get("rect_track")
        if (p.get("panel_id") != f"panel-{i}" or not keys or len(keys) > 200
                or keys[0]["t"] != 0 or keys[0]["rect"] != p["rect"]):
            raise ValueError("Invalid panel identity or initial placement")
        last = -1
        for key in keys:
            t = key["t"]
            x,y,w,h = key["rect"]
            if not (math.isfinite(t) and last < t <= 1 and type(key["cut"]) is bool
                    and all(type(v) is int for v in key["rect"])
                    and 0 <= x < x+w <= 1080 and 0 <= y < y+h <= 1920):
                raise ValueError("Invalid panel track")
            last = t
    a,b = [p["rect_track"] for p in panels]
    if len(a) != len(b) or any(
        (l["t"], l["cut"]) != (r["t"], r["cut"]) or not separate(l["rect"], r["rect"])
        for l,r in zip(a,b)
    ):
        raise ValueError("Inconsistent comparison tracks")


def at(p, n, total):
    keys = p.get("rect_track")
    if not keys:
        return p["rect"]
    t = n / total
    i = bisect_right(keys, t, key=lambda k: k["t"])
    a = keys[i-1]
    if i == len(keys) or keys[i]["cut"]:
        return a["rect"]
    b = keys[i]
    u = (t-a["t"])/(b["t"]-a["t"])
    return [round(x+(y-x)*u) for x,y in zip(a["rect"], b["rect"])]
