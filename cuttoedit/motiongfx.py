# Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
# Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
# copy, redistribute, sell or publish modified versions of this code without written permission.
"""Moving graphics for the prompt box, drawn from fixed templates over the finished cut.

The same page is drawn by HyperFrames (Apache 2.0) when the user has added it, and by the built-in browser otherwise, so nobody needs to install
anything. Remotion (its own license, free for individuals and teams of up to three) can draw the plain title.
HyperFrames and Remotion are separate programs that need Node.js. They are never shipped with Cut To Edit: the user adds one, and it is installed at a fixed version
in <CUTTOEDIT_HOME>/engines. Only the fixed templates in this package are drawn; text is escaped. The result is a see-through video.
Remotion is a local test until its makers confirm in writing that it may be offered to users, so it needs CUTTOEDIT_TEST_REMOTION=1."""
import html
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

from playwright.sync_api import sync_playwright

from cuttoedit import env

ROOT = env.PKG / "motion"
ENGINES = {"hyperframes": ["hyperframes@0.10.85"], "remotion": ["remotion@4.0.553", "@remotion/cli@4.0.553", "react@19", "react-dom@19"]}
NODE = (22, 19)
FONTS = env.ENGINE / "templates" / "fonts"
FONT = FONTS / "instrument-serif-latin-400-italic.woff2"
FPS = 30
QUIET = {"HYPERFRAMES_NO_TELEMETRY": "1", "DO_NOT_TRACK": "1", "CI": "1"}


def home(engine): return env.HOME / "engines" / engine


def node():
    """Path of a Node.js that is new enough, or None."""
    exe = shutil.which("node")
    if not exe: return None
    try: v = tuple(int(x) for x in re.findall(r"\d+", subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=15).stdout)[:2])
    except (OSError, subprocess.TimeoutExpired): return None
    return exe if v >= NODE else None


def allowed(engine): return engine in ENGINES and (engine != "remotion" or os.environ.get("CUTTOEDIT_TEST_REMOTION") == "1")


def _program(engine):
    """The command line script of an installed engine, run with node directly (no shell, no .cmd file)."""
    package = home(engine) / "node_modules" / ("@remotion/cli" if engine == "remotion" else "hyperframes")
    try: bins = json.loads((package / "package.json").read_text(encoding="utf-8"))["bin"]
    except (OSError, ValueError, KeyError): return None
    script = package / (bins if isinstance(bins, str) else bins[engine]); return script if script.is_file() else None


def ready(engine): return bool(allowed(engine) and node() and _program(engine))


def status(): return {e: dict(ready=ready(e), allowed=allowed(e), node=bool(node())) for e in ENGINES}


def add(engine):
    """Install an engine for this user. Only ever called because the user asked for it."""
    if not allowed(engine): raise ValueError(f"{engine} is not available yet.")
    if not node(): raise ValueError(f"{engine} needs Node.js {NODE[0]}.{NODE[1]} or newer. Get it from nodejs.org, then try again.")
    d = home(engine); d.mkdir(parents=True, exist_ok=True); (d / "package.json").write_text('{"private":true}')
    npm = Path(node()).parent / "node_modules" / "npm" / "bin" / "npm-cli.js"
    cmd = [node(), str(npm)] if npm.is_file() else [shutil.which("npm") or "npm"]
    r = subprocess.run([*cmd, "install", "--no-audit", "--no-fund", "--save-exact", *ENGINES[engine]], cwd=d, capture_output=True, text=True, errors="replace", timeout=900)
    if r.returncode or not _program(engine): raise RuntimeError(f"{engine} could not be installed: {(r.stderr or r.stdout)[-400:]}")


def _work(engine):
    work = home(engine) / "work"; shutil.rmtree(work, ignore_errors=True); work.mkdir(parents=True); return work


def _call(engine, cmd, cwd, out):
    r = subprocess.run([node(), str(_program(engine)), *cmd], cwd=cwd, capture_output=True, text=True, errors="replace", timeout=420, env={**env.env_for_children(), **QUIET})
    if r.returncode or not out.exists(): raise RuntimeError(f"{engine} could not draw the graphics: {(r.stderr or r.stdout)[-600:]}")


