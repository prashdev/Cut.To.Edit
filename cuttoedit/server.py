# Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
# Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
# copy, redistribute, sell or publish modified versions of this code without written permission.
"""Cut To Edit MCP server: gives any MCP-capable AI (Claude Code, Claude Desktop, Codex, ...) the tools to
turn a raw talking clip into a fully edited short: pause cutting, word-timed captions, motion graphics,
subject cut-out text, story cards, sound design, original music and a cinematic grade.
The AI client does the creative planning; everything renders locally on the user's machine."""
import sys, os, re, json, uuid, shutil, subprocess, threading, time, functools
from pathlib import Path
import cv2, numpy as np
from mcp.server.mcpserver import MCPServer, Image
from mcp.server.mcpserver.exceptions import ToolError
from cuttoedit import env

INSTRUCTIONS = (
    "Cut To Edit edits short vertical videos (Reels/Shorts/TikTok) on the user's computer. Call get_playbook before the "
    "first edit. The user's one-liner is 'Edit my video with Cut To Edit' (or anything like 'edit my video'): answer it by "
    "starting the guided questionnaire, ALWAYS in this order, ONE question per message, plain friendly words, numbered "
    "options with a recommended default: (1) STYLE first - show_styles (picture menu + 'help me choose' + 'copy a reel I "
    "love: paste its Instagram link'), and ask them to share clips (Downloads + file names, in script order) and the script; (2) clips -> "
    "start_project; (3) STORYBOARD - always build the plan and show the storyboard before any full video, collect "
    "feedback; (4) FONTS - keep the style's or upload their own (add_font); (5) BRAND COLOURS - keep, hex codes, or from a "
    "logo (colors_from_image); (6) FOOTAGE - only if the script shows real things (history, places, medical, products, "
    "people, news) ask for stock clips/photos (find_media/add_media), otherwise say you'll use illustrations; (7) EXTRAS - "
    "'anything else to add? your own music, a logo watermark, photos'; (8) final storyboard if anything changed, then "
    "render. Record every answer with save_choices - it says what is left; render refuses until every step is done. "
    "If the user asks how to install, connect or use it, call how_to_use. For 'edit it like this video': a reel LINK -> clone_reel, a video file -> analyze_reference.")
mcp = MCPServer(name="cut-to-edit", instructions=INSTRUCTIONS)
_register_tool = mcp.tool


def _tool(*a, **k):
    """Like mcp.tool, but our error messages ("couldn't find 'clip.mp4'...") reach the AI instead of a bare
    "Error executing tool" - they tell it what to ask the user."""
    deco = _register_tool(*a, **k)

    def reg(fn):
        @functools.wraps(fn)
        def wrapped(*x, **y):
            try:
                return fn(*x, **y)
            except ToolError:
                raise
            except Exception as e:
                raise ToolError(str(e) or e.__class__.__name__) from e
        return deco(wrapped)
    return reg


mcp.tool = _tool
PY = sys.executable
JOBS = {}
TASKS = {}
WAIT = float(os.environ.get("CUTTOEDIT_TOOL_WAIT", "40"))  # stay under AI apps' tool-call timeouts


def _bounded(label, fn, *a, **k):
    """Run fn in a thread; return its result if it finishes within WAIT seconds, else a pending ticket."""
    tid = uuid.uuid4().hex[:6]; box = {"label": label, "done": False}
    def run():
        try: box["result"] = fn(*a, **k)
        except Exception as e: box["error"] = str(e)[-3000:]
        box["done"] = True
    TASKS[tid] = box; threading.Thread(target=run, daemon=True).start()
    return _collect(tid, WAIT)


def _collect(tid, wait):
    box = TASKS.get(tid)
    if not box: return "unknown task_id"
    t0 = time.time()
    while not box["done"] and time.time() - t0 < wait: time.sleep(0.5)
    if not box["done"]:
        return json.dumps({"pending": True, "task_id": tid, "working_on": box["label"],
                           "next": f"call check_task(task_id='{tid}') to get the result"})
    if "error" in box: raise RuntimeError(box["error"])
    return box["result"]


def _run(mod, *args, env_extra=None, stream=None):
    e = env.env_for_children(); e.update(env_extra or {})
    cmd = [PY, "-m", f"cuttoedit.engine.{mod}", *map(str, args)]
    if stream is None:
        r = subprocess.run(cmd, capture_output=True, text=True, env=e)
        if r.returncode: raise RuntimeError(f"{mod} failed:\n{r.stderr[-2500:]}")
        return r.stdout
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=e)
    tail = []
    for line in p.stdout:
        stream(line.strip()); tail = (tail + [line])[-40:]
    if p.wait(): raise RuntimeError(f"{mod} failed:\n{''.join(tail)[-2500:]}")


def _grid(paths, w=360, cols=4):
    ims = [cv2.imread(str(p)) for p in paths]; ims = [cv2.resize(i, (w, int(i.shape[0] * w / i.shape[1]))) for i in ims if i is not None]
    if not ims: raise RuntimeError("no frames rendered")
    h = max(i.shape[0] for i in ims); ims = [cv2.copyMakeBorder(i, 0, h - i.shape[0], 0, 0, cv2.BORDER_CONSTANT) for i in ims]
    while len(ims) % cols and len(ims) > cols: ims.append(np.zeros_like(ims[0]))
    rows = [np.hstack(ims[r:r + cols]) for r in range(0, len(ims), cols)]
    ok, buf = cv2.imencode(".jpg", np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 88])
    return Image(data=buf.tobytes(), format="jpeg")


def _project(pid):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", str(pid)): raise ValueError(f"unknown project_id {pid}")
    d = env.PROJECTS / pid
    if not (d / "meta.json").exists(): raise ValueError(f"unknown project_id {pid}; call start_project first")
    return d, json.loads((d / "meta.json").read_text())


WREF = re.compile(r"^@w(\d+)(\.end)?([+-]\d*\.?\d+)?$")
def _resolve(obj, words):
    """Turn word references like "@w17", "@w17.end", "@w17+0.3" into seconds on the transcript timeline."""
    if isinstance(obj, dict): return {k: _resolve(v, words) for k, v in obj.items()}
    if isinstance(obj, list): return [_resolve(v, words) for v in obj]
    if isinstance(obj, str):
        m = WREF.match(obj.strip())
        if m:
            i = int(m.group(1))
            if i >= len(words): raise ValueError(f"{obj}: transcript only has words 0..{len(words)-1}")
            base = words[i]["t1"] if m.group(2) else words[i]["t0"]
            return round(base + float(m.group(3) or 0), 3)
    return obj


DEFAULTS = {"renderer": "stellar.html", "look": "teal_orange", "bg_dim": 0.45, "bg_blur": 4, "grain": 0.01, "fade_out": 0.6}
def _templates():
    out = {}
    for base in (env.PKG / "templates", env.USER_TEMPLATES):
        if base.is_dir():
            for f in sorted(base.glob("*/template.json")):
                try: t = json.loads(f.read_text(encoding="utf-8")); t["_dir"] = str(f.parent); out[t["id"]] = t
                except Exception: pass
    return out


def _media_refs(obj, md):
    """'media:name' -> absolute path for a "src" field (b-roll, photo stickers), file:// URI inside html."""
    if isinstance(obj, dict): return {k: (str(md / v[6:]) if k == "src" and isinstance(v, str) and v.startswith("media:") else _media_refs(v, md)) for k, v in obj.items()}
    if isinstance(obj, list): return [_media_refs(v, md) for v in obj]
    if isinstance(obj, str) and "media:" in obj:
        return re.sub(r"media:([A-Za-z0-9._-]+)", lambda m: (md / m.group(1)).as_uri(), obj)
    return obj

_PATHISH = re.compile(r"^(~|/|\\\\|[A-Za-z]:[\\/])")
_FILEURI = re.compile(r"file://[^\s\"'()<>]+")


_PATHKEYS = {"src", "music_file", "music", "file", "path", "logo", "image", "img", "video", "font", "sfx", "watermark"}


def _guard_plan(obj, key=None):
    """ChatGPT mode: every file path or file:// link inside a plan must sit in the allowed folders."""
    from urllib.parse import urlsplit, unquote
    from urllib.request import url2pathname
    if isinstance(obj, dict):
        for k, v in obj.items(): _guard_plan(v, k)
    elif isinstance(obj, list):
        for v in obj: _guard_plan(v, key)
    elif isinstance(obj, str):
        if key in _PATHKEYS and _PATHISH.match(obj.strip()): _guard(obj.strip())
        for u in _FILEURI.findall(obj): _guard(url2pathname(unquote(urlsplit(u).path)))


