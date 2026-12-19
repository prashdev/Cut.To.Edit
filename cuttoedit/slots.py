"""Versioned, project-local constraints and single-event visual repairs."""
import copy
import json
import uuid
from pathlib import Path

import cv2
import numpy as np

from . import planstore
from .engine import composition, layers

LAYER_FIELDS = {"asset", "in_s", "crop", "opacity", "rotation"}
PANEL_FIELDS = {"pick", "keys", "widen", "anchor", "anchor_track"}


def events(plan):
    if "layer_stack" in plan:
        layers.validate(plan["layer_stack"])
        return {x["id"]: x for x in plan["layer_stack"]["layers"]}, "layer"
    if plan.get("layout_source") and plan.get("panels"):
        composition.panel_motion.validate(plan["panels"])
        return {f"panel-{i}": p for i, p in enumerate(plan["panels"])}, "panel"
    raise ValueError("Choose a saved layered montage or Director composition")


def template(plan, locked):
    items, kind = events(plan)
    if set(locked) - items.keys():
        raise ValueError("Unknown lock target")
    fields = (("start", "end", "flash", "rect", "keys", "mask", "z", "speed")
              if kind == "layer" else ("role", "start", "rect", "rect_track"))
    slots = []
    for key, item in items.items():
        slot = {name: item[name] for name in fields if name in item}
        slot.update(locked=key in locked, required=True)
        slots.append(slot)
    return dict(schema=1, canvas=[1080, 1920], fps=30, kind=kind,
                duration=plan.get("duration"), slots=slots)


def read(d):
    path = Path(d)/"plans"/"constraints.json"
    if not path.exists():
        return None
    data = json.loads(path.read_text())
    if data["template"]["schema"] != 1:
        raise ValueError("Unsupported slot template version")
    return data


def guard(d, old, new):
    """Shared by ordinary plan edits, undo and targeted commits."""
    policy = read(d)
    if not policy:
        return
    a, kind = events(old)
    b, other = events(new)
    if kind != other or list(a) != list(b):
        raise ValueError("Slot identity or order changed")
    if template(new, policy["locks"]) != policy["template"]:
        raise ValueError("Fixed slot timing, role or layout changed")
    allowed = LAYER_FIELDS if kind == "layer" else PANEL_FIELDS
    baseline = copy.deepcopy(old)
    targets, _ = events(baseline)
    for name, target in targets.items():
        if name in policy["locks"]:
            continue
        for field in allowed:
            if field in b[name]:
                target[field] = b[name][field]
            else:
                target.pop(field, None)
    if baseline != new:
        raise ValueError("Locked event or protected plan field changed")


def configure(d, plan, locks, source=None):
    items, _ = events(plan)
    if source is not None:
        other = read(source)
        if not other:
            raise ValueError("Source has no active template")
        slots = other["template"]["slots"]
        locks = [k for k,s in zip(items,slots) if s["locked"]]
        if template(plan, locks) != other["template"]:
            raise ValueError("Incompatible layout or timing")
    data = dict(revision=uuid.uuid4().hex, locks=sorted(set(locks)),
                template=template(plan, locks))
    path = d/"plans"/"constraints.json"
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, indent=2, allow_nan=False))
    temp.replace(path)
    return data


def repair(plan, name, changes, scans=None):
    from . import director
    candidate = copy.deepcopy(plan)
    items, kind = events(candidate)
    if name not in items or not changes:
        raise ValueError("Select one existing slot and a nonempty change")
    item = items[name]
    if kind == "layer":
        if set(changes) - LAYER_FIELDS:
            raise ValueError("Change asset, in_s, crop, opacity or rotation only")
        item.update(changes)
        layers.validate(candidate["layer_stack"])
    else:
        if set(changes) == {"clip"}:
            index = changes["clip"]
            if type(index) is not int or not 0 <= index < len(scans):
                raise ValueError("Choose an indexed clip")
            if item.get("locked") or item.get("anchor"):
                raise ValueError("Explicit picks and tracked anchors require manual review")
            _, options = composition.rank(scans, candidate["panels"], candidate["duration"])
            others = [p["pick"] for p in items.values() if p is not item]
            choices = [m for m in options[item["index"]] if m["clip"] == index and
                       not any(o["clip"] == index and min(o["last"],m["last"]) >=
                               max(o["first"],m["first"]) for o in others)]
            if not choices:
                raise ValueError("No distinct suitable moment for this role")
            director.set_pick(item, max(choices, key=lambda m: m["utility"]), scans)
        elif set(changes) == {"widen"} and .65 <= changes["widen"] <= 1.8:
            director.set_pick(item, item["pick"], scans, changes["widen"])
        else:
            raise ValueError("Supply widen between 0.65 and 1.8 or an indexed clip")
    if candidate == plan:
        raise ValueError("No visual settings changed")
    return candidate