def _keep(out, folder, name):
    folder = Path(folder); folder.mkdir(parents=True, exist_ok=True); name += out.suffix; shutil.move(str(out), folder / name); return name


def fit(text, width, most, least=56):
    """A font size at which the text fits on one line."""
    return int(max(least, min(most, width / max(4, len(text)) * 1.9)))


def remotion_title(text, seconds, folder):
    """The plain title with Remotion. Only for local tests."""
    if not ready("remotion"): raise ValueError("remotion is not installed")
    text = " ".join(str(text).split())[:40]; work = _work("remotion"); out = work / "title.webm"; shutil.copy(ROOT / "remotion" / "index.jsx", work / "index.jsx"); (work / "public").mkdir(); shutil.copy(FONT, work / "public" / "font.woff2")
    (work / "props.json").write_text(json.dumps(dict(text=text, size=fit(text, 940, 210), seconds=seconds)), encoding="utf-8")
    _call("remotion", ["render", str(work / "index.jsx"), "title", str(out), f"--props={work / 'props.json'}", f"--public-dir={work / 'public'}", "--codec=vp8", "--image-format=png", "--pixel-format=yuva420p"], home("remotion"), out)
    return _keep(out, folder, "title-remotion")


# ------------------------------------------------------------------ travel graphics
ROUTE = "M70 1500C210 1390 330 1390 440 1480S690 1600 800 1500S950 1380 1000 1420"


def bursts(shots):
    """Runs of fast shots: [(first, last)]."""
    out, i = [], 0
    while i < len(shots):
        j = i
        while j < len(shots) and shots[j]["pace"] == "flash": j += 1
        if j - i >= 3: out.append((i, j - 1))
        i = max(j, i + 1)
    return out


def _anim(*parts): return "animation:" + ",".join(f"{name} {length:.3f}s {ease} {at:.3f}s {fill}" for name, length, ease, at, fill in parts)


def _seen(name, spans, total, fade=.18):
    """Keyframes that show something only in these spans."""
    rows = [(0, 0)]
    for a, b in spans: rows += [(a, 0), (min(b, a + fade), 1), (max(a, b - fade), 1), (b, 0)]
    rows.append((total, 0)); return f"@keyframes {name}{{" + "".join(f"{100 * t / total:.3f}%{{opacity:{o}}}" for t, o in rows) + "}"


DESIGNS = {"diary": "Travel diary", "clean": "Clean and cinematic", "scrapbook": "Scrapbook", "city": "Bold city"}


