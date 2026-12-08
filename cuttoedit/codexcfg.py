# Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
# Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
# copy, redistribute, sell or publish modified versions of this code without written permission.
"""`cuttoedit setup-codex`: register Cut To Edit with Codex (desktop app, CLI, IDE extension - they share
~/.codex/config.toml) so it runs straight from this computer: no tunnel, no web address.

Uses the full path of the installed `cuttoedit` program (desktop apps often can't find `uvx` on PATH, and uvx
re-downloads from GitHub at every start, which hit Codex's start-up time limit). Replaces any older Cut To Edit entry,
keeps everything else in the file, saves a backup and checks the result before keeping it.
"""
import os, re, shutil, sys, time
from pathlib import Path

NAMES = ("cut-to-edit", "cuttoedit", "cut_to_edit")


def config_path():
    home = os.environ.get("CODEX_HOME")
    return (Path(home) if home else Path.home() / ".codex") / "config.toml"


def program():
    """Full path of the cuttoedit program that `uv tool install` put on this computer."""
    exe = "cuttoedit.exe" if os.name == "nt" else "cuttoedit"
    cands = [Path.home() / ".local" / "bin" / exe, Path(sys.executable).parent / exe]
    w = shutil.which("cuttoedit")
    if w: cands.insert(1, Path(w))
    for c in cands:
        if c.exists(): return str(c.resolve() if os.name != "nt" else c)
    return None


def _is_ours(inner):
    h = re.sub(r'"([^"]*)"|\'([^\']*)\'', lambda m: m.group(1) or m.group(2) or "", inner.strip())
    parts = h.split(".")
    return len(parts) >= 2 and parts[0] == "mcp_servers" and parts[1] in NAMES


def strip_entries(text):
    """Remove every [mcp_servers.<cut to edit name>...] table (and its sub-tables) from config text."""
    out, skip = [], False
    for line in text.splitlines(keepends=True):
        s = line.strip()
        if re.match(r"^\[\[?[^\]]+\]\]?\s*(#.*)?$", s):
            skip = _is_ours(re.sub(r"\s*#.*$", "", s).strip().strip("[]"))
        if not skip: out.append(line)
    return re.sub(r"\n{3,}$", "\n\n", "".join(out))


def block(prog):
    return ("\n[mcp_servers.cut-to-edit]\n"
            f"command = '{prog}'\n"
            "args = []\n"
            "startup_timeout_sec = 180\n"
            "tool_timeout_sec = 600\n")


def setup(prog=None, cfg=None, quiet=False):
    prog = prog or program()
    if not prog:
        raise SystemExit("Couldn't find the cuttoedit program. Run the installer first:\n"
                         "  Windows: irm https://raw.githubusercontent.com/prashdev/Cut.To.Edit/main/install/codex.ps1 | iex\n"
                         "  Mac:     curl -fsSL https://raw.githubusercontent.com/prashdev/Cut.To.Edit/main/install/codex.sh | bash")
    if "'" in prog: raise SystemExit(f"unsupported path (contains a quote): {prog}")
    cfg = Path(cfg) if cfg else config_path()
    cfg.parent.mkdir(parents=True, exist_ok=True)
    old = cfg.read_text(encoding="utf-8") if cfg.exists() else ""
    new = strip_entries(old).rstrip("\n") + ("\n" if old.strip() else "") + block(prog)
    if old:
        bak = cfg.with_name(f"config.toml.bak-{time.strftime('%Y%m%d-%H%M%S')}"); bak.write_text(old, encoding="utf-8")
    try:
        import tomllib
        tomllib.loads(new)
    except ImportError:
        pass
    except Exception as e:
        raise SystemExit(f"Not changing {cfg}: the result wouldn't be valid ({e}). Your file is untouched.")
    cfg.write_text(new, encoding="utf-8")
    if not quiet:
        print(f"==> Codex is set up to run Cut To Edit from {prog}\n    ({cfg})\n"
              "==> Now: 1) quit Codex completely and open it again  2) if you also see a 'Cut To Edit' app marked\n"
              "    'created by me' in Codex, switch it off there (that's the ChatGPT tunnel version)  3) put your clip in\n"
              "    Downloads and say: \"Edit my video with Cut To Edit, my clip is myclip.mp4\"")
    return str(cfg)


def main(argv=None):
    a = list(argv or [])
    prog = a[a.index("--program") + 1] if "--program" in a else None
    cfg = a[a.index("--config") + 1] if "--config" in a else None
    setup(prog, cfg)


if __name__ == "__main__":
    main(sys.argv[1:])
