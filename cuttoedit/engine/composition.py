"""Geometry and motion evidence for reference-led compositions."""

import math

import cv2
import numpy as np

from cuttoedit import env
from . import panel_motion

ROLES = (
    "profile",
    "close",
    "portrait",
    "outfit",
    "detail",
    "action",
    "product",
    "wide",
)


def detector():
    if not env.FACE_MODEL.is_file():
        raise ValueError("Run setup_cuttoedit to install the face detector.")
    return cv2.FaceDetectorYN.create(str(env.FACE_MODEL), "", (320, 320), 0.54)


def face(model, im):
    h, w = im.shape[:2]
    scale = min(1.8, 640 / max(h, w))
    thumb = cv2.resize(im, None, fx=scale, fy=scale)
    model.setInputSize(thumb.shape[1::-1])
    found = model.detect(thumb)[1]
    if found is None:
        return None
    f = max(found, key=lambda f: f[2] * f[3] * f[-1])
    x, y, b, d, ex, ey, ex2, ey2, nx, ny = map(float, f[:10] / scale)
    return [
        round(z, 5)
        for z in (
            (x + b / 2) / w,
            (y + d / 2) / h,
            b / w,
            d / h,
            (nx - (ex + ex2) / 2) / max(1, b),
            (ey + ey2) / 2 / h,
            float(f[-1]),
        )
    ]


def appearance(im):
    small = cv2.resize(im, (48, 64), interpolation=cv2.INTER_AREA)
    lab = cv2.cvtColor(small, cv2.COLOR_BGR2LAB)
    return (
        np.concatenate(
            [np.mean(a, axis=(0, 1)) for a in (lab[:22], lab[38:, 12:36], lab[:, ::4])]
        )
        .round(2)
        .tolist()
    )


def scan(path, model, rate=7):
    cap = cv2.VideoCapture(str(path))
    fps = cap.get(5)
    if not cap.isOpened() or fps <= 0:
        cap.release()
        raise ValueError(f"Unreadable clip {path.name}")
    step = max(1, round(fps / rate))
    frames = []
    prev = None
    i = 0
    try:
        while cap.grab():
            if i % step == 0:
                ok, im = cap.retrieve()
                if not ok:
                    break
                h, w = im.shape[:2]
                g = cv2.resize(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), (144, 256))
                motion = 0.0 if prev is None else float(cv2.absdiff(g, prev).mean())
                prev = g
                f = face(model, im)
                patch = g
                if f:
                    x, y, b, d = f[:4]
                    region = g[
                        max(0, int(256 * (y - d / 2))) : int(256 * (y + d / 2)),
                        max(0, int(144 * (x - b / 2))) : int(144 * (x + b / 2)),
                    ]
                    if min(region.shape) >= 8:
                        patch = region
                sharp = float(cv2.Laplacian(patch, cv2.CV_32F).var())
                head = im
                if f:
                    center = int(f[1] * h)
                    radius = max(8, int(f[3] * h * 1.12))
                    head = im[max(0, center - radius) : center + radius]
                frames.append(
                    dict(
                        head=appearance(head),
                        i=i,
                        t=round(i / fps, 4),
                        face=f,
                        sharp=round(sharp, 2),
                        movement=round(motion, 2),
                        light=round(float(patch.mean()), 1),
                        colour=appearance(im),
                    )
                )
            i += 1
    finally:
        cap.release()
    if not frames:
        raise ValueError(f"No readable frames in {path.name}")
    return dict(
        name=path.name, fps=fps, width=w, height=h, duration=i / fps, frames=frames
    )


