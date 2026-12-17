"""Reference profiles and reversible, measured caption edits."""
import json
import math
import re
import tempfile
import threading
import uuid
from collections import Counter
from pathlib import Path
from statistics import median

import cv2
import numpy as np

from cuttoedit import caption_layout, env, planstore

FONTS = ("Inter", "Anton", "Bebas", "Marker", "Caslon Cond")
ROW_STYLES = ("lit marker scatter editorial script boxed paper_tag pop stack th pod seam vox "
              "info lime gold digicam thin_caps serif_header oneday clock matched").split()
_LOCK = threading.Lock()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def directory():
    return env.HOME / "learned_styles"


def load(profile_id):
    if not re.fullmatch("[a-f0-9]{16}", profile_id):
        raise ValueError("Invalid learned profile ID")
    return read(directory() / (profile_id + ".json"))


def bands(result):
    text = result.get("text", {})
    rows = text.get("line_samples", [])
    lanes = []
    for t, y, h, width in sorted(rows, key=lambda r: -r[3]):
        if not (.06 < y < .96 and .012 <= h <= .16 and width >= .1):
            continue
        lane = next((a for a in lanes if abs(a[0]-y) < .038), None)
        if lane is None:
            lane = (y, {})
            lanes.append(lane)
        lane[1].setdefault(t, (y, h))
    out = []
    for _, samples in lanes:
        if len(samples) < 3:
            continue
        ys, hs = zip(*samples.values())
        if median(abs(x-median(hs)) for x in hs) > .28*median(hs):
            continue
        out.append(dict(y=round(median(ys), 5), height=round(median(hs), 5),
                        samples=len(samples), times=sorted(samples)[:6]))
    if not rows and text.get("main_text_y_px_of_1920") and text.get("text_line_height_px_of_1920"):
        for y in text["main_text_y_px_of_1920"]:
            out.append(dict(y=y/1920, height=text["text_line_height_px_of_1920"]/1920,
                            samples=0, legacy_estimate=True))
    return sorted(out, key=lambda b: -b["samples"])


def learn(server, name, ref_ids, lane_y, font, line_count=1):
    if line_count not in (1,2,3):
        raise ValueError("Choose 1, 2 or 3 caption lines")
    ids = list(dict.fromkeys(ref_ids))
    if not name.strip() or not ids:
        raise ValueError("Provide a name and at least one analyzed reference")
    if font and font not in FONTS:
        raise ValueError(f"Choose one of {FONTS}")
    if lane_y is not None and not 0 < lane_y < 1:
        raise ValueError("lane_y must be a vertical fraction from 0 to 1")
    sources, selected, issues = [], [], []
    for rid in ids:
        result = read(server._ref(rid)[0] / "analysis.json")
        lanes = bands(result)
        entry = dict(ref_id=rid, bands=lanes, pace=result.get("pace", {}),
                     suggestions=result.get("suggest", {}), colours=result.get("colour", {}),
                     speech={k:v for k,v in result.get("speech", {}).items() if k != "topic_hint"},
                     highlight=result.get("text", {}).get("highlight_colour"))
        sources.append(entry)
        if line_count > 1:
            pick = caption_layout.select(caption_layout.layouts(result),line_count,lane_y)
            if pick is None:
                issues.append(f"{rid}: inspect simultaneous lines with extract_text_styles and select a stable layout")
            else:
                selected.append(pick)
                entry["selected"] = pick
            continue
        choices = [b for b in lanes if b["samples"] and
                   (lane_y is None or abs(lane_y-b["y"]) < .07)]
        if not choices:
            issues.append(f"{rid}: no reliable caption band. Reanalyze older references.")
            continue
        if lane_y is None and (choices[0]["y"] < .35 or
                               len(choices)>1 and choices[1]["samples"] >= .75*choices[0]["samples"]):
            issues.append(f"{rid}: check the example frames and specify lane_y")
        pick = choices[0] if lane_y is None else min(choices, key=lambda b: abs(b["y"]-lane_y))
        selected.append(pick)
        entry["selected"] = pick
    if selected and line_count > 1:
        lines = caption_layout.aggregate(selected)
        if not lines:
            issues.append("Line heights or spacing disagree across references.")
    elif selected:
        h = [b["height"] for b in selected]
        y = [b["y"] for b in selected]
        if max(y)-min(y) > .075 or max(h)/min(h) > 1.35:
            issues.append("Conflicting references. Learn these styles separately.")
    if issues:
        return dict(status="review", issues=issues, sources=sources)
    defaults = {}
    for key in ("transition_style", "look"):
        values = [s["suggestions"].get(key) for s in sources]
        winner, votes = Counter(values).most_common(1)[0]
        if isinstance(winner, str) and votes > len(ids)/2:
            defaults[key] = winner
    if font:
        defaults["learned_font"] = font
    pace = [s["pace"]["cuts_per_min"] for s in sources if "cuts_per_min" in s["pace"]]
    target = dict(lines=lines) if line_count>1 else dict(y=median(y),height=median(h))
    record = dict(schema=2 if line_count>1 else 1, name=name.strip(), sources=sources,
                  target=target, defaults=defaults,
                  cuts_per_min=median(pace) if pace else None)
    return save_profile(record)


