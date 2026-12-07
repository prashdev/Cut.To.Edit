# Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
# Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
# copy, redistribute, sell or publish modified versions of this code without written permission.
"""Community styles: styles made by other Cut To Edit users, reviewed by the maintainer and shared with everyone.

Library: the `community/` folder of the GitHub repo (index.json + <id>/template.json + <id>/preview.jpg), read over
plain HTTPS from raw.githubusercontent.com. Sharing: `package()` makes a small zip (style recipe + preview picture, no
video, no voice, no script, no file paths, no custom font files) that the user uploads through a GitHub issue form;
once the maintainer adds the label `approved-style`, a GitHub Action validates it again and publishes it.

A style is data, but its strings end up inside the page that draws the graphics, so everything is validated twice
(when shared and when installed): no scripts / event handlers / links / file paths / remote URLs, known fonts only,
size limits, and the preview picture is re-encoded.
"""
import io, json, os, re, time, zipfile, urllib.request
from pathlib import Path

REPO = "prashdev/Cut.To.Edit"
BASE = os.environ.get("CUTTOEDIT_COMMUNITY_BASE", f"https://raw.githubusercontent.com/{REPO}/main/community")
ISSUE_FORM = f"https://github.com/{REPO}/issues/new"
MAX_JSON = 200_000
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{2,40}$")
BAD = re.compile(r"<\s*/?\s*(script|iframe|object|embed|link|meta|base|form|svg|img|video|audio|style)\b|javascript:|vbscript:|"
                 r"\bon[a-z]+\s*=|srcdoc|@import|url\s*\(|expression\s*\(|file:|https?://|//[a-z0-9-]+\.[a-z]|\bdata:|"
                 r"^\s*(~|/|\\\\|[a-z]:[\\/])", re.I)
GENERIC = {"serif", "sans-serif", "monospace", "cursive", "system-ui", "fantasy", "inherit", "ui-sans-serif", "ui-serif"}
DROP_KEYS = {"cloned_from", "_dir", "example_plan", "your_fonts", "source"}


def builtin_fonts():
    css = Path(__file__).parent / "engine" / "templates" / "fonts.css"
    try: return {m.strip("'\" ") for m in re.findall(r"font-family:\s*([^;}]+)", css.read_text(encoding="utf-8"))}
    except OSError: return set()


def slug(s):
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9-]+", "-", str(s).lower())).strip("-")[:40] or "style"


def _walk(o, path=""):
    if isinstance(o, dict):
        for k, v in o.items(): yield from _walk(v, f"{path}.{k}")
    elif isinstance(o, list):
        for i, v in enumerate(o): yield from _walk(v, f"{path}[{i}]")
    else:
        yield path, o


def _fix_fonts(o, fonts, warn, key=""):
    """Replace font families that aren't bundled (e.g. the sharer's own font files) with Inter Tight."""
    if isinstance(o, dict): return {k: _fix_fonts(v, fonts, warn, k) for k, v in o.items()}
    if isinstance(o, list): return [_fix_fonts(v, fonts, warn, key) for v in o]
    if isinstance(o, str) and "font" in key.lower() and "size" not in key.lower() and "weight" not in key.lower():
        fams = [f.strip().strip("'\"") for f in o.split(",") if f.strip()]
        if fams and not all(f in fonts or f.lower() in GENERIC for f in fams):
            keep = [f for f in fams if f in fonts or f.lower() in GENERIC]
            warn.append(f"font '{o}' isn't built in, so other people won't have it - shared as Inter Tight")
            return ", ".join(f"'{f}'" if " " in f else f for f in (keep or ["Inter Tight", "sans-serif"]))
    return o


def clean(template: dict, fonts=None):
    """-> (clean template, warnings). Raises ValueError if it can't be made safe."""
    if not isinstance(template, dict): raise ValueError("a style must be a JSON object")
    fonts = fonts if fonts is not None else builtin_fonts(); warn = []
    t = {k: v for k, v in template.items() if k not in DROP_KEYS and not str(k).startswith("_")}
    for k in ("label", "tagline"):
        if not isinstance(t.get(k), str) or not t[k].strip(): raise ValueError(f"the style needs a '{k}'")
    if not isinstance(t.get("defaults"), dict): raise ValueError("the style needs its 'defaults' (the settings it applies)")
    t["best_for"] = [str(x)[:80] for x in (t.get("best_for") or [])][:8] or ["talking-head videos"]
    t = _fix_fonts(t, fonts, warn)
    for p, v in _walk(t):
        if isinstance(v, str):
            if len(v) > 2000: raise ValueError(f"{p} is too long")
            if BAD.search(v): raise ValueError(f"{p} contains something that isn't allowed in a shared style "
                                               f"(code, a link, a web address or a file path): {v[:60]!r}")
        elif not (v is None or isinstance(v, (bool, int, float))): raise ValueError(f"{p} has an unsupported value")
    if len(json.dumps(t)) > MAX_JSON: raise ValueError("the style is too big to share")
    return t, warn


