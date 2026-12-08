#!/usr/bin/env bash
# Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
# Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
# copy, redistribute, sell or publish modified versions of this code without written permission.
# Cut To Edit for Codex (desktop app, CLI, IDE) on macOS / Linux - installs or updates Cut To Edit and connects it
# to Codex. Also fixes "Cut To Edit couldn't connect" in the Codex desktop app.
#   curl -fsSL https://raw.githubusercontent.com/prashdev/Cut.To.Edit/main/install/codex.sh | bash
set -euo pipefail
REPO="${CUTTOEDIT_REPO:-git+https://github.com/prashdev/Cut.To.Edit}"
export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
echo "==> Cut To Edit for Codex"

if ! command -v uv >/dev/null 2>&1; then
  echo "==> Installing uv (Python package runner)"
  curl -LsSf https://astral.sh/uv/install.sh | sh
fi

echo "==> Installing the newest Cut To Edit (first time also downloads models, ~700 MB)"
uv tool install --python 3.12 --force --refresh "$REPO" >/dev/null
EXE="$(uv tool dir --bin)/cuttoedit"
"$EXE" setup

echo "==> Connecting it to Codex"
"$EXE" setup-codex --program "$EXE"
