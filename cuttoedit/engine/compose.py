"""Step 3: render the Layercut edit.
usage: python3 compose.py work/cut.mp4 plan.json out.mp4 [start_s end_s]
Layers per frame: graded footage -> 'back' graphics -> person cut-out -> dot grid -> 'front' graphics/cards,
then whip-blur transitions, punch-in zooms, and an audio mix of voice + SFX."""
from cuttoedit.env import ffmpeg as _ff, duration as _dur, HOME as _HOME, PARAKEET_DIR as _PK, SEG_MODEL as _SEG, SFX as _SFXDIR, chrome as _chrome
FF = _ff()
import sys, json, subprocess, numpy as np, cv2, os
from playwright.sync_api import sync_playwright
from ai_edge_litert.interpreter import Interpreter

HERE = os.path.dirname(os.path.abspath(__file__))
SEG = str(_SEG)
W, H, FPS = 1080, 1920, 30
src, plan_path, out = sys.argv[1:4]
plan = json.load(open(plan_path))
dur = _dur(src)
T0 = float(sys.argv[4]) if len(sys.argv) > 4 else 0.0
T1 = float(sys.argv[5]) if len(sys.argv) > 5 else dur

# ---------- segmentation ----------
it = Interpreter(model_path=SEG); it.allocate_tensors()
I, O = it.get_input_details()[0], it.get_output_details()[0]
def person_mask(rgb):
    x = cv2.resize(rgb, (256, 256)).astype(np.float32) / 255.
    it.set_tensor(I["index"], x[None]); it.invoke()
    return cv2.resize(it.get_tensor(O["index"])[0, ..., 0], (rgb.shape[1], rgb.shape[0]))

# ---------- look ----------
LOOKS = {  # (contrast, saturation, (B,G,R) gains, black lift, shadow tint BGR)
    "warm":          (1.06, 1.08, (0.88, 1.00, 1.07), 0.035, (0, 0, 0)),
    "teal_orange":   (1.06, 1.08, (0.95, 1.00, 1.04), 0.035, (0.06, 0.015, -0.02)),
    "film_warm":     (1.14, 0.95, (0.78, 0.96, 1.14), 0.03, (-0.02, 0.0, 0.03)),
    "lens_pop":      (1.10, 1.18, (0.96, 1.02, 1.03), 0.02,  (0.05, 0.03, -0.02)),
    "clean":         (1.03, 1.04, (0.99, 1.00, 1.01), 0.01,  (0, 0, 0)),
    "burgundy":      (1.09, 1.05, (0.93, 0.92, 1.09), 0.02,  (0.0, -0.01, 0.03)),
    "dark_contrast": (1.16, 0.92, (1.03, 1.00, 0.96), -0.03, (0.03, 0.01, 0.0)),
}
_VIG = {}
def vignette_map(h, w):
    key = (h, w)
    if key not in _VIG:
        v = plan.get("vignette") or {"shape": "soft", "strength": 0.28}
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        if v.get("shape") == "none": m = np.ones((h, w), np.float32)
        elif v.get("shape") == "tunnel":
            d = ((xx - w / 2) / (w * .56)) ** 2 + ((yy - h * .47) / (h * .52)) ** 2
            e = np.clip((d - .55) / .6, 0, 1); m = 1 - v.get("strength", .85) * (e * e * (3 - 2 * e))
        else:
            m = 1 - v.get("strength", .28) * (((xx - w / 2) / (w / 1.4)) ** 2 + ((yy - h / 2.2) / (h / 1.3)) ** 2)
        _VIG[key] = np.clip(m, 0, 1)[..., None]
    return _VIG[key]

def grade(bgr):
    f = bgr.astype(np.float32) / 255.
    con, sat, gains, lift, tint = LOOKS.get(plan.get("look", "warm"), LOOKS["warm"])
    f = f * (1 - abs(lift) * 2) + max(lift, 0)
    if lift < 0: f = np.clip(f + lift, 0, 1)
    f = np.clip((f - .5) * con + .5, 0, 1)
    lum0 = f.mean(2, keepdims=True); sh = np.clip(1 - lum0 * 1.6, 0, 1)
    f = f + sh * np.array(tint, np.float32)
    f = f * np.array(gains, np.float32)
    lum = f.mean(2, keepdims=True); f = lum + (f - lum) * sat
    if (plan.get("vignette") or {}).get("shape") != "tunnel": f = f * vignette_map(*f.shape[:2])
    return np.clip(f, 0, 1)

