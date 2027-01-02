#!/usr/bin/env bash
# Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
# Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
# copy, redistribute, sell or publish modified versions of this code without written permission.
# Cut To Edit prompt box (test version) for macOS and Linux. One line for the first time and for updates; afterwards use the file on the Desktop.
#   curl -fsSL https://raw.githubusercontent.com/prashdev/Cut.To.Edit/prompt-box-prototype/install/app.sh | bash
# Needs no Git and no Python. It runs beside an installed Cut To Edit and does not change it.
set -euo pipefail
FROM="${CUTTOEDIT_APP_FROM:-https://github.com/prashdev/Cut.To.Edit/archive/refs/heads/prompt-box-prototype.zip}"
export PATH="$HOME/.local/bin:$PATH"
echo "==> Cut To Edit prompt box (test version)"

if ! command -v uvx >/dev/null 2>&1; then
  echo "==> Installing uv, the program that starts Cut To Edit"
  curl -LsSf https://astral.sh/uv/install.sh | sh
fi

echo "==> Getting Cut To Edit. The first time takes 5 to 20 minutes (about 1 GB, 3 GB on your disk). Please keep this window open."
uvx --python 3.12 --refresh-package cut-to-edit --from "$FROM" cuttoedit setup

if [ -z "${CUTTOEDIT_NO_SHORTCUT:-}" ] && [ -d "$HOME/Desktop" ]; then
  f="$HOME/Desktop/Cut To Edit (test).command"
  printf '#!/usr/bin/env bash\nexport PATH="$HOME/.local/bin:$PATH"\nuvx --python 3.12 --from "%s" cuttoedit app\n' "$FROM" > "$f"
  chmod +x "$f"
  echo "==> Next time, double-click 'Cut To Edit (test)' on your Desktop"
fi
uvx --python 3.12 --from "$FROM" cuttoedit app