def _prepare_plan(plan, words, project_dir=None):
    if isinstance(plan, str): plan = json.loads(plan)
    plan = _resolve(plan, words)
    if project_dir is not None: plan = _media_refs(plan, Path(project_dir) / "media")
    if SANDBOX is not None: _guard_plan(plan)
    base = dict(DEFAULTS)
    tid = plan.get("template")
    if tid:
        T = _templates().get(tid)
        if not T: raise ValueError(f"unknown template '{tid}'. Call list_templates.")
        d = json.loads(json.dumps(T.get("defaults", {})))
        theme = {**d.pop("theme", {}), **plan.get("theme", {})}
        base.update(d); base["theme"] = theme
    p = {**base, **{k: v for k, v in plan.items() if k != "theme"}}
    if "theme" in base: p["theme"] = base["theme"]
    elif "theme" in plan: p["theme"] = plan["theme"]
    warn = []
    for c in p.get("cards", []):
        if c.get("type") not in ("statement", "stat", "compare", "list", "custom", "counter", "collapse", "sun_city", "scale",
                                 "blackout", "strip", "paper_number", "map_route", "isotype", "newspaper", "bars", "graph", "orbit_chips",
                                 "fold_counter", "tower", "week_fail", "logo_reveal", "logo_end", "type_slam", "vox"):
            warn.append(f"unknown card type {c.get('type')}")
        if c.get("t1", 0) - c.get("t0", 0) < 1.0: warn.append(f"card at {c.get('t0')} is shorter than 1s - viewers can't read it")
    for c in p.get("captions", []):
        if c.get("accent") and len(c["accent"].get("w", "")) > 26: warn.append(f"accent '{c['accent']['w']}' is long; keep accents under ~22 chars")
    return p, warn


SETUP = {"running": False, "log": [], "error": None}

@mcp.tool()
def setup_cuttoedit() -> str:
    """One-time setup on this computer: downloads the speech and person-cutout models (~700 MB), a headless
    browser for graphics, and builds the sound-effects kit. Runs in the background: call it again every ~30 s
    until it reports ready:true (tell the user it can take 5-30 minutes on a slow connection)."""
    st = env.status()
    ready = all(st[k] for k in ("ffmpeg", "speech_model", "segmentation_model", "sfx_kit", "browser"))
    if not ready and not SETUP["running"]:
        SETUP.update(running=True, error=None)
        def go():
            try: env.setup(log=SETUP["log"].append)
            except Exception as e: SETUP["error"] = str(e)[-2000:]
            SETUP["running"] = False
        threading.Thread(target=go, daemon=True).start(); time.sleep(3)
    return json.dumps({"ready": ready, "in_progress": SETUP["running"], "error": SETUP["error"],
                       "recent_log": SETUP["log"][-5:], "status": st}, indent=1)


@mcp.tool()
def check_task(task_id: str):
    """Fetch the result of a step that was still working (start_project, preview, analyze_reference, clone_reel,
    compare_with_reel)."""
    return _collect(task_id, WAIT)


@mcp.tool()
def get_playbook() -> str:
    """The editing playbook: workflow, plan JSON format, every component with examples, pacing and quality rules.
    Read it before planning an edit."""
    return (env.PKG / "playbook.md").read_text(encoding="utf-8")


CLONE_STEPS = (
    "NEXT (do these in order):\n"
    "1. Tell the user in plain words, 5 short lines max, what makes this reel's style: pace, captions (look, size, where, "
    "how many words), transitions, camera moves, graphics/b-roll, colour, music feel. Use the numbers above, the sheets, "
    "and what you see - the measurements are estimates, trust your eyes where they disagree.\n"
    "2. Build it as a Cut To Edit style: start from the closest built-in template (get_template), then save_template with "
    "id 'cloned-<short-name>', label like 'Cloned: <creator or topic>', and defaults built ONLY from existing building "
    "blocks (caption styles, transition_style, look, camera, punch, cards, music_mood/bpm, snap_to_beat, fonts). Pass "
    "ref_id so the style gets a preview picture. Then save_choices(style=<that id>).\n"
    "3. Once the user's clip is loaded (start_project) and you have a plan, call compare_with_reel(project_id, plan, "
    "ref_id) and ask 'Does this look like the reel?' - adjust and compare again if they want changes, then continue the "
    "normal steps (storyboard...).\n"
    "Copy the STYLE only: never reuse the creator's footage, music, logo, characters or exact words.")


def _study(video_path, ref_meta=None):
    rid = uuid.uuid4().hex[:8]; out = env.HOME / "refs" / rid
    res = json.loads(_run("study", video_path, out).strip().splitlines()[-1])
    meta = {"ref_id": rid, "duration": res["duration_s"], "stills": res.get("stills", []), **(ref_meta or {})}
    (out / "meta.json").write_text(json.dumps(meta))
    short = {k: v for k, v in res.items() if k not in ("images", "stills")}
    short["transitions"] = {"counts": res["transitions"]["counts"], "list": res["transitions"]["list"][:20]}
    short["camera"] = {"seconds_by_move": res["camera"]["seconds_by_move"]}
    return rid, res, short


def _analyze_reference_impl(video_path: str) -> list:
    src = _resolve_video(video_path)
    rid, res, short = _study(src, {"source": str(src)})
    return [json.dumps({"ref_id": rid, **short}, indent=1) + "\n\n" + CLONE_STEPS] + [Image(path=p) for p in res["images"]]


def _clone_reel_impl(link: str, use_browser_login: bool = False, browser: str | None = None) -> list:
    from cuttoedit import reel
    try:
        got = reel.download(link, use_browser_login, browser)
    except reel.LoginNeeded:
        return ["LOGIN NEEDED - Instagram wants a logged-in account for this reel. Ask the user exactly this (one message):\n"
                "'Instagram needs you to be logged in to fetch this reel. Can I use the Instagram login from your web browser "
                "(Chrome, Edge, Firefox or Safari)? I only use it for this one download and don't save it. Or, if you prefer, "
                "download the reel on your phone (Share > Download), put it in Downloads and tell me the file name.'\n"
                "If they say yes: call clone_reel again with use_browser_login=true (and browser='firefox' etc. if they name "
                "one). If they send a file instead: analyze_reference(<file name>)."]
    try:
        rid, res, short = _study(got["path"], {"link": got["url"], "creator": got.get("creator"), "handle": got.get("handle")})
    finally:
        reel.forget(got["path"])          # never keep someone else's video
    head = {"ref_id": rid, "reel": {"link": got["url"], "creator": got.get("creator"), "used_browser_login": got["used_login"]}}
    return [json.dumps({**head, **short}, indent=1) + "\n\n" + CLONE_STEPS] + [Image(path=p) for p in res["images"]]


@mcp.tool()
def save_style(name: str, spec: dict) -> str:
    """Save a style description (palette, fonts, caption treatment, card types, pacing, sound) to reuse later."""
    env.STYLES.mkdir(parents=True, exist_ok=True)
    (env.STYLES / f"{re.sub(r'[^a-z0-9_-]+', '-', name.lower())}.json").write_text(json.dumps(spec, indent=1))
    return f"saved style '{name}'"


@mcp.tool()
def list_templates() -> str:
    """The template library: each template's name, one-line look, what it's best for / not for, energy (1-5) and tags.
    Use it to recommend a template from the user's script and goal (explain your pick in one line), or to show
    the user the options. Then call get_template for the chosen one before planning."""
    rows = []
    for t in _templates().values():
        rows.append({"id": t["id"], "name": t["label"], "look": t["tagline"], "best_for": t["best_for"], "avoid_for": t.get("avoid_for", []),
                     "energy": t.get("energy"), "tags": t.get("tags", []), "source": "yours" if str(env.USER_TEMPLATES) in t["_dir"] else "built-in"})
    return json.dumps(rows, indent=1, ensure_ascii=False)


