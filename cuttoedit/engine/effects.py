"""Transition vocabulary, analysis records and legacy plan timing. No media imports."""
from dataclasses import dataclass
from fractions import Fraction
from math import isfinite


@dataclass(frozen=True)
class Effect:
    family: str
    duration: float = .14
    timing: str = "symmetric"
    mixer: bool = False
    recognized: bool = False
    aliases: tuple = ()
    parameters: tuple = ()
    assets: tuple = ()
    fallback: str = "cut"
    operations: tuple = ()
    planning: bool = True
    preview: bool = True
    export: bool = True
    verification: str = "sampled visibility"


REGISTRY = {
    **{f"whip_{d}": Effect("whip", recognized=True, parameters=("strength",),
                           operations=("translate", "blur")) for d in ("left", "right", "up", "down")},
    "zoom_in": Effect("zoom", recognized=True),
    "zoom_out": Effect("zoom", recognized=True, aliases=("punch_out",)),
    "flash": Effect("flash", recognized=True, parameters=("strength",)),
    "spin": Effect("spin"),
    "film_wrap": Effect("film_wrap"),
    "dissolve": Effect("mix", .25, mixer=True, recognized=True, assets=("adjacent_frames",)),
    "blend": Effect("mix", .3, mixer=True, recognized=True, assets=("adjacent_frames",)),
    "mask": Effect("mask", .3, mixer=True, recognized=True, parameters=("dir",), assets=("adjacent_frames",)),
    "dip": Effect("dip", .2, mixer=True, recognized=True, aliases=("dip_to_black",)),
    "spin_blend": Effect("mix", .6, mixer=True, assets=("adjacent_frames",)),
    "punch_in": Effect("zoom", .17, "post", mixer=True, recognized=True),
    "portal": Effect("portal", .6, "post", mixer=True, parameters=("quad", "zoom"), assets=("previous_frame",)),
    "cutout_pop": Effect("cutout", .24, "post", mixer=True, assets=("matte", "previous_frame"),
                         fallback="flash", operations=("freeze", "matte", "stroke")),
    "streak": Effect("whip", .9, "post", mixer=True),
    "dark_wipe": Effect("mask", .75, "post", mixer=True),
    "light_sweep": Effect("mask", 1.2, "post", mixer=True),
    "nest": Effect("nest", .8, "post", mixer=True, parameters=("x", "y", "size"), assets=("previous_frame",)),
    "freeze_flash": Effect("freeze", .3, "post", mixer=True, operations=("freeze", "flash")),
}
ALIASES = {a: name for name, effect in REGISTRY.items() for a in effect.aliases}
FAMILIES = {name: effect.family for name, effect in REGISTRY.items()}
FAMILIES.update({a: FAMILIES[name] for a, name in ALIASES.items()})
MIX_DUR = {name: effect.duration for name, effect in REGISTRY.items() if effect.mixer}


def capabilities():
    return {name: dict(recognition=e.recognized, planning=e.planning, preview=e.preview,
                       export=e.export, verification=e.verification, timing=e.timing,
                       operations=e.operations or (name,), assets=e.assets, fallback=e.fallback,
                       parameters=("t", "dur") + e.parameters)
            for name, e in REGISTRY.items()}


def playbook():
    lines = ["Supported plan.transitions IDs (dur in seconds, legacy endpoints inclusive)."]
    for timing in ("symmetric", "post"):
        label = "Each side of the cut" if timing == "symmetric" else "After the cut only"
        lines.append(label + " — " + ", ".join(name for name, e in REGISTRY.items() if e.timing == timing))
    lines.append("Study aliases — " + ", ".join(f"{a} → {n}" for a, n in ALIASES.items()))
    lines.append("Recognition and automatic planning — " + ", ".join(
        name for name, flags in capabilities().items() if flags["recognition"] and flags["planning"]))
    lines.append("Preview and export — " + ", ".join(
        name for name, flags in capabilities().items() if flags["preview"] and flags["export"]))
    lines.append("Verification checks sampled visibility only. Set effect_version=1 for half-open frame windows.")
    lines.append("A planned match does not verify rendered appearance. Check the preview.")
    return "\n".join(lines)


@dataclass(frozen=True)
class Interval:
    cut: int
    pre: int
    post: int

    @property
    def start(self):
        return self.cut - self.pre

    @property
    def end(self):
        return self.cut + self.post

    def contains(self, frame):
        return self.start <= frame < self.end


def interval(event, fps=30, *, before=None, after=None):
    """Convert plan seconds to [start,end). Handles are available frames on each side."""
    spec = REGISTRY[event["type"]]
    t, d = event["t"], event.get("dur", spec.duration)
    if not isfinite(t) or t < 0 or not isfinite(d) or d <= 0 or fps <= 0:
        raise ValueError("Invalid effect time, duration or frame rate")
    span = max(1, round(Fraction(str(d)) * fps))
    if after is not None:
        span = min(span, max(0, after))
    if before is not None and spec.timing == "symmetric":
        span = min(span, max(0, before))
    return Interval(round(Fraction(str(t)) * fps), span if spec.timing == "symmetric" else 0, span)


