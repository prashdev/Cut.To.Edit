"""Optional reference review. No export or implicit approval."""
import hashlib
import json
import uuid
from pathlib import Path

from . import auto_edit, planstore, slots
from .engine import layers, verification as v


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, allow_nan=False).encode()).hexdigest()


def study(server, rid):
    folder, _ = server._ref(rid)
    timeline = json.loads((folder/"analysis.json").read_text())["timeline"]
    if "regional_clock" not in timeline:
        raise ValueError("Study this reference again for regional evidence")
    return timeline


def record(d, report):
    folder = d/"plans"/"evidence"
    folder.mkdir(exist_ok=True)
    path = folder/(uuid.uuid4().hex+".json")
    path.write_text(json.dumps(report, indent=2, allow_nan=False))
    return str(path)


def preview(d, plan, total, timeline, grid):
    rows = v.expected(timeline,grid,30)
    # Center on a real slot frame to include context on both sides.
    mid = (rows[0]["start"]+rows[-1]["flash"])//2
    item = next((x for x in plan["layer_stack"]["layers"] if x.get("group")==grid["id"]
                 and x["start"] <= mid < x["end"]), None)
    if item is None:
        return dict(status="unverified", reason="No active grid at midpoint")
    clip = slots.motion(d,plan,item["id"],total,frame=mid)
    obs, fps = v.decode(clip["path"])
    return dict(v.compare_grid(timeline,grid,obs,fps,clip["first"]), clip=clip)


def review(server,pid,rid,group,video,repair,commit,version):
    d,meta = server._project(pid)
    tl = study(server,rid)
    with planstore.WRITE:
        plan,current = server._plan_arg(d,None)
    if commit and (not repair or current != version):
        raise ValueError("Commit a repair only against the current expected_version")
    if plan.get("remake_of") and plan["remake_of"] != rid:
        raise ValueError("Reference differs from the saved remake")
    total = round(meta["duration"]*30)
    report = dict(project=pid, reference=rid, version=current, plan_digest=digest(plan),
                  study_digest=digest(tl), planned={}, preview={}, export=None, trials=[])
    report["planned_flashes"] = v.flashes(tl,plan.get("fx",[]),30,total,planned_fx=True)
    if plan.get("remake_of")==rid and not slots.read(d):
        report["flash_trial"] = v.flash_proposal(tl,plan,total)
    grids = v.grids(tl)
    for grid in grids:
        report["planned"][grid["id"]] = v.planned(plan,tl,grid)
    if video:
        path = server._resolve_file(video,server.VIDEO_EXT,"rendered video")
        if path.suffix.lower() not in server.VIDEO_EXT or not path.is_file():
            raise ValueError("Choose a local encoded video")
        report["export"] = v.inspect_file(tl,path)
        report["export"]["file"] = str(path)
    selected = next((g for g in grids if group is None or g["id"]==group),None)
    if (group or repair) and not selected:
        raise ValueError("Unknown reveal")
    winner = None
    if selected and "layer_stack" in plan:
        key = selected["id"]
        media = layers.fingerprints(plan["layer_stack"],d)
        report["media"] = media
        report["preview"][key] = preview(d,plan,total,tl,selected)
        if repair and report["planned"][key]["status"] != "matched":
            seen = {digest(plan)}
            for geometry in (False,True):
                try:
                    trial = v.correction(plan,tl,selected,geometry)
                    if digest(trial) in seen:
                        continue
                    seen.add(digest(trial))
                    slots.guard(d,plan,trial)
                    check = v.planned(trial,tl,selected)
                    result = preview(d,trial,total,tl,selected)
                    report["trials"].append(dict(planned=check,preview=result))
                    if check["status"]=="matched" and result["status"]=="verified":
                        winner = trial
                        break
                except ValueError as exc:
                    report["trials"].append(dict(status="blocked",reason=str(exc)))
        if media != layers.fingerprints(plan["layer_stack"],d):
            raise ValueError("Media changed during review")
    report["candidate"] = winner
    with planstore.WRITE:
        if current != planstore.version(d) or digest(study(server,rid)) != report["study_digest"]:
            raise ValueError("Plan or study changed during review")
        if commit and winner:
            _, current = server._plan_arg(d,winner,"Verified grid correction")
    export = report["export"]
    return json.dumps(dict(version=current, evidence=record(d,report),
        planned={k:r["status"] for k,r in report["planned"].items()},
        preview=report["preview"], export=None if not export else
        dict(grids={k:r["status"] for k,r in export["grids"].items()},
             flashes=export["full_flashes"]["matched"], targets=len(report["planned_flashes"]["events"])),
        repair="committed, renew storyboard approval" if winner and commit else
               "verified candidate" if winner else "unchanged", trials=report["trials"]))


def register(server):
    @server.mcp.tool()
    def verify_reference(project_id: str, ref_id: str, group: str | None = None,
                         video: str | None = None, repair: bool = False,
                         commit: bool = False, expected_version: int | None = None):
        """Compare saved grid timing, one silent preview and optional video starting at zero.
        Repair tests up to two timing/layout fixes. Commit requires current version and fresh review."""
        return server._bounded("checking regional effects",auto_edit.serialized,review,server,
                               project_id,ref_id,group,video,repair,commit,expected_version)