_PAPER = {}
def paper_canvas(h, w):
    if "c" not in _PAPER:
        col = (plan.get("layout") or {}).get("paper", "#f4ebe3").lstrip("#")
        rgb = np.array([int(col[i:i + 2], 16) for i in (4, 2, 0)], np.float32) / 255.
        noise = cv2.GaussianBlur(np.random.default_rng(3).normal(0, 1, (h, w)).astype(np.float32), (0, 0), 1.2) * 0.012
        _PAPER["c"] = np.clip(np.ones((h, w, 3), np.float32) * rgb + noise[..., None], 0, 1)
    return _PAPER["c"].copy()

def _segs():
    L = dict(plan.get("layout") or {}); out = []
    for sg in plan.get("layout_segments", []): d = dict(L); d.update(sg); out.append(d)
    return L, out

def _card_pose(L):
    side = L.get("side", "right")
    dx = {"right": .74, "left": .27, "center": .5}.get(side, .5); dr = {"right": 4, "left": -4, "center": -1.5}.get(side, 0)
    return np.array([L.get("x", dx), L.get("y", .45), L.get("rot", dr)], np.float32)

def layout_at(t):
    """Current layout plus a pose that glides (0.5 s) from the previous segment's pose - deterministic in t."""
    L, segs = _segs(); cur = None; prev = None
    for i, sg in enumerate(segs):
        if sg["t0"] <= t < sg["t1"]: cur = sg; prev = segs[i - 1] if i else None
    if not cur: return L, _card_pose(L)
    pose = _card_pose(cur)
    if prev is not None:
        k = min(1.0, max(0.0, (t - cur["t0"]) / .5)); k = 1 - (1 - k) ** 3
        pose = _card_pose(prev) + (pose - _card_pose(prev)) * k
    return cur, pose

_prev_card = {}
def photo_card(g, t):
    """Notebook layout: footage as a rounded, tilted photo card on paper."""
    h, w = g.shape[:2]; L, cur = layout_at(t); canvas = paper_canvas(h, w)
    cw = int(w * L.get("w", .40)); ch = int(cw * L.get("aspect", 1.25))
    src_h, src_w = g.shape[:2]; crop_h = int(src_w * L.get("aspect", 1.25)); y0 = int(src_h * L.get("crop_top", .12))
    crop = g[y0:y0 + crop_h] if y0 + crop_h <= src_h else g[-crop_h:]
    card = cv2.resize(crop, (cw, ch), interpolation=cv2.INTER_AREA)
    cur = np.array([cur[0] * w, cur[1] * h, cur[2]], np.float32)
    r = int(cw * .07); mask = np.zeros((ch, cw), np.float32)
    cv2.rectangle(mask, (r, 0), (cw - r, ch), 1, -1); cv2.rectangle(mask, (0, r), (cw, ch - r), 1, -1)
    for cx, cy in ((r, r), (cw - r, r), (r, ch - r), (cw - r, ch - r)): cv2.circle(mask, (cx, cy), r, 1, -1, cv2.LINE_AA)
    M = cv2.getRotationMatrix2D((cw / 2, ch / 2), -float(cur[2]), 1.0); M[0, 2] += cur[0] - cw / 2; M[1, 2] += cur[1] - ch / 2
    wc = cv2.warpAffine(card, M, (w, h), flags=cv2.INTER_LINEAR); wm = cv2.warpAffine(mask, M, (w, h), flags=cv2.INTER_LINEAR)[..., None]
    sh = cv2.GaussianBlur(np.roll(np.roll(wm[..., 0], 18, 0), 6, 1), (0, 0), 16)[..., None] * .35
    canvas = canvas * (1 - sh)
    return canvas * (1 - wm) + wc * wm

_RRM = {}
def _rounded(cw, ch, r):
    key = (cw, ch, r)
    if key not in _RRM:
        m = np.zeros((ch, cw), np.float32)
        cv2.rectangle(m, (r, 0), (cw - r, ch), 1, -1); cv2.rectangle(m, (0, r), (cw, ch - r), 1, -1)
        for cx, cy in ((r, r), (cw - r, r), (r, ch - r), (cw - r, ch - r)): cv2.circle(m, (cx, cy), r, 1, -1, cv2.LINE_AA)
        _RRM[key] = m[..., None]
    return _RRM[key]