def motion(d, plan, name, total, paths=None, frame=None, window_start=None):
    """Silent diagnostic loop. Keep the official storyboard and approval separate."""
    items, kind = events(plan)
    item = items[name]
    start = item["start"] if kind == "layer" else round(item["start"]*total)
    end = item["end"] if kind == "layer" else total
    if not 0 <= start < end <= total:
        raise ValueError("Slot exceeds project duration")
    center = item.get("flash", start) if frame is None else frame
    if not start <= center < end:
        raise ValueError("Preview frame outside slot")
    first = max(0, center-22) if window_start is None else window_start
    indices = range(first, min(total, first+45))
    folder = d/"plans"/"previews"
    folder.mkdir(exist_ok=True)
    dest = folder/(uuid.uuid4().hex+".mp4")
    writer = cv2.VideoWriter(str(dest), cv2.VideoWriter_fourcc(*"mp4v"), 30, (540,960))
    if not writer.isOpened():
        raise ValueError("Cannot open motion preview encoder")
    try:
        if kind == "panel":
            for im in composition.compose(paths, plan["panels"], total, indices):
                writer.write(cv2.resize(im,(540,960), interpolation=cv2.INTER_AREA))
        else:
            src = d/"cut.mp4"
            with layers.Compositor(plan["layer_stack"], src) as comp:
                base = layers.Reader(src)
                try:
                    # Even a short preview must reject a replacement that ends too early.
                    for n in (start, end-1):
                        comp.render(np.zeros((96,54,3),np.float32), n)
                    for n in indices:
                        im = cv2.resize(base.read(n/30),(540,960),interpolation=cv2.INTER_AREA)
                        out = comp.render(im.astype(np.float32)/255, n)
                        writer.write(np.clip(out*255,0,255).round().astype(np.uint8))
                finally:
                    base.close()
    finally:
        writer.release()
    cap = cv2.VideoCapture(str(dest))
    try:
        if int(cap.get(7)) != len(indices) or not cap.read()[0]:
            raise ValueError("Incomplete motion preview")
    finally:
        cap.release()
    return dict(path=str(dest), first=first, frames=len(indices), fps=30,
                scope="Silent visual layers before final grading, captions and audio")


def run(server, pid, action, version, revision, locks, source, name, changes, commit, frame):
    from . import director
    if commit and action != "repair":
        raise ValueError("Only repair accepts commit")
    d, meta = server._project(pid)
    with planstore.WRITE:
        plan = planstore.load(d)
        if not plan:
            raise ValueError("Save a storyboard first")
        items, kind = events(plan)
        current = planstore.version(d)
        policy = read(d)
        token = policy["revision"] if policy else None
        if action != "inspect" and (version != current or revision != token):
            raise ValueError("Stale plan or template. Inspect again.")
        if action == "author":
            if policy and source:
                raise ValueError("Release the current template before importing another")
            if source and locks:
                raise ValueError("Choose source template or explicit locks")
            policy = configure(d, plan, locks or [], server._project(source)[0] if source else None)
        elif action == "release":
            (d/"plans"/"constraints.json").unlink(missing_ok=True)
            policy = None
        elif action not in ("inspect","preview","repair"):
            raise ValueError("Unknown slot action")
    result = dict(version=current, kind=kind, count=len(items), action=action,
                  committed=False,
                  revision=policy["revision"] if policy else None,
                  locked=policy["locks"] if policy else [], slots=list(items)[:16])
    if action in ("repair","preview"):
        if name not in items:
            raise ValueError("Unknown slot")
        paths = scans = None
        if kind == "panel":
            _, _, paths, scans = director.project(server,pid)
        if action == "repair":
            if not policy:
                raise ValueError("Author constraints before repair")
            plan = repair(plan,name,changes,scans)
            guard(d,planstore.load(d),plan)
        result["preview"] = motion(d,plan,name,round(meta["duration"]*30),paths,frame)
        result["slot"] = name
        if action == "repair" and commit:
            with planstore.WRITE:
                if (current != planstore.version(d) or (read(d) or {}).get("revision") != token):
                    raise ValueError("Project changed during preview")
                _, result["version"] = server._plan_arg(d,plan,"Repair "+name)
            result["committed"] = True
            result["next"] = "Review a fresh storyboard and obtain approval before export"
    folder = d/"plans"/"evidence"
    folder.mkdir(exist_ok=True)
    path = folder/(uuid.uuid4().hex+".json")
    path.write_text(json.dumps(dict(summary=result, constraints=policy, plan=plan),indent=2))
    result["evidence"] = str(path)
    return json.dumps(result)


def register(server):
    from . import auto_edit

    @server.mcp.tool()
    def edit_slots(project_id: str, action: str = "inspect", expected_version: int | None = None,
                   revision: str | None = None, locks: list[str] | None = None,
                   source_project: str | None = None, slot: str | None = None,
                   changes: dict | None = None, commit: bool = False, frame: int | None = None):
        """Inspect, author, preview, repair or release slot constraints. Pass expected_version and revision after inspect.
        Author activates fixed timing, captions, audio and optional whole-slot locks or copies a compatible source_project.
        Repair a layer's asset/in_s/crop/opacity/rotation or a panel's widen or clip. Preview first. Only repair with commit writes a plan."""
        return server._bounded("slot review", auto_edit.serialized, run, server, project_id,
                               action, expected_version, revision, locks, source_project,
                               slot, changes, commit, frame)
