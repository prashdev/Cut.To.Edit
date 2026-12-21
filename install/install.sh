#!/usr/bin/env bash
# Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
# Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
# copy, redistribute, sell or publish modified versions of this code without written permission.
# Cut To Edit installer for macOS / Linux.
# Registers the agent with every AI app it finds: Claude Code, Claude Desktop, Codex, Antigravity.
#   curl -fsSL https://raw.githubusercontent.com/prashdev/Cut.To.Edit/main/install/install.sh | bash
set -euo pipefail
REPO="${CUTTOEDIT_REPO:-git+https://github.com/prashdev/Cut.To.Edit}"
echo "==> Cut To Edit installer"

if ! command -v uv >/dev/null 2>&1; then
  echo "==> Installing uv (Python package runner)"
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
fi

echo "==> Pre-installing and downloading models (one time, ~500 MB)"
uv tool install --python 3.12 --force "$REPO" >/dev/null
# Apps start the installed program by its full path: fast, and works even when a desktop app can't see uv on PATH.
EXE="$(uv tool dir --bin)/cuttoedit"
"$EXE" setup

if command -v claude >/dev/null 2>&1; then
  echo "==> Claude Code"
  claude mcp remove cuttoedit -s user >/dev/null 2>&1 || true
  claude mcp add cuttoedit -s user -- "$EXE"
fi

DESKTOP_CFG=""
case "$(uname)" in
  Darwin) DESKTOP_CFG="$HOME/Library/Application Support/Claude/claude_desktop_config.json" ;;
  Linux)  DESKTOP_CFG="$HOME/.config/Claude/claude_desktop_config.json" ;;
esac
if [ -n "$DESKTOP_CFG" ] && [ -d "$(dirname "$DESKTOP_CFG")" ]; then
  echo "==> Claude Desktop ($DESKTOP_CFG)"
  python3 - "$DESKTOP_CFG" "$EXE" <<'PY'
import json, sys, os
p, exe = sys.argv[1:3]
cfg = json.load(open(p)) if os.path.exists(p) and os.path.getsize(p) else {}
cfg.setdefault("mcpServers", {})["cuttoedit"] = {"command": exe, "args": []}
json.dump(cfg, open(p, "w"), indent=2)
PY
fi

if [ -d "${CODEX_HOME:-$HOME/.codex}" ] || command -v codex >/dev/null 2>&1; then
  echo "==> Codex (desktop app, CLI, IDE)"
  "$EXE" setup-codex --program "$EXE"
fi
if [ -d "$HOME/.gemini/antigravity" ] || command -v agy >/dev/null 2>&1; then
  echo "==> Google Antigravity"
  "$EXE" setup-antigravity --program "$EXE"
fi
echo "==> Done. Quit and reopen your AI app, put your clip in Downloads, then say: \"Edit my video with Cut To Edit, my clip is myclip.mp4\""
