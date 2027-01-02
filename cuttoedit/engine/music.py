# Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
# Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
# copy, redistribute, sell or publish modified versions of this code without written permission.
"""Original 'mysterious science' score, synthesised and arranged to the edit's structure.
D minor, 96 BPM: sub drone + dark detuned pad, a ticking clock, a pulsing arpeggio with echoes,
a heartbeat kick during the big reveals, and a lift into a brighter chord on the punchline.
usage: python3 music.py plan.json duration out.wav"""
import sys, json, numpy as np, wave
plan = json.load(open(sys.argv[1])); DUR = float(sys.argv[2]); OUT = sys.argv[3]
SR = 48000; N = int(DUR * SR); t = np.arange(N) / SR
BPM = float(plan.get('music_bpm', 96)); beat = 60 / BPM; rng = np.random.default_rng(1)
cards = [(c["t0"], c["t1"]) for c in plan.get("cards", [])]
relief = plan.get("music_relief_at", DUR - 5)              # punchline: tension drops, chord brightens
def in_card(x): return any(a - 0.3 <= x <= b for a, b in cards)
hz = lambda m: 440 * 2 ** ((m - 69) / 12)

def lowpass(x, fc):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(X / np.sqrt(1 + (f / fc) ** 4), len(x))
def reverb(x, secs=2.8, mix=0.35):
    n = int(secs * SR); ir = rng.standard_normal(n) * np.exp(-np.arange(n) / (SR * secs / 6.5))
    ir = lowpass(ir, 5000); ir /= np.sqrt(np.sum(ir ** 2))
    L = len(x) + n; F = 1 << (L - 1).bit_length()
    wet = np.fft.irfft(np.fft.rfft(x, F) * np.fft.rfft(ir, F), F)[:len(x)]
    return (1 - mix) * x + mix * wet
def saw(f, ph=0):  # band-limited-ish saw via a few harmonics
    return sum(np.sin(2 * np.pi * f * k * t + ph * k) / k for k in range(1, 9))