def shrink_at(g, t):
    """'Zoom out to reveal': the footage glides into a rounded window on a dark canvas (e.g. inside an editor UI drawn
    by a back-layer overlay). plan.shrink: [{t0, t1, scale: .62, y: .40, radius: 36, bg: '#0b0b12', ease: .45}]"""
    for f in plan.get("shrink", []):
        if not (f["t0"] <= t <= f["t1"]): continue
        e = f.get("ease", .45); k = min(1, (t - f["t0"]) / e, (f["t1"] - t) / e); k = max(0, k); k = 1 - (1 - k) ** 3
        sc = 1 - (1 - f.get("scale", .62)) * k; h, w = g.shape[:2]
        cw, ch = int(w * sc) // 2 * 2, int(h * sc) // 2 * 2
        cy = h / 2 + (f.get("y", .40) * h - h / 2) * k
        col = f.get("bg", "#0b0b12").lstrip("#"); rgb = np.array([int(col[i:i + 2], 16) for i in (4, 2, 0)], np.float32) / 255.
        yy = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
        canvas = np.ones((h, w, 3), np.float32) * rgb * (1.25 - .45 * yy)
        card = cv2.resize(g, (cw, ch), interpolation=cv2.INTER_AREA)
        m = _rounded(cw, ch, max(1, int(f.get("radius", 36) * k)))
        x0, y0 = int(w / 2 - cw / 2), int(cy - ch / 2)
        sh = np.zeros((h, w), np.float32); sh[max(0, y0 + 24):y0 + ch + 24, max(0, x0):x0 + cw] = .55 * k
        sh = cv2.GaussianBlur(sh, (0, 0), 30)[..., None]; canvas = canvas * (1 - sh)
        ys, ye = max(0, y0), min(h, y0 + ch); xs, xe = max(0, x0), min(w, x0 + cw)
        mm = m[ys - y0:ye - y0, xs - x0:xe - x0]
        canvas[ys:ye, xs:xe] = canvas[ys:ye, xs:xe] * (1 - mm) + card[ys - y0:ye - y0, xs - x0:xe - x0] * mm
        return canvas
    return None

def glitch(img, s, seed):
    if s < .05: return img
    rng = np.random.default_rng(seed); out = img.copy(); sh = int(6 + 34 * s)
    out[..., 2] = np.roll(img[..., 2], -sh, 1); out[..., 0] = np.roll(img[..., 0], sh, 1)
    for _ in range(int(3 + 8 * s)):
        y = rng.integers(0, img.shape[0] - 40); hh = rng.integers(8, 60); dx = int(rng.integers(-80, 80) * s)
        out[y:y + hh] = np.roll(out[y:y + hh], dx, 1)
    return out

def background(g, mk):
    d = plan.get("bg_dim", 0)
    if not d and not plan.get("bg_tint"): return g
    inv = np.clip(1 - mk * 1.4, 0, 1); sg = plan.get("bg_blur", 4)       # blur only background pixels (no subject halo)
    b = cv2.GaussianBlur(g * inv, (0, 0), sg) / (cv2.GaussianBlur(inv, (0, 0), sg)[..., None] + 1e-4)
    lum = b.mean(2, keepdims=True); b = lum + (b - lum) * 0.45            # desaturate
    b = b * (1 - d); b[..., 0] *= 1.10; b[..., 2] *= 0.92                   # darker + cooler (BGR)
    tint = plan.get("bg_tint")
    if tint:                                                                 # recolour the room (e.g. a wine-red studio)
        col = tint["color"].lstrip("#"); rgb = np.array([int(col[i:i + 2], 16) for i in (4, 2, 0)], np.float32) / 255.
        lum = b.mean(2, keepdims=True); st = tint.get("strength", .7)
        b = b * (1 - st) + np.clip(lum * 2.2, 0, 1.4) * rgb * st
    return np.clip(b, 0, 1)

def subject_grade(g):
    if not plan.get("bg_dim"): return g
    x = np.clip(g * 1.04, 0, 1); x = x * x * (3 - 2 * x) * 0.35 + x * 0.65    # gentle S-curve for punch
    x[..., 2] *= 1.03; x[..., 0] *= 0.97                                     # warm skin
    return np.clip(x, 0, 1)

