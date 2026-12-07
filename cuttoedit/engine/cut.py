# Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
# Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
# copy, redistribute, sell or publish modified versions of this code without written permission.
"""Step 1: remove pauses. Writes cut.mp4 and cutmap.json (kept ranges, for mapping original -> cut times).
usage: python3 cut.py raw.mp4 outdir [threshold_db] [min_pause_s]"""
from cuttoedit.env import ffmpeg as _ff, duration as _dur, HOME as _HOME, PARAKEET_DIR as _PK, SEG_MODEL as _SEG, SFX as _SFXDIR, chrome as _chrome
FF = _ff()
import subprocess, re, json, sys, os

src, out = sys.argv[1], sys.argv[2]
th = sys.argv[3] if len(sys.argv) > 3 else "auto"
mind = float(sys.argv[4]) if len(sys.argv) > 4 else 0.3
PAD = 0.07      # air kept after a word ends
PAD_IN = 0.16   # air kept before speech resumes: soft starts like 'p', 'h', 'f' are quiet
os.makedirs(out, exist_ok=True)

dur = _dur(src)
import numpy as np
pcm = subprocess.run([FF, "-v", "error", "-i", src, "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], capture_output=True).stdout
x = np.frombuffer(pcm, np.int16).astype(np.float32) / 32768
HOP = 160; WIN = 400                                           # 10 ms hop, 25 ms window
n = max(1, (len(x) - WIN) // HOP)
rms = np.array([np.sqrt(np.mean(x[i * HOP:i * HOP + WIN] ** 2) + 1e-12) for i in range(n)])
db = 20 * np.log10(rms + 1e-9)
db = np.convolve(db, np.ones(5) / 5, mode="same")              # smooth 50 ms
if th == "auto":
    # adapt to the room: threshold sits between the background noise (fans, AC, hiss) and the voice
    floor, voice = np.percentile(db, 12), np.percentile(db, 92)
    thr = floor + max(4.0, 0.32 * (voice - floor))
else:
    thr = float(th)
quiet = db < thr
starts, ends, i = [], [], 0
while i < len(quiet):
    if quiet[i]:
        j = i
        while j < len(quiet) and quiet[j]: j += 1
        a, b = i * HOP / 16000, min(dur, (j * HOP + WIN) / 16000)
        if b - a >= mind or i == 0 or j >= len(quiet): starts.append(a); ends.append(b if j < len(quiet) else dur)
        i = j
    else: i += 1
print(f"pause threshold {thr:.1f} dB ({'auto' if th == 'auto' else 'fixed'})")
keep, cur = [], 0.0
for s, e in zip(starts, ends):
    if s - PAD > cur: keep.append([round(cur, 3), round(s + PAD, 3)])
    cur = max(cur, e - PAD_IN)
if dur - cur > 0.1: keep.append([round(cur, 3), round(dur, 3)])

parts, labels = [], []
for i, (a, b) in enumerate(keep):
    parts.append(f"[0:v]trim={a}:{b},setpts=PTS-STARTPTS,fps=30[v{i}];[0:a]atrim={a}:{b},asetpts=PTS-STARTPTS,"
                 f"afade=t=in:d=0.01,afade=t=out:st={max(0,b-a-0.012)}:d=0.012[a{i}]")
    labels.append(f"[v{i}][a{i}]")
fc = ";".join(parts) + ";" + "".join(labels) + f"concat=n={len(keep)}:v=1:a=1[v][a]"
subprocess.run([FF, "-v", "error", "-y", "-i", src, "-filter_complex", fc, "-map", "[v]", "-map", "[a]",
                "-c:v", "libx264", "-crf", "14", "-preset", "veryfast", "-c:a", "aac", "-b:a", "192k",
                f"{out}/cut.mp4"], check=True)
json.dump({"source": src, "keep": keep, "removed_s": round(dur - sum(b - a for a, b in keep), 2)},
          open(f"{out}/cutmap.json", "w"), indent=1)
print("kept", keep, "removed", round(dur - sum(b - a for a, b in keep), 2), "s")