def rectangles(im):
    h, w = im.shape[:2]
    mono = (im.max(axis=2) > 15).astype("uint8")
    size = max(3, round(min(h, w) * 0.012)) | 1
    mask = cv2.morphologyEx(mono, cv2.MORPH_OPEN, np.ones((size, size), np.uint8))
    n, ids, stats, _ = cv2.connectedComponentsWithStats(mask)
    result = []
    for i in range(1, n):
        x, y, b, d, a = map(int, stats[i])
        if a < 0.022 * w * h or min(b, d) < min(h, w) * 0.1 or a < 0.44 * b * d:
            continue
        r = (ids[y : y + d, x : x + b] == i) & (
            im[y : y + d, x : x + b].max(axis=2) > 25
        )
        xx = np.where(r.mean(axis=0) > 0.24)[0]
        yy = np.where(r.mean(axis=1) > 0.24)[0]
        if len(xx) and len(yy):
            result.append(
                [
                    x + int(xx[0]),
                    y + int(yy[0]),
                    int(np.ptp(xx)) + 1,
                    int(np.ptp(yy)) + 1,
                ]
            )
    return sorted(result, key=lambda r: (round(r[1] / max(1, h * 0.03)), r[0]))


def stable_layout(frames):
    """Require recurring, separate panels. A single flash or dark costume can split a tile."""
    groups = []
    for _, im in frames:
        rects = rectangles(im)
        if (
            len(rects) < 2
            or sum(w * h for x, y, w, h in rects) < 0.30 * im.shape[0] * im.shape[1]
        ):
            continue
        if any(
            min(x + w, X + W) - max(x, X) > 2 and min(y + h, Y + H) - max(y, Y) > 2
            for i, (x, y, w, h) in enumerate(rects)
            for X, Y, W, H in rects[:i]
        ):
            continue
        for g in groups:
            if (
                len(rects) == len(g[0][0])
                and np.max(np.abs(np.array(rects) - g[0][0])) <= 10
            ):
                g.append((rects, im))
                break
        else:
            groups.append([(rects, im)])
    valid = [g for g in groups if len(g) >= max(2, math.ceil(len(frames) * 0.08))]
    if not valid:
        return [], frames[len(frames) // 2][1]
    group = max(valid, key=lambda g: (sum(w * h for x, y, w, h in g[0][0]), len(g)))
    return group[len(group) // 2]


def read_reference(layout, video, model, roles, duration, moving_panels=False):
    image = layout is not None
    frames = []
    fps = 0
    if video:
        cap = cv2.VideoCapture(str(video))
        try:
            fps = cap.get(5)
            total = int(cap.get(7))
            if not fps or not total:
                raise ValueError("Cannot decode the reference timeline")
            duration = duration or total / fps
            step = max(1, round(total / 90))
            for i in range(total):
                if not cap.grab():
                    break
                if i % step:
                    continue
                ok, im = cap.retrieve()
                if ok:
                    frames.append((float(i) / total, cv2.resize(im, (360, 640))))
        finally:
            cap.release()
    tracks = None
    if moving_panels:
        if image or not frames:
            raise ValueError("Moving panels require a video without a layout override")
        tracks = panel_motion.measure(frames, rectangles)
        rects = [[v//3 for v in track[0]["rect"]] for track in tracks]
        im = frames[0][1]
    elif image:
        im = cv2.imread(str(layout))
        if im is None:
            raise ValueError("Unreadable layout image")
        rects = rectangles(im)
    else:
        if not frames:
            raise ValueError("Provide a layout image or reference video")
        rects, im = stable_layout(frames)
    h, w = im.shape[:2]
    if len(rects) < 2:
        rects = [[0, 0, w, h]]
    if roles and len(roles) != len(rects):
        raise ValueError(f"Give one role per panel ({len(rects)} in reading order)")
    left = min(x for x, y, b, d in rects)
    top = min(y for x, y, b, d in rects)
    rw = max(x + b for x, y, b, d in rects) - left
    rh = max(y + d for x, y, b, d in rects) - top
    scale = min(936 / rw, 1640 / rh) if len(rects) > 1 else min(1080 / rw, 1920 / rh)
    result = []
    for k, (x, y, b, d) in enumerate(rects):
        crop = im[y : y + d, x : x + b]
        f = face(model, crop)
        inferred = (
            (
                "profile"
                if abs(f[4]) > 0.155 and f[3] > 0.25
                else "close"
                if f[3] > 0.46
                else "outfit"
                if f[3] < 0.2
                else "portrait"
            )
            if f
            else ("detail" if b / d > 1.65 else "wide")
        )
        role = roles[k] if roles else inferred
        if role not in ROLES:
            raise ValueError(f"Use one of {ROLES}")
        rect = [
            round((1080 - rw * scale) / 2 + (x - left) * scale),
            round((1920 - rh * scale) / 2 + (y - top) * scale),
            round(b * scale),
            round(d * scale),
        ]
        start = 0.0
        if len(rects) > 1:
            u, v = (x + b * 0.5 - left) / rw, (y + d * 0.5 - top) / rh
            for t, frame in frames:
                cx, cy = round(36 + 288 * u), round(60 + 520 * v)
                if frame[cy - 14 : cy + 14, cx - 14 : cx + 14].mean() > 14:
                    start = t
                    break
        result.append(
            dict(
                index=k,
                rect=rect,
                role=role,
                detected_role=inferred,
                reference_face=f,
                colour=appearance(crop),
                start=round(start, 5),
            )
        )
    if tracks:
        for p, track in zip(result, tracks):
            p.update(panel_id=f"panel-{p['index']}", rect_track=track, rect=track[0]["rect"], start=0.)
        panel_motion.validate(result)
    if not 0.5 <= float(duration or 8) <= 600:
        raise ValueError("Choose a duration between 0.5 and 600 seconds")
    return dict(
        panels=result,
        duration=round(float(duration or 8) * 30) / 30,
        layout_source="image" if image else "video",
    )


def view(role, rect, shape, f, ref, widen=1):
    w, h = shape
    aspect = rect[2] / rect[3]
    full = min(w, aspect * h)
    if role == "anchor" and f:
        cx, cy, b, d = f[:4]
        width = min(full, max(w * b, aspect * h * d) * 1.3 * widen)
    elif role in ("detail", "wide", "product") or not f:
        cx, cy = (0.5, 0.5)
        if role == "detail" and f:
            cx, cy = f[0], max(0.80, min(0.895, f[1] + 5.3 * f[3]))
        width = full * min(1, widen)
    else:
        cx, cy, b, d, yaw, eye = f[:6]
        target = {
            "close": 0.49,
            "portrait": 0.31,
            "profile": 0.36,
            "outfit": 0.135,
            "action": 0.18,
        }[role]
        if ref:
            target = max(target * 0.78, min(target * 1.22, ref[3]))
        width = min(full, max(w * b * 1.65, h * d * aspect / min(target, 0.49)) * widen)
        ygoal = {"outfit": 0.23, "action": 0.30}.get(role, 0.50)
        if ref and role != "outfit":
            ygoal = np.clip(ref[1], 0.465, 0.55)
        ygoal = max(ygoal, min(0.58, d * h * aspect / width * 0.99 + 0.04))
        xgoal = np.clip(0.50 - yaw * 0.42, 0.36, 0.64)
        cx += (0.5 - xgoal) * width / w
        cy += (0.5 - ygoal) * width / aspect / h
    return [
        float(np.clip(cx * w - width / 2, 0, w - width)),
        float(np.clip(cy * h - width / aspect / 2, 0, h - width / aspect)),
        width,
        width / aspect,
    ]


def candidates(scan, panel, span=3):
    items = scan["frames"]
    role = panel["role"]
    ref = panel.get("reference_face")
    portrait = role not in ("detail", "wide", "product")
    n = max(1, min(len(items), round(len(items) * span / scan["duration"])))
    choices = []
    for start in sorted(
        set([*range(0, len(items) - n + 1, max(1, n // 9)), len(items) - n])
    ):
        rows = items[start : start + n]
        faces = [r["face"] for r in rows if r["face"]]
        valid = len(faces) / n
        if portrait and not faces:
            continue
        motion = np.array([r["movement"] for r in rows])
        if n > 2 and max(motion[1:]) > 64:
            continue
        quality = np.mean(
            [
                min(1, math.log1p(r["sharp"]) / 6)
                * min(1, r["light"] / 50, (255 - r["light"]) / 32)
                for r in rows
            ]
        )
        typical = np.median(faces, axis=0).tolist() if faces else None
        box = view(role, panel["rect"], (scan["width"], scan["height"]), typical, ref)
        size = typical[3] * scan["height"] / box[3] if typical else 0.0
        match = 1.0
        if portrait:
            expected = (
                ref[3]
                if ref
                else {
                    "profile": 0.36,
                    "outfit": 0.14,
                    "action": 0.18,
                    "portrait": 0.3,
                    "close": 0.5,
                }[role]
            )
            match = math.exp(-4 * abs(expected - size))
            if role == "profile":
                orient = 1 if not ref or ref[4] > 0 else -1
                match *= min(1, 0.25 + sum(f[4] * orient > 0.16 for f in faces) / n)
        colour = np.median(
            [
                r.get("head", r["colour"]) if role == "close" else r["colour"]
                for r in rows
            ],
            axis=0,
        )
        delta = np.abs(colour - panel.get("colour", colour)).reshape(3, 3)
        look = math.exp(
            -float(np.mean(delta[:, 0] / 100 + delta[:, 1:].mean(axis=1) / 15))
        )
        score = (
            0.24 * quality
            + 0.25 * match
            + 0.25 * look
            + 0.26 * (valid if portrait else 1)
        )
        if role in ("action", "detail"):
            score += min(0.12, float(np.mean(motion)) * 0.007)
        if role == "detail" and typical:
            score -= min(0.3, typical[3] * 1.45)
        if role == "outfit" and typical:
            score -= max(0, typical[3] - 0.12)
        if role == "close" and typical:
            score -= abs(typical[3] - 0.28) * 0.65
        score -= max(0, 0.75 - scan["duration"] / span) * 0.19
        choices.append(
            dict(
                first=rows[0]["i"],
                last=rows[-1]["i"],
                match=round(float(score), 4),
                face_share=round(valid, 3),
                sharpness=round(float(quality), 3),
                movement=round(float(np.mean(motion)), 2),
                appearance=round(look, 3),
            )
        )
    return sorted(choices, key=lambda c: -c["match"])


def rank(scans, panels, duration, excluded=(), preferences=None):
    sets = []
    for p in panels:
        options = []
        for i, s in enumerate(scans):
            if (p["index"], i) in excluded:
                continue
            span = min(
                2.8 if p["role"] in ("profile", "close") else 4.2,
                duration * (1 - p["start"]) * 0.55,
            )
            scarce = len(scans) < len(panels)
            if scarce:
                # Leave enough source time for the other panels to use distinct moments.
                span = min(
                    span, max(0.65, 0.74 * s["duration"] * len(scans) / len(panels))
                )
            pool = candidates(s, p, span)
            if scarce and len(pool) > 4:
                # Keep a range of starting times, even if the best few overlap.
                bins = {}
                for option in pool:
                    bins.setdefault(
                        option["first"] // max(1, round(span * s["fps"] / 4)), option
                    )
                pool = list(
                    {
                        o["first"]: o
                        for o in [
                            *list(bins.values())[:22],
                            min(pool, key=lambda x: x["first"]),
                            max(pool, key=lambda x: x["first"]),
                        ]
                    }.values()
                )
            for m in pool[: 24 if scarce else 3]:
                m["clip"] = i
                history = (preferences or {}).get(p["role"], [])
                lean = sum(
                    (rating - 5.5)
                    * math.exp(
                        -abs(m["movement"] - move) / 6 - abs(m["sharpness"] - sharp) * 4
                    )
                    for move, sharp, rating in history
                ) / max(5, len(history))
                m["utility"] = m["match"] + 0.02 * lean
                options.append(m)
        if not options:
            raise ValueError(
                f"No usable footage for panel {p['index']}. Supply another clip or change the requested role."
            )
        sets.append(options)
    beam = [(0, [])]
    for options in sets:
        next_states = []
        for score, prev in beam:
            for m in options:
                penalty = 0
                for old in prev:
                    if old["clip"] == m["clip"]:
                        overlap = min(old["last"], m["last"]) - max(
                            old["first"], m["first"]
                        )
                        penalty += 0.38 if overlap >= 0 else 0.012
                next_states.append((score + m["utility"] - penalty, prev + [m]))
        beam = sorted(next_states, key=lambda x: -x[0])[:96]
    return beam[0][1], sets


def track(scan, panel, option, widen=1):
    width, height = scan["width"], scan["height"]
    rows = [r for r in scan["frames"] if option["first"] <= r["i"] <= option["last"]]
    if not rows:
        raise ValueError("Moment outside clip")
    good = [r for r in rows if r["face"]]
    keys = []
    for r in rows:
        nearest = [v for v in good if abs(v["t"] - r["t"]) <= 0.42]
        f = None
        if nearest:
            weights = [
                math.exp(-0.5 * ((v["t"] - r["t"]) / 0.17) ** 2) for v in nearest
            ]
            f = np.average(
                [v["face"] for v in nearest], axis=0, weights=weights
            ).tolist()
        if panel.get("anchor"):
            cx, cy, b, d = panel["anchor"]
            points = panel["anchor_track"]
            u = (r["i"] - option["first"]) / max(1, option["last"] - option["first"])
            dx, dy, scale = [
                float(np.interp(u, [q["u"] for q in points], [q[key] for q in points]))
                for key in ("x", "y", "scale")
            ]
            f = [cx + dx, cy + dy, b * scale, d * scale]
        box = view(
            "anchor" if panel.get("anchor") else panel["role"],
            panel["rect"],
            (width, height),
            f,
            panel.get("reference_face"),
            widen,
        )
        if "rect_track" in panel and panel["role"] == "product" and not panel.get("anchor"):
            box = [0, 0, width, height]
        keys.append([r["i"]] + [round(z, 2) for z in box])
    return keys


def mask(w, h):
    r = round(min(w, h) * 0.085)
    a = np.zeros((h, w), np.uint8)
    cv2.rectangle(a, (r, 0), (w - r - 1, h - 1), 255, -1)
    cv2.rectangle(a, (0, r), (w - 1, h - r - 1), 255, -1)
    for x in (r, w - r - 1):
        for y in (r, h - r - 1):
            cv2.circle(a, (x, y), r, 255, -1, cv2.LINE_AA)
    return a.astype("float32")[:, :, None] / 255


class Tile:
    def __init__(self, path, p):
        self.p = p
        self.cap = cv2.VideoCapture(str(path))
        self.i = -10
        self.keys = np.array(p["keys"])
        self.alpha = mask(*p["rect"][2:])

    def draw(self, canvas, n, total):
        p = self.p
        start = round(p["start"] * total)
        if n < start:
            return
        x, y, w, h = panel_motion.at(p, n, total)
        u = (n - start) / max(1, total - start - 1)
        f = self.keys[0, 0] * (1 - u) + self.keys[-1, 0] * u
        i = int(f)
        if i != self.i:
            if self.i + 1 == i:
                self.a = self.b
            else:
                self.cap.set(1, i)
                self.a = self.cap.read()[1]
            if self.a is None:
                raise ValueError("Source frame missing. Reanalyze footage.")
            self.b = self.cap.read()[1]
            if self.b is None:
                self.b = self.a
            self.i = i
        frame = cv2.addWeighted(self.a, 1 - f + i, self.b, f - i, 0)
        left, top, width, height = [
            np.interp(f, self.keys[:, 0], k) for k in self.keys.T[1:]
        ]
        scale = w / width
        if "rect_track" in p:
            # Fit the entire approved crop. Never stretch or trim a product on resize.
            scale = min(scale, h / height)
            left -= (w / scale - width) / 2
            top -= (h / scale - height) / 2
            if self.alpha.shape[:2] != (h, w):
                self.alpha = mask(w, h)
        tile = cv2.warpAffine(
            frame,
            np.float32([[scale, 0, -scale * left], [0, scale, -scale * top]]),
            (w, h),
            borderMode=cv2.BORDER_CONSTANT if "rect_track" in p else cv2.BORDER_REPLICATE,
        )
        canvas[y : y + h, x : x + w] = tile * self.alpha * min(1, (n - start + 1) / 4)


def compose(paths, panels, total, indices):
    panel_motion.validate(panels)
    tiles = []
    try:
        for p in panels:
            tiles.append(Tile(paths[p["pick"]["clip"]], p))
        for n in indices:
            im = np.zeros((1920, 1080, 3), np.uint8)
            for tile in tiles:
                tile.draw(im, n, total)
            yield im
    finally:
        for tile in tiles:
            tile.cap.release()


def check(model, p, im):
    x, y, w, h = p["rect"]
    tile = im[y : y + h, x : x + w]
    issues = []
    if tile.std() < 5:
        issues.append("blank")
    if p["role"] in ("detail", "wide", "product"):
        return dict(issues=issues, manual=True)
    f = face(model, tile)
    if not f:
        return dict(issues=issues + ["missing face"])
    cx, cy, b, d, yaw, eye, _ = f
    clearance = min(cx - b * 0.5, 1 - cx - b * 0.5, cy - d * 0.5, 1 - cy - d * 0.5)
    if clearance < 0.02:
        issues.append("face at edge")
    if cy - d * 0.80 < 0.01:
        issues.append("headroom")
    if cy > 0.74 or eye < 0.06:
        issues.append("eye line")
    return dict(issues=issues, face=f[:6], clearance=round(clearance, 4))


def audit(model, panels, total, frames):
    results = [[] for p in panels]
    for n, im in frames:
        for k, p in enumerate(panels):
            if n >= round(p["start"] * total) + min(
                3, max(0, total - round(p["start"] * total) - 1)
            ):
                rect = panel_motion.at(p, n, total)
                row = dict(frame=int(n), **check(model, dict(p, rect=rect), im))
                if "rect_track" in p:
                    row.update(panel_id=p["panel_id"], rect=rect)
                results[k].append(row)
    return summarize(panels, results, total)


def summarize(panels, results, total):
    report = []
    evaluated = inside = attempted = bad = 0
    for p, rows in zip(panels, results):
        failures = [r for r in rows if r["issues"]]
        manual = p["role"] in ("wide", "product", "detail")
        measured = [r for r in rows if r.get("face")]
        safe = sum(r["clearance"] >= 0.02 for r in measured)
        if not manual:
            evaluated += len(measured)
            inside += safe
            attempted += len(rows)
            bad += len(failures)
        ref = p.get("reference_face")
        geometry = None
        warnings = []
        if measured and ref:
            errors = [
                sum(abs(r["face"][j] - ref[j]) for j in (0, 1, 3)) / 3 for r in measured
            ]
            geometry = round(float(np.mean(errors)) * 100, 1)
            if geometry > 14:
                warnings.append("Check face size and position")
            if p["role"] == "profile" and not any(
                r["face"][4] * np.sign(ref[4]) > 0.10 for r in measured
            ):
                warnings.append("Check profile direction")
        report.append(
            dict(
                geometry_error_pct=geometry,
                warnings=warnings,
                index=p["index"],
                role=p["role"],
                samples=len(rows),
                detected=len(measured),
                inside=safe,
                failed=len(failures),
                manual=manual,
                examples=failures[:4],
                status="review"
                if failures or warnings or not rows or manual
                else "pass",
            )
        )
        if "rect_track" in p:
            report[-1].update(panel_id=p["panel_id"], clip=p["pick"]["clip"],
                              placements=[[r["frame"], r["rect"]] for r in rows])
    coverage = sum(len(z) for z in results)
    possible = sum(total - round(p["start"] * total) for p in panels)
    return dict(
        panels=report,
        checked=coverage,
        possible=possible,
        verification_coverage=round(100 * coverage / max(1, possible), 1),
        portraits=dict(
            sampled=attempted, detected=evaluated, inside=inside, failed=bad
        ),
        framing=round(100 * (attempted - bad) / attempted, 1) if attempted else None,
        status="review" if any(r["status"] == "review" for r in report) else "pass",
    )