class Sheet:
    """What one cut gives a design to work with, and the parts the designs share."""
    def __init__(self, shots, title, seconds):
        self.shots, self.total, self.out, self.rules = shots, seconds, [], []; self.title = " ".join(str(title or "").split())[:40]; self.safe = html.escape(self.title); self.runs = bursts(shots)
        self.peak = next((s for s in shots if s["moment"]), None); k = next((i for i, s in enumerate(shots) if s.get("text")), 0); own = shots[k]; self.t0, self.t1 = own["t0"] + (.05 if k == 0 else .1), own["t1"]
        if k + 1 < len(shots) and shots[k + 1]["job"] != "person" and self.t1 - self.t0 < 1.6: self.t1 = min(self.t0 + 2.2, shots[k + 1]["t1"])
        self.y = int(own.get("title_y", 960)); self.close = seconds - 1.15

    def add(self, text): self.out.append(text)

    def letters(self, name, start, gap=.025, length=.75):
        return "".join(f'<span style="display:inline-block;{_anim((name, length, EASE, start + i * gap, "both"))}">{"&nbsp;" if c == " " else html.escape(c)}</span>' for i, c in enumerate(self.title))

    def leave(self, length=.25): return ("out", length, "linear", self.t1 - length, "forwards")

    def flash(self):
        a = self.peak["t0"]; self.add(f'<div class="flash" style="{_anim(("in", .01, "linear", a - .01, "both"), ("flash", .28, "ease-out", a, "forwards"))}"></div>')

    def leak(self):
        """One warm light where the first burst lets go. More would be decoration."""
        if self.runs: self.add(f'<div class="leak" style="{_anim(("leak", .95, "ease-out", self.shots[self.runs[0][1]]["t1"] - .12, "both"))}"></div>')

    def corners(self):
        """A camera looking around: the corners snap on every fast cut."""
        for n, (a, b) in enumerate(self.runs):
            t0, t1 = self.shots[a]["t0"], self.shots[b]["t1"]; self.rules.append(_seen(f"run{n}", [(t0, t1)], self.total, .06)); marks = []
            for x, y, sides in ((80, 300, "8px 0 0 8px"), (910, 300, "8px 8px 0 0"), (80, 1500, "0 0 8px 8px"), (910, 1500, "0 8px 8px 0")):
                k = f"corner{n}{len(marks)}"; dx, dy = (-34 if x < 500 else 34), (-34 if y < 900 else 34); frames = []
                for s in self.shots[a:b + 1]: frames += [(s["t0"], 1), (min(s["t1"] - .01, s["t0"] + .16), 0)]
                self.rules.append(f"@keyframes {k}{{0%{{transform:translate({dx}px,{dy}px)}}" + "".join(f"{100 * t / self.total:.3f}%{{transform:translate({dx * v}px,{dy * v}px)}}" for t, v in frames) + "}")
                marks.append(f'<div class="mark" style="position:absolute;left:{x}px;top:{y}px;border-width:{sides};{_anim((k, self.total, "linear", 0, "both"))}"></div>')
            counts = "".join(f'<div class="count" style="position:absolute;{_anim(("in", .01, "linear", s["t0"], "both"), ("out", .01, "linear", s["t1"] - .01, "forwards"))}"><i></i>{i + 1} / {b - a + 1}</div>' for i, s in enumerate(self.shots[a:b + 1]))
            self.add(f'<div class="cover" style="position:absolute;{_anim((f"run{n}", self.total, "linear", 0, "both"))}">{"".join(marks)}{counts}</div>')

    def route(self):
        """A way that runs through the calm shots and arrives at a pin."""
        seconds = self.total; hide = sorted([(self.shots[a]["t0"], self.shots[b]["t1"]) for a, b in self.runs] + ([(self.peak["t0"], self.peak["t1"])] if self.peak else [])); spans, t = [], .5
        for a, b in hide + [(seconds, seconds)]:
            if a - t > .6: spans.append((t, a))
            t = max(t, b)
        if not spans: return
        ends = spans[-1][1] >= seconds; arrive = self.close if ends else spans[-1][1] - .1; rule = _seen("route", [(a, min(b, seconds)) for a, b in spans], seconds)
        self.rules.append(_hold_end(rule) if ends else rule)
        self.add(f'<svg class="cover" style="position:absolute;filter:drop-shadow(0 3px 8px rgba(0,0,0,.55));{_anim(("route", seconds, "linear", 0, "both"))}" width="1080" height="1920" viewBox="0 0 1080 1920">'
                 f'<defs><mask id="drawn" maskUnits="userSpaceOnUse" x="0" y="0" width="1080" height="1920"><path d="{ROUTE}" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1" fill="none" stroke="#fff" stroke-width="40" style="{_anim(("draw", arrive - .4, "linear", .4, "both"))}"/></mask></defs>'
                 f'<circle cx="70" cy="1500" r="15" fill="none" stroke="#FFF6DF" stroke-width="8"/><path d="{ROUTE}" fill="none" stroke="#FFF6DF" stroke-width="9" stroke-linecap="round" stroke-dasharray="3 25" mask="url(#drawn)"/>'
                 f'<circle r="17" style="fill:var(--accent);offset-path:path(\'{ROUTE}\');offset-distance:0%;{_anim(("go", arrive - .4, "linear", .4, "both"), ("out", .1, "linear", arrive, "forwards"))}" stroke="#FFF6DF" stroke-width="6"/>'
                 f'<g transform="translate(1000 1420)"><g style="{_anim(("pin", .55, "ease-out", arrive, "both"))}"><path d="M0 0C-12 -30 -46 -56 -46 -92A46 46 0 1 1 46 -92C46 -56 12 -30 0 0Z" style="fill:var(--accent)" stroke="#FFF6DF" stroke-width="7"/><circle cy="-92" r="16" fill="#FFF6DF"/></g></g></svg>')
        if self.title and ends and arrive > self.t1 + 1:
            self.add(f'<div class="title" style="left:60px;width:820px;text-align:right;top:1230px;height:130px;line-height:130px;font-size:{fit(self.title, 620, 120, 48)}px;{_anim(("in", .3, "linear", arrive + .1, "both"))}">{self.safe}</div>')

    def photo(self, face="", tape=False):
        """The picture the song was waiting for, as a photo."""
        a, b = self.peak["t0"], self.peak["t1"]; label = f'<b style="{face}font-size:{fit(self.title, 800, 104, 44)}px">{self.safe}</b>' if self.title else ""
        bits = "".join(f'<div class="tape" style="position:absolute;left:{x}px;top:{y}px;transform:rotate({t}deg)"></div>' for x, y, t in ((-90, -84, -38), (760, -92, 35))) if tape else ""
        self.add(f'<div class="photo" style="{_anim(("slam", .34, "ease-out", a, "both"), ("leave", .14, "ease-in", b - .14, "forwards"))}">{label}{bits}</div>')

    def strokes(self, paths, at, width=12, colour="#FFF6DF", until=.75, each=.22, gap=.03):
        drawn = "".join(f'<path class="spark" pathLength="1" stroke-dasharray="1" stroke-dashoffset="1" d="{d}" style="stroke:{colour};stroke-width:{width};{_anim(("draw", each, "ease-out", at + i * gap, "both"), ("out", .2, "linear", at + until, "forwards"))}"/>' for i, d in enumerate(paths))
        self.add(f'<svg class="cover" style="position:absolute" width="1080" height="1920" viewBox="0 0 1080 1920">{drawn}</svg>')


