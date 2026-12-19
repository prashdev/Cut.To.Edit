"""Compare requested, compiled and decoded regional effects independently."""
import copy
import math

import cv2

from . import layers, regional


def grids(timeline):
    return [g for g in timeline.get("compounds_v2", []) if g["kind"] == "grid_reveal"]


def expected(timeline, grid, fps):
    subset = dict(compounds_v2=[grid], events_v2=timeline["events_v2"])
    return layers.grid_stack(subset, [{}], fps)["layers"]


def planned(plan, timeline, grid):
    rows = expected(timeline, grid, 30)
    actual = [x for x in plan.get("layer_stack", {}).get("layers", []) if x.get("group") == grid["id"]]
    by_id = {x["id"]: x for x in actual}
    errors = {r["id"]: [k for k in ("start","end","flash","rect")
                       if by_id.get(r["id"], {}).get(k) != r[k]] for r in rows}
    errors = {key: value for key,value in errors.items() if value}
    extras = sorted(set(by_id) - {r["id"] for r in rows})
    return dict(status="matched" if not errors and not extras else "mismatch",
                differences=errors, extras=extras)


def correction(plan, timeline, grid, geometry=False):
    """Only restore observed fields on known slots. Never rebind footage."""
    candidate = copy.deepcopy(plan)
    want = {x["id"]: x for x in expected(timeline, grid, 30)}
    items = [x for x in candidate["layer_stack"]["layers"] if x.get("group") == grid["id"]]
    if {x["id"] for x in items} != set(want):
        raise ValueError("Missing or extra slots require review")
    for x in items:
        for field in ("flash","start","end") + (("rect",) if geometry else ()):
            x[field] = want[x["id"]][field]
    layers.validate(candidate["layer_stack"])
    return candidate


def decode(path):
    cap = cv2.VideoCapture(str(path))
    try:
        fps = cap.get(5)
        if not math.isfinite(fps) or fps <= 0:
            raise ValueError("Unreadable video clock")
        analysis = regional.RegionalAnalysis(fps)
        while True:
            ok, image = cap.read()
            if not ok:
                break
            analysis.add(image, cap.get(0)/1000)
        if not analysis.times or len(analysis.times) < int(cap.get(7)):
            raise ValueError("Missing video frames")
        return analysis.finish(), fps
    finally:
        cap.release()


def compare_grid(timeline, grid, observed, fps, first=0):
    frames = [x["flash"] for x in expected(timeline, grid, fps)]
    end = frames[-1]+1
    if first > frames[0] or first+observed["clock"]["frames"] <= end:
        return dict(status="unverified", reason="Missing reveal or clear frame")
    candidates = [x for x in observed["compounds"] if x["kind"] == "grid_reveal"
                  and x["frame"]+first <= end and x["end_frame"]+first > frames[0]]
    if len(candidates) != 1:
        return dict(status="mismatch", reason="Expected one visible reveal", count=len(candidates))
    got = candidates[0]
    checks = {k: grid[k] == got[k] for k in ("rows","cols","order","direction")}
    checks.update(flash_frames=frames == [n+first for n in got["frames"]],
                  clear_frame=end == got["first_clear_frame"]+first)
    return dict(status="verified" if all(checks.values()) else "mismatch",
                checks=checks, expected_frames=frames, observed=got,
                clear_error_ms=round(1000*((got["first_clear_frame"]+first)/fps-grid["end_t"]),3))


def flashes(timeline, events, fps, count, first=0, planned_fx=False):
    """Match each flash at most once, preferring exact onsets."""
    refs = [x for x in timeline["events_v2"] if x["kind"] == "full_flash"]
    key = "t0" if planned_fx else "t"
    found = sorted((x for x in events if x.get("type" if planned_fx else "kind") ==
                    ("flash" if planned_fx else "full_flash")), key=lambda x:x[key])
    pairs = {}
    rows = []
    for i, ref in enumerate(refs):
        frame = round(ref["t"]*fps)
        covered = first < frame and round(ref["end_t"]*fps) < first+count
        rows.append(dict(frame=frame, status="missing" if covered else "unverified"))
        if covered:
            for j, event in enumerate(found):
                delta = round(event[key]*fps)+first-frame
                if abs(delta) <= 1:
                    pairs[i,j] = delta
    # Exact onsets first so that a nearby miss cannot steal an exact observation.
    used = set()
    for (i,j), delta in sorted(pairs.items(), key=lambda pair:abs(pair[1])):
        if j in used or rows[i]["status"] != "missing":
            continue
        used.add(j)
        e = found[j]
        duration = round((e["t1" if planned_fx else "end_t"]-e[key])*fps)
        target = max(1, round((refs[i]["end_t"]-refs[i]["t"])*fps))
        rows[i].update(status="matched" if duration == target else "duration_mismatch",
                       offset_frames=delta, duration=duration, expected_duration=target)
    return dict(events=rows, matched=sum(r["status"]=="matched" for r in rows),
                extras=[e[key]+first/fps for j,e in enumerate(found) if j not in used])


def inspect_file(timeline, path):
    observed, fps = decode(path)
    clock = observed["clock"]
    return dict(clock=clock, grids={g["id"]:compare_grid(timeline,g,observed,fps)
                                   for g in grids(timeline)},
                full_flashes=flashes(timeline,observed["events"],fps,clock["frames"]),
                extra_grids=[g for g in observed["compounds"] if g["kind"]=="grid_reveal"
                             and not any(r["t"] <= g["t"]+1/fps and g["t"] < r["end_t"]
                                         for r in grids(timeline))])