def zoom_at(t):
    z = 1.0
    for p in plan.get("punch", []):
        if p["t0"] <= t <= p["t1"]:
            k = min(1, (t - p["t0"]) / max(1e-3, p.get("ease", 0.12)))  # fast punch in (ease 0 = hard cut zoom), hold
            if p.get("drift"): k = k + p["drift"] * (t - p["t0"])   # slow push while held
            z = max(z, 1 + (p.get("scale", 1.07) - 1) * k)
    return z

def fx_footage(g, t):
    """Black & white on the footage only, so stickers and captions keep their colour on top."""
    for f in plan.get("fx", []):
        if f.get("type") == "bw" and f.get("layer", "footage") == "footage" and f["t0"] <= t <= f.get("t1", f["t0"] + .12):
            lum = (g * np.array([.114, .587, .299], np.float32)).sum(2, keepdims=True)
            lum = np.clip((lum - .5) * f.get("contrast", 1.25) + .5, 0, 1); ramp = min(1, (t - f["t0"]) / .06)
            g = g * (1 - ramp) + lum * ramp
    return g

def fx_post(comp, t, fi):
    """Gen Z finishing fx: white flash frames, black & white 'sad' moments, RGB split hits."""
    for f in plan.get("fx", []):
        a, b, ty = f["t0"], f.get("t1", f["t0"] + .12), f.get("type", "flash")
        if not (a <= t <= b): continue
        k = (t - a) / max(.001, b - a)
        if ty == "flash": comp = comp + (1 - comp) * f.get("strength", .85) * (1 - k) ** 2
        elif ty == "bw" and f.get("layer") == "all":
            lum = (comp * np.array([.114, .587, .299], np.float32)).sum(2, keepdims=True)
            lum = np.clip((lum - .5) * f.get("contrast", 1.25) + .5, 0, 1); ramp = min(1, (t - a) / .06)
            comp = comp * (1 - ramp) + lum * ramp
        elif ty == "rgb": comp = glitch(comp, f.get("strength", .6) * (1 - k * .5), fi)
        elif ty == "invert": comp = 1 - comp
    if plan.get("transition_style") == "flash":
        for bd in boundaries():
            q = t - bd
            if 0 <= q < .1: comp = comp + (1 - comp) * .7 * (1 - q / .1) ** 2
    return np.clip(comp, 0, 1)

def shake_at(t):
    dx = dy = 0.0
    for sk in plan.get("shake", []):
        q = t - sk["t"]
        if 0 <= q < 0.4:
            a = sk.get("amp", 14) * np.exp(-q * 9)
            dx += a * np.sin(q * 95); dy += a * np.cos(q * 77)
    return dx, dy

