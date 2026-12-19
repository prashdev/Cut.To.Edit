"""Bounded, data-only transition recipes. Never load source paths or executable code."""
import copy
import json
import re

from . import auto_edit, env, planstore, slots
from .engine import layers, verification as v
from .reference_review import digest, record, study

FIELDS = {"start","end","flash","rect","opacity","rotation","keys","mask","z"}


def group_items(plan, group):
    if not isinstance(group,str) or not group:
        raise ValueError("Select a named layer group")
    items,kind = slots.events(plan)
    rows = [x for x in items.values() if x.get("group")==group]
    if kind != "layer" or not 1 <= len(rows) <= 16:
        raise ValueError("Expected 1–16 existing layers in the group")
    return sorted(rows,key=lambda x:x["id"])


def shift(row, offset):
    data = copy.deepcopy(row)
    for key in ("start","end","flash"):
        if key in data:
            data[key] += offset
    for key in data.get("keys",[]):
        key["frame"] += offset
    return data


def extract(plan, group):
    rows = group_items(plan,group)
    base = min(x["start"] for x in rows)
    return dict(version=1, fps=30, steps=[
        shift({k:x[k] for k in FIELDS if k in x},-base) for x in rows])


def validate(recipe):
    if (not isinstance(recipe,dict) or set(recipe)!={"version","fps","steps"} or
            recipe["version"]!=1 or recipe["fps"]!=30 or
            not isinstance(recipe["steps"],list) or not 1<=len(recipe["steps"])<=16):
        raise ValueError("Expected a version 1 recipe with 1–16 steps")
    steps = recipe["steps"]
    for row in steps:
        if not isinstance(row,dict) or set(row)-FIELDS or len(row.get("keys",[]))>45:
            raise ValueError("Unsupported operation or excessive keyframes")
    layers.validate(dict(version=1,layers=[dict(x,id=str(i)) for i,x in enumerate(steps)]))
    if min(x["start"] for x in steps)!=0 or max(x["end"] for x in steps)>42:
        raise ValueError("Use a zero-based interval of at most 42 frames")


def bind(plan,group,recipe,total):
    validate(recipe)
    draft = copy.deepcopy(plan)
    items = group_items(draft,group)
    if len(items)!=len(recipe["steps"]):
        raise ValueError("Different slot count")
    origin = min(x["start"] for x in items)
    for item,step in zip(items,recipe["steps"]):
        for key in FIELDS:
            item.pop(key,None)
        item.update(shift(step,origin))
        if item["end"]>total:
            raise ValueError("Recipe extends beyond project")
    layers.validate(draft["layer_stack"])
    return draft


def signature(recipe):
    validate(recipe)
    rows = recipe["steps"]
    order = sorted(range(len(rows)),key=lambda i:rows[i].get("flash",999))
    return dict(count=len(rows), duration=max(x["end"] for x in rows),
                layout=[x.get("rect") for x in rows],
                order=[i for i in order if "flash" in rows[i]])


def search(folder, recipe):
    target = signature(recipe)
    results = []
    for path in folder.glob("*.json"):
        try:
            item = json.loads(path.read_text())
            if item["id"]!=path.stem or digest(item["recipe"])!=item["id"]:
                continue
            sig = signature(item["recipe"])
            if sig["count"] == target["count"]:
                results.append(dict(id=item["id"], same_layout=sig["layout"]==target["layout"],
                                    same_order=sig["order"]==target["order"],
                                    frame_delta=abs(sig["duration"]-target["duration"])))
        except (KeyError,TypeError,ValueError):
            continue
    return sorted(results,key=lambda x:(not x["same_layout"],not x["same_order"],x["frame_delta"]))[:5]


def run(server,pid,group,action,recipe,recipe_id,version,token):
    d,meta = server._project(pid)
    with planstore.WRITE:
        plan,current = server._plan_arg(d,None)
    base = extract(plan,group)
    folder = env.HOME/"transition_recipes"
    if action=="inspect":
        try:
            matches = search(folder,base)
        except ValueError as exc:
            return json.dumps(dict(status="unsupported", reason=str(exc),group=group))
        return json.dumps(dict(version=current, recipe=base, matches=matches,
                               slots=[x["id"] for x in group_items(plan,group)]))
    if action not in ("preview","save","apply") or version!=current:
        raise ValueError("Inspect and supply current expected_version")
    if recipe_id is not None:
        if recipe is not None or not re.fullmatch("[a-f0-9]{64}",recipe_id):
            raise ValueError("Choose one reviewed recipe")
        recipe = json.loads((folder/(recipe_id+".json")).read_text())["recipe"]
        if digest(recipe)!=recipe_id:
            raise ValueError("Recipe changed")
    if recipe is None:
        recipe = base
    total = round(meta["duration"]*30)
    candidate = bind(plan,group,recipe,total)
    slots.guard(d,plan,candidate)
    rows = group_items(candidate,group)
    start = min(x["start"] for x in rows)
    last = max(x["end"] for x in rows)
    media = layers.fingerprints(candidate["layer_stack"],d)
    proof = digest([pid,current,group,candidate,media,slots.read(d)])
    if action=="preview":
        # Render all steps from a single bounded window, including gaps.
        clip = slots.motion(d,candidate,rows[0]["id"],total,window_start=max(0,start-1))
        status = "manual_review"
        if plan.get("remake_of"):
            tl = study(server,plan["remake_of"])
            grid = next((x for x in v.grids(tl) if x["id"]==group),None)
            if grid:
                obs,fps = v.decode(clip["path"])
                status = v.compare_grid(tl,grid,obs,fps,clip["first"])["status"]
        report = dict(proof=proof,status=status,clip=clip,interval=[start,last],recipe=recipe)
        evidence = record(d,report)
        return json.dumps(dict(status=status,preview=clip,review_id=evidence.rsplit("/",1)[-1][:-5],
                               interval=[start,last],version=current))
    if not token or not re.fullmatch("[a-f0-9]{32}",token):
        raise ValueError("Review the motion preview before saving or applying")
    report = json.loads((d/"plans"/"evidence"/(token+".json")).read_text())
    if report.get("proof")!=proof or report.get("status") not in ("verified","manual_review"):
        raise ValueError("Mismatched or stale preview. Review again.")
    with planstore.WRITE:
        if planstore.version(d)!=current or digest([pid,current,group,candidate,media,slots.read(d)])!=proof:
            raise ValueError("Plan or constraints changed")
        if action=="save":
            key = digest(recipe)
            folder.mkdir(exist_ok=True)
            (folder/(key+".json")).write_text(json.dumps(dict(id=key,recipe=recipe)))
            return json.dumps(dict(recipe_id=key,version=current))
        _,new = server._plan_arg(d,candidate,"Reviewed transition recipe")
        return json.dumps(dict(version=new,next="Review storyboard before export"))


def register(server):
    @server.mcp.tool()
    def transition_recipe(project_id:str, group:str, action:str="inspect", recipe:dict|None=None,
                          recipe_id:str|None=None, expected_version:int|None=None,
                          review_id:str|None=None):
        """Inspect a named group, preview a data-only recipe, then save or apply with explicit review.
        Use the same proposal and preview review_id. Manual review requires visual confirmation."""
        return server._bounded("transition recipe",auto_edit.serialized,run,server,
                               project_id,group,action,recipe,recipe_id,expected_version,review_id)