EASE = "cubic-bezier(.16,1,.3,1)"
SPARKS = ("M70 300L20 220", "M150 265L135 165", "M235 268L262 185", "M1010 1600L1062 1672", "M930 1640L950 1735", "M845 1642L828 1722")


def _hold_end(rule): k = rule.rindex("100.000%{opacity:0}"); rule = rule[:k] + "100.000%{opacity:1}}"; return re.sub(r"(?:(?:100\.000|99\.\d+)%\{opacity:[01]\})+\}$", "100%{opacity:1}}", rule)


def _diary(p):
    p.leak()
    if p.title:
        p.add(f'<div class="title" style="top:{p.y - 170}px;height:280px;line-height:280px;font-size:{fit(p.title, 960, 230)}px;{_anim(p.leave())}">{p.letters("rise", p.t0)}</div>')
        p.add(f'<div class="rule" style="top:{p.y + 125}px;{_anim(("wipe", .7, EASE, p.t0 + .3, "both"), p.leave())}"></div>')
    p.corners(); p.route()
    if p.peak: p.photo(); p.strokes(SPARKS, p.peak["t0"] + .2); p.flash()


def _clean(p):
    """Almost nothing: black bars, a wide quiet title, one thin line around the peak."""
    def bars(a, b):
        for top, off in ((0, -150), (1770, 150)): p.add(f'<div class="bar" style="top:{top}px;--from:{off}px;{_anim(("barin", .5, EASE, a, "both"), ("barout", .35, "ease-in", b - .35, "forwards"))}"></div>')
    if p.title:
        bars(p.t0 - .05, p.t1); p.add(f'<div class="caps" style="top:{p.y - 60}px;height:120px;line-height:120px;font-size:{fit(p.title, 640, 92, 34)}px;{_anim(("spread", 1.1, EASE, p.t0 + .1, "both"), p.leave(.3))}">{p.safe}</div>')
        p.add(f'<div class="caps" style="top:1560px;height:90px;line-height:90px;letter-spacing:.3em;font-size:{fit(p.title, 420, 54, 26)}px;{_anim(("in", .5, "linear", p.close, "both"))}">{p.safe}</div>')
    if p.peak: bars(p.peak["t0"], p.peak["t1"]); p.add(f'<div class="thin" style="{_anim(("in", .25, "linear", p.peak["t0"], "both"), ("out", .2, "linear", p.peak["t1"] - .2, "forwards"))}"></div>'); p.flash()