def transform(img, z, cy=0.38, dx=0.0, dy=0.0):
    if z == 1.0 and dx == 0 and dy == 0: return img
    h, w = img.shape[:2]; M = cv2.getRotationMatrix2D((w / 2, h * cy), 0, z); M[0, 2] += dx; M[1, 2] += dy
    return cv2.warpAffine(img, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

def boundaries():
    return [b for c in plan.get("cards", []) + plan.get("broll", []) for b in (c["t0"], c["t1"])]

# ---------- the user's own stock footage / photos (b-roll) ----------
_BR = {}
IMG_EXT = (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif")
def _cover(img, w, h):
    ih, iw = img.shape[:2]; s = max(w / iw, h / ih); r = cv2.resize(img, (int(iw * s + .5), int(ih * s + .5)), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)
    y0, x0 = (r.shape[0] - h) // 2, (r.shape[1] - w) // 2; return r[y0:y0 + h, x0:x0 + w]
def broll_at(t):
    """(frame BGR 1080x1920 uint8, spec) of the b-roll covering time t, or (None, None)."""
    for i, b in enumerate(plan.get("broll", [])):
        if not (b["t0"] <= t < b["t1"]): continue
        src = b["src"]; st = _BR.setdefault(i, {})
        k = (t - b["t0"]) / max(.01, b["t1"] - b["t0"])
        if src.lower().endswith(IMG_EXT):
            if "img" not in st: st["img"] = cv2.imread(src)
            if st["img"] is None: return None, None
            fr = st["img"]
        else:
            if "cap" not in st: st["cap"] = cv2.VideoCapture(src); st["fps"] = st["cap"].get(5) or 30; st["n"] = int(st["cap"].get(7)) or 1; st["last"] = -9
            fi_ = int((b.get("start", 0) + (t - b["t0"]) * b.get("speed", 1)) * st["fps"]) % st["n"]
            if fi_ != st["last"] + 1: st["cap"].set(cv2.CAP_PROP_POS_FRAMES, fi_)
            ok, fr = st["cap"].read(); st["last"] = fi_
            if not ok: return None, None
            st["frame"] = fr
        fr = _cover(fr, W, H); z = 1 + (b.get("zoom", 1.08) - 1) * k       # slow Ken Burns push
        return transform(fr, z, .5, b.get("pan", 0) * k * 60, 0), b
    return None, None

def whip_strength(t):
    if plan.get("transition_style", "whip") not in ("whip", "paper"): return 0.0
    s = 0.0
    for c in plan.get("cards", []):
        for b in (c["t0"], c["t1"]):
            s = max(s, max(0, 1 - abs(t - b) / 0.2))
    for b in plan.get("blur_pops", []):
        s = max(s, 0.6 * max(0, 1 - abs(t - b) / 0.12))
    return s

def motion_blur(img, s):
    if s < 0.05: return img
    k = int(9 + s * 120) | 1
    ker = np.zeros((k, k), np.float32); ker[k // 2, :] = 1 / k
    out = cv2.filter2D(img, -1, ker)
    return transform(out, 1 + 0.06 * s)

dot = np.zeros((H, W), np.float32)
dot[7::14, 7::14] = 1; dot = cv2.GaussianBlur(dot, (0, 0), 1.0); dot = dot / dot.max() * 0.10

# ---------- render ----------
cap = cv2.VideoCapture(src)
STILLS = [float(x) for x in os.environ.get("CUTTOEDIT_STILLS", "").split(",") if x.strip()]
start_f, end_f = int(T0 * FPS), int(T1 * FPS)
if STILLS: os.makedirs(out, exist_ok=True)
cap.set(cv2.CAP_PROP_POS_FRAMES, start_f)
tmpv = out + ".video.mp4"
REUSE = os.environ.get("REUSE_VIDEO")
if REUSE:
    subprocess.run([FF, "-v", "error", "-y", "-i", REUSE, "-an", "-c:v", "copy", tmpv], check=True)
enc = None if (REUSE or STILLS) else subprocess.Popen([FF, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS),
                        "-i", "-", "-c:v", "libx264", "-crf", "17", "-preset", "veryfast", "-pix_fmt", "yuv420p", tmpv],
                       stdin=subprocess.PIPE)
prev_m = None
from contextlib import nullcontext
with (nullcontext() if REUSE else sync_playwright()) as pw:
  if not REUSE:
    br = pw.chromium.launch(executable_path=_chrome(), args=["--force-color-profile=srgb","--disable-sync","--no-first-run","--disable-background-networking","--disable-component-update"])
    pg = br.new_page(viewport={"width": W, "height": H})
    pg.goto((__import__("pathlib").Path(HERE) / "templates" / plan.get("renderer", "stellar.html")).as_uri()); pg.wait_for_timeout(300)
    ufd = _HOME / "fonts"
    if ufd.is_dir():
        faces = "".join(f"@font-face{{font-family:'{f.stem}';src:url('{f.as_uri()}')}}" for f in ufd.iterdir() if f.suffix.lower() in (".ttf", ".otf", ".woff", ".woff2"))
        if faces: pg.add_style_tag(content=faces)
    pg.evaluate("() => document.fonts.ready"); pg.wait_for_timeout(200)
    pg.evaluate("p=>{window.PLAN=p}", plan)
    def layer(t, name):
        pg.evaluate("([t,l])=>window.render(window.PLAN,t,l)", [t, name])
        png = pg.screenshot(omit_background=True, type="png")
        a = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_UNCHANGED).astype(np.float32) / 255.
        if a.ndim == 2: a = cv2.cvtColor(a, cv2.COLOR_GRAY2BGR)
        if a.shape[2] == 3: return a, np.ones(a.shape[:2] + (1,), np.float32)
        return a[..., :3], a[..., 3:4]
    frame_ids = [int(round(x * FPS)) for x in STILLS] if STILLS else range(start_f, end_f); si = 0
    for fi in frame_ids:
        if STILLS: cap.set(cv2.CAP_PROP_POS_FRAMES, fi); prev_m = None
        ok, fr = cap.read()
        if not ok: break
        t = fi / FPS
        fr = cv2.resize(fr, (W, H), interpolation=cv2.INTER_CUBIC)
        fr = transform(fr, zoom_at(t))
        g = fx_footage(grade(fr), t)
        m = person_mask(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB))
        m = m if prev_m is None else 0.6 * m + 0.4 * prev_m; prev_m = m   # temporal smoothing
        mk = cv2.GaussianBlur(np.clip((m - .4) / .25, 0, 1), (0, 0), 1.6)[..., None]
        bc, ba = layer(t, "back")
        in_card = any(c["t0"] <= t <= c["t1"] for c in plan.get("cards", []))
        photo = (plan.get("layout") or {}).get("mode") == "photo_card" and not in_card
        bfr, bsp = broll_at(t)
        shr = shrink_at(g, t)
        if shr is not None:
            mk = np.zeros_like(mk); g = bgd = subj = shr
        elif bfr is not None:
            bg_ = fx_footage(grade(bfr), t)
            if bsp.get("dim"): bg_ = bg_ * (1 - bsp["dim"])
            if bsp.get("speaker"): bgd = bg_; subj = subject_grade(g)                  # speaker cut out in front of the footage
            else: mk = np.zeros_like(mk); bgd = subj = bg_                             # full-screen cutaway
        elif photo:
            g = photo_card(g, t); mk = np.zeros_like(mk); bgd = subj = g          # paper collage: no room dimming
        else:
            bgd = background(g, mk); subj = subject_grade(g)
        comp = bgd * (1 - ba) + bc * ba
        comp = comp * (1 - mk) + subj * mk                    # person stays in front of 'back' graphics
        comp = np.clip(comp + dot[..., None] * (1 - mk) * (0.5 if plan.get("bg_dim") else 1), 0, 1)
        fc, fa = layer(t, "front")
        comp = comp * (1 - fa) + fc * fa
        if (plan.get("vignette") or {}).get("shape") == "tunnel" and not in_card:
            comp = comp * vignette_map(*comp.shape[:2])
        comp = motion_blur(comp, whip_strength(t))
        ts = plan.get("transition_style", "whip")
        if ts == "glitch":
            gs = max([max(0, 1 - abs(t - b) / .12) for b in boundaries() + plan.get("glitches", [])] + [0])
            comp = glitch(comp, gs, fi)
        elif ts == "fade_black":
            for b in boundaries():
                if abs(t - b) < .25: comp = comp * (abs(t - b) / .25)
        comp = fx_post(comp, t, fi)
        sx, sy = shake_at(t)
        if sx or sy: comp = transform(comp, 1.03, 0.5, sx, sy)
        if plan.get("grain"): comp = np.clip(comp + np.random.default_rng(fi).normal(0, plan["grain"], comp.shape[:2])[..., None], 0, 1)
        fo = plan.get("fade_out", 0)
        if fo and t > dur - fo: comp = comp * max(0, (dur - t) / fo)
        if STILLS:
            cv2.imwrite(os.path.join(out, f"still_{si:02d}.png"), (comp * 255).astype(np.uint8)); si += 1; continue
        enc.stdin.write((comp * 255).astype(np.uint8).tobytes())
        if fi % 60 == 0: print(f"frame {fi}/{end_f}", flush=True)
    br.close()