def save_profile(record):
    pid = uuid.uuid4().hex[:16]
    record["profile_id"] = pid
    directory().mkdir(parents=True, exist_ok=True)
    with (directory() / f"{pid}.json").open("x", encoding="utf-8") as f:
        json.dump(record, f, allow_nan=False)
    return dict(status="learned", **record)


def measure(ink, frame, count=1):
    if ink is None or frame is None or ink.ndim != 3 or ink.shape[2] != 4:
        return {"issue": "missing caption layer"}
    h, w = frame.shape[:2]
    mask = ink[:, :, 3] >= 135
    yy, xx = np.where(mask)
    if len(xx) < 60:
        return {"issue": "no visible caption"}
    if xx.min() <= 3 or xx.max() >= w-4 or yy.min() <= 3 or yy.max() >= h-4:
        return {"issue": "caption near edge"}
    rows = np.flatnonzero(mask.sum(axis=1) >= 3)
    lines = [r for r in np.split(rows, np.where(np.diff(rows) > 5)[0]+1) if len(r) >= 6]
    if len(lines) != count:
        return {"issue":"Unexpected visible line count", "found":len(lines), "expected":count}
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    measured = []
    for line in lines:
        region = np.zeros_like(mask)
        region[line] = mask[line]
        value = measure_line(gray,mask,region,line,h)
        if "issue" in value:
            return value
        measured.append(value)
    return measured[0] if count == 1 else dict(lines=measured)


def measure_line(gray,mask,region,line,h):
    ring = cv2.dilate(region.astype("uint8"), np.ones((11,11), np.uint8)).astype(bool) & ~mask
    if not ring.any():
        return {"issue": "no surrounding pixels"}
    contrast = abs(float(np.median(gray[region]))-float(np.median(gray[ring])))
    return dict(y=round(float(line[0]+line[-1]+1)/(2*h), 5),
                height=round(float(line[-1]-line[0]+1)/h, 5),
                contrast=round(contrast, 1), low_contrast=contrast < 25)


def evaluate(rows, target):
    if len(rows) < 3 or any("issue" in r for r in rows):
        return dict(status="review", frames=rows, reason="Need at least three clear, single-line frames")
    losses = []
    for r in rows:
        dy = target["y"] - r["y"]
        ratio = target["height"] / r["height"]
        losses.append(max(abs(dy)/.018, abs(ratio-1)/.09))
    sy = target["y"]-median(r["y"] for r in rows)
    k = target["height"]/median(r["height"] for r in rows)
    status = "pass" if max(losses) <= 1 else "adjust"
    if any(r["low_contrast"] for r in rows) or abs(sy) > .18 or not .55 <= k <= 1.65:
        status = "review"
    return dict(status=status, frames=rows, worst=round(max(losses), 4),
                scale_ratio=round(k, 5), shift_px=round(sy*1920))


