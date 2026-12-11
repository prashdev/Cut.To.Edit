# Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
# Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
# copy, redistribute, sell or publish modified versions of this code without written permission.
"""Claude Desktop extension launcher.

Claude Desktop never updates extensions installed from a file, so Cut To Edit updates itself: "update Cut To Edit"
downloads the newest code from the official GitHub repo into ~/.cuttoedit/app/<version>/ (see
cuttoedit/selfupdate.py). On every start this launcher picks the newest downloaded copy that is
  - complete (it has the ok.json written only after a verified, fully extracted download),
  - newer than the copy built into this extension, and
  - satisfied by the Python packages this extension already installed (same dependency list),
and falls back to the built-in copy if there is none or if it fails to load. Users never lose a working tool."""
import os, sys, json, re
from pathlib import Path

HERE = Path(__file__).resolve().parent                 # <extension>/src
EXT = HERE.parent                                       # <extension> (manifest.json, pyproject.toml)
os.environ["CUTTOEDIT_EXTENSION_DIR"] = str(EXT)        # tells the code it runs as the Claude Desktop extension


def _home():
    env = os.environ.get("CUTTOEDIT_HOME") or os.environ.get("EDITAGENT_HOME")
    if env: return Path(env)
    new, old = Path.home() / ".cuttoedit", Path.home() / ".editagent"
    return old if (not new.exists() and old.exists()) else new


def _vt(v):
    return tuple(int(x) for x in re.findall(r"\d+", str(v))[:4])


def _deps(text):
    m = re.search(r"(?ms)^dependencies\s*=\s*\[(.*?)^\]", text)          # up to the closing ] on its own line
    return sorted(re.findall(r'"([^"]+)"', m.group(1))) if m else None


def _builtin_version():
    m = re.search(r'__version__\s*=\s*"([^"]+)"', (HERE / "cuttoedit" / "__init__.py").read_text(encoding="utf-8"))
    return m.group(1) if m else "0"


def _pick_update():
    try:
        root = _home() / "app"; mine = _vt(_builtin_version())
        have = _deps((EXT / "pyproject.toml").read_text(encoding="utf-8"))
        best = None
        for d in root.iterdir() if root.is_dir() else []:
            ok = d / "ok.json"
            if not ok.is_file() or not (d / "cuttoedit" / "__init__.py").is_file(): continue
            info = json.loads(ok.read_text(encoding="utf-8"))
            if _vt(info.get("version")) <= mine or info.get("deps") != have: continue
            if best is None or _vt(info["version"]) > _vt(best[1]): best = (d, info["version"])
        return best
    except Exception:
        return None


def _drop_cuttoedit_modules():
    for k in [k for k in sys.modules if k == "cuttoedit" or k.startswith("cuttoedit.")]: del sys.modules[k]


upd = _pick_update()
if upd:
    sys.path.insert(0, str(upd[0]))
    try:
        from cuttoedit.server import main
        os.environ["CUTTOEDIT_RUNNING_UPDATE"] = upd[1]
    except Exception as e:                              # broken download: use the built-in copy instead
        print(f"Cut To Edit: downloaded update {upd[1]} failed to load ({e}); using the built-in version", file=sys.stderr)
        sys.path.remove(str(upd[0])); _drop_cuttoedit_modules(); upd = None
if not upd:
    sys.path.insert(0, str(HERE))
    from cuttoedit.server import main
main()