if enc: enc.stdin.close(); enc.wait()
if STILLS: print("stills done"); sys.exit(0)

# ---------- audio: voice chain + SFX ----------
sfx = [s for s in plan.get("sfx", []) if T0 <= s["t"] < T1]
if any(not (_SFXDIR / (s["type"] + ".wav")).exists() for s in sfx):
    subprocess.run([sys.executable, "-m", "cuttoedit.engine.sfx", str(_SFXDIR)], check=True)
args = [FF, "-v", "error", "-y", "-ss", str(T0), "-t", str(T1 - T0), "-i", src]
for s in sfx: args += ["-i", str(_SFXDIR / (s["type"] + ".wav"))]
voice = "[0:a]highpass=f=80,acompressor=threshold=-20dB:ratio=3:attack=5:release=80,volume=1.0[v]"
chains = [voice]
for i, s in enumerate(sfx):
    d = int((s["t"] - T0 - s.get("lead", 0)) * 1000)
    chains.append(f"[{i+1}:a]volume={s.get('vol', 0.35)},adelay={max(0,d)}|{max(0,d)}[s{i}]")
if plan.get("music_file"):
    args += ["-ss", str(T0), "-i", plan["music_file"]]; mi = len(sfx) + 1
    chains[0] = chains[0].replace("[v]", "[vv];[vv]asplit=2[v][key]")
    chains.append(f"[{mi}:a]volume={plan.get('music_vol', 0.2)}[m0];[m0][key]sidechaincompress=threshold=0.06:ratio=2.5:attack=40:release=500[m]")
    sfx_inputs_extra = "[m]"
