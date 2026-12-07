# Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
# Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
# copy, redistribute, sell or publish modified versions of this code without written permission.
"""Publish a shared style into community/ (used by the GitHub Action, or by hand).

  python scripts/community_add.py --zip CutToEdit-style-x.zip [--author NAME] [--issue N]
  python scripts/community_add.py --issue-body-file body.md --issue N     (finds the .zip link in the issue)

Imports only cuttoedit/community.py (no models, no MCP), so it runs with just numpy + opencv-python-headless.
"""
import argparse, datetime, importlib.util, json, os, re, sys, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("community", ROOT / "cuttoedit" / "community.py")
cm = importlib.util.module_from_spec(spec); spec.loader.exec_module(cm)
LIB = ROOT / "community"
ZIP_URL = re.compile(r"https://github\.com/(?:user-attachments/files/\d+/[^\s)\]\"']+?\.zip|[\w.-]+/[\w.-]+/files/\d+/[^\s)\]\"']+?\.zip)")


def field(body, label):
    m = re.search(r"###\s*" + re.escape(label) + r"\s*\n+(.+?)(?:\n###|\Z)", body, re.S)
    return m.group(1).strip() if m else ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip"); ap.add_argument("--issue-body-file"); ap.add_argument("--issue", type=int)
    ap.add_argument("--author"); ap.add_argument("--description")
    a = ap.parse_args()
    body = Path(a.issue_body_file).read_text(encoding="utf-8") if a.issue_body_file else ""
    if a.zip:
        data = Path(a.zip).read_bytes()
    else:
        m = ZIP_URL.search(body)
        if not m: sys.exit("No .zip attachment found in the issue. Ask the sharer to drag the CutToEdit-style-....zip file into the form.")
        hdr = {"User-Agent": "cut-to-edit-community"}
        if os.environ.get("GITHUB_TOKEN"): hdr["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
        with urllib.request.urlopen(urllib.request.Request(m.group(0), headers=hdr), timeout=60) as r:
            data = r.read(6_000_000)
    t, pv = cm.read_zip(data)
    author = (a.author or field(body, "Name to credit") or t.get("author") or "a Cut To Edit editor")
    author = re.sub(r"[<>\n\r]", "", author)[:40]
    desc = a.description or field(body, "What is it good for?") or t.get("description", "")
    name = field(body, "Style name") or t["label"]
    t["label"] = re.sub(r"[<>\n\r]", "", name)[:60]; t["author"] = author
    if desc: t["description"] = re.sub(r"[<>]", "", desc)[:300]
    t, warn = cm.clean(t)
    idx = json.loads((LIB / "index.json").read_text(encoding="utf-8")) if (LIB / "index.json").exists() else {"version": 1, "styles": []}
    taken = {s["id"] for s in idx["styles"]}
    sid = base = cm.slug(t["label"]); n = 2
    while sid in taken or (LIB / sid).exists() or not cm.ID_RE.match(sid):
        sid = cm.slug(f"{base}-{n}"); n += 1
    t["id"] = sid
    d = LIB / sid; d.mkdir(parents=True)
    (d / "template.json").write_text(json.dumps(t, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    if pv: (d / "preview.jpg").write_bytes(pv)
    idx["styles"].insert(0, {"id": sid, "label": t["label"], "tagline": t.get("tagline", ""), "best_for": t.get("best_for", []),
                             "tags": t.get("tags", []), "energy": t.get("energy"), "author": author,
                             "description": t.get("description", ""), "added": datetime.date.today().isoformat(),
                             **({"issue": a.issue} if a.issue else {})})
    (LIB / "index.json").write_text(json.dumps(idx, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"id": sid, "label": t["label"], "author": author, "warnings": warn}))
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f: f.write(f"id={sid}\nlabel={t['label']}\n")


if __name__ == "__main__":
    main()
