"""Learn simultaneous caption rows and refine a rendered layout in 1080x1920 coordinates."""
from itertools import combinations
from statistics import median


def layouts(result):
    lanes = []
    rows = result.get("text", {}).get("line_samples", [])
    for t, y, h, w in sorted(rows, key=lambda r: -r[3]):
        if not (.06 < y < .96 and .012 <= h <= .16 and w >= .1):
            continue
        lane = next((a for a in lanes if abs(a[0]-y) < .018), None)
        if lane is None:
            lane = (y, {})
            lanes.append(lane)
        lane[1].setdefault(t, (y, h))
    supported = sorted((y, data) for y, data in lanes if len(data) >= 3)
    groups = []
    for n in (2, 3):
        for group in combinations(supported, n):
            if group[-1][0] - group[0][0] > .14*(n-1):
                continue
            together = set.intersection(*(set(samples) for _, samples in group))
            if len(together) < max(3, .65*max(len(samples) for _, samples in group)):
                continue
            lines = []
            for _, data in group:
                heights = [data[t][1] for t in together]
                h = median(heights)
                if median(abs(x-h) for x in heights) > .24*h:
                    break
                lines.append(dict(y=median(data[t][0] for t in together), height=h))
            if len(lines) != n or not safe(lines):
                continue
            groups.append(dict(lines=lines, samples=len(together), times=sorted(together)[:6],
                               y=median(r["y"] for r in lines)))
    return sorted(groups, key=lambda g: (-g["samples"], -len(g["lines"])))


def safe(lines):
    return (all(.05 < r["y"]-r["height"]/2 and r["y"]+r["height"]/2 < .965 for r in lines)
            and all(.004 <= b["y"]-a["y"]-(a["height"]+b["height"])/2 <= .085
                    for a,b in zip(lines,lines[1:])))


def select(groups, count, lane_y):
    matches = [g for g in groups if len(g["lines"]) == count and
               (lane_y is None or abs(g["y"]-lane_y) < .07)]
    if lane_y is not None:
        matches.sort(key=lambda g: abs(g["y"]-lane_y))
    if not matches:
        return None
    if lane_y is None and len(matches)>1 and matches[1]["samples"] >= .75*matches[0]["samples"]:
        return None
    return matches[0]


def aggregate(selected):
    lines = []
    for group in zip(*(s["lines"] for s in selected)):
        h = [r["height"] for r in group]
        y = [r["y"] for r in group]
        if max(y)-min(y) > .055 or max(h)/min(h) > 1.35:
            return None
        lines.append(dict(y=median(y), height=median(h)))
    return lines if safe(lines) else None


def initial(lines):
    return [dict(center=round(r["y"]*1920), size=round(r["height"]*1920/.75,1)) for r in lines]


def evaluate(rows, lines):
    report = dict(status="review", frames=rows)
    if len(rows)<3 or any(r.get("issue") or len(r.get("lines",[]))!=len(lines) for r in rows):
        return dict(report,reason="Missing, clipped or merged lines. Check timing, word count and line spacing.")
    losses, changes = [], []
    for i, target in enumerate(lines):
        found = [r["lines"][i] for r in rows]
        shifts = [target["y"]-r["y"] for r in found]
        scales = [target["height"]/r["height"] for r in found]
        if any(r["low_contrast"] for r in found):
            return dict(report,reason=f"Low contrast on line {i+1}")
        if max(map(abs,shifts))>.18 or min(scales)<.55 or max(scales)>1.65:
            return dict(report,reason=f"Large discrepancy on line {i+1}")
        error = max(max(map(abs,shifts))/.009, max(abs(k-1) for k in scales)/.10)
        losses.append(error)
        changes.append(dict(shift_px=round(median(shifts)*1920),scale_ratio=round(median(scales),5)))
    for row in rows:
        gaps = []
        for i in range(1,len(lines)):
            def gap(items):
                a,b = items[i-1:i+1]
                return b["y"]-a["y"]-(a["height"]+b["height"])/2
            actual = gap(row["lines"])
            if actual < .003:
                return dict(report,reason="Lines too close for reliable separation")
            gaps.append(round(actual*1920))
            losses.append(abs(actual-gap(lines))/.012)
        row["gap_px"] = gaps
    report.update(status="pass" if max(losses)<=1 else "adjust", worst=round(max(losses),4),
                  adjustments=changes)
    return report


def refine(layout, check):
    next_rows = [dict(center=r["center"]+change["shift_px"],
                      size=round(r["size"]*change["scale_ratio"],1))
                 for r,change in zip(layout,check["adjustments"])]
    if not all(22 <= r["size"] <= 320 and 60 < r["center"] < 1860 for r in next_rows):
        return None
    return next_rows