elif plan.get("music"):
    import wave as _w
    SR = 48000; n = int((T1 - T0 + 1) * SR); tt = np.arange(n) / SR
    chords = [[220.0, 261.63, 329.63], [174.61, 220.0, 261.63], [196.0, 246.94, 293.66], [164.81, 207.65, 246.94]]
    pad = np.zeros(n)
    for ci in range(int((T1 - T0) / 4) + 2):
        a0 = int(ci * 4 * SR); seg = slice(a0, min(n, a0 + int(4.6 * SR)))
        ts = tt[seg] - ci * 4; envl = np.clip(ts / 1.2, 0, 1) * np.clip((4.6 - ts) / 1.2, 0, 1)
        for f0 in chords[ci % 4]:
            pad[seg] += envl * (np.sin(2*np.pi*f0*tt[seg]) + .35*np.sin(2*np.pi*f0*2.003*tt[seg]) + .2*np.sin(2*np.pi*f0/2*tt[seg]))
    pad += 0.15 * np.sin(2*np.pi*55*tt) * (0.6 + 0.4*np.sin(2*np.pi*tt/8))
    pulse = (np.sin(2*np.pi*tt*(112/60)) > 0.97).astype(float)                     # soft heartbeat tick
    pad += 0.25 * np.convolve(pulse, np.exp(-np.arange(2400)/300), "same") * np.sin(2*np.pi*90*tt)
    pad = pad / np.abs(pad).max() * 0.8
    with _w.open(out + ".music.wav", "wb") as wv:
        wv.setnchannels(1); wv.setsampwidth(2); wv.setframerate(SR); wv.writeframes((pad * 32767).astype(np.int16).tobytes())
    args += ["-i", out + ".music.wav"]; mi = len(sfx) + 1
    chains[0] = chains[0].replace("[v]", "[vv];[vv]asplit=2[v][key]")
    chains.append(f"[{mi}:a]lowpass=f=2500,volume={plan.get('music_vol', 0.22)}[m0];[m0][key]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=350[m]")
    sfx_inputs_extra = "[m]"
else:
    sfx_inputs_extra = ""
mix = "[v]" + sfx_inputs_extra + "".join(f"[s{i}]" for i in range(len(sfx))) + f"amix=inputs={len(sfx)+1+(1 if sfx_inputs_extra else 0)}:normalize=0:duration=first[a]"
vin = len(sfx) + 1 + (1 if sfx_inputs_extra else 0)
args += ["-i", tmpv, "-filter_complex", ";".join(chains) + ";" + mix, "-map", f"{vin}:v", "-map", "[a]",
         "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", out]
args[-1] = out + ".pre.mp4"
subprocess.run(args, check=True); os.remove(tmpv)
# linear loudness: measure, then one gain change + limiter (keeps the voice/SFX/music balance intact)
import re as _re
meas = subprocess.run([FF, "-i", out + ".pre.mp4", "-af", "ebur128=framelog=quiet", "-f", "null", "-"], capture_output=True, text=True).stderr
I = float(_re.findall(r"I:\s+(-?[\d.]+) LUFS", meas)[-1]); gain = min(20.0, -14.0 - I)
subprocess.run([FF, "-v", "error", "-y", "-i", out + ".pre.mp4", "-c:v", "copy", "-af", f"volume={gain:.2f}dB,alimiter=limit=0.89:level=false" + (f",afade=t=out:st={T1-T0-plan['fade_out']}:d={plan['fade_out']}" if plan.get("fade_out") and T1 >= dur - 0.05 and T1 - T0 > plan["fade_out"] + 1 else ""),
                "-c:a", "aac", "-b:a", "192k", out], check=True); os.remove(out + ".pre.mp4")
for f in (out + ".music.wav",):
    if os.path.exists(f): os.remove(f)
print("done", out)
