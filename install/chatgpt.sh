#!/usr/bin/env bash
# Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
# Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
# copy, redistribute, sell or publish modified versions of this code without written permission.
# Cut To Edit for ChatGPT (macOS / Linux).
# Installs Cut To Edit (first time only), then starts it with a private HTTPS address you paste into ChatGPT.
#   curl -fsSL https://raw.githubusercontent.com/prashdev/Cut.To.Edit/main/install/chatgpt.sh | bash
set -euo pipefail
REPO="${CUTTOEDIT_REPO:-git+https://github.com/prashdev/Cut.To.Edit}"
export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
echo "==> Cut To Edit for ChatGPT"

if ! command -v uv >/dev/null 2>&1; then
  echo "==> Installing uv (Python package runner)"
  curl -LsSf https://astral.sh/uv/install.sh | sh
fi

if ! command -v cuttoedit >/dev/null 2>&1 || [ "${CUTTOEDIT_UPDATE:-0}" = "1" ]; then
  echo "==> Installing Cut To Edit and downloading models (one time, ~700 MB)"
  uv tool install --python 3.12 --force "$REPO" >/dev/null
  "$(uv tool dir --bin)/cuttoedit" setup
fi

# Also connect the Codex desktop app (if installed) so it runs Cut To Edit directly, without the tunnel.
if [ -d "${CODEX_HOME:-$HOME/.codex}" ]; then
  "$(uv tool dir --bin)/cuttoedit" setup-codex --program "$(uv tool dir --bin)/cuttoedit" >/dev/null \
    && echo "==> Codex desktop app connected too (restart Codex to use it)" || true
fi

# A double-click launcher for next time.
if [ "$(uname)" = "Darwin" ]; then
  L="$HOME/Desktop/Cut To Edit for ChatGPT.command"
  printf '#!/bin/bash\nexport PATH="$HOME/.local/bin:$PATH"\ncuttoedit chatgpt\n' > "$L"; chmod +x "$L"
  echo "==> Next time, just double-click 'Cut To Edit for ChatGPT' on your Desktop"
fi

exec cuttoedit chatgpt "$@"