# ================= 'hype': half-time trap beat for fast Gen Z edits =================
if plan.get("music_mood") == "hype":
    BPM = float(plan.get("music_bpm", 140)); beat = 60 / BPM; bar = 4 * beat
    relief = plan.get("music_relief_at", DUR + 1)
    drops = [(d["t0"], d["t1"]) for d in plan.get("music_drops", [])] + [(relief, DUR + 1)]
    live = lambda x: not any(a <= x < b for a, b in drops)
    def hit_at(buf, x, sig):
        i0 = int(x * SR)
        if i0 >= N or i0 < 0: return
        i1 = min(N, i0 + len(sig)); buf[i0:i1] += sig[:i1 - i0]
    tt = lambda d: np.arange(int(d * SR)) / SR
    a = tt(.5); KICK = np.sin(2 * np.pi * (48 + 110 * np.exp(-a * 32)) * a) * np.exp(-a * 7)
    a = tt(.25); SNARE = (rng.standard_normal(len(a)) * .8 + .5 * np.sin(2 * np.pi * 190 * a)) * np.exp(-a * 16)
    CLAP = sum(np.roll(rng.standard_normal(len(a)) * np.exp(-a * 30), int(o * SR)) for o in (0, .008, .017)) * .6
    a = tt(.05); HAT = rng.standard_normal(len(a)) * np.exp(-a * 110)
    prog = [45, 41, 48, 43]                                    # Am - F - C - G roots (minor, catchy)
    chords = [[57, 60, 64], [53, 57, 60], [55, 60, 64], [55, 59, 62]]
    kick = np.zeros(N); snr = np.zeros(N); hat = np.zeros(N); bass = np.zeros(N); bell = np.zeros(N); pad = np.zeros(N)
    nb = int(DUR / bar) + 2
    for bi in range(nb):
        b0 = bi * bar; root = prog[bi % 4]
        for off in (0, 1.5 * beat, 2.75 * beat if bi % 2 else 3.5 * beat):          # bouncy kick pattern
            x = b0 + off
            if live(x): hit_at(kick, x, KICK)
        x = b0 + 2 * beat
        if live(x): hit_at(snr, x, SNARE + CLAP)
        for i in range(8):                                                           # 8th hats + rolls
            x = b0 + i * beat / 2
            if not live(x): continue
            if i == 7 and bi % 2:                                                    # 1/32 roll into next bar
                for r in range(4): hit_at(hat, x + r * beat / 8, HAT * (.5 + .12 * r))
            elif i in (3,) and bi % 4 == 3:
                for r in range(3): hit_at(hat, x + r * beat / 6, HAT * .7)
            else: hit_at(hat, x, HAT * (1 if i % 2 == 0 else .6))
        x = b0                                                                       # 808 with long tail
        if live(x):
            a = tt(bar * .95); f = hz(root - 12) * (1 + .5 * np.exp(-a * 30))
            ph = 2 * np.pi * np.cumsum(f) / SR; sub = np.tanh(1.8 * np.sin(ph)) * np.exp(-a * 1.1)
            cut = int(min(bar * .95, max(0.05, min([d0 - x for d0, _ in drops if d0 > x] + [9]))) * SR)
            sub[cut:] = 0; hit_at(bass, x, sub)
        for j, m in enumerate([0, 2, 1, 2, 0, 1, 2, 1]):                             # plucky bell hook
            x = b0 + j * beat / 2
            ch = chords[bi % 4]; f = hz(ch[m] + 12); a = tt(.35)
            hit_at(bell, x, (np.sin(2 * np.pi * f * a) + .4 * np.sin(2 * np.pi * 3 * f * a) * np.exp(-a * 20)) * np.exp(-a * 9) * (1 if live(x) else .0))
        i0 = int(b0 * SR); i1 = min(N, int((b0 + bar + .3) * SR))
        if i0 < N:
            a = t[i0:i1] - b0; ev = np.clip(a / .2, 0, 1) * np.clip((bar + .3 - a) / .3, 0, 1)
            for m in chords[bi % 4]: pad[i0:i1] += ev * (np.sin(2 * np.pi * hz(m) * t[i0:i1]) + .5 * np.sin(2 * np.pi * hz(m) * 1.005 * t[i0:i1]))
    pad = lowpass(pad, 1400)
    # after the relief the pad goes muffled and sad (lowpassed + quieter); before it, tight and bright
    rel = np.clip((t - relief) / .15, 0, 1)
    pad = pad * (1 - rel) + lowpass(pad, 500) * rel * .6
    hat = hat - lowpass(hat, 7000)
    mix = 1.0 * kick + .55 * snr + .32 * hat + .75 * bass + .30 * bell + .22 * pad
    mix = reverb(mix, 1.2, .12)
    fade = np.clip(t / .05, 0, 1) * np.clip((DUR - t) / .8, 0, 1)
    mix = mix * fade; mix = mix / np.abs(mix).max() * .85
    st = np.stack([mix, np.roll(mix, int(.008 * SR))], 1)
    with wave.open(OUT, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((st * 32767).astype(np.int16).tobytes())
    print("music written (hype)", OUT, round(DUR, 2), "s; beat drops out at", relief); sys.exit(0)

# ---- intensity curve: low on speech, up inside cards, lifted at the punchline
inten = np.full(N, 0.35)
for a, b in cards:
    i0, i1 = int(max(0, a - .4) * SR), int(min(DUR, b) * SR); ramp = np.clip((t[i0:i1] - (a - .4)) / .8, 0, 1)
    inten[i0:i1] = np.maximum(inten[i0:i1], 0.35 + 0.65 * ramp)
M = int(.3 * SR); run = np.concatenate([np.zeros(M), np.cumsum(inten)]); run = np.concatenate([run, np.full(M, run[-1])])   # the average of .3 s around every sample;
k = np.arange(N) + M + (M - 1) // 2; inten = (run[k] - run[k - M]) / M                                                   # the same as np.convolve(..., "same"), which took a minute

# ---- chord progression (2 bars each): Dm(add9) - Bbmaj7 - Gm9 - A7sus ; brighter Fmaj7 / Bb at the relief
MOOD = plan.get("music_mood", "mysterious")
prog = [[50, 57, 60, 64, 65], [46, 53, 57, 62, 65], [43, 50, 57, 58, 62], [45, 52, 57, 59, 62]]
if MOOD == "uplifting": prog = [[48, 55, 60, 64, 67], [45, 52, 57, 60, 64], [41, 48, 57, 60, 65], [43, 50, 55, 59, 62]]
if MOOD == "tense": prog = [[50, 57, 60, 63, 65], [51, 58, 62, 65, 67], [50, 56, 60, 63, 65], [49, 56, 59, 64, 65]]
if MOOD == "melancholic": prog = [[45, 52, 57, 60, 64], [41, 48, 57, 60, 65], [48, 55, 60, 64, 67], [43, 50, 55, 59, 62]]
if MOOD == "lofi": prog = [[50, 57, 60, 64, 65], [43, 50, 57, 59, 62], [48, 55, 59, 62, 64], [45, 52, 55, 59, 62]]
if MOOD == "premium": prog = [[41, 48, 57, 60, 64], [43, 50, 58, 62, 65], [45, 52, 57, 60, 64], [46, 53, 57, 62, 65]]
if MOOD == "electronic": prog = [[45, 52, 57, 60, 64], [45, 52, 57, 59, 64], [41, 48, 57, 60, 65], [43, 50, 55, 59, 62]]
if MOOD == "documentary": prog = [[43, 50, 55, 59, 62], [40, 47, 55, 59, 64], [45, 52, 57, 60, 64], [42, 50, 54, 57, 62]]
FEEL = {  # arp, ticks, heartbeat kick, four-on-floor, swing hats, arp speed (notes per beat)
  "mysterious": (1, 1, 1, 0, 0, 2), "tense": (1, 1, 1, 0, 0, 2), "uplifting": (1, 0, 0, 0, 0, 2),
  "melancholic": (1, 0, 0, 0, 0, 1), "lofi": (1, 0, 0, 0, 1, 1), "premium": (1, 0, 0, 0, 0, 2),
  "electronic": (1, 1, 0, 1, 0, 4), "documentary": (1, 0, 0, 0, 0, 1)}.get(MOOD, (1, 1, 1, 0, 0, 2))
bright = [[41, 48, 57, 60, 64], [46, 53, 58, 62, 69]]
bar = 4 * beat
pad = np.zeros(N); drone = np.zeros(N)
for ci in range(int(DUR / (2 * bar)) + 1):
    s0 = ci * 2 * bar
    ch = prog[ci % 4] if s0 < relief else bright[ci % 2]
    i0 = int(s0 * SR); i1 = min(N, int((s0 + 2 * bar + 1.2) * SR))
    if i0 >= N: break
    tt = t[i0:i1] - s0; env = np.clip(tt / 1.5, 0, 1) * np.clip((2 * bar + 1.2 - tt) / 1.2, 0, 1)
    for m in ch:
        f = hz(m + 12)
        pad[i0:i1] += env * (np.sin(2 * np.pi * f * t[i0:i1]) * .5 + np.sin(2 * np.pi * f * 1.004 * t[i0:i1] + 1) * .5
                             + .18 * np.sin(2 * np.pi * f * 2.002 * t[i0:i1]))
    drone[i0:i1] += env * np.sin(2 * np.pi * hz(ch[0] - 12) * t[i0:i1])
pad = lowpass(pad * (0.6 + 0.4 * np.sin(2 * np.pi * t / 9)), 2200)
drone = drone + 0.3 * np.sin(2 * np.pi * hz(26) * t) * (t < relief)   # D1 sub under the tension

# ---- arpeggio: 8th notes, plucked, with ping-pong echoes
arp = np.zeros(N); step = beat / FEEL[5]; pattern = [0, 3, 2, 4, 1, 3, 2, 4]
k = 0; x = 2.0
while x < DUR - .2:
    ci = int(x / (2 * bar)); ch = prog[ci % 4] if x < relief else bright[ci % 2]
    m = ch[pattern[k % 8] % len(ch)] + 24; f = hz(m); i0 = int(x * SR); n = int(.5 * SR); i1 = min(N, i0 + n)
    tt = np.arange(i1 - i0) / SR
    note = (np.sin(2 * np.pi * f * tt) + .3 * np.sin(2 * np.pi * 2 * f * tt)) * np.exp(-tt * 9)
    arp[i0:i1] += note * (0.5 + 0.5 * inten[i0]) * (1.25 if in_card(x) else 0.8)
    k += 1; x += step
echo = np.zeros(N); d = int(beat * .75 * SR)
for r in range(1, 4): echo[d * r:] += arp[:-d * r] * (0.45 ** r)
arp = lowpass(arp + echo, 4500)

# ---- clock ticks (16ths, accented on beats) - the 'science' texture
tick = np.zeros(N); x = 0.0; i = 0
while x < DUR:
    i0 = int(x * SR); n = int(.03 * SR); i1 = min(N, i0 + n); tt = np.arange(i1 - i0) / SR
    amp = (1.0 if i % 4 == 0 else .45) * (0.0 if x >= relief else 1.0) * FEEL[1]
    tick[i0:i1] += amp * rng.standard_normal(i1 - i0) * np.exp(-tt * 260)
    x += beat / 4; i += 1
tick = tick - lowpass(tick, 6000)

# ---- heartbeat kick inside the big reveal cards
kick = np.zeros(N); x = 0.0
while x < DUR:
    for off, a in ((0, 1.0), (beat * .45, .6)):
        y = x + off
        if in_card(y) and y < relief and FEEL[2]:
            i0 = int(y * SR); n = int(.5 * SR); i1 = min(N, i0 + n); tt = np.arange(i1 - i0) / SR
            kick[i0:i1] += a * np.sin(2 * np.pi * (45 + 70 * np.exp(-tt * 30)) * tt) * np.exp(-tt * 7)
    x += 2 * beat

# ---- shimmer swell on the punchline
sh = np.zeros(N); i0 = int(relief * SR)
if i0 < N:
    tt = t[i0:] - relief
    sh[i0:] = sum(np.sin(2 * np.pi * hz(m) * tt) for m in (81, 84, 88, 93)) * np.clip(tt / 1.5, 0, 1) * 0.25

# four-on-the-floor (electronic) and lazy swung hats (lofi)
groove = np.zeros(N); x = 0.0; i = 0
while x < DUR - .1:
    i0 = int(x * SR)
    if FEEL[3]:
        n = int(.3 * SR); i1 = min(N, i0 + n); tt = np.arange(i1 - i0) / SR
        groove[i0:i1] += .8 * np.sin(2 * np.pi * (50 + 80 * np.exp(-tt * 35)) * tt) * np.exp(-tt * 9)
    if FEEL[4]:
        for off in (0, beat * .66):
            j0 = int((x + off) * SR); n = int(.04 * SR); j1 = min(N, j0 + n)
            if j0 < N: groove[j0:j1] += .18 * rng.standard_normal(j1 - j0) * np.exp(-np.arange(j1 - j0) / SR * 160)
    x += beat; i += 1
mix = (0.42 * groove + 0.55 * pad * (0.7 + 0.5 * inten) + 0.55 * drone + 0.42 * arp + 0.10 * tick * (0.6 + 0.6 * inten)
       + 0.65 * kick + sh)
mix = reverb(mix, 2.8, 0.32)
fade = np.clip(t / 1.0, 0, 1) * np.clip((DUR - t) / 1.2, 0, 1)
mix = mix * fade; mix = mix / np.abs(mix).max() * 0.85
st = np.stack([mix, np.roll(mix, int(.012 * SR))], 1)   # slight stereo width
with wave.open(OUT, "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((st * 32767).astype(np.int16).tobytes())
print("music written", OUT, round(DUR, 2), "s; relief at", relief)