@mcp.tool()
def get_template(template_id: str) -> str:
    """Full card for one template: palette, fonts, caption/big-word styles, card types, pacing targets, signature moves
    (when and how to use each), what it never does, and a worked example plan. Put "template": "<id>" in your plan to
    inherit its look; anything you set explicitly in the plan overrides the template."""
    T = _templates().get(template_id)
    if not T: return f"unknown template '{template_id}'. Options: {', '.join(_templates())}"
    ex = Path(T["_dir"]) / "example_plan.json"
    card = {k: v for k, v in T.items() if not k.startswith("_")}
    if ex.exists(): card["example_plan"] = json.loads(ex.read_text(encoding="utf-8"))
    uf = sorted(p.stem for p in env.FONTS.glob("*") if p.suffix.lower() in (".ttf", ".otf", ".woff", ".woff2")) if env.FONTS.exists() else []
    card["your_fonts"] = uf
    return json.dumps(card, indent=1, ensure_ascii=False)


@mcp.tool()
def save_template(template: dict, ref_id: str | None = None) -> str:
    """Save a NEW template you built from a reference video (after analyze_reference): same fields as get_template returns
    (id, label, tagline, best_for, avoid_for, tags, energy, pace, look, palette, fonts, captions, big, cards, sound,
    signature_moves, never, defaults). Its defaults must only use caption styles, big styles, cards, looks and fonts that
    exist (see get_playbook). Saved templates appear in list_templates for every future edit."""
    tid = re.sub(r"[^a-z0-9-]+", "-", str(template.get("id") or template.get("label", "my-template")).lower()).strip("-")
    d = env.USER_TEMPLATES / tid; d.mkdir(parents=True, exist_ok=True)
    if ref_id:
        try:
            _, rm = _ref(ref_id)
            if rm.get("link") or rm.get("creator"): template.setdefault("cloned_from", {"link": rm.get("link"), "creator": rm.get("creator")})
            st = [x["path"] for x in rm.get("stills", []) if Path(x["path"]).exists()]
            if len(st) >= 2:
                a, b = cv2.imread(st[1]), cv2.imread(st[-2])
                pv = np.hstack([cv2.resize(a, (270, 480)), cv2.resize(b, (270, 480))]); cv2.imwrite(str(d / "preview.jpg"), pv)
        except Exception:
            pass
    template["id"] = tid; (d / "template.json").write_text(json.dumps(template, indent=1, ensure_ascii=False), encoding="utf-8")
    return f"saved template '{tid}'" + (" with a preview picture" if (d / "preview.jpg").exists() else "")


COMMUNITY_DIR = env.HOME / "community"


