# Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
# Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
# copy, redistribute, sell or publish modified versions of this code without written permission.
"""The edit plan lives on the user's computer, so the AI never has to re-send the whole plan for a change.

Every saved plan gets a version (plans/v<N>.json + plans/current.json); changes are small operations on paths like
"theme.accent", "captions[3].words[1].w", "overlays[-1]", "sfx[*].vol" or "#5" (the main item on storyboard frame 5).
"""
import json, re, time, copy
from pathlib import Path
from threading import RLock

WRITE = RLock()

_TOK = re.compile(r"([^.\[\]]+)|\[(-?\d+|\*)\]")


def _dir(d): p = Path(d) / "plans"; p.mkdir(exist_ok=True); return p


def load(d):
    f = _dir(d) / "current.json"
    return json.loads(f.read_text()) if f.exists() else None


def version(d):
    f = _dir(d) / "log.json"
    return json.loads(f.read_text())[-1]["v"] if f.exists() else 0


def save(d, plan, note):
    with WRITE:
        if (_dir(d) / "constraints.json").exists():
            from .slots import guard
            guard(d, load(d), plan)
        return _save(d, plan, note)


def _save(d, plan, note):
    pd = _dir(d); logf = pd / "log.json"
    log = json.loads(logf.read_text()) if logf.exists() else []
    v = (log[-1]["v"] if log else 0) + 1
    (pd / f"v{v}.json").write_text(json.dumps(plan)); (pd / "current.json").write_text(json.dumps(plan))
    log.append({"v": v, "at": time.time(), "note": str(note)[:160]}); logf.write_text(json.dumps(log[-60:]))
    return v


def restore(d, v):
    f = _dir(d) / f"v{int(v)}.json"
    if not f.exists(): raise ValueError(f"there is no plan version {v}")
    plan = json.loads(f.read_text()); return plan, save(d, plan, f"restored v{v}")


def history(d):
    f = _dir(d) / "log.json"
    return json.loads(f.read_text()) if f.exists() else []


def parse(path):
    toks = []
    for name, idx in _TOK.findall(str(path)):
        if name: toks.append(name)
        else: toks.append("*" if idx == "*" else int(idx))
    if not toks: raise ValueError(f"bad path '{path}'")
    return toks


def _targets(root, toks):
    """-> list of (container, key) pairs the path points at (several when [*] is used)."""
    cur = [(None, None, root)]
    for i, t in enumerate(toks):
        nxt = []
        for _, _, obj in cur:
            if t == "*":
                if not isinstance(obj, list): raise ValueError(f"'[*]' used on something that isn't a list")
                nxt += [(obj, k, obj[k]) for k in range(len(obj))]
            elif isinstance(t, int):
                if not isinstance(obj, list): raise ValueError(f"index [{t}] used on something that isn't a list")
                if not -len(obj) <= t < len(obj): raise ValueError(f"index [{t}] is out of range (list has {len(obj)})")
                nxt.append((obj, t % len(obj), obj[t]))
            else:
                if not isinstance(obj, dict): raise ValueError(f"'{t}' used on something that isn't an object")
                last = i == len(toks) - 1
                if t not in obj:
                    if last: nxt.append((obj, t, None)); continue
                    obj[t] = [] if i + 1 < len(toks) and isinstance(toks[i + 1], int) else {}
                nxt.append((obj, t, obj[t]))
        cur = nxt
    return [(c, k) for c, k, _ in cur]


def apply(plan, changes, frame_map=None):
    """Apply small changes. Ops (one per change):
      {"set": path, "value": v}        replace / create
      {"merge": path, "value": {...}}  update some fields of an object
      {"remove": path}                 delete (list items or keys; "#5" removes what storyboard frame 5 shows)
      {"add": list_path, "value": v, "at": index?}  append / insert into a list
      {"scale": path, "by": 1.2}       multiply a number (works with [*])
      {"shift": path, "by": 0.3}       add to a number (e.g. move timings)
    Returns (plan, list of short human notes)."""
    plan = copy.deepcopy(plan); notes = []
    if isinstance(changes, dict): changes = [changes]
    removals = []
    for ch in changes:
        op = next((k for k in ("set", "merge", "remove", "add", "scale", "shift") if k in ch), None)
        if not op: raise ValueError(f"each change needs one of set/merge/remove/add/scale/shift: {json.dumps(ch)[:120]}")
        path = str(ch[op])
        if path.startswith("#"):
            n = int(re.sub(r"\D", "", path) or 0)
            paths = (frame_map or {}).get(str(n))
            if not paths: raise ValueError(f"storyboard frame {path} has no item mapped (draw the storyboard first)")
            if op != "remove":
                if len(paths) != 1: raise ValueError(f"frame {path} shows several items {paths}: name the path instead")
                path = paths[0]
            else:
                for p_ in paths: removals.append(p_); notes.append(f"removed {p_} (frame {path})")
                continue
        toks = parse(path)
        if op == "remove":
            removals.append(path); notes.append(f"removed {path}"); continue
        if op == "add":
            tg = _targets(plan, toks)
            for c, k in tg:
                if isinstance(c, dict) and c.get(k) is None: c[k] = []
                if not isinstance(c[k], list): raise ValueError(f"{path} is not a list")
                at = ch.get("at"); (c[k].insert(int(at), ch.get("value")) if at is not None else c[k].append(ch.get("value")))
            notes.append(f"added to {path}"); continue
        for c, k in _targets(plan, toks):
            if op == "set": c[k] = ch.get("value")
            elif op == "merge":
                if isinstance(c, dict) and c.get(k) is None: c[k] = {}
                if not isinstance(c[k], dict) or not isinstance(ch.get("value"), dict): raise ValueError(f"merge needs an object at {path}")
                c[k].update(ch["value"])
            elif op in ("scale", "shift"):
                v = c[k] if isinstance(c, list) or k in c else None
                if not isinstance(v, (int, float)) or isinstance(v, bool): raise ValueError(f"{path} is not a number (it's {json.dumps(v)[:40]}); can't {op} it")
                c[k] = round(v * float(ch["by"]) if op == "scale" else v + float(ch["by"]), 4)
        notes.append(f"{op} {path}" + (f" = {json.dumps(ch.get('value'))[:60]}" if op in ("set",) else f" by {ch.get('by')}" if op in ("scale", "shift") else ""))
    # removals last, highest list index first so earlier indexes stay valid
    def key(p):
        t = parse(p); return (len(t), t[-1] if isinstance(t[-1], int) else -1)
    for p_ in sorted(set(removals), key=key, reverse=True):
        for c, k in _targets(plan, parse(p_)):
            if isinstance(c, list): c.pop(k)
            elif isinstance(c, dict): c.pop(k, None)
    return plan, notes


def touched_times(plan, paths):
    """Rough time span [t0, t1] of the items a change touched (for redrawing only the affected storyboard frames)."""
    spans = []
    for p_ in paths:
        try:
            toks = parse(p_)
        except ValueError:
            continue
        top = toks[0]
        if top not in ("captions", "cards", "overlays", "big", "broll", "chips", "punch", "sfx", "meters", "orbits", "panels", "transitions"):
            return None                      # global change: everything may look different
        items = plan.get(top) or []
        if len(toks) > 1 and isinstance(toks[1], int) and -len(items) <= toks[1] < len(items): items = [items[toks[1]]]
        for it in items:
            if isinstance(it, dict):
                t0, t1 = it.get("t0", it.get("t")), it.get("t1", it.get("t"))
                if isinstance(t0, (int, float)) and isinstance(t1, (int, float)): spans.append((t0, t1))
                else: return None
    return spans
