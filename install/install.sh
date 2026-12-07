#!/usr/bin/env bash
# Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
# Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
# copy, redistribute, sell or publish modified versions of this code without written permission.
# Cut To Edit installer for macOS / Linux.
# Registers the agent with every AI app it finds: Claude Code, Claude Desktop, Codex.
#   curl -fsSL https://raw.githubusercontent.com/prashdev/Cut.To.Edit/main/install/install.sh | bash
set -euo pipefail
REPO="${CUTTOEDIT_REPO:-git+https://github.com/prashdev/Cut.To.Edit}"
echo "==> Cut To Edit installer"

if ! command -v uv >/dev/null 2>&1; then
  echo "==> Installing uv (Python package runner)"
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
fi
UVX="$(command -v uvx)"
ARGS=(--python 3.12 --from "$REPO" cuttoedit)

echo "==> Pre-installing and downloading models (one time, ~500 MB)"
uv tool install --python 3.12 --force "$REPO" >/dev/null
"$(uv tool dir)/cuttoedit/bin/python" -c "from cuttoedit import env; print(env.setup())"

if command -v claude >/dev/null 2>&1; then
  echo "==> Claude Code"
  claude mcp remove cuttoedit -s user >/dev/null 2>&1 || true
  claude mcp add cuttoedit -s user -- "$UVX" "${ARGS[@]}"
fi

DESKTOP_CFG=""
case "$(uname)" in
  Darwin) DESKTOP_CFG="$HOME/Library/Application Support/Claude/claude_desktop_config.json" ;;
  Linux)  DESKTOP_CFG="$HOME/.config/Claude/claude_desktop_config.json" ;;
esac
if [ -n "$DESKTOP_CFG" ] && [ -d "$(dirname "$DESKTOP_CFG")" ]; then
  echo "==> Claude Desktop ($DESKTOP_CFG)"
  python3 - "$DESKTOP_CFG" "$UVX" "$REPO" <<'PY'
import json, sys, os
p, uvx, repo = sys.argv[1:4]
cfg = json.load(open(p)) if os.path.exists(p) and os.path.getsize(p) else {}
cfg.setdefault("mcpServers", {})["cuttoedit"] = {"command": uvx, "args": ["--python", "3.12", "--from", repo, "cuttoedit"]}
json.dump(cfg, open(p, "w"), indent=2)
PY
fi

if [ -d "$HOME/.codex" ] || command -v codex >/dev/null 2>&1; then
  echo "==> Codex (~/.codex/config.toml)"
  mkdir -p "$HOME/.codex"; CFG="$HOME/.codex/config.toml"; touch "$CFG"
  if ! grep -q "^\[mcp_servers.cuttoedit\]" "$CFG"; then
    cat >> "$CFG" <<EOF

[mcp_servers.cuttoedit]
command = "$UVX"
args = ["--python", "3.12", "--from", "$REPO", "cuttoedit"]
startup_timeout_sec = 60
tool_timeout_sec = 600
EOF
  fi
fi
echo "==> Done. Restart your AI app, then say: \"Edit ~/Videos/myclip.mp4 with Cut To Edit\""
