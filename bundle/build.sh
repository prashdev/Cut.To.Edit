#!/usr/bin/env bash
# Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
# Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
# copy, redistribute, sell or publish modified versions of this code without written permission.
# Builds dist/CutToEdit.mcpb (Claude Desktop extension). Needs: uv, npm i -g @anthropic-ai/mcpb
set -euo pipefail
cd "$(dirname "$0")"; ROOT=$(cd .. && pwd); OUT=build/stage
rm -rf build && mkdir -p $OUT/src dist
cp manifest.json pyproject.toml icon.png $OUT/
cp "$ROOT/LICENSE" $OUT/LICENSE.txt; cp "$ROOT/THIRD_PARTY_NOTICES.md" $OUT/THIRD_PARTY_NOTICES.md
[ -f .mcpbignore ] && cp .mcpbignore $OUT/
cp server.py $OUT/src/server.py
cp -r "$ROOT/cuttoedit" $OUT/src/cuttoedit
find $OUT -name __pycache__ -prune -exec rm -rf {} +
find $OUT -name "*.pyc" -delete
mcpb validate $OUT/manifest.json
mcpb pack $OUT dist/CutToEdit.mcpb