@mcp.tool()
def community_styles(search: str = ""):
    """The COMMUNITY STYLE menu: styles made and shared by other Cut To Edit editors (reviewed before they're listed).
    Shows a numbered picture + list (name, look, best for, made by). Use it when the user says 'community styles',
    'what do other editors use', or is a beginner unsure what to ask for. Then use_community_style(<id>) on their pick.
    search filters by words in the name / look / tags."""
    from cuttoedit import community as cm
    try:
        idx = cm.index(COMMUNITY_DIR)
    except Exception as e:
        return f"Couldn't reach the community style library right now ({str(e)[:80]}). Check the internet and try again, or pick a built-in style (show_styles)."
    st = [x for x in idx.get("styles", []) if isinstance(x, dict) and cm.ID_RE.match(str(x.get("id", "")))]
    q = search.lower().strip()
    if q: st = [x for x in st if q in json.dumps(x, ensure_ascii=False).lower()]
    if not st:
        return ("No community styles yet" + (f" matching '{search}'" if q else "") + ". Tell the user: built-in styles are "
                "below (show_styles), and once they make a style they love they can share it with everyone - just say "
                "'share my style'.")
    st = st[:24]; tiles, rows = [], []
    for i, x in enumerate(st, 1):
        b = cm.preview(x["id"], COMMUNITY_DIR)
        im = cv2.imdecode(np.frombuffer(b, np.uint8), cv2.IMREAD_COLOR) if b else None
        if im is None: im = np.full((480, 540, 3), 40, np.uint8)
        im = cv2.resize(im, (540, 480)); bar = np.full((70, 540, 3), 20, np.uint8)
        cv2.putText(bar, f"{i}. {str(x.get('label', x['id']))[:26]}", (12, 48), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2, cv2.LINE_AA)
        tiles.append(np.vstack([bar, im]))
        rows.append(f"{i}. {x.get('label')} by {x.get('author', 'a Cut To Edit editor')} - {x.get('tagline', '')} "
                    f"Best for: {', '.join((x.get('best_for') or [])[:3])}. (id: {x['id']})")
    cols = min(4, len(tiles))
    while len(tiles) % cols: tiles.append(np.zeros_like(tiles[0]))
    grid = np.vstack([np.hstack(tiles[r:r + cols]) for r in range(0, len(tiles), cols)])
    grid = cv2.resize(grid, (grid.shape[1] * 3 // 4 // 2 * 2, grid.shape[0] * 3 // 4 // 2 * 2))
    ok, buf = cv2.imencode(".jpg", grid, [cv2.IMWRITE_JPEG_QUALITY, 85])
    return ["COMMUNITY STYLES - made by other editors. Show the picture and the list, then ask which one they'd like "
            "(a number). Recommend one in one line if you know their script.\n" + "\n".join(rows),
            Image(data=buf.tobytes(), format="jpeg")]


@mcp.tool()
def use_community_style(style_id: str) -> str:
    """Download a community style (id from community_styles), check it, and add it to the user's styles as
    'community-<id>'. Then save_choices(style='community-<id>') and get_template('community-<id>') before planning."""
    from cuttoedit import community as cm
    sid = str(style_id).strip().removeprefix("community-")
    t, pv = cm.fetch(sid)
    tid = f"community-{sid}"; d = env.USER_TEMPLATES / tid; d.mkdir(parents=True, exist_ok=True)
    t["id"] = tid; t["source"] = "community"
    (d / "template.json").write_text(json.dumps(t, indent=1, ensure_ascii=False), encoding="utf-8")
    if pv: (d / "preview.jpg").write_bytes(pv)
    return (f"Added '{t['label']}' by {t.get('author', 'a Cut To Edit editor')} as style id '{tid}'. Now: "
            f"save_choices(style='{tid}') and get_template('{tid}'), then carry on with the normal steps.")


@mcp.tool()
def share_style(template_id: str, author: str, description: str = "") -> str:
    """Share one of the user's OWN saved styles (from save_template / a cloned reel) with every Cut To Edit user.
    ASK first: the name to credit (author) and one line on what it's good for (description). Makes a small file in
    their Downloads (the style recipe + preview picture only: no video, voice, script, file paths or font files) and
    returns a link to the sharing form. Tell them: open the link, sign in to GitHub (free), drag the file into the
    'Style file' box, Submit. Prasheek reviews it, then it appears in everyone's Community styles."""
    from cuttoedit import community as cm
    T = _templates().get(template_id)
    if not T: return f"unknown style '{template_id}'. Their own styles: " + ", ".join(k for k, v in _templates().items() if str(env.USER_TEMPLATES) in v["_dir"])
    if str(env.USER_TEMPLATES) not in T["_dir"]: return "That's a built-in style - everyone already has it. Share a style the user made (save_template) instead."
    if T.get("source") == "community": return "That style came from the community library already - it's shared."
    pvf = Path(T["_dir"]) / "preview.jpg"
    zp, sid, warn = cm.package(T, pvf.read_bytes() if pvf.exists() else None, author, description,
                               Path.home() / "Downloads" if (Path.home() / "Downloads").is_dir() else env.HOME / "share")
    author = re.sub(r"[<>\n\r]", "", str(author or "")).strip()[:40] or "anonymous"
    link = cm.share_link(T["label"], author, description)
    return json.dumps({"file": str(zp), "share_link": link, "style_id": sid, "warnings": warn,
                       "tell_the_user": "Your style is packed in Downloads as " + zp.name + ". To share it: 1) open the link, "
                       "2) sign in to GitHub (free account), 3) drag that file into the 'Style file' box, 4) tick the box "
                       "and press Submit. Once it's approved it shows up in everyone's Community styles with your name."},
                      indent=1, ensure_ascii=False)


@mcp.tool()
def add_font(font_path: str, name: str | None = None) -> str:
    """Add the user's own font file (.ttf/.otf/.woff/.woff2) so templates and plans can use it by name
    (e.g. theme.capsFont = "MyBrandFont"). font_path can be a full path or just the file name (searched in Downloads,
    Desktop, Documents). Only for fonts the user owns or has a licence for (Google Fonts downloads are fine)."""
    src = _resolve_file(font_path, FONT_EXT, "font")
    if src.suffix.lower() not in FONT_EXT: raise ValueError("fonts must be .ttf, .otf, .woff or .woff2 files")
    env.FONTS.mkdir(parents=True, exist_ok=True); fam = re.sub(r"[^A-Za-z0-9 _-]+", "", name or src.stem)
    shutil.copy(src, env.FONTS / f"{fam}{src.suffix.lower()}")
    return f"font added as '{fam}' - use it in a plan as theme.capsFont / accentFont / bigFont / headFont = \"{fam}\""


@mcp.tool()
def list_styles() -> str:
    """Built-in looks plus styles the user saved."""
    saved = {p.stem: json.loads(p.read_text()) for p in env.STYLES.glob("*.json")} if env.STYLES.exists() else {}
    builtin = {"stellar": "deep-space navy + cyan/gold accents, word-lit captions with italic serif accent words, chrome-gradient words behind the head, story cards",
               "charcoal": "use card bg 'charcoal' + themes cyan/mint: dark fluted glass, silver condensed headlines",
               "paper": "use card bg 'paper': warm documentary paper look"}
    return json.dumps({"builtin": builtin, "saved": saved}, indent=1)


def _start_project_impl(video_path, remove_pauses: bool = True, pause_threshold_db: int | None = None) -> str:
    """Start editing a raw clip: removes dead-air pauses, transcribes with word-level timings, and finds where the
    speaker's head sits. Returns project_id and the numbered transcript. In plans, refer to words as "@w<index>"
    (start), "@w<index>.end", or "@w<index>+0.2"."""
    names = video_path if isinstance(video_path, list) else [x for x in re.split(r"\s*\|\s*|\n", str(video_path)) if x.strip()]
    srcs = [_resolve_video(n) for n in names] or [_resolve_video("latest")]
    st = env.status()
    if not (st["speech_model"] and st["segmentation_model"]): raise RuntimeError("run setup_cuttoedit first")
    pid = uuid.uuid4().hex[:8]; d = env.PROJECTS / pid; d.mkdir(parents=True)
    if len(srcs) == 1: src = srcs[0]
    else:                                   # several takes: normalise each to 1080x1920/30fps and join them in order
        parts = []
        for i, sp in enumerate(srcs):
            o = d / f"part{i}.mp4"; parts.append(o)
            subprocess.run([env.ffmpeg(), "-v", "error", "-y", "-i", str(sp), "-vf",
                            "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,setsar=1",
                            "-af", "aresample=48000", "-ac", "2", "-c:v", "libx264", "-crf", "15", "-preset", "veryfast", "-c:a", "aac", "-b:a", "192k", str(o)], check=True)
        (d / "parts.txt").write_text("".join(f"file '{p.as_posix()}'\n" for p in parts))
        src = d / "joined.mp4"
        subprocess.run([env.ffmpeg(), "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(d / "parts.txt"), "-c", "copy", str(src)], check=True)
        for p_ in parts: p_.unlink()
    if remove_pauses: _run("cut", src, d, "auto" if pause_threshold_db is None else pause_threshold_db, 0.3)
    else: subprocess.run([env.ffmpeg(), "-v", "error", "-y", "-i", str(src), "-vf", "fps=30", "-c:v", "libx264", "-crf", "14", "-c:a", "aac", str(d / "cut.mp4")], check=True)
    _run("words", d / "cut.mp4", d / "words.json")
    words = json.loads((d / "words.json").read_text())
    cap = cv2.VideoCapture(str(d / "cut.mp4")); W, H = int(cap.get(3)), int(cap.get(4))
    dur = env.duration(d / "cut.mp4")
    removed = json.loads((d / "cutmap.json").read_text())["removed_s"] if (d / "cutmap.json").exists() else 0
    meta = {"source": str(src), "clips": [str(x) for x in srcs], "duration": round(dur, 2), "width": W, "height": H, "removed_pause_s": removed, "words": len(words)}
    (d / "meta.json").write_text(json.dumps(meta))
    lines = " ".join(f"[{i}]{w['w']}@{w['t0']:.2f}" for i, w in enumerate(words))
    return (f"project_id: {pid}\n{json.dumps(meta)}\nOutput canvas is 1080x1920; the speaker's head top is usually near y≈560 "
            f"(check with look_at).\nTRANSCRIPT (index, word, start s):\n{lines}\n\nNEXT: tell the user the clips are ready (length, pauses cut, any "
            f"misheard/missing line vs their script). If they haven't picked a STYLE yet, show_styles now (or recommend one if they "
            f"said 'help me choose'); record it with save_choices(project_id, style=...). Then ask about the storyboard.")


VIDEO_EXT = {".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi", ".3gp"}
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif"}
FONT_EXT = {".ttf", ".otf", ".woff", ".woff2"}
SEARCH_DIRS = ["Downloads", "Desktop", "Movies", "Videos", "Documents", "Pictures", "OneDrive/Desktop", "OneDrive/Documents"]


def _scan_files(exts, limit=400):
    home = Path.home(); found = []
    for sub in SEARCH_DIRS:
        base = home / sub
        if not base.is_dir(): continue
        for root, dirs, files in os.walk(base):
            if len(Path(root).relative_to(base).parts) >= 3: dirs[:] = []
            dirs[:] = [d for d in dirs if not d.startswith(".")]
            for f in files:
                p = Path(root) / f
                if p.suffix.lower() in exts and "_edited" not in p.stem:
                    try: st = p.stat()
                    except OSError: continue
                    found.append((st.st_mtime, st.st_size, p))
            if len(found) > limit: break
    return sorted(found, reverse=True)


SANDBOX = None   # set in ChatGPT/HTTP mode: the only folders tools may read or write


def enable_http_sandbox():
    """Limit file access to the usual media folders + Cut To Edit's data folder (used when served over the internet)."""
    global SANDBOX
    home = Path.home()
    roots = [home / d for d in SEARCH_DIRS] + [home / "CutToEdit", env.HOME]
    extra = os.environ.get("CUTTOEDIT_ALLOW_DIRS", "")
    roots += [Path(x).expanduser() for x in extra.split(os.pathsep) if x.strip()]
    SANDBOX = [r.resolve() for r in roots]


def _guard(p):
    """In ChatGPT mode, refuse paths outside the allowed folders (symlinks and .. resolved first)."""
    p = Path(p)
    if SANDBOX is None: return p
    rp = p.expanduser().resolve()
    if any(rp == r or r in rp.parents for r in SANDBOX): return p
    raise ValueError(f"'{p}' is outside the folders Cut To Edit may use from ChatGPT (Downloads, Desktop, Movies, Videos, "
                     "Documents, Pictures). Ask the user to move the file into Downloads and tell you its name.")


def _resolve_file(name, exts, what="file"):
    """Full path, ~ path, or just a file name searched in Downloads/Desktop/Documents/Pictures/Videos."""
    raw = str(name).strip().strip('"').strip("'"); p = Path(raw).expanduser()
    if p.exists(): return _guard(p)
    fs = _scan_files(exts); key = p.name.lower()
    exact = [f for f in fs if f[2].name.lower() == key]
    if exact: return _guard(exact[0][2])
    part = [f for f in fs if key and key.rsplit(".", 1)[0] in f[2].name.lower()]
    if len(part) == 1: return _guard(part[0][2])
    if part: raise ValueError(f"several {what}s match: " + "; ".join(str(f[2]) for f in part[:8]) + " - ask the user which one")
    raise ValueError(f"couldn't find the {what} '{raw}'. Ask the user to put it in Downloads and tell you its name.")


def _scan_videos(limit=400):
    home = Path.home(); found = []
    for sub in SEARCH_DIRS:
        base = home / sub
        if not base.is_dir(): continue
        for root, dirs, files in os.walk(base):
            depth = Path(root).relative_to(base).parts
            if len(depth) >= 3: dirs[:] = []
            dirs[:] = [d for d in dirs if not d.startswith(".")]
            for f in files:
                p = Path(root) / f
                if p.suffix.lower() in VIDEO_EXT and "_edited" not in p.stem:
                    try: st = p.stat()
                    except OSError: continue
                    found.append((st.st_mtime, st.st_size, p))
            if len(found) > limit: break
    return sorted(found, reverse=True)


def _resolve_video(name: str) -> Path:
    """Accept a full path, a path with ~, a bare file name, or 'latest'."""
    raw = name.strip().strip('"').strip("'")
    p = Path(raw).expanduser()
    if p.exists(): return _guard(p)
    vids = _scan_videos()
    if raw.lower() in ("", "latest", "newest", "last", "my latest video", "most recent"):
        if vids: return _guard(vids[0][2])
        raise ValueError("no videos found in Downloads, Desktop, Movies, Videos or Documents")
    key = p.name.lower()
    exact = [v for v in vids if v[2].name.lower() == key]
    if exact: return _guard(exact[0][2])
    partial = [v for v in vids if key and key.rsplit(".", 1)[0] in v[2].name.lower()]
    if len(partial) == 1: return _guard(partial[0][2])
    if partial: raise ValueError("several videos match: " + "; ".join(str(v[2]) for v in partial[:8]) + " - ask the user which one")
    raise ValueError(f"couldn't find '{raw}'. Call find_videos to show the user their recent videos and let them pick.")


@mcp.tool()
def find_videos(name_contains: str = "", limit: int = 12) -> str:
    """List the user's most recent video files (Downloads, Desktop, Movies, Videos, Documents), newest first.
    Use this when the user doesn't give a full path ("edit my latest video", "the clip I just recorded", a file name)
    - show them the list (name, folder, when, size) and confirm which one before editing."""
    import datetime
    vids = [v for v in _scan_videos() if name_contains.lower() in v[2].name.lower()][:max(1, min(limit, 40))]
    if not vids: return "No videos found in Downloads, Desktop, Movies, Videos or Documents. Ask the user to move the clip into Downloads (e.g. AirDrop / WhatsApp / Google Drive from their phone) and try again."
    rows = [f"{i+1}. {v[2].name} | {v[2].parent} | {datetime.datetime.fromtimestamp(v[0]):%d %b %H:%M} | {v[1]/1e6:.0f} MB | path: {v[2]}" for i, v in enumerate(vids)]
    return "Most recent videos (newest first):\n" + "\n".join(rows)


@mcp.tool()
def look_at(project_id: str, times: list[float]) -> Image:
    """See raw frames of the (pause-cut) clip at given seconds - check framing, where the face is, what's in shot."""
    d, meta = _project(project_id); out = d / "look"; out.mkdir(exist_ok=True); paths = []
    cap = cv2.VideoCapture(str(d / "cut.mp4"))
    for i, t in enumerate(times[:12]):
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000); ok, fr = cap.read()
        if ok: p = out / f"f{i}.png"; cv2.imwrite(str(p), fr); paths.append(p)
    return _grid(paths)


def _preview_impl(project_id: str, plan: dict, times: list[float]) -> list:
    """Render fully composited stills of your plan at chosen seconds (transcript timeline, holds not applied).
    ALWAYS preview each card and each big-word moment before rendering, and fix overlaps, clipping, unreadable text."""
    d, meta = _project(project_id); words = json.loads((d / "words.json").read_text())
    p, warn = _prepare_plan(plan, words, d); pp = d / "plan_preview.json"; pp.write_text(json.dumps(p))
    out = d / "stills"; shutil.rmtree(out, ignore_errors=True)
    _run("compose", d / "cut.mp4", pp, out, env_extra={"CUTTOEDIT_STILLS": ",".join(str(t) for t in times[:8])})
    return [json.dumps({"warnings": warn}), _grid(sorted(out.glob("still_*.png")))]


@mcp.tool()
def analyze_reference(video_path: str):
    """Study a reference video FILE the user wants to imitate (full path or file name): every cut and its transition
    type, camera moves, faces/framing, split screen, on-screen text (position, size, colours, how often it changes),
    words per second and per caption, music tempo and beat-sync, SFX, colour grade. Returns the numbers plus sheets to
    look at (contact sheet, transitions, caption close-ups, key frames) and a ref_id for save_template /
    compare_with_reel. For an Instagram/TikTok/Shorts LINK use clone_reel instead. May return a pending task_id: then
    call check_task."""
    return _bounded("studying the reference video", _analyze_reference_impl, video_path)


@mcp.tool()
def clone_reel(link: str, use_browser_login: bool = False, browser: str | None = None):
    """The user pasted an Instagram reel link (TikTok / YouTube Shorts links work too) and wants their video edited in
    that style. Downloads the reel to THEIR computer, studies it in depth (same as analyze_reference), deletes the
    download, and returns the measurements, sheets to look at and a ref_id. Use it the moment a reel link appears - no
    need to ask first. Leave use_browser_login false: if Instagram needs a login, this tells you to ASK the user, and only
    after a clear yes call again with use_browser_login=true. Clones the STYLE only, never the content.
    May return a pending task_id: then call check_task."""
    return _bounded("fetching and studying the reel", _clone_reel_impl, link, use_browser_login, browser)


def _ref(ref_id):
    if not re.fullmatch(r"[a-f0-9]{8}", str(ref_id)): raise ValueError("unknown ref_id")
    d = env.HOME / "refs" / ref_id
    if not (d / "meta.json").exists(): raise ValueError("unknown ref_id - study the reel again (clone_reel / analyze_reference)")
    return d, json.loads((d / "meta.json").read_text())


def _compare_impl(project_id: str, plan: dict, ref_id: str) -> list:
    d, meta = _project(project_id); rd, rm = _ref(ref_id)
    stills = [s for s in rm.get("stills", []) if Path(s["path"]).exists()]
    if not stills: raise ValueError("no reference stills saved for that ref_id")
    pick = [stills[k] for k in sorted(set(int(round(x)) for x in np.linspace(0, len(stills) - 1, 4)))]
    total = float(meta.get("duration") or 30); rdur = float(rm.get("duration") or 30)
    times = [round(min(total - 0.2, max(0.2, s["t"] / rdur * total)), 2) for s in pick]
    words = json.loads((d / "words.json").read_text())
    p, warn = _prepare_plan(plan, words, d); pp = d / "plan_compare.json"; pp.write_text(json.dumps(p))
    out = d / "compare"; shutil.rmtree(out, ignore_errors=True)
    _run("compose", d / "cut.mp4", pp, out, env_extra={"CUTTOEDIT_STILLS": ",".join(str(t) for t in times)})
    mine = sorted(out.glob("still_*.png"))
    W, H = 300, 533; bar = 34

    def tile(path, text):
        im = cv2.imread(str(path)); im = cv2.resize(im, (W, H)) if im is not None else np.zeros((H, W, 3), np.uint8)
        top = np.full((bar, W, 3), 20, np.uint8)
        cv2.putText(top, text, (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (255, 255, 255), 1, cv2.LINE_AA)
        return np.vstack([top, im])
    row1 = np.hstack([tile(s["path"], f"REEL {s['t']:.1f}s") for s in pick])
    row2 = np.hstack([tile(mine[k] if k < len(mine) else "", f"YOURS {times[k]:.1f}s") for k in range(len(pick))])
    gap = np.full((10, row1.shape[1], 3), 255, np.uint8)
    ok, buf = cv2.imencode(".jpg", np.vstack([row1, gap, row2]), [cv2.IMWRITE_JPEG_QUALITY, 86])
    return [json.dumps({"warnings": warn, "note": "Top: the reel. Bottom: the user's clip with your plan at the same "
                        "points. Compare caption look/size/position, framing, graphics density, colour. Show it and ask "
                        "'Does this look like the reel? Anything to change?'"}), Image(data=buf.tobytes(), format="jpeg")]


@mcp.tool()
def compare_with_reel(project_id: str, plan: dict, ref_id: str):
    """Side-by-side check after cloning a reel: 4 moments of the reel (top) next to the user's clip rendered with your
    plan at the same points (bottom). Show it and ask if it looks right before the storyboard/render.
    May return a pending task_id: then call check_task."""
    return _bounded("rendering the side-by-side", _compare_impl, project_id, plan, ref_id)


@mcp.tool()
def start_project(video_path: str | list[str], remove_pauses: bool = True, pause_threshold_db: int | None = None):
    """Start editing a raw clip: removes dead-air pauses, transcribes with word-level timings, and finds where the
    speaker's head sits. video_path can be a full path, just a file name, or "latest" (newest video in
    Downloads/Desktop/Movies/Videos). Several takes/clips? Pass a list of names IN SCRIPT ORDER (or one string with
    names separated by |): they are joined into one clip first. Compare the transcript with the user's script and
    tell them if a line seems missing or repeated. Returns project_id and the numbered transcript. In plans, refer to words as
    "@w<index>" (start), "@w<index>.end", or "@w<index>+0.2". May return a pending task_id: then call check_task."""
    return _bounded("transcribing", _start_project_impl, video_path, remove_pauses, pause_threshold_db)


@mcp.tool()
def preview(project_id: str, plan: dict, times: list[float]):
    """Render fully composited stills of your plan at chosen seconds (transcript timeline, holds not applied).
    ALWAYS preview each card and each big-word moment before rendering, and fix overlaps, clipping, unreadable text.
    May return a pending task_id: then call check_task."""
    return _bounded("rendering preview stills", _preview_impl, project_id, plan, times)


@mcp.prompt(name="edit_my_video", title="Edit my video with Cut To Edit",
            description="Start a guided edit: pick a style, share your clips and script, check a storyboard, render.")
def edit_my_video() -> str:
    return ("I want to edit a video with Cut To Edit. Start the guided flow: first call show_styles and show me the style "
            "menu (with 'help me choose' and 'paste an Instagram reel link to copy its style' options), and tell me how to share my clips (put them in "
            "Downloads and tell you the names, in script order) and my script while I pick. Then go step by step: "
            "storyboard, fonts, brand colours, my own footage if needed, extras (music / logo / photos), final video. "
            "One question at a time.")


HOW_TO_USE = """CUT TO EDIT - HOW TO USE (show this to the user in plain words)

What it is: an AI video editor that lives inside the Claude (or ChatGPT/Codex) you already use. Give it a raw
talking-to-camera clip and it hands back a finished vertical short: pauses cut, word-timed captions, motion graphics
that match what you say, music, sound effects and colour grade. Everything renders on your own computer.

CONNECT IT
- Claude Desktop (Windows / Mac): double-click CutToEdit.mcpb (Mac: right-click > Open With > Claude, or drag it onto
  Settings > Extensions) > Install > switch it on > start a new chat. First use asks permission: choose "Allow always".
- Claude Code: install uv, unzip CutToEdit.mcpb to a folder, then
  claude mcp add cut-to-edit -s user -- uv run --directory "<folder>" src/server.py
- ChatGPT app (Plus/Pro/Business/Enterprise/Edu, on the web): run the ChatGPT starter once
    Mac:     curl -fsSL https://raw.githubusercontent.com/prashdev/Cut.To.Edit/main/install/chatgpt.sh | bash
    Windows: irm https://raw.githubusercontent.com/prashdev/Cut.To.Edit/main/install/chatgpt.ps1 | iex
  It prints a private https address ending in /mcp. In ChatGPT: Settings > turn on Developer mode, then
  Settings > Apps > Create > paste the address, Authentication "No authentication" > Create. Keep the window open while
  you edit; next time double-click "Cut To Edit for ChatGPT" on your Desktop (the free address changes each start -
  update it in ChatGPT if so). From ChatGPT, Cut To Edit can only open files in Downloads, Desktop, Movies, Videos,
  Documents and Pictures.
- Codex: add to ~/.codex/config.toml
  [mcp_servers.cut-to-edit]  command = "uvx"  args = ["--python", "3.12", "--from", "git+https://github.com/prashdev/Cut.To.Edit", "cuttoedit"]
  startup_timeout_sec = 180  tool_timeout_sec = 600

USE IT - just say: "Edit my video with Cut To Edit"
  (or pick "Edit my video with Cut To Edit" from the + menu). Then answer a few quick questions:
  1. Style - pick a number from the style menu, say "help me choose", or paste an Instagram reel link whose look
     you love ("Clone this reel: instagram.com/reel/...") - it studies the reel and copies the style
     ... or say "community styles" to use a style shared by other editors (and "share my style" to share yours)
  2. Your clips + script - put the clip(s) in Downloads and say the names (several takes? list them in order)
  3. Storyboard - a numbered preview of every key moment in about a minute; ask for changes here
  4. Fonts - keep the style's or drop your own .ttf/.otf in Downloads
  5. Brand colours - keep, send hex codes, or a logo
  6. Your footage - stock clips/photos only if your script shows real things
  7. Extras - your own music, a logo watermark, photos
  8. The finished video is saved next to your original clip (10-30 minutes on a laptop)

PRIVACY: your video never leaves your computer; Claude only sees the transcript and a few preview frames.
FIRST RUN: a one-time ~700 MB download (speech model, cut-out model, renderer), 5-30 minutes."""


@mcp.tool()
def how_to_use() -> str:
    """How to install, connect (Claude Desktop, Claude Code, ChatGPT/Codex) and use Cut To Edit, in plain words. Call it
    when the user asks how it works, how to set it up, or what to say to start."""
    return HOW_TO_USE


@mcp.tool()
def show_styles():
    """Show the user the style menu: one picture with every template (2 sample frames each, numbered) plus a plain-words
    list - name, what it looks like, what it's best for. Use this when asking "which style do you want?". Then recommend
    the one that fits their script best in one sentence and let them pick a number or name."""
    T = list(_templates().values()); tiles, rows = [], []
    for i, t in enumerate(T, 1):
        pv = Path(t["_dir"]) / "preview.jpg"
        im = cv2.imread(str(pv)) if pv.exists() else None
        if im is None: im = np.full((480, 540, 3), 40, np.uint8)
        im = cv2.resize(im, (540, 480)); bar = np.full((70, 540, 3), 20, np.uint8)
        cv2.putText(bar, f"{i}. {t['label']}", (12, 48), cv2.FONT_HERSHEY_SIMPLEX, 1.05, (255, 255, 255), 2, cv2.LINE_AA)
        tiles.append(np.vstack([bar, im]))
        rows.append(f"{i}. {t['label']} - {t['tagline']} Best for: {', '.join(t['best_for'][:3])}. (id: {t['id']})")
    cols = 4
    while len(tiles) % cols: tiles.append(np.zeros_like(tiles[0]))
    grid = np.vstack([np.hstack(tiles[r:r + cols]) for r in range(0, len(tiles), cols)])
    grid = cv2.resize(grid, (grid.shape[1] // 2 * 2 * 3 // 4 // 2 * 2, grid.shape[0] * 3 // 4 // 2 * 2))
    ok, buf = cv2.imencode(".jpg", grid, [cv2.IMWRITE_JPEG_QUALITY, 85])
    return ["STYLE MENU - show the picture, then ask exactly this (plain words, one short line per style):\n"
            "'Which editing style do you like for this video?'\n" + "\n".join(rows) +
            "\nOr:\n- Not sure? Say 'help me choose' - I'll pick the best one from your script and clips.\n"
            "- Love another creator's look? Paste the Instagram reel link (or send the video) and I'll copy its style.\n"
            "- Want to see styles other editors made? Say 'community styles'.\n"
            "If you already have their script/clips, add ONE line recommending a number and why. Save the answer with save_choices(style=...).",
            Image(data=buf.tobytes(), format="jpeg")]


def _beats(p, words, limit):
    """Pick the storyboard moments: hook, every card, every sticker/overlay, big words, the ending."""
    def said(t):
        near = [w["w"] for w in words if t - 1.2 <= w["t0"] <= t + .4]
        return " ".join(near[-8:])
    cand = [(min(1.2, words[-1]["t1"] * .1) if words else .5, "Hook: opening caption")]
    for c in p.get("cards", []):
        cand.append((c["t0"] + min(1.0, (c["t1"] - c["t0"]) * .65), f"Full-screen card '{c.get('type')}'" + (f": {c.get('headline')}" if c.get("headline") else "")))
    for o in p.get("overlays", []):
        lab = o.get("label") or o.get("text") or o.get("title") or o.get("icon") or ""
        cand.append((o["t0"] + min(.7, (o["t1"] - o["t0"]) * .6), f"Graphic '{o.get('type', 'html')}'" + (f": {lab}" if lab else "")))
    for b in p.get("big", []): cand.append((b["t0"] + .6, f"Big word: {b.get('word') or b.get('words', [{}])[0].get('w', '')}"))
    for c in p.get("captions", []):                      # the caption's key moment: its big / accent word landing
        ws = c.get("words") or []
        key = [w for w in ws if w.get("k") in ("b", "i") or w.get("hl")] or ([{"t": c.get("accent", {}).get("t")}] if c.get("accent") else [])
        if key and key[-1].get("t") is not None:
            tk = min(float(key[-1]["t"]) + .7, float(c.get("t1", key[-1]["t"])) - .05)
            cand.append((tk, "Caption: " + " ".join(str(w.get("w", "")) for w in ws)[:48]))
    for b in p.get("broll", []): cand.append((b["t0"] + .5, f"Your footage/photo: {Path(str(b.get('src', ''))).name}"))
    if words: cand.append((words[-1]["t1"] - .03, "Ending"))
    cand.sort(); out = []
    for t, what in cand:
        if out and t - out[-1][0] < .6: out[-1] = (out[-1][0], out[-1][1] + " + " + what); continue
        out.append((t, what))
    if len(out) > limit:
        keep = [out[0]] + sorted(sorted(out[1:-1], key=lambda x: -len(x[1]))[:limit - 2]) + [out[-1]]; out = sorted(keep)
    return [(round(t, 2), w, said(t)) for t, w in out]


def _storyboard_impl(project_id: str, plan: dict, max_frames: int = 12) -> list:
    d, meta = _project(project_id); words = json.loads((d / "words.json").read_text())
    p, warn = _prepare_plan(plan, words, d); pp = d / "plan_storyboard.json"; pp.write_text(json.dumps(p))
    beats = _beats(p, words, max(4, min(16, max_frames)))
    out = d / "storyboard"; shutil.rmtree(out, ignore_errors=True)
    _run("compose", d / "cut.mp4", pp, out, env_extra={"CUTTOEDIT_STILLS": ",".join(str(b[0]) for b in beats)})
    stills = sorted(out.glob("still_*.png"))
    for i, f in enumerate(stills):
        im = cv2.imread(str(f)); cv2.rectangle(im, (0, 0), (300, 120), (20, 20, 20), -1)
        cv2.putText(im, f"#{i + 1}  {beats[i][0]:.1f}s", (18, 85), cv2.FONT_HERSHEY_SIMPLEX, 2.0, (255, 255, 255), 4, cv2.LINE_AA)
        cv2.imwrite(str(f), im)
    ch = _choices(d); ch["storyboard_at"] = time.time(); (d / "choices.json").write_text(json.dumps(ch, indent=1))
    lines = [f"#{i + 1} at {t:.1f}s | says: \"{s_}\" | shows: {w}" for i, (t, w, s_) in enumerate(beats)]
    dur = meta["duration"]
    est = f"Full render will take roughly {int(dur * 20 / 60) + 1}-{int(dur * 60 / 60) + 1} minutes on a typical laptop."
    return ["STORYBOARD (show the picture, then walk the user through each numbered frame in one short line, and ask: "
            "'Anything to change before I render? You can say e.g. \"#3 bigger\", \"different graphic on #5\", \"faster\".')\n"
            + "\n".join(lines) + "\n" + est + ("\nwarnings: " + "; ".join(warn) if warn else ""), _grid(stills, w=300, cols=4)]


@mcp.tool()
def storyboard(project_id: str, plan: dict, max_frames: int = 12):
    """Storyboard BEFORE rendering: renders one finished-looking frame for every key moment of the plan (hook, each card,
    each graphic/sticker, b-roll, ending), numbered, with what is being said at that moment. Takes ~1 minute instead of the
    10+ minutes of a full render, so the user can give feedback cheaply. Show it, collect feedback, edit the plan, and
    storyboard again if the changes were big. May return a pending task_id: then call check_task."""
    return _bounded("drawing storyboard", _storyboard_impl, project_id, plan, max_frames)


@mcp.tool()
def find_media(name_contains: str = "", kind: str = "any", limit: int = 20) -> str:
    """List the user's recent photos and video clips (Downloads, Desktop, Pictures, Videos, Documents) - for stock
    footage, b-roll, product shots, logos, historical photos they want in the edit. kind: any | image | video."""
    import datetime
    ex = IMAGE_EXT if kind == "image" else VIDEO_EXT if kind == "video" else IMAGE_EXT | VIDEO_EXT
    fs = [f for f in _scan_files(ex) if name_contains.lower() in f[2].name.lower()][:max(1, min(limit, 60))]
    if not fs: return "No matching photos or videos found. Ask the user to put them in Downloads (any names) and try again."
    return "Recent media (newest first):\n" + "\n".join(
        f"{i + 1}. {f[2].name} | {'video' if f[2].suffix.lower() in VIDEO_EXT else 'image'} | {datetime.datetime.fromtimestamp(f[0]):%d %b %H:%M} | {f[1] / 1e6:.1f} MB | path: {f[2]}"
        for i, f in enumerate(fs))


@mcp.tool()
def add_media(project_id: str, files: list[str]):
    """Bring the user's own stock photos / video clips into a project (full paths or just file names). Returns, for each,
    the "media:<name>" reference to use in the plan plus its size/length, and a contact sheet so you can SEE them and
    match each one to the line of the script it illustrates. Use them as:
      - full-screen b-roll: "broll": [{"t0","t1","src":"media:x.mp4","start":0,"zoom":1.08,"speaker":false}]
        (speaker:true keeps the cut-out speaker in front of the footage, like a green screen)
      - a die-cut photo sticker: overlay {"type":"photo","src":"media:x.jpg","x","y","w","label","t0","t1"}
      - inside custom card html: <img src="media:x.jpg">.
    Only use media the user owns or has a licence for."""
    d, meta = _project(project_id); md = d / "media"; md.mkdir(exist_ok=True); rows, thumbs = [], []
    for n in files:
        src = _resolve_file(n, IMAGE_EXT | VIDEO_EXT, "photo or video")
        name = re.sub(r"[^A-Za-z0-9._-]+", "_", src.name); dst = md / name; shutil.copy(src, dst)
        if dst.suffix.lower() in VIDEO_EXT:
            cap = cv2.VideoCapture(str(dst)); n_ = cap.get(7); fps = cap.get(5) or 30; cap.set(1, n_ // 2); ok, fr = cap.read()
            info = f"video {int(cap.get(3))}x{int(cap.get(4))}, {n_ / fps:.1f}s"
        else:
            fr = cv2.imread(str(dst)); ok = fr is not None; info = f"image {fr.shape[1]}x{fr.shape[0]}" if ok else "image"
        rows.append(f"media:{name} | {info}")
        if ok:
            t_ = d / "media" / f"_thumb_{len(thumbs)}.jpg"; h = 360; fr = cv2.resize(fr, (int(fr.shape[1] * h / fr.shape[0]), h))
            cv2.putText(fr, str(len(thumbs) + 1), (10, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.3, (0, 255, 255), 3); cv2.imwrite(str(t_), fr); thumbs.append(t_)
    out = ["Added:\n" + "\n".join(f"{i + 1}. {r}" for i, r in enumerate(rows))]
    if thumbs: out.append(_grid(thumbs, w=300, cols=4))
    return out


@mcp.tool()
def colors_from_image(image_path: str, count: int = 5) -> str:
    """Pull the main brand colours (hex) out of a logo, brand sheet or screenshot (full path or file name). Show the user
    the hex codes, confirm, then put them in the plan's "theme" (accent / ink / card / highlight, and accent2-4 for
    Gen Z Chaos)."""
    src = _resolve_file(image_path, IMAGE_EXT, "image")
    im = cv2.imread(str(src), cv2.IMREAD_UNCHANGED)
    if im is None: raise ValueError("couldn't open that image")
    if im.ndim == 3 and im.shape[2] == 4: px = im[im[..., 3] > 128][:, :3]
    else: px = im.reshape(-1, im.shape[-1])[:, :3] if im.ndim == 3 else cv2.cvtColor(im, cv2.COLOR_GRAY2BGR).reshape(-1, 3)
    px = px[::max(1, len(px) // 40000)].astype(np.float32)
    k = max(2, min(8, count + 2))
    _, lab, cen = cv2.kmeans(px, k, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 1.0), 3, cv2.KMEANS_PP_CENTERS)
    share = np.bincount(lab.ravel(), minlength=k) / len(lab)
    cols, kept = [], []
    for i in np.argsort(-share):
        if any(np.linalg.norm(cen[i] - cen[j]) < 60 for j in kept): continue   # skip edge/antialias shades
        kept.append(i)
        b, g, r = cen[i]; mx, mn = max(r, g, b), min(r, g, b); sat = (mx - mn) / (mx + 1e-6)
        hx = "#%02x%02x%02x" % (int(r), int(g), int(b))
        kind = "near-white (background?)" if mn > 225 else "near-black (text?)" if mx < 40 else "colour" if sat > .25 else "grey"
        cols.append(f"{hx}  {share[i] * 100:.0f}%  {kind}")
    return "Main colours (most used first):\n" + "\n".join(cols[:count + 2]) + "\nSuggest: the strongest 'colour' as accent, a second one as card/highlight; keep text white or near-black for readability."


def _render_job(jid, d, p, holds, music, output):
    J = JOBS[jid]
    try:
        src, plan_path = d / "cut.mp4", d / "plan.json"; plan_path.write_text(json.dumps(p))
        if p.get("end_at"):                     # drop a stray word / outtake after the last line ("end_at": "@w78.end+0.25")
            J["stage"] = "trimming the end"; tr = d / "cut_trim.mp4"
            subprocess.run([env.ffmpeg(), "-v", "error", "-y", "-i", str(src), "-t", str(float(p["end_at"])), "-c:v", "libx264", "-crf", "14",
                            "-preset", "veryfast", "-af", f"afade=t=out:st={max(0, float(p['end_at']) - 0.06):.3f}:d=0.06", "-c:a", "aac", "-b:a", "192k", str(tr)], check=True)
            src = tr
        if holds:
            J["stage"] = "adding pauses"; (d / "holds.json").write_text(json.dumps(holds))
            _run("extend", src, plan_path, d / "holds.json", d / "ext")
            src, plan_path = d / "ext" / "ext.mp4", d / "ext" / "plan_ext.json"; p = json.loads(plan_path.read_text())
        dur = env.duration(src)
        if music == "auto":
            J["stage"] = "composing music"
            relief = [c for c in p.get("captions", []) if c.get("music_relief")]
            if relief and "music_relief_at" not in p: p["music_relief_at"] = relief[0]["t0"]
            plan_path.write_text(json.dumps(p)); _run("music", plan_path, dur, d / "music.wav")
            p.update(music_file=str(d / "music.wav"), music_vol=p.get("music_vol", 0.32))
        elif music and music != "none":
            p.update(music_file=str(Path(music).expanduser()), music_vol=p.get("music_vol", 0.25))
        if p.get("snap_to_beat") and p.get("music_file"):          # podcast style: cuts land on the music beat
            J["stage"] = "finding the beat"
            from cuttoedit.engine.beats import beat_times, snap
            try: p = snap(p, beat_times(p["music_file"], dur), p.get("snap_window", 0.15))
            except Exception as e: J.setdefault("notes", []).append(f"beat snap skipped: {e}")
        plan_path.write_text(json.dumps(p))
        J["stage"] = "rendering frames"; total = int(dur * 30)
        def prog(line):
            m = re.match(r"frame (\d+)/(\d+)", line)
            if m: J["progress"] = f"{m.group(1)}/{m.group(2)} frames"
        _run("compose", src, plan_path, d / "master.mp4", stream=prog)
        J["stage"] = "encoding for upload"
        subprocess.run([env.ffmpeg(), "-v", "error", "-y", "-i", str(d / "master.mp4"), "-c:v", "libx264", "-preset", "medium", "-crf", "21",
                        "-maxrate", "14M", "-bufsize", "28M", "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", str(output)], check=True)
        J.update(stage="done", output=str(output), duration=round(env.duration(output), 2), seconds=round(time.time() - J["started"]))
    except Exception as e:
        J.update(stage="failed", error=str(e)[-3000:])


def _choices(d):
    f = d / "choices.json"
    return json.loads(f.read_text()) if f.exists() else {}


@mcp.tool()
def save_choices(project_id: str, style: str = "", font: str = "", colors: list[str] | None = None, media: str = "",
                 extras: str = "", notes: str = "") -> str:
    """Record the user's answers from the guided questionnaire (call after each answer; empty fields stay as they were).
    style: template id they picked, or "auto:<id>" when they asked you to choose. font: "template" or the font name.
    colors: hex list, or [] to keep the style's. media: "illustrations", "none" or the media:<names> you added.
    extras: "none" or what they added (e.g. "music: media:song.mp3", "watermark: media:logo.png").
    The storyboard is tracked automatically when you call storyboard. Returns what is still left to ask, in order."""
    d, meta = _project(project_id); c = _choices(d); changed = False
    defaults = {"font": "template", "media": "illustrations", "extras": "none"}
    for k, v in (("style", style), ("font", font), ("media", media), ("extras", extras), ("notes", notes)):
        if not v: continue
        if k == "style" and c.get("style") not in (None, v): changed = True           # restyled after a storyboard
        if k in defaults and v not in (defaults[k], "none"): changed = True          # their own font / footage / extras
        c[k] = v
    if colors is not None:
        if colors and colors != c.get("colors"): changed = True
        c["colors"] = colors
    if changed: c["changed_at"] = time.time()
    (d / "choices.json").write_text(json.dumps(c, indent=1))
    todo = _todo(c)
    return "Saved: " + json.dumps(c) + ("\nStill to do, in this order (one question per message):\n- " + "\n- ".join(todo) if todo else "\nAll answered - render now.")


def _todo(c):
    todo = []
    if not c.get("style"): todo.append("STYLE: show_styles - pick a number / 'help me choose' / send a video to copy")
    if not c.get("storyboard_at"): todo.append("STORYBOARD: write the plan, call storyboard, walk through it and get their OK")
    if not c.get("font"): todo.append("FONTS: keep the style's font or upload their own .ttf/.otf (add_font)")
    if "colors" not in c: todo.append("BRAND COLOURS: keep the style's, hex codes, or from a logo (colors_from_image)")
    if not c.get("media"): todo.append("FOOTAGE: if the script shows real things ask for stock clips/photos (find_media/add_media); otherwise tell them you'll use illustrations and save media='illustrations'")
    if not c.get("extras"): todo.append("EXTRAS: 'Anything else to add? Your own music, a logo watermark, photos - put them in Downloads and tell me the names, or say no.'")
    if c.get("storyboard_at") and c.get("changed_at", 0) > c["storyboard_at"]: todo.append("FINAL STORYBOARD: fonts/colours/footage/extras changed after the last storyboard - show it again and get their OK")
    return todo


@mcp.tool()
def render(project_id: str, plan: dict, holds: list[dict] | None = None, music: str = "auto", output_path: str | None = None) -> str:
    """Render the final 1080x1920 MP4 in the background. holds = breathing pauses [{"at": "@w17.end", "dur": 1.2}]
    placed INSIDE cards so reveals land (freeze + silence; music swells). music = "auto" (original score, see
    music_mood in the playbook), "none", or a path to a licensed track. Returns a job_id; poll render_status."""
    d, meta = _project(project_id); words = json.loads((d / "words.json").read_text())
    missing = _todo(_choices(d))
    if missing:
        return ("NOT RENDERED - the guided questionnaire isn't finished. Do these first, one question per message, and "
                "record each answer with save_choices:\n- " + "\n- ".join(missing))
    p, warn = _prepare_plan(plan, words, d); hl = _resolve(holds or [], words)
    for h in hl:
        h["at"] = float(h["at"]); h["exact"] = True
        if not any(c["t0"] < h["at"] < c["t1"] for c in p.get("cards", [])) and h["at"] < meta["duration"] - 0.1:
            warn.append(f"hold at {h['at']:.2f}s is not inside a card - the speaker will freeze on screen")
    src = Path((meta.get("clips") or [meta["source"]])[0]); output = _guard(Path(output_path).expanduser()) if output_path else src.with_name(src.stem + "_edited.mp4")
    if music not in ("auto", "none", "", None): _guard(Path(music).expanduser())
    jid = uuid.uuid4().hex[:6]; JOBS[jid] = {"stage": "queued", "started": time.time(), "warnings": warn}
    threading.Thread(target=_render_job, args=(jid, d, p, hl, music, output), daemon=True).start()
    return json.dumps({"job_id": jid, "warnings": warn, "note": "rendering takes roughly 20-60 s per second of video depending on the computer; poll render_status every minute or so"})


@mcp.tool()
def render_status(job_id: str) -> str:
    """Progress of a render job; when done, gives the output file path."""
    J = JOBS.get(job_id)
    if not J: return "unknown job_id (jobs are lost if the server restarted)"
    return json.dumps({k: v for k, v in J.items() if k != "started"} | {"elapsed_s": round(time.time() - J["started"])})


def main():
    """cuttoedit            -> stdio (Claude Desktop, Claude Code, Codex)
    cuttoedit chatgpt    -> HTTPS connector for the ChatGPT app (tunnel + secret address)
    cuttoedit http       -> plain local HTTP server on 127.0.0.1 (bring your own tunnel)"""
    args = sys.argv[1:]
    if args and args[0] in ("chatgpt", "http", "--http"):
        from cuttoedit import chatgpt
        rest = args[1:] + (["--no-tunnel"] if args[0] != "chatgpt" else [])
        return chatgpt.main(rest)
    if args and args[0] in ("-h", "--help", "help"):
        print(main.__doc__); return
    mcp.run()


if __name__ == "__main__":
    main()
