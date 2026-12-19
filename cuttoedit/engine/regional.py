"""Native-frame observations. Keep the source clock and legacy shot map independent."""
from fractions import Fraction
from math import isfinite

import cv2
import numpy as np


# A common subdivision supports square and rectangular layouts without storing images.
GRIDS = ((2, 2), (2, 3), (3, 2), (3, 3), (4, 4))
BINS = 12


def _cells(values, rows, cols):
    return values.reshape(len(values), rows, BINS//rows, cols, BINS//cols).mean((2, 4)).reshape(len(values), -1)


def _direction(order, rows, cols):
    ring = (list(range(cols)) + list(range(2*cols-1, rows*cols, cols))
            + list(range(rows*cols-2, (rows-1)*cols-1, -1))
            + list(range((rows-2)*cols, 0, -cols)))
    if order[0] in ring:
        start = ring.index(order[0])
        for step, name in ((1, "clockwise"), (-1, "counterclockwise")):
            if all(order[i] == ring[(start+step*i) % len(ring)] for i in range(len(ring))):
                return name
    return "custom"


class RegionalAnalysis:
    """Consume each decoded frame once. Keep only small statistics and timestamps."""

    def __init__(self, fps):
        self.fps = fps if isfinite(fps) and fps > 0 else 30.
        self.times = []
        self.bins = []
        self.seams = []
        self.estimated = 0

    def add(self, frame, seconds):
        if not isfinite(seconds) or seconds < 0 or (self.times and seconds <= self.times[-1]):
            seconds = self.times[-1]+1/self.fps if self.times else 0.
            self.estimated += 1
        self.times.append(seconds)
        # Sample the decoded image before any legacy letterboxing or grading.
        thumb = cv2.resize(frame, (108, 192), interpolation=cv2.INTER_LINEAR)
        gray = cv2.cvtColor(thumb, cv2.COLOR_BGR2GRAY)
        self.bins.append(cv2.resize(gray, (BINS, BINS), interpolation=cv2.INTER_AREA))
        # Mean contrast across candidate internal boundaries, in display orientation.
        edges = {}
        for axis, size in enumerate(gray.shape):
            lines = gray if axis == 0 else gray.T
            for n in (2, 3, 4):
                at = np.arange(1, n) * (size//n)
                edges[axis, n] = cv2.absdiff(lines[at], lines[at-1]).mean()
        self.seams.append([(edges[0, r]+edges[1, c])/2 for r, c in GRIDS])

    def _event(self, kind, start, end, **kwargs):
        return dict(kind=kind, frame=int(start), end_frame=int(end),
                    t=round(self.times[start], 7), end_t=round(self.times[end], 7), **kwargs)

    def _flashes(self, bins):
        # Only bracketed peaks qualify. A bright scene or a sustained fade is not a flash.
        level = bins.mean((1, 2))
        bright = (level >= 170) & ((bins >= 165).mean((1, 2)) >= .6)
        boundaries = np.flatnonzero(np.diff(np.r_[False, bright, False]))
        for start, end in boundaries.reshape(-1, 2):
            if not start or end == len(bins) or self.times[end]-self.times[start] > max(.13, 1.1/self.fps):
                continue
            if min(level[start]-level[start-1], level[end-1]-level[end]) < 40:
                continue
            peak = bins[start:end].mean(0)
            spread = float(((peak - np.maximum(bins[start-1], bins[end])) > 25).mean())
            if spread < .5:
                continue
            change = float(np.abs(bins[start-1]-bins[end]).mean())
            yield self._event("full_flash", start, end, coverage=round(spread, 3),
                              scene_change=round(change, 2), cut_candidate=change >= 22)

    def _grid_sequences(self, bins, seams, rows, cols, blocked):
        # A flash rises and falls inside one tile. At frame zero only the fall is visible.
        cells = _cells(bins, rows, cols)
        if len(cells) < rows*cols+1:
            return
        gain = cells[:-1]-cells[1:]
        gain[1:] = np.minimum(gain[1:], cells[1:-1]-cells[:-2])
        largest = np.argmax(gain, axis=1)
        peak = gain.max(1)
        runner_up = np.partition(gain, -2, axis=1)[:, -2]
        hits = np.flatnonzero((peak >= 20) & (runner_up < peak*.55) & ~blocked[:-1])
        if len(hits) < rows*cols:
            return
        for offset in range(len(hits)-rows*cols+1):
            frames = hits[offset:offset+rows*cols]
            start, end = int(frames[0]), int(frames[-1])+1
            order = largest[frames].tolist()
            if len(set(order)) != rows*cols or blocked[start:end+1].any():
                continue
            gaps = np.diff(np.asarray([self.times[i] for i in frames]))
            if gaps.max() > .4 or gaps.max() > 2.5*np.median(gaps):
                continue
            # Require actual tile replacements, not just a light chasing over a stable grid.
            valid = frames[frames > 0]
            turnover = _cells(np.abs(bins[valid-1]-bins[valid+1]), rows, cols)
            replaced = turnover[np.arange(len(valid)), largest[valid]]
            if np.mean(replaced >= 15) < .7:
                continue
            prior = float(np.median(seams[frames]))
            settled = float(np.median(seams[end:end+3]))
            if prior < 12 or settled > .72*prior:
                continue
            yield dict(rows=rows, cols=cols, order=order, frames=frames.tolist(),
                       direction=_direction(order, rows, cols),
                       seam_before=round(prior, 2), seam_after=round(settled, 2),
                       change=round(float(np.median(replaced)), 2))

    def finish(self):
        rate = Fraction(str(self.fps)).limit_denominator(100000)
        clock = dict(frames=len(self.times), fps=[rate.numerator, rate.denominator],
                     estimated_timestamps=self.estimated, unit="seconds", ranges="half-open")
        if len(self.times) < 2:
            return dict(version=2, clock=clock, events=[], compounds=[])
        bins = np.asarray(self.bins, dtype=np.float32)
        seams = np.asarray(self.seams)
        events = list(self._flashes(bins))
        compounds = []
        blocked = np.zeros(len(bins), dtype=bool)
        for event in events:
            start, end = event["frame"], event["end_frame"]
            blocked[start:end] = True
            if event["cut_candidate"]:
                compounds.append(self._event("flash_cut_candidate", start, end,
                                             components=["full_flash", "scene_change"]))
        candidates = []
        for index, (rows, cols) in enumerate(GRIDS):
            candidates.extend(self._grid_sequences(bins, seams[:, index], rows, cols, blocked))
        # A finer grid can also trigger a coarser hypothesis. Keep the stronger seam loss.
        for grid in sorted(candidates, key=lambda x: x["seam_before"]-x["seam_after"], reverse=True):
            frames = grid["frames"]
            start, end = frames[0], frames[-1]+1
            if blocked[start:end].any():
                continue
            blocked[start:end] = True
            group = f"grid-{start}"
            compounds.append(self._event("grid_reveal", start, end, id=group,
                                         first_clear_frame=end, **grid))
            for i, tile in zip(frames, grid["order"]):
                r, c = divmod(tile, grid["cols"])
                rect = [c/grid["cols"], r/grid["rows"], 1/grid["cols"], 1/grid["rows"]]
                events.append(self._event("tile_flash", i, i+1, tile=tile, group=group,
                                          rect=rect, exit_frame=i+1))
        return dict(version=2, clock=clock, events=sorted(events, key=lambda e: e["frame"]),
                    compounds=sorted(compounds, key=lambda e: e["frame"]))


def attach(timeline, analysis):
    """Add evidence only. Leave shot IDs, durations and plan fingerprints alone."""
    timeline["events_v2"] = analysis["events"]
    timeline["compounds_v2"] = analysis["compounds"]
    timeline["regional_clock"] = analysis["clock"]


def summary(timeline):
    if "regional_clock" not in timeline:
        return None
    events = timeline["events_v2"]
    compounds = timeline["compounds_v2"]
    grids = [g for g in compounds if g["kind"] == "grid_reveal"]
    return dict(clock=timeline["regional_clock"],
                full_flashes=sum(e["kind"] == "full_flash" for e in events),
                tile_flashes=sum(e["kind"] == "tile_flash" for e in events),
                flash_cut_candidates=sum(g["kind"] == "flash_cut_candidate" for g in compounds),
                grid_count=len(grids), grid_examples=grids[:3],
                scope="Source observations only. Grid reveals are not compiled or scored by the legacy planner.")