def _scrapbook(p):
    """Paper, tape and a marker pen."""
    def note(top, size, a, b, tilt, left=90, width=900):
        ends = [("out", .15, "linear", b - .15, "forwards")] if b < p.total else []
        p.add(f'<div class="strip" style="left:{left}px;width:{width}px;top:{top}px;height:{int(size * 1.7)}px;line-height:{int(size * 1.7)}px;font-size:{size}px;--tilt:{tilt}deg;{_anim(("stick", .3, "ease-out", a, "both"), *ends)}">{p.safe}</div>')
        p.add(f'<div class="tape" style="left:{left + width - 150}px;top:{top - 30}px;--tilt:{tilt + 24}deg;{_anim(("stick", .2, "ease-out", a + .22, "both"), *ends)}"></div>')
    if p.title:
        size = fit(p.title, 720, 150, 52); note(p.y - int(size * .85), size, p.t0, p.t1, -4); p.strokes((f"M170 {p.y + 190}C330 {p.y + 160} 520 {p.y + 220} 900 {p.y + 170}",), p.t0 + .4, 14, "var(--accent)", max(.3, p.t1 - p.t0 - .6), .4)
        note(1290, fit(p.title, 420, 84, 40), p.close, p.total + 1, 3, 470, 540)
    friends = [s for s in p.shots if s["job"] == "person" and s["pace"] in ("normal", "short") and not s["moment"] and not s.get("text")][:2]
    for s, art in zip(friends, (("M820 330C820 270 905 270 905 330S820 390 820 330", "M862 225L862 250", "M862 410L862 436", "M757 330L782 330", "M943 330L968 330", "M790 258L806 274", "M934 402L918 386", "M934 258L918 274", "M790 402L806 386"),
                                ("M170 470C90 380 130 300 190 350C250 300 300 380 190 480",))): p.strokes(art, s["t0"] + .12, 11, "#FFF6DF", max(.3, s["t1"] - s["t0"] - .35), .25, .04)
    if p.peak: p.photo("font-family:'Marker Face',cursive;", True); p.strokes(SPARKS, p.peak["t0"] + .2, colour="var(--accent)"); p.flash()


def _city(p):
    """Poster type and blocks of one colour from the footage."""
    if p.title:
        size = fit(p.title, 1000, 330, 90); tall = int(size * 1.12)
        p.add(f'<div class="block" style="left:0;top:{p.y - tall // 2}px;width:1080px;height:{tall}px;transform-origin:left;{_anim(("wipe", .35, EASE, p.t0, "both"), p.leave(.12))}"></div>')
        p.add(f'<div style="left:0;top:{p.y - tall // 2}px;width:1080px;height:{tall}px;overflow:hidden;{_anim(p.leave(.1))}"><div class="huge" style="position:absolute;color:#111;top:0;line-height:{tall}px;font-size:{size}px;{_anim(("up", .45, EASE, p.t0 + .18, "both"))}">{p.safe}</div></div>')
        p.add(f'<div class="huge" style="top:1380px;font-size:{fit(p.title, 620, 150, 60)}px;{_anim(("in", .05, "linear", p.close, "both"))}">{p.safe}</div><div class="block" style="left:390px;top:1560px;width:300px;height:16px;{_anim(("wipe", .4, EASE, p.close + .1, "both"))}"></div>')
    for n, (a, b) in enumerate(p.runs):
        for i, s in enumerate(p.shots[a:b + 1]): p.add(f'<div class="block" style="left:{0 if i % 2 else 1030}px;top:0;width:50px;height:1920px;{_anim(("in", .01, "linear", s["t0"], "both"), ("out", .01, "linear", s["t1"] - .01, "forwards"))}"></div>')
    if p.peak:
        a, b = p.peak["t0"], p.peak["t1"]
        if p.title:
            for top in (230, 1540): p.add(f'<div style="left:0;top:{top}px;width:1080px;height:150px;overflow:hidden;{_anim(("in", .05, "linear", a, "both"), ("out", .1, "linear", b - .1, "forwards"))}"><div class="run" style="position:absolute;{_anim(("side", b - a + .2, "linear", a, "both"))}">{(p.safe + " &nbsp; ") * 12}</div></div>')
        p.flash()


