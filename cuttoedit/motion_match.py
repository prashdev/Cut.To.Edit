"""Transfer measured camera travel to the base footage without retiming the edit."""
import json
import math
import tempfile
from pathlib import Path

import cv2
import numpy as np

from cuttoedit import learned_style as ls
from cuttoedit.engine.motion_style import make_path, signature, travel


def reference(server, ref_id, sections):
    if not 1 <= sections <= 8:
        raise ValueError("Choose 1 to 8 motion sections")
    analysis = ls.read(server._ref(ref_id)[0]/"analysis.json")
    camera = analysis.get("camera",{})
    samples = camera.get("travel_samples",[])
    duration = analysis.get("duration_s",0)
    steps = signature(samples,duration,sections)
    record = dict(ref_id=ref_id, duration=duration, tracked_pairs=len(samples),
                  move_seconds=camera.get("seconds_by_move",{}),
                  units=["log_zoom","x_fraction","y_fraction"], steps=steps)
    if not steps:
        record["review"] = ("Run analyze_reference again for this older analysis."
                            if "travel_samples" not in camera else
                            "Insufficient consistent points. Try fewer sections or a clearer clip.")
    return record


def learn(server,name,ref_ids,sections):
    if not name.strip() or not ref_ids:
        raise ValueError("Provide a name and at least one reference")
    sources = [reference(server,r,sections) for r in dict.fromkeys(ref_ids)]
    if any(not s["steps"] for s in sources):
        return dict(status="review",sources=sources)
    moves = np.array([s["steps"] for s in sources])
    if (np.ptp(moves,axis=0)>[.08,.07,.07]).any():
        return dict(status="review",reason="Camera movements disagree. Save separate styles.",sources=sources)
    return ls.save_profile(dict(name=name.strip(),kind="motion",schema=2,sources=sources,
                                target=dict(steps=np.median(moves,axis=0).round(6).tolist())))


def windows(duration,n):
    step = duration/n
    if step < .5:
        raise ValueError("Use fewer sections for this short timeline")
    return [[round((i+f)*step*30)/30 for f in (.12,.37,.63,.88)] for i in range(n)]


def check(server,d,plan,duration,desired):
    times = windows(duration,len(desired))
    with tempfile.TemporaryDirectory(dir=d) as tmp:
        folder = Path(tmp)
        source = folder/"trial.json"
        source.write_text(json.dumps(plan))
        server._run("compose", d/"cut.mp4",source,folder,env_extra={
            "CUTTOEDIT_STILLS": ",".join(str(t) for block in times for t in block),
            "CUTTOEDIT_MEASURE_CAMERA":"1"})
        observed,counts = [],[]
        for i,block in enumerate(times):
            frames = [cv2.imread(str(folder/f"camera_{4*i+j:02d}.png")) for j in range(4)]
            estimates = []
            for j in range(3):
                delta = travel(frames[j],frames[j+1])
                if delta is not None:
                    estimates.append(delta*duration/len(desired)/(block[j+1]-block[j]))
            counts.append(len(estimates))
            if len(estimates)<2 or (np.ptp(estimates,axis=0)>[.1,.085,.085]).any():
                return dict(status="review",reason="Unstable or insufficient camera tracking",
                            section=i+1,times=block,tracked_pairs=counts)
            observed.append(np.median(estimates,axis=0))
    residual = desired-np.asarray(observed)
    worst = float(np.max(np.abs(residual)/[.014,.012,.012]))
    return dict(status="pass" if worst<=1 else "adjust",worst=round(worst,4),
                tracked_pairs=counts, times=times, observed=np.round(observed,6).tolist(),
                residual=residual.round(6).tolist())


def workflow(server,project_id,profile_id,action,strength,expected_version,commit):
    with ls._LOCK:
        d,meta,original,version = ls.snapshot(server,project_id,expected_version,commit)
        profile = ls.load(profile_id)
        if profile.get("kind")!="motion":
            raise ValueError("Choose a profile from learn_motion_style")
        if action=="correct" and original.get("motion_profile")!=profile_id:
            raise ValueError("Apply this motion style before correcting it")
        if strength is None:
            strength = original.get("motion_strength",1.) if original.get("motion_profile")==profile_id else 1.
        if not 0 <= strength <= 1:
            raise ValueError("Strength must be between 0 and 1")
        desired = np.asarray(profile["target"]["steps"])*strength
        duration = float(meta["duration"])
        words = ls.read(d/"words.json")
        trial = dict(original)
        steps = np.zeros_like(desired)
        if action=="apply":
            trial.update(motion_path=[],motion_profile=profile_id,motion_strength=strength)
        if action=="correct":
            path = trial.get("motion_path",[])
            if path:
                if len(path)!=len(desired)+1 or any(abs(p["t"]-i*duration/len(desired))>.04 for i,p in enumerate(path)):
                    raise ValueError("Timeline has changed. Reapply the profile.")
                steps = np.diff([[math.log(p["z"]),p["x"],p["y"]] for p in path],axis=0)
        plan,warnings = server._prepare_plan(trial,words,d)
        result = check(server,d,plan,duration,desired)
        report = dict(profile_id=profile_id,plan_version=version,committed=False,
                      scope="Base footage camera before overlays, transitions and cuts to other footage",
                      target=desired.tolist(),strength=strength,checks=[result],warnings=warnings)
        if action!="check":
            for _ in range(2):
                if result["status"]!="adjust":
                    break
                steps += np.asarray(result["residual"])
                path = make_path(steps,duration)
                if path is None:
                    report["blocked"]="The required crop exceeds safe limits. Reduce strength or try a shorter reference."
                    break
                candidate = dict(trial,motion_path=path)
                prepared,_ = server._prepare_plan(candidate,words,d)
                test = check(server,d,prepared,duration,desired)
                report["checks"].append(test)
                if test["status"]=="review" or test["worst"]>=result["worst"]:
                    report["blocked"]="Camera correction did not improve the worst measured deviation"
                    break
                trial,result = candidate,test
        report["status"] = result["status"]
        return ls.finish(server,d,original,trial,version,action,commit,report,"motion")


def register(server):
    tool = server.mcp.tool

    @tool()
    def extract_motion_style(ref_id: str, sections: int = 4):
        """Inspect camera pan and log zoom per equal section after analyze_reference. Choose 1-8 sections."""
        return json.dumps(reference(server,ref_id,sections))

    @tool()
    def learn_motion_style(name: str, ref_ids: list[str], sections: int = 4):
        """Learn a reusable camera path independently of captions from one or more references."""
        return json.dumps(learn(server,name,ref_ids,sections))

    @tool()
    def apply_motion_style(project_id: str, profile_id: str, strength: float = 1.0,
                           commit: bool = False, expected_version: int | None = None):
        """Preview a new motion path over existing footage and camera settings. Strength 0-1. Commit only after a passing trial."""
        return server._bounded("matching camera motion",workflow,server,project_id,profile_id,
                               "apply",strength,expected_version,commit)

    @tool()
    def check_motion_style(project_id: str, profile_id: str, strength: float | None = None):
        """Compare sampled camera frames to learned motion. Checks the base layer before graphics and transitions."""
        return server._bounded("checking camera motion",workflow,server,project_id,profile_id,
                               "check",strength,None,False)

    @tool()
    def correct_motion_style(project_id: str, profile_id: str, commit: bool = False,
                             expected_version: int | None = None):
        """Refine an applied path after edits. Remeasure before saving against the supplied plan version."""
        return server._bounded("refining camera motion",workflow,server,project_id,profile_id,
                               "correct",None,expected_version,commit)
