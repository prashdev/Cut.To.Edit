# Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
# Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
# copy, redistribute, sell or publish modified versions of this code without written permission.
"""Synthesised sound-effect kit (no downloads, no licensing issues). Writes WAVs to engine/sfx/."""
import numpy as np, wave, os, sys
SR = 48000
rng = np.random.default_rng(7)
out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "sfx"); os.makedirs(out, exist_ok=True)

def save(name, x):
    x = x / (np.abs(x).max() + 1e-9) * 0.9
    st = np.stack([x, x], 1)
    with wave.open(f"{out}/{name}.wav", "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((st * 32767).astype(np.int16).tobytes())

def bandsweep(n, f0, f1, q=0.15):
    # noise through a moving one-pole band (cheap 'whoosh' filter)
    noise = rng.standard_normal(n); y = np.zeros(n); lp = 0.0; hp_prev = 0.0; hp = 0.0
    fs = np.geomspace(f0, f1, n)
    for i in range(n):
        a = 1 - np.exp(-2 * np.pi * fs[i] / SR)
        lp += a * (noise[i] - lp)
        b = 1 - np.exp(-2 * np.pi * fs[i] * q / SR)
        hp_prev += b * (lp - hp_prev); y[i] = lp - hp_prev
    return y

def env(n, att, rel):
    t = np.linspace(0, 1, n); return np.minimum(t / att, 1) * np.exp(-np.maximum(t - att, 0) / rel)

n = int(.45 * SR); save("whoosh", bandsweep(n, 300, 6000) * np.sin(np.linspace(0, np.pi, n)) ** 1.5)
n = int(.6 * SR); save("whoosh_down", bandsweep(n, 5000, 200) * np.sin(np.linspace(0, np.pi, n)) ** 2)
n = int(.04 * SR); t = np.arange(n) / SR; save("click", (np.sin(2*np.pi*2400*t) + .5*rng.standard_normal(n)) * np.exp(-t*180))
n = int(.12 * SR); t = np.arange(n) / SR; save("pop", np.sin(2*np.pi*(900 - 2500*t)*t) * np.exp(-t*40))
n = int(.25 * SR); t = np.arange(n) / SR; save("tick", np.sin(2*np.pi*3200*t) * np.exp(-t*90) + .3*np.sin(2*np.pi*1600*t)*np.exp(-t*60))
n = int(1.2 * SR); t = np.arange(n) / SR
save("riser", bandsweep(n, 200, 9000) * (t / t[-1]) ** 2 + .3*np.sin(2*np.pi*(200 + 600*t**2)*t) * (t/t[-1])**2)
n = int(.9 * SR); t = np.arange(n) / SR
save("hit", np.sin(2*np.pi*(55 + 60*np.exp(-t*12))*t) * np.exp(-t*4) + .4*rng.standard_normal(n)*np.exp(-t*30))
n = int(.5 * SR); t = np.arange(n) / SR
save("shimmer", sum(np.sin(2*np.pi*f*t) for f in (1760, 2217, 2637, 3520)) * env(n, .05, .25) * .5)
n = int(.22 * SR); t = np.arange(n) / SR
save("glitch", np.sign(np.sin(2*np.pi*(180 + 900*rng.random(n))*t)) * (rng.random(n) > .35) * np.exp(-t*12) + .4*rng.standard_normal(n)*np.exp(-t*20))
n = int(.5 * SR); t = np.arange(n) / SR
save("paper", bandsweep(n, 1800, 4200, .4) * (0.5 + 0.5*np.abs(np.sin(2*np.pi*9*t))) * np.sin(np.linspace(0, np.pi, n)))
n = int(.05 * SR); t = np.arange(n) / SR
save("keyclick", (np.sin(2*np.pi*1900*t) + .7*rng.standard_normal(n)) * np.exp(-t*220))

# ---- meme / Gen Z kit ----
n = int(1.6 * SR); t = np.arange(n) / SR                              # deep cinematic 'boom'
f = 38 + 90 * np.exp(-t * 9); ph = 2 * np.pi * np.cumsum(f) / SR
b = np.tanh(2.2 * (np.sin(ph) + .35 * np.sin(2 * ph))) * np.exp(-t * 2.2) + .25 * rng.standard_normal(n) * np.exp(-t * 40)
save("boom", b)
n = int(.55 * SR); t = np.arange(n) / SR                              # record scratch (back-and-forth)
sp = np.interp(t, [0, .12, .24, .36, .55], [0, 1, -.6, 1.1, .2]); f = 300 + 1400 * np.abs(np.gradient(sp, t)) / 9
ph = 2 * np.pi * np.cumsum(f) / SR; sc = (2 * ((ph / (2 * np.pi)) % 1) - 1) * .6 + .5 * rng.standard_normal(n)
save("scratch", sc * np.abs(np.gradient(sp, t)) / 9 * np.sin(np.linspace(0, np.pi, n)) ** .4)
n = int(1.0 * SR); t = np.arange(n) / SR                              # bright 'ding'
save("ding", sum(a * np.sin(2 * np.pi * 1318.5 * r * t) * np.exp(-t * d) for r, a, d in ((1, 1, 3.5), (2.76, .45, 6), (5.4, .25, 9), (2, .3, 5))))
n = int(.6 * SR); t = np.arange(n) / SR                               # cartoon 'boing'
f = 180 + 140 * t / t[-1] + 60 * np.sin(2 * np.pi * 14 * t) * np.exp(-t * 4); ph = 2 * np.pi * np.cumsum(f) / SR
save("boing", (np.sin(ph) + .3 * np.sin(2 * ph)) * np.exp(-t * 5) * np.minimum(t / .01, 1))
n = int(.25 * SR); t = np.arange(n) / SR; sh = np.zeros(n)            # camera shutter (two clacks)
for o in (0, int(.07 * SR)):
    m = n - o; tt = np.arange(m) / SR; sh[o:] += (rng.standard_normal(m) + .6 * np.sin(2 * np.pi * 2200 * tt)) * np.exp(-tt * 90)
save("shutter", sh)
n = int(.22 * SR); save("swish", bandsweep(n, 1200, 9000, .3) * np.sin(np.linspace(0, np.pi, n)) ** 3)
x = np.zeros(int(2.2 * SR))                                            # sad trombone 'wah wah wah waaah'
for i, (m, d) in enumerate(((58, .38), (57, .38), (56, .38), (55, 1.0))):
    i0 = int(i * .4 * SR); n = int(d * SR); tt = np.arange(n) / SR
    f = 440 * 2 ** ((m - 69) / 12) * (1 + (.018 * np.sin(2 * np.pi * 6 * tt) * np.clip((tt - .25) / .2, 0, 1) if d > .5 else 0))
    ph = 2 * np.pi * np.cumsum(f) / SR; sawv = sum(np.sin(k * ph) / k for k in range(1, 12))
    ev = np.minimum(tt / .04, 1) * np.clip((d - tt) / .12, 0, 1); x[i0:i0 + n] += np.tanh(1.5 * sawv) * ev * (.85 if d < .5 else 1)
save("sad_trombone", x)
n = int(.35 * SR); t = np.arange(n) / SR                              # bass-y 'thud' for sticker slams
save("thud", np.sin(2 * np.pi * (60 + 120 * np.exp(-t * 25)) * t) * np.exp(-t * 11) + .3 * rng.standard_normal(n) * np.exp(-t * 60))
print("sfx:", sorted(os.listdir(out)))