def sample_times(plan, duration):
    times = []
    for c in plan.get("captions", []):
        a, b = c["t0"], min(duration, c["t1"])
        if b-a < .42:
            continue
        t = round(a+(b-a)*(.73 if plan.get("caption_rows") else .57), 3)
        if any(card["t0"] <= t <= card["t1"] for card in plan.get("cards", [])):
            continue
        if not times or t > times[-1]+.1:
            times.append(t)
    return [times[i] for i in np.linspace(0,len(times)-1,min(len(times),6),dtype=int)]


def render_check(server, d, plan, times, target):
    with tempfile.TemporaryDirectory(dir=d) as folder:
        out = Path(folder)
        source = out/"trial.json"
        source.write_text(json.dumps(plan))
        server._run("compose", d/"cut.mp4", source, out, env_extra={
            "CUTTOEDIT_STILLS": ",".join(map(str,times)), "CUTTOEDIT_MEASURE_CAPTIONS": "1"})
        rows = []
        for index, t in enumerate(times):
            ink = cv2.imread(str(out/f"ink_{index:02d}.png"), cv2.IMREAD_UNCHANGED)
            frame = cv2.imread(str(out/f"still_{index:02d}.png"))
            rows.append(dict(time=t, **measure(ink, frame,len(target.get("lines",[])) or 1)))
        if "lines" in target:
            return caption_layout.evaluate(rows,target["lines"])
        return evaluate(rows, target)

def snapshot(server,project_id,expected_version,commit):
    d, meta = server._project(project_id)
    original = planstore.load(d)
    version = planstore.version(d)
    if not original:
        raise ValueError("Create a storyboard plan first")
    if expected_version is not None and version != expected_version:
        raise ValueError("Plan changed. Check the new version first.")
    if commit and expected_version is None:
        raise ValueError("Use the plan_version returned by a dry run")
    return d,meta,original,version


def finish(server,d,original,trial,version,action,commit,report,kind):
    if version != planstore.version(d) or original != planstore.load(d):
        raise ValueError("Project changed during verification. Run again.")
    if action != "check":
        report["proposed"] = {k:v for k,v in trial.items() if original.get(k) != v}
        if commit and report["status"] == "pass" and report["proposed"]:
            _, saved = server._plan_arg(d, trial, f"verified {kind} {action}")
            report.update(committed=True, previous_version=version, plan_version=saved,
                          next="Review storyboard before export. quick_change undo restores the previous version.")
    return json.dumps(report,allow_nan=False)


