# Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
# Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
# copy, redistribute, sell or publish modified versions of this code without written permission.
"""`cuttoedit app`: the prompt box. A page on this computer where people drop clips, say one sentence and get a video.

Everything runs here: no account, no AI service, no upload to the internet. Decisions come from autopilot.py; cutting, storyboard and rendering are the
same tools the AI apps use. The user approves the storyboard before anything is rendered.
The website's box can pass a sentence on (http://127.0.0.1:8771/?say=...). It only fills in the words: nothing starts by itself, and it only works in a
browser where this app was opened, because the secret is in its cookie.
Safety: only 127.0.0.1, a new secret for every start, and only this page's own requests (checked by Host, Origin and the secret)."""
import argparse
import hmac
import json
import mimetypes
import os
import re
import secrets
import shutil
import threading
import time
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from cuttoedit import autopilot, diagnostics, env, motiongfx, server

PAGE = env.PKG / "page"
PORT = 8771                          # the same every time, so that the website can find the app
FONTS = env.ENGINE / "templates" / "fonts"
VIDEO, SONG = server.VIDEO_EXT, {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg"}
MOST = 8 * 1024 ** 3
TYPES = {".webm": "video/webm", ".mp4": "video/mp4", ".woff2": "font/woff2", ".js": "text/javascript", ".css": "text/css"}
FILES, WORK = {}, {}                 # dropped files and videos in progress, by random id
ONE = threading.Lock()               # one heavy job at a time: a laptop can't do two


RUN = uuid.uuid4().hex


def uploads(): return env.HOME / "prompt-box" / "clips" / RUN


def tidy(days=2):
    """Remove old copies of dropped clips. The user's own files are never touched, nor the copies of another window that is open now."""
    for old in [*(env.HOME / "prompt-box" / "clips").glob("*"), *(env.HOME / "prompt-box" / "openings").glob("*")]:
        if old.is_dir() and not old.is_symlink() and old.name != RUN and time.time() - old.stat().st_mtime > days * 86400: shutil.rmtree(old, ignore_errors=True)


def output_folder():
    if os.environ.get("CUTTOEDIT_OUTPUT"): return Path(os.environ["CUTTOEDIT_OUTPUT"])
    home = Path.home(); base = next((home / n for n in ("Videos", "Movies") if (home / n).is_dir()), home); return base / "Cut To Edit"


def free_name(title):
    folder = output_folder(); folder.mkdir(parents=True, exist_ok=True); name = re.sub(r"[^\w -]", "", title).strip()[:40] or "My video"; n = 1
    while (out := folder / f"{name}{f' {n}' if n > 1 else ''}.mp4").exists(): n += 1
    return out


def say(w, stage, **more): w.update(stage=stage, **more)


def plain(error):
    """An error the user can act on. Our own sentences are kept; anything else gets a short one (the details are in the report)."""
    text = str(error).strip()
    return text if isinstance(error, ValueError) and len(text) < 220 and "\n" not in text else "Something went wrong while making this. Try again, or run cuttoedit diagnose for a report."


def run(w, step):
    def go():
        try:
            if ONE.locked(): say(w, "Waiting for the other video")
            with ONE: step(w)
        except Exception as e:
            diagnostics.note("app: " + w["stage"], e); w.update(state="failed", error=plain(e))
    w.update(state="working", error=None); threading.Thread(target=go, daemon=True).start()


def graphics(w):
    """Draw the travel graphics with HyperFrames when it is there, else with the built-in browser. A failure never costs the user their video."""
    if w["graphics"] == "none": return None
    def draw(shots, title, seconds, folder, design="diary", accent="#FF4B33"):
        say(w, "Drawing your titles and graphics")
        for engine in (["hyperframes"] if motiongfx.ready("hyperframes") else []) + [""]:
            try: return motiongfx.travel(shots, title, seconds, folder, engine, design, accent)
            except Exception as e: diagnostics.note(f"app: graphics {engine or 'built-in'}", e)
        w["notes"].append("The graphics didn't work this time, so the video has a simple title."); return None
    return draw


OPENED = {"view": "A beautiful view", "hello": "A friendly face", "rush": "A fast burst"}


def openings(w, paths):
    """The first picture of every different way to begin, for the user to choose from."""
    import cv2
    out, folder = [], env.HOME / "prompt-box" / "openings" / w["id"]; folder.mkdir(parents=True, exist_ok=True)
    for n, o in enumerate(w["options"][:3]):
        im = autopilot._frame(paths[o["shots"][0]["clip"] - 1], o["shots"][0]["start"] + .4); f = folder / f"{n}.jpg"
        if im is None: im = autopilot.np.zeros((640, 360, 3), autopilot.np.uint8)
        cv2.imencode(".jpg", im)[1].tofile(str(f)); out.append(dict(label=OPENED[o["opening"]], file=str(f)))
    return out


def cut(w):
    w["notes"] = []; paths = [FILES[c]["path"] for c in w["clips"]]; song = FILES[w["song"]]["path"] if w["song"] in FILES else None
    if w["kind"] == "travel":
        if w["song"] == "ours":
            if not w.get("track"):
                say(w, "Writing original music"); folder = env.HOME / "prompt-box" / "music" / w["id"]; folder.mkdir(parents=True, exist_ok=True); w["track"] = autopilot.own_song(server, folder)
            song = w["track"]
        if not w.get("seen"): w["seen"] = autopilot.look(paths, lambda text: say(w, text))
        if song and not w.get("music"): say(w, "Listening to your song"); w["music"] = autopilot.hear(song)
        if not w.get("options"): say(w, "Trying many cuts and keeping the best"); w["options"] = autopilot.cuts(w["seen"], w.get("music")); w["openings"] = openings(w, paths)
        say(w, "Cutting to the music" if song else "Cutting")
        pid, notes, about = autopilot.travel(server, paths, song, w["title"], w["take"], graphics(w), w["seen"], w.get("music"), w["design"] or None); w["design_used"] = about["design"]
    else:
        say(w, "Listening to what is said and cutting the pauses")
        pid, notes = autopilot.explainer(server, paths, song, "none" if w["song"] == "none" else "ours", w["style"])
    w["notes"] += notes; w["project"] = pid; say(w, "Drawing the storyboard"); server._storyboard_impl(pid, None, 12)
    d = env.PROJECTS / pid; w["frames"] = [str(f) for f in sorted((d / "storyboard").glob("still_*.png"))]; w["seconds"] = json.loads((d / "meta.json").read_text())["duration"]; w["version"] = w.get("version", 0) + 1
    w.update(state="storyboard", stage="Ready for you to check")


def render(w):
    d, meta = server._project(w["project"]); out = free_name(w["title"] or autopilot.LABEL[w["kind"]]); say(w, "Starting")
    answer = server._queue_render(d, meta, server._plan_arg(d, None)[0], None, "auto", str(out))
    if answer.startswith("NOT RENDERED"): raise RuntimeError(answer)
    job = server.JOBS[json.loads(answer)["job_id"]]
    while job.get("stage") not in ("done", "failed"):
        done = re.match(r"(\d+)/(\d+)", job.get("progress") or ""); w.update(stage="Making your video", percent=round(100 * int(done[1]) / max(1, int(done[2]))) if done else 0); time.sleep(.7)
    if job["stage"] == "failed": raise RuntimeError(job.get("error") or "render failed")
    w.update(state="done", stage="Your video is ready", percent=100, output=str(out), saved=f"{out.parent.name} / {out.name}")


def start(body):
    clips = [c for c in body.get("clips") or [] if c in FILES and FILES[c]["kind"] == "clip"]; asked = autopilot.understand(body.get("sentence")); kind = body.get("kind") or asked["kind"]
    if not clips: raise ValueError("Drop your clips in first.")
    if kind not in autopilot.KINDS: raise ValueError("Tell me what kind of video: a travel video or an explainer?")
    if kind not in autopilot.READY: raise ValueError(f"{autopilot.LABEL[kind]}s don't work in this box yet. They work today with Cut To Edit inside ChatGPT, Claude, Codex or Antigravity.")
    if kind == "travel" and not 2 <= len(clips) <= 60: raise ValueError("A travel video needs 2 to 60 clips.")
    song = body.get("song")
    if song not in ("ours", "none") and (song not in FILES or FILES[song]["kind"] != "song"): raise ValueError("Which song would you like? Add one, or choose our original music or no music.")
    style = body.get("style") if body.get("style") in autopilot.STYLES and body.get("style") != "reaction" else "infotainment"
    w = dict(id=secrets.token_urlsafe(9), kind=kind, title=" ".join(str(body.get("title", asked["title"]) or "").split())[:40], clips=clips, song=song, style=style, graphics="none" if body.get("graphics") == "none" else "travel", take=0, design=body.get("design") if body.get("design") in motiongfx.DESIGNS else "", stage="Starting", notes=[])
    WORK[w["id"]] = w; run(w, cut); return w


def change(w, body):
    if w["state"] not in ("storyboard", "failed", "done"): raise ValueError("Please wait until this step is finished.")
    what = body.get("change")
    if what == "another" and w["kind"] == "travel": w["take"] = (w["take"] + 1) % max(1, len(w.get("options") or [1]))
    elif what == "opening" and w["kind"] == "travel" and body.get("n") in range(len(w.get("openings") or [])): w["take"] = body["n"]
    elif what == "design" and w["kind"] == "travel" and body.get("design") in motiongfx.DESIGNS: w["design"] = body["design"]; w["graphics"] = "travel"
    elif what == "title": w["title"] = " ".join(str(body.get("title") or "").split())[:40]
    elif what == "graphics" and w["kind"] == "travel": w["graphics"] = "none" if w["graphics"] != "none" else "travel"
    elif what == "style" and body.get("style") in autopilot.STYLES and w["kind"] == "explainer" and body["style"] != "reaction": w["style"] = body["style"]
    elif what != "again": raise ValueError("That change isn't possible here.")
    run(w, cut)


def view(w):
    """What the page may know: never a path."""
    out = {k: w.get(k) for k in ("id", "kind", "title", "state", "stage", "percent", "notes", "error", "seconds", "version", "saved", "style", "song", "graphics")}
    out["openings"] = [o["label"] for o in w.get("openings") or []]; out["opening"] = w["take"]; out["design"] = w.get("design_used", ""); out["song"] = w["song"] if w["song"] in ("ours", "none") else "yours"; out["frames"] = len(w.get("frames") or []) if w["state"] in ("storyboard", "done") else 0; return out


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"; secret = ""; port = 0

    def log_message(self, *a): pass

    def send(self, code, body=b"", kind="application/json", **head):
        if isinstance(body, (dict, list)): body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type", kind); self.send_header("Content-Length", str(len(body)))
        for k, v in {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "X-Frame-Options": "DENY",
                     "Content-Security-Policy": "default-src 'self'; img-src 'self' blob:; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'", **{k.replace("_", "-"): v for k, v in head.items()}}.items(): self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD": self.wfile.write(body)

    def file(self, path, download=None):
        """A file with ranges, so that the finished video can be scrubbed."""
        path = Path(path); size = path.stat().st_size; a, b = 0, size - 1; part = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range") or "")
        if part and (part[1] or part[2]):
            a, b = (int(part[1]), min(b, int(part[2] or b))) if part[1] else (max(0, size - int(part[2])), b)
            if a > b: return self.send(416, Content_Range=f"bytes */{size}")
        self.send_response(206 if part else 200); self.send_header("Content-Type", TYPES.get(path.suffix.lower()) or mimetypes.guess_type(path.name)[0] or "application/octet-stream")
        self.send_header("Content-Length", str(b - a + 1)); self.send_header("Accept-Ranges", "bytes"); self.send_header("X-Content-Type-Options", "nosniff"); self.send_header("Cache-Control", "no-store")
        if part: self.send_header("Content-Range", f"bytes {a}-{b}/{size}")
        if download: self.send_header("Content-Disposition", 'attachment; filename="video.mp4"')
        self.end_headers()
        if self.command == "HEAD": return
        with path.open("rb") as f:
            f.seek(a); left = b - a + 1
            while left and (data := f.read(min(left, 1 << 20))): self.wfile.write(data); left -= len(data)

    def trusted(self, url):
        """Only our own page: the right address (no DNS tricks), the right origin, and the secret as a cookie or, once, in the address."""
        here = {f"127.0.0.1:{self.port}", f"localhost:{self.port}"}
        if self.headers.get("Host") not in here: return False
        origin = self.headers.get("Origin")
        if origin and urlsplit(origin).netloc not in here or self.command == "POST" and not origin: return False
        cookie = re.search(rf"(?:^|;\s*)cte{self.port}=([\w-]+)", self.headers.get("Cookie") or ""); given = cookie[1] if cookie else ""
        return hmac.compare_digest(given, self.secret) or url.path == "/" and self.command == "GET" and hmac.compare_digest((parse_qs(url.query).get("key") or [""])[0].encode(), self.secret.encode())

    def handle_request_safely(self, work):
        url = urlsplit(self.path)
        if not self.trusted(url): self.close_connection = True; return self.send(403, {"error": "Open Cut To Edit again from its own window."})
        try: work(url)
        except (BrokenPipeError, ConnectionError): self.close_connection = True
        except ValueError as e: self.send(400, {"error": plain(e)})
        except Exception as e: diagnostics.note("app", e); self.send(500, {"error": plain(e)})

    def do_GET(self): self.handle_request_safely(self.get)
    do_HEAD = do_GET
    def do_POST(self): self.handle_request_safely(self.post)

    def work(self, url):
        w = WORK.get((parse_qs(url.query).get("id") or [""])[0])
        if not w: raise ValueError("This video is no longer open. Start a new one.")
        return w

    def get(self, url):
        name = url.path.strip("/")
        if name == "":
            if "key=" in url.query: return self.send(303, Location="/", Set_Cookie=f"cte{self.port}={self.secret}; Path=/; HttpOnly; SameSite=Lax")
            return self.send(200, (PAGE / "index.html").read_bytes(), "text/html; charset=utf-8")
        if name == "api/here": return self.send(200, {})
        if name in ("app.js", "app.css"): return self.file(PAGE / name)
        if name.startswith("fonts/") and name[6:] in {f.name for f in FONTS.glob("*.woff2")}: return self.file(FONTS / name[6:])
        if name == "api/about":
            st = env.status(); return self.send(200, dict(ready=st["segmentation_model"] and st["browser"], speech=st["speech_model"], engines=motiongfx.status(), designs=[dict(id=k, label=v) for k, v in motiongfx.DESIGNS.items()], styles=[dict(id=t, label=server._templates()[t]["label"]) for t in autopilot.STYLES]))
        if name == "api/job": return self.send(200, view(self.work(url)))
        if name == "api/frame":
            w = self.work(url); n = int((parse_qs(url.query).get("n") or ["0"])[0]); frames = w.get("frames") or []
            if not 0 <= n < len(frames): raise ValueError("No such picture")
            return self.file(frames[n])
        if name == "api/opening":
            w = self.work(url); n = int((parse_qs(url.query).get("n") or ["0"])[0]); rows = w.get("openings") or []
            if not 0 <= n < len(rows): raise ValueError("No such picture")
            return self.file(rows[n]["file"])
        if name in ("api/video", "api/download"):
            w = self.work(url)
            if not w.get("output"): raise ValueError("The video isn't ready yet.")
            return self.file(w["output"], name.endswith("download"))
        self.send(404, {"error": "Not found"})

    def post(self, url):
        size = int(self.headers.get("Content-Length") or 0); name = url.path.strip("/")
        if name == "api/upload": return self.upload(url, size)
        if size > 100_000: self.close_connection = True; raise ValueError("Too much text.")
        body = json.loads(self.rfile.read(size) or b"{}")
        if not isinstance(body, dict): raise ValueError("Unexpected request")
        if name == "api/understand": return self.send(200, autopilot.understand(body.get("sentence")))
        if name == "api/start": return self.send(200, view(start(body)))
        if name == "api/change": w = self.work(url); change(w, body); return self.send(200, view(w))
        if name == "api/render":
            w = self.work(url)
            if w["state"] != "storyboard": raise ValueError("Check the storyboard first.")
            w["percent"] = 0; run(w, render); return self.send(200, view(w))
        if name == "api/engine": motiongfx.add(str(body.get("engine"))); return self.send(200, motiongfx.status())
        self.send(404, {"error": "Not found"})

    def upload(self, url, size):
        name = Path(unquote((parse_qs(url.query).get("name") or ["clip"])[0]).replace("\\", "/")).name; ext = Path(name).suffix.lower(); kind = "clip" if ext in VIDEO else "song" if ext in SONG else None
        if not kind or not 0 < size <= MOST or shutil.disk_usage(env.HOME).free < size + 2e9:
            left = size                                       # read it to the end: a browser only shows the reason after it has sent everything
            while 0 < left <= MOST and (data := self.rfile.read(min(left, 1 << 20))): left -= len(data)
            self.close_connection = True; raise ValueError(f"I can't use {name[:60]}. Add video clips (MP4, MOV) or a song (MP3, M4A, WAV)." if not kind else "This file is empty, too big, or there isn't enough free space.")
        fid = secrets.token_urlsafe(9); folder = uploads(); folder.mkdir(parents=True, exist_ok=True); path = folder / f"{uuid.uuid4().hex}{ext}"; left = size
        try:
            with path.open("wb") as f:
                while left and (data := self.rfile.read(min(left, 1 << 20))): f.write(data); left -= len(data)
            if left: raise ConnectionError("upload stopped")
            try: seconds = env.duration(path)
            except RuntimeError: raise ValueError(f"I can't open {name[:60]}. It may be damaged.") from None
        except BaseException: path.unlink(missing_ok=True); raise
        FILES[fid] = dict(path=path, kind=kind); self.send(200, dict(id=fid, kind=kind, name=name[:80], seconds=round(seconds, 1)))


class Server(ThreadingHTTPServer):
    allow_reuse_address = os.name != "nt"                                  # on Windows this would let two apps share one port


def _listen(port, handler):
    """The wanted port, or any free one when something else is using it."""
    try: return Server(("127.0.0.1", port), handler)
    except OSError:
        if not port: raise
        return Server(("127.0.0.1", 0), handler)


def serve(port=0):
    tidy(); env.HOME.mkdir(parents=True, exist_ok=True); secret = secrets.token_urlsafe(24); handler = type("Page", (Handler,), {}); httpd = _listen(port, handler); httpd.daemon_threads = True
    handler.secret, handler.port = secret, httpd.server_address[1]; return httpd, f"http://127.0.0.1:{handler.port}/?key={secret}"


def main(argv=None):
    ap = argparse.ArgumentParser(prog="cuttoedit app"); ap.add_argument("--port", type=int, default=PORT); ap.add_argument("--no-browser", action="store_true"); a = ap.parse_args(argv)
    httpd, address = serve(a.port); print(f"Cut To Edit is open at {address}\nKeep this window open while you edit. Close it to stop.", flush=True)
    if not a.no_browser: webbrowser.open(address)
    try: httpd.serve_forever()
    except KeyboardInterrupt: pass
