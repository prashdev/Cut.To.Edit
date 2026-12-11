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
# Claude Desktop blocks a prompt whose text differs from the manifest declaration ("content validation failed ...
# prompt injection"). Refuse to build unless every manifest prompt matches the server word for word, and the tool lists match.
(cd "$ROOT" && CUTTOEDIT_HOME="$(mktemp -d)" PYTHONPATH="$ROOT" python3 - <<'PY'
import json, asyncio, sys
from cuttoedit import server as s
m = json.load(open("bundle/manifest.json"))
async def main():
    bad = []
    for p in m.get("prompts", []):
        r = await s.mcp.get_prompt(p["name"])
        got = r.messages[0].content.text if r.messages else ""
        if got != p["text"]: bad.append(f"prompt {p['name']}: server text differs from manifest")
    st = {t.name for t in await s.mcp.list_tools()}; mt = {t["name"] for t in m.get("tools", [])}
    if st != mt: bad.append(f"tools differ: only server {sorted(st - mt)}, only manifest {sorted(mt - st)}")
    if bad: sys.exit("BUILD STOPPED: " + "; ".join(bad))
    print("manifest matches the server (prompts + tools)")
asyncio.run(main())
PY
)
mcpb pack $OUT dist/CutToEdit.mcpb
