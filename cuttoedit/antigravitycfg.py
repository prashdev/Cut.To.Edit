"""Connect the installed Cut To Edit stdio server to Google Antigravity."""
import argparse
import json
import os
import tempfile
from pathlib import Path

from cuttoedit import __version__, codexcfg

NAME = "cut-to-edit"
SKILL = """---
name: cut-to-edit
description: Edit local videos with Cut To Edit. Use for reels, shorts, reference matching, storyboard review and revisions.
---

Use the Cut To Edit MCP server. Call begin_edit first, then get_playbook.
When a reference is supplied, pass reference=true. Use the files already provided.
For local footage and a local reference, call auto_edit with video_path and
reference_path. For a link, follow the playbook's clone_reel workflow.
Ask only for missing or ambiguous inputs. Poll check_task for pending operations.
Inspect the storyboard against the reference and explain any unresolved issues.
Only after the user approves the current storyboard, use approve_and_export
for automatic projects or render for guided edits. Poll render_status.
After revisions show the updated storyboard and wait for fresh approval.
"""


def config_path():
    return Path.home() / ".gemini" / "config" / "mcp_config.json"


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key in Antigravity config. Resolve it before setup.")
        result[key] = value
    return result


def _json(data):
    return (json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode("utf8")


def _read(path):
    if path.is_symlink():
        raise ValueError("Use the real configuration path instead of a symlink.")
    raw = path.read_bytes() if path.exists() else None
    text = (raw or b"").decode("utf-8-sig")
    data = json.loads(text, object_pairs_hook=_unique) if text.strip() else {}
    if not isinstance(data, dict) or not isinstance(data.setdefault("mcpServers", {}), dict):
        raise ValueError("Expected a JSON object with an mcpServers object.")
    return raw, data


def _save(path, old, data):
    payload = _json(data)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
    try:
        tmp.write_bytes(payload)
        if _read(tmp)[1] != data:
            raise ValueError("Could not verify the new configuration.")
        if _read(path)[0] != old:
            raise ValueError("Configuration changed while setting up. Retry.")
        if old is not None:
            with tempfile.NamedTemporaryFile(dir=path.parent, prefix=path.name+".bak-", delete=False) as backup:
                backup.write(old)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def setup(prog=None, cfg=None, plugin_dir=None):
    path = Path(cfg) if cfg else config_path()
    old, data = _read(path)
    servers = data["mcpServers"]
    keys = [k for k in servers if k.lower() in codexcfg.NAMES]
    if len(keys) > 1:
        raise ValueError("Multiple Cut To Edit entries found. Keep one before running setup.")
    if (path.parent / "plugins" / NAME).is_dir():
        raise ValueError("The Cut To Edit plugin is installed. Manage it in Antigravity Plugins.")
    exe = prog or codexcfg.program()
    if not exe or not Path(exe).is_file():
        raise ValueError("Install Cut To Edit first or pass --program with its executable path.")
    command = str(Path(exe).absolute())
    entry = dict(command=command, args=[], timeoutSeconds=600)
    if plugin_dir:
        if keys:
            raise ValueError("Remove the direct Cut To Edit MCP entry before using plugin mode.")
        root = Path(plugin_dir).absolute()
        root.mkdir(parents=True, exist_ok=False)
        skill = root / "skills" / NAME
        skill.mkdir(parents=True)
        manifest = {"$schema":"https://antigravity.google/schemas/v1/plugin.json",
                    "name":NAME, "displayName":"Cut To Edit", "version":__version__,
                    "description":"Edit local footage, match a reference and approve a storyboard before export.",
                    "suggestedPrompts":["Edit my video with Cut To Edit", "Make my footage look like this reference."]}
        (root/"plugin.json").write_bytes(_json(manifest))
        (root/"mcp_config.json").write_bytes(_json({"mcpServers":{NAME:entry}}))
        (skill/"SKILL.md").write_text(SKILL, encoding="utf8")
        return root
    key = keys[0] if keys else NAME
    prior = servers.get(key, {})
    if not isinstance(prior,dict) or {"url","serverUrl","httpUrl","sseUrl"} & prior.keys():
        raise ValueError("Conflicting server entry. No settings changed.")
    if prior.get("command") and Path(prior["command"]).name.lower() not in ("cuttoedit","cuttoedit.exe",Path(command).name.lower()):
        raise ValueError("Existing entry uses another launcher. No settings changed.")
    if prior.get("args"):
        raise ValueError("Custom launch arguments found. Check this entry before setup.")
    updated = {**prior, **entry}
    if updated != prior:
        servers[key] = updated
        _save(path, old, data)
    return path


def main(argv=None):
    parser = argparse.ArgumentParser(prog="cuttoedit setup-antigravity")
    parser.add_argument("--program")
    parser.add_argument("--config")
    parser.add_argument("--plugin-dir", help="Generate a local plugin instead of registering a direct server")
    args = parser.parse_args(argv)
    try:
        target = setup(args.program, args.config, args.plugin_dir)
        if args.plugin_dir:
            print(f'Run agy plugin validate --strict "{target}" then agy plugin install "{target}"')
        else:
            print(f"Configured {target}. Restart Antigravity and check MCP Servers for Cut To Edit.")
    except (OSError, ValueError, TypeError) as exc:
        parser.error(str(exc))