def travel_page(shots, title, seconds, design="diary", accent="#FF4B33"):
    """-> the page for this cut. Every graphic has a reason in the edit: the name, the bursts, the song's peak, the arrival. It only shows words the user gave."""
    p = Sheet(shots, title, seconds); {"diary": _diary, "clean": _clean, "scrapbook": _scrapbook, "city": _city}[design](p)
    page = (ROOT / "hyperframes" / "travel.html").read_text(encoding="utf-8"); accent = accent if re.fullmatch(r"#[0-9a-fA-F]{6}", accent) else "#FF4B33"
    for k, v in dict(SECONDS=f"{seconds:.3f}", ACCENT=accent, KEYFRAMES="\n".join(p.rules), BODY="\n".join(p.out)).items(): page = page.replace(f"__{k}__", v)
    return page


def travel(shots, title, seconds, folder, engine="", design="diary", accent="#FF4B33"):
    """Draw the travel graphics for this cut into folder. -> the file name. engine: "hyperframes", or "" for the built-in browser."""
    seconds = round(seconds * FPS) / FPS; page = travel_page(shots, title, seconds, design, accent); work = _work(engine or "built-in")
    (work / "index.html").write_text(page, encoding="utf-8")
    for name, f in dict(title=FONT, hand=FONTS / "caveat-latin-600-normal.woff2", small=FONTS / ("inter-tight-latin-500-normal.woff2" if design == "clean" else "inter-tight-latin-800-normal.woff2"), bold=FONTS / "anton-latin-400-normal.woff2",
                        marker=FONTS / "permanent-marker-latin-400-normal.woff2").items(): shutil.copy(f, work / f"{name}.woff2")
    if engine == "hyperframes":
        if not ready(engine): raise ValueError("HyperFrames is not installed")
        pictures = work / "pictures"; _call(engine, ["render", str(work), "--format", "png-sequence", "-o", str(pictures)], work, pictures)      # packing a WebM would take as long as drawing
        files = sorted(pictures.glob("*.png")); out = work / "travel.mov"
        need = round(seconds * FPS); files = files[:need] if need <= len(files) <= need + 2 else files                     # it rounds the length up
        if len(files) != need: raise RuntimeError(f"HyperFrames drew {len(files)} of {need} pictures")
        enc = _packer(out)
        for f in files: enc.stdin.write(f.read_bytes())
        _finish(enc)
    else: out = work / "travel.mov"; _draw(work / "index.html", seconds, out)
    return _keep(out, folder, f"travel-{engine or 'built-in'}")


def _packer(out): return subprocess.Popen([env.ffmpeg(), "-v", "error", "-y", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "png", "-i", "-", "-c:v", "qtrle", str(out)], stdin=subprocess.PIPE)


def _finish(enc):
    enc.stdin.close()
    if enc.wait(): raise RuntimeError("the graphics could not be written")


def _draw(page, seconds, out):
    """The same page without HyperFrames: step its animations and take a see-through picture of every frame."""
    enc = _packer(out)
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(executable_path=env.chrome(), args=["--force-color-profile=srgb", "--disable-background-networking", "--no-first-run"]); pg = b.new_page(viewport=dict(width=1080, height=1920)); pg.goto(page.as_uri())
            pg.evaluate("async () => { await document.fonts.ready; window.all = document.getAnimations(); all.forEach(a => a.pause()); }")
            for i in range(round(seconds * FPS)):
                pg.evaluate("t => all.forEach(a => { a.currentTime = t; })", i * 1000 / FPS); enc.stdin.write(pg.screenshot(omit_background=True, type="png"))
            b.close()
    finally: _finish(enc)
