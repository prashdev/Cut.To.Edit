"""Opt-in grid preflight and staged export verification for layered remakes."""
import hashlib
import json
import uuid

from . import auto_edit, planstore
from .engine import layers, verification as v
from .reference_review import digest, preview, record, study


def state(d):
    return d/"plans"/"reference_gate.json"


def snapshot(server,d,plan,tl):
    ch = server._choices(d)
    version = planstore.version(d)
    if (ch.get("storyboard_version") != version or ch.get("pending_frames")
            or not ch.get("storyboard_full_at") or ch["storyboard_full_at"] != ch.get("storyboard_at")):
        raise ValueError("Review the current full storyboard first")
    media = layers.fingerprints(plan["layer_stack"],d)
    if media != ch.get("layer_hashes"):
        raise ValueError("Layer footage changed. Review the full storyboard again")
    prepared,_ = server._prepare_plan(plan,json.loads((d/"words.json").read_text()),d)
    if prepared != json.loads((d/"plan_storyboard.json").read_text()):
        raise ValueError("Prepared plan differs from storyboard")
    files = {}
    for name in ("song.json","song.wav","meta.json"):
        if (d/name).is_file():
            h = hashlib.sha256()
            with (d/name).open("rb") as f:
                for block in iter(lambda:f.read(1024*1024), b""):
                    h.update(block)
            files[name] = h.hexdigest()
    return dict(plan=digest(plan), prepared=digest(prepared), version=version, files=files,
                media=media, study=digest(tl), storyboard=ch["storyboard_full_at"])


def write(d, data):
    temp = state(d).with_suffix(".tmp")
    temp.write_text(json.dumps(data))
    temp.replace(state(d))


def preflight(server,pid,action,expected):
    d,meta = server._project(pid)
    with planstore.WRITE:
        plan,version = server._plan_arg(d,None)
        if action=="status":
            return state(d).read_text() if state(d).exists() else '{"status":"off"}'
        if expected!=version:
            raise ValueError("Supply current expected_version")
        if action=="disable":
            state(d).unlink(missing_ok=True)
            return '{"status":"off"}'
        if action!="check" or not plan.get("remake_of") or not plan.get("layer_stack"):
            raise ValueError("Check a layered reference remake")
        rid = plan["remake_of"]
        tl = study(server,rid)
        groups = v.grids(tl)
        if not groups:
            raise ValueError("No supported reference grid")
        write(d,dict(status="blocked",version=version,reason="Check incomplete"))
    before = snapshot(server,d,plan,tl)
    total = round(meta["duration"]*30)
    results = {}
    for g in groups:
        planned = v.planned(plan,tl,g)
        measured = preview(d,plan,total,tl,g) if planned["status"]=="matched" else dict(status="unverified")
        results[g["id"]] = dict(planned=planned,preview=measured)
    ready = all(row["preview"]["status"]=="verified" for row in results.values())
    flashes = v.flashes(tl,plan.get("fx",[]),30,total,planned_fx=True)
    details = record(d,dict(grids=results,planned_full_flashes=flashes,snapshot=before))
    result = dict(status="ready" if ready else "blocked",snapshot=before,reference=rid,
                  evidence=details,grids={k:x["preview"]["status"] for k,x in results.items()},
                  planned_full_flashes=flashes["matched"],targets=len(flashes["events"]),
                  scope="Grid timing and geometry only. Full-screen flashes are advisory. Approval still required.")
    with planstore.WRITE:
        if version!=planstore.version(d) or before!=snapshot(server,d,plan,study(server,rid)):
            raise ValueError("Project changed during preflight")
        write(d,result)
    return json.dumps(result)


def check(server,d,plan,prepared=None):
    if not state(d).exists():
        return None
    data = json.loads(state(d).read_text())
    if data.get("status")!="ready":
        raise ValueError("Reference preflight incomplete or failed. Review the evidence and check again.")
    tl = study(server,data["reference"])
    if (data["snapshot"]!=snapshot(server,d,plan,tl) or
            (prepared is not None and digest(prepared)!=data["snapshot"]["prepared"])):
        raise ValueError("Stale reference preflight. Review and check again.")
    return data


def publish(server,d,gate,staged,output,job):
    tl = study(server,gate["reference"])
    observed = v.inspect_file(tl,staged)
    job["regional_evidence"] = record(d,observed)
    targets = observed["grids"]
    if (set(targets)!=set(gate["grids"]) or observed["extra_grids"] or
            any(r["status"]!="verified" for r in targets.values())):
        raise ValueError("Encoded grid failed. Review the staged file and regional evidence.")
    clock = observed["clock"]
    duration = json.loads((d/"meta.json").read_text())["duration"]
    fps = clock["fps"][0]/clock["fps"][1]
    if abs(fps-30)>.001 or abs(clock["frames"]-round(duration*30))>1:
        raise ValueError("Unexpected output cadence or duration")
    hits = observed["full_flashes"]["matched"]
    job["regional_flash_matches"] = [hits,gate["targets"]]
    if hits!=gate["targets"] or observed["full_flashes"]["extras"]:
        job.setdefault("warnings",[]).append("Full-screen flash differences. See regional evidence.")
    with planstore.WRITE:
        if check(server,d,planstore.load(d))!=gate:
            raise ValueError("Reference approval changed during encoding")
        staged.replace(output)


def register(server):
    @server.mcp.tool()
    def reference_preflight(project_id:str,action:str="status",expected_version:int|None=None):
        """Check or disable the opt-in grid export guard with expected_version. Status reads last result.
        Run check after full storyboard review. Export still needs explicit approval."""
        return server._bounded("reference preflight", auto_edit.serialized,
                               preflight,server,project_id,action,expected_version)