def workflow(server, project_id, profile_id, times, action, expected_version, commit):
    with _LOCK:
        d,meta,original,version = snapshot(server,project_id,expected_version,commit)
        profile = load(profile_id)
        if profile.get("kind","caption") != "caption":
            raise ValueError("Use apply_motion_style for camera motion or apply_animation_style for layers and transitions")
        target = profile["target"]
        lines = target.get("lines")
        trial = dict(original)
        if action == "apply":
            trial.update(profile["defaults"])
            trial["learned_profile"] = profile_id
        if action != "check" and lines:
            if action == "apply" or len(trial.get("caption_rows",[])) != len(lines):
                trial.update(caption_rows=caption_layout.initial(lines),text_scale=1,text_shift_y=0)
        if action == "apply" and not lines and trial.get("caption_rows"):
            trial.update(caption_rows=[],text_scale=1,text_shift_y=0)
        if action == "correct" and original.get("learned_profile") not in (None, profile_id):
            raise ValueError("Apply the newly selected profile first")
        words = read(d/"words.json")
        plan, warnings = server._prepare_plan(trial, words, d)
        duration = float(meta["duration"])
        at = sample_times(plan, duration) if times is None else sorted(set(times))
        if not 3 <= len(at) <= 10 or any(not math.isfinite(t) or not 0 <= t < duration for t in at):
            raise ValueError("Supply 3 to 10 different times within the transcript timeline")
        if len({round(t*30) for t in at}) != len(at):
            raise ValueError("Select distinct frames")
        if lines and action != "check":
            for c in plan.get("captions",[]):
                style=c.get("style") or plan.get("caption_style") or "lit"
                count=len(c.get("words",[]))
                if style=="serif_header" and isinstance(c.get("lines"),list):
                    count=sum(len(s.split()) for s in c["lines"])
                if style=="clock" and (c.get("time") or c.get("note")):
                    count=int(bool(c.get("time")))+len(c["note"].split()) if "note" in c else count
                if isinstance(c.get("accent"),dict) and c["accent"].get("w"):
                    count+=1
                if count < len(lines):
                    raise ValueError("Each cue needs at least one word per row. Regroup short cues first.")
        check = render_check(server, d, plan, at, target)
        report = dict(profile_id=profile_id, plan_version=version, committed=False,
                      target=target, warnings=warnings, checks=[check])
        if action != "check":
            for _ in range(2):
                if check["status"] != "adjust":
                    break
                if lines:
                    revised = caption_layout.refine(trial["caption_rows"],check)
                    if not revised:
                        report["blocked"] = "Unsafe row geometry"
                        break
                    candidate = dict(trial,caption_rows=revised)
                else:
                    k = float(plan.get("text_scale", 1))*check["scale_ratio"]
                    shift = float(plan.get("text_shift_y", 0))+check["shift_px"]
                    if not .6 <= k <= 1.8 or abs(shift)>350:
                        report["blocked"] = "Outside safe caption adjustment range"
                        break
                    candidate = dict(trial, text_scale=round(k,4), text_shift_y=round(shift))
                prepared, _ = server._prepare_plan(candidate, words, d)
                result = render_check(server, d, prepared, at, target)
                report["checks"].append(result)
                if result["status"] == "review" or result["worst"] >= check["worst"]:
                    report["blocked"] = "Trial failed to improve the worst frame safely"
                    break
                trial, plan, check = candidate, prepared, result
        report["status"] = check["status"]
        return finish(server,d,original,trial,version,action,commit,report,"caption")


def match(server, ref_id, index, box, text):
    from playwright.sync_api import sync_playwright
    rd, meta = server._ref(ref_id)
    if not 0 <= index < len(meta.get("stills", [])):
        raise ValueError("Choose a zero-based still index returned by extract_text_styles")
    path = Path(meta["stills"][index]["path"]).resolve()
    if rd.resolve() not in path.parents:
        raise ValueError("Use a saved reference still")
    image = cv2.imread(str(path))
    if image is None:
        raise ValueError("Missing still")
    if len(box)!=4 or not all(0<=v<=1 for v in box) or not 2<=len(text.strip())<=36:
        raise ValueError("Supply normalized [left, top, right, bottom] and 2-36 visible characters")
    x,y,r,b = [round(v*image.shape[1-i%2]) for i,v in enumerate(box)]
    if r-x < 12 or b-y < 8:
        raise ValueError("Crop is too small")
    def glyph(gray):
        _, binary = cv2.threshold(gray,0,255,cv2.THRESH_BINARY+cv2.THRESH_OTSU)
        if np.median(np.concatenate((binary[0],binary[-1],binary[:,0],binary[:,-1]))) > 0:
            binary = 255-binary
        i,j,w,h = cv2.boundingRect(binary)
        if min(w,h)<4:
            raise ValueError("No usable lettering in crop")
        return cv2.resize(binary[j:j+h,i:i+w],(180,48),interpolation=cv2.INTER_AREA), w/h
    ref, aspect = glyph(cv2.cvtColor(image[y:b,x:r],cv2.COLOR_BGR2GRAY))
    ranked = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=env.chrome())
        page = browser.new_page()
        page.goto((env.ENGINE/"templates"/"stellar.html").as_uri())
        for family in FONTS:
            pixels = page.evaluate("""async ([family,word])=>{
                const canvas=document.createElement('canvas');
                canvas.width=2400; canvas.height=150;
                const ctx=canvas.getContext('2d');
                const font='bold 64px "' + family + '"';
                if (!(await document.fonts.load(font,word)).length) return null;
                ctx.font=font;ctx.fillStyle='white';ctx.fillText(word,12,100);
                return canvas.toDataURL().split(',')[1]
            }""",[family,text])
            if not pixels:
                continue
            import base64
            rgba=cv2.imdecode(np.frombuffer(base64.b64decode(pixels),np.uint8),-1)
            shape, ar = glyph(rgba[:,:,3])
            distance=float(cv2.absdiff(ref,shape).mean()/255)+.15*abs(math.log(ar/aspect))
            ranked.append(dict(font=family, distance=round(distance,4)))
        browser.close()
    return json.dumps(dict(candidates=sorted(ranked,key=lambda x:x["distance"]),
                           note="Approximate silhouette match. Review before passing font to learn_style."))