def clean_preview(data: bytes):
    """Decode + re-encode the preview so nothing but pixels survives. -> jpeg bytes or None."""
    import cv2, numpy as np
    if not data or len(data) > 3_000_000: return None
    im = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if im is None or im.shape[0] < 50 or im.shape[1] < 50: return None
    im = cv2.resize(im, (540, 480)); ok, buf = cv2.imencode(".jpg", im, [cv2.IMWRITE_JPEG_QUALITY, 85])
    return buf.tobytes() if ok else None


def package(template: dict, preview: bytes | None, author: str, description: str, out_dir: Path):
    """Make the shareable zip. -> (zip path, style id, warnings)"""
    t, warn = clean(template)
    author = re.sub(r"[<>\n\r]", "", str(author or "").strip())[:40] or "anonymous"
    sid = slug(t.get("label"))
    if not ID_RE.match(sid): sid = slug("style-" + sid)
    t["id"] = sid; t["author"] = author
    if description: t["description"] = re.sub(r"[<>]", "", str(description))[:300]
    t, w2 = clean(t); warn += w2
    pv = clean_preview(preview) if preview else None
    if pv is None: warn.append("no preview picture - it will show as a grey tile until one is added")
    out_dir.mkdir(parents=True, exist_ok=True); zp = out_dir / f"CutToEdit-style-{sid}.zip"
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("template.json", json.dumps(t, indent=1, ensure_ascii=False))
        if pv: z.writestr("preview.jpg", pv)
    return zp, sid, warn


def read_zip(data: bytes):
    """Validate an uploaded style zip. -> (template, preview bytes|None)"""
    if len(data) > 5_000_000: raise ValueError("file too big")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = {Path(n).name: n for n in z.namelist() if not n.endswith("/")}
        if "template.json" not in names: raise ValueError("zip has no template.json")
        if z.getinfo(names["template.json"]).file_size > MAX_JSON: raise ValueError("template.json too big")
        t = json.loads(z.read(names["template.json"]).decode("utf-8"))
        pv = z.read(names["preview.jpg"]) if "preview.jpg" in names and z.getinfo(names["preview.jpg"]).file_size < 3_000_000 else None
    t, _ = clean(t)
    return t, (clean_preview(pv) if pv else None)


def share_link(label, author, description):
    from urllib.parse import urlencode
    q = {"template": "share-style.yml", "title": f"Community style: {label}"[:120], "style-name": label[:80],
         "author": author[:40], "description": (description or "")[:300], "labels": "community-style"}
    return ISSUE_FORM + "?" + urlencode(q)


# ---------------------------------------------------------------- reading the library (user side)
def _get(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": "cut-to-edit"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(6_000_000)


def index(cache_dir: Path, max_age=3600):
    f = cache_dir / "index.json"
    if f.exists() and time.time() - f.stat().st_mtime < max_age:
        try: return json.loads(f.read_text(encoding="utf-8"))
        except ValueError: pass
    try:
        data = json.loads(_get(f"{BASE}/index.json").decode("utf-8"))
        cache_dir.mkdir(parents=True, exist_ok=True); f.write_text(json.dumps(data), encoding="utf-8")
        return data
    except Exception:
        if f.exists(): return json.loads(f.read_text(encoding="utf-8"))
        raise


def preview(sid, cache_dir: Path):
    if not ID_RE.match(sid): return None
    f = cache_dir / "previews" / f"{sid}.jpg"
    if f.exists() and time.time() - f.stat().st_mtime < 86400: return f.read_bytes()
    try:
        b = clean_preview(_get(f"{BASE}/{sid}/preview.jpg"))
        if b: f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(b)
        return b
    except Exception:
        return f.read_bytes() if f.exists() else None


def fetch(sid):
    """Download + validate one community style. -> (template, preview bytes|None)"""
    if not ID_RE.match(sid): raise ValueError("unknown community style")
    t, _ = clean(json.loads(_get(f"{BASE}/{sid}/template.json").decode("utf-8")))
    try: pv = clean_preview(_get(f"{BASE}/{sid}/preview.jpg"))
    except Exception: pv = None
    return t, pv