def validate(plan):
    """Unversioned plans retain their original reader and rendering behavior."""
    if "effect_version" not in plan:
        return
    if plan["effect_version"] != 1:
        raise ValueError("Unsupported effect_version")
    if not isinstance(plan.get("transitions", []), list):
        raise ValueError("transitions must be a list")
    for tr in plan.get("transitions", []):
        if not isinstance(tr, dict) or not isinstance(tr.get("type"), str):
            raise ValueError("Expected a transition with a type")
        if tr["type"] not in REGISTRY:
            raise ValueError(f"Unknown transition ID {tr.get('type')!r}")
        if not isinstance(tr.get("t"), (int, float)) or not isinstance(tr.get("dur", 1), (int, float)):
            raise ValueError("Expected numeric transition time and duration")
        interval(tr)
        spec = REGISTRY[tr["type"]]
        allowed = {"type", "t", "dur", "animation_profile", "panel", "target", *spec.parameters}
        if set(tr) - allowed:
            raise ValueError(f"Unexpected parameters for {tr['type']}: {sorted(set(tr)-allowed)}")
        for key in ("strength", "x", "y", "size", "zoom"):
            if key in tr and (not isinstance(tr[key], (int, float)) or not isfinite(tr[key])):
                raise ValueError(f"Invalid {key}")
        if "size" in tr and not 0 < tr["size"] <= 1:
            raise ValueError("Expected size in (0,1]")
        if "quad" in tr:
            points = tr["quad"]
            if not isinstance(points, list) or len(points) != 4 or not all(
                isinstance(pt, (list, tuple)) and len(pt) == 2 and
                all(isinstance(v, (int, float)) and 0 <= v <= 1 for v in pt) for pt in points
            ):
                raise ValueError("Expected four normalized corners")


def study_record(events, fps):
    """Preserve all observations, even when the chat summary is truncated."""
    rate = Fraction(str(fps)).limit_denominator(100000)
    rows = []
    for i, event in enumerate(events):
        kind = event["type"]
        name = ALIASES.get(kind, kind)
        spec = REGISTRY.get(name)
        row = dict(id=f"e{i}", observed=event, frame=round(Fraction(str(event["t"])) * rate),
                   effect=name, status="cut" if kind == "cut" else "recognized" if spec else "unsupported")
        if spec:
            row.update(family=spec.family, timing=spec.timing, fallback=spec.fallback)
        rows.append(row)
    return dict(version=1, fps=[rate.numerator, rate.denominator], clock="estimated from study seconds", events=rows)


def schedule(plan, total, fps=30):
    """Resolve versioned windows once. Never move a legacy boundary."""
    validate(plan)
    events = plan.get("transitions", [])
    if "effect_version" not in plan:
        return [(i, event, None) for i, event in enumerate(events)]
    anchors = [interval(event, fps).cut for event in events]
    cuts = {round(t * fps) for t in plan.get("cut_times", [])}
    cuts.update(anchors)
    result = []
    for i, (event, cut) in enumerate(zip(events, anchors)):
        spec = REGISTRY[event["type"]]
        left = max((c for c in cuts if 0 < c < cut), default=0)
        right = min((c for c in cuts if cut < c < total), default=total)
        window = interval(event, fps, before=cut-left, after=right-cut)
        if window.post == 0 or (cut == 0 and "previous_frame" in spec.assets):
            continue
        result.append((i, {**event, "t": cut/fps, "dur": window.post/fps}, window))
    return result


class Visibility:
    """Evidence of a pixel change at the effect stage, never a reference fidelity score."""

    def __init__(self, plan):
        self.rows = {}
        for track in ("transitions", "fx"):
            for i, event in enumerate(plan.get(track, [])):
                kind = event.get("type", "flash" if track == "fx" else "whip_left")
                if track == "fx" and kind != "flash":
                    continue
                self.rows[track, i] = dict(id=f"{track}.{i}", type=kind, samples=0,
                                           status="unverified" if kind in REGISTRY else "unsupported")

    def observe(self, track, index, frame, before, after, adapted=False):
        import numpy as np
        row = self.rows[track, index]
        if row["status"] == "unsupported":
            return
        row["samples"] += 1
        if adapted:
            row.update(status="adapted", fallback="flash")
        elif row["status"] == "unverified":
            delta = np.abs(before[::8, ::8] - after[::8, ::8]).max(axis=2)
            if delta.mean() > .002 and (delta > .03).mean() > .01:
                row.update(status="verified", frame=frame)

    def report(self, complete=False):
        rows = list(self.rows.values())
        if complete:
            for row in rows:
                if not row["samples"] and row["status"] == "unverified":
                    row["status"] = "skipped"
        return dict(scope="Sampled pixel change at compositor stage only", events=rows,
                    counts={s: sum(r["status"] == s for r in rows)
                            for s in ("unsupported", "skipped", "verified", "unverified", "adapted")})