def register(server):
    tool = server.mcp.tool

    @tool()
    def list_caption_styles():
        """List caption_style values supporting learn_style, apply_style, check_style and correct_style."""
        return json.dumps(dict(styles=ROW_STYLES,line_counts=[1,2,3],
                               layout="Corrected rows share timed positioning and retain sampled typography. Review free-positioned effects."))

    @tool()
    def extract_text_styles(ref_id: str, still_index: int | None = None):
        """Find recurring text bands and saved still indices after analyze_reference. Coordinates are fractions."""
        rd, meta = server._ref(ref_id)
        result = read(rd / "analysis.json")
        summary = json.dumps(dict(bands=bands(result), layouts=caption_layout.layouts(result), still_times=[s["t"] for s in meta["stills"]],
                                  colours=result["text"].get("text_tones"), highlight=result["text"].get("highlight_colour")))
        if still_index is None:
            return summary
        if not 0 <= still_index < len(meta["stills"]):
            raise ValueError("Choose a saved still index")
        path = Path(meta["stills"][still_index]["path"]).resolve()
        if rd.resolve() not in path.parents or not path.is_file():
            raise ValueError("Missing reference still")
        return [summary, server.Image(path=str(path))]

    @tool()
    def match_font(ref_id: str, still_index: int, box: list[float], text: str):
        """Rank bundled fonts for a tight single text crop. Give visible text and normalized left, top, right, bottom."""
        return server._bounded("comparing fonts", match, server, ref_id, still_index, box, text)

    @tool()
    def learn_style(name: str, ref_ids: list[str], lane_y: float | None = None, font: str = "", line_count: int = 1):
        """Learn 1, 2 or 3 simultaneous caption rows. Optional lane_y is the vertical center fraction of the block."""
        return json.dumps(learn(server,name,ref_ids,lane_y,font,line_count))

    @tool()
    def list_learned_styles():
        """List measured reference styles and their IDs."""
        return json.dumps([dict(kind=p.get("kind","caption"),name=p["name"],profile_id=p["profile_id"],target=p["target"]) for p in
                           (read(f) for f in sorted(directory().glob("*.json")))])

    @tool()
    def get_learned_style(profile_id: str):
        """Read evidence, caption targets and defaults of one measured profile."""
        return json.dumps(load(profile_id))

    @tool()
    def check_style(project_id: str, profile_id: str, times: list[float] | None = None):
        """Measure each rendered line, gap and contrast against the profile. Uses transcript seconds."""
        return server._bounded("checking rendered captions",workflow,server,project_id,profile_id,times,"check",None,False)

    @tool()
    def apply_style(project_id: str, profile_id: str, times: list[float] | None = None,
                    commit: bool = False, expected_version: int | None = None):
        """Try learned look, transition, optional font and automatic caption calibration. Commit only passing trials with expected_version."""
        return server._bounded("applying a learned style",workflow,server,project_id,profile_id,times,"apply",expected_version,commit)

    @tool()
    def correct_style(project_id: str, profile_id: str, times: list[float] | None = None,
                      commit: bool = False, expected_version: int | None = None):
        """Correct caption size, wrapping and row centers across all styles. Dry run before versioned commit."""
        return server._bounded("correcting captions",workflow,server,project_id,profile_id,times,"correct",expected_version,commit)
