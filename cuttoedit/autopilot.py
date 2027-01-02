# Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
# Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
# copy, redistribute, sell or publish modified versions of this code without written permission.
"""Editing decisions without an AI, for the prompt box. Free, private and works offline.

It reads a short sentence for the kind of video and a title, measures the clips, and chooses with rules what an AI would choose by looking.
It cannot know that a laugh is funny or a place matters, so it only claims what it measured and the user approves the storyboard."""
import json
import random
import re
import time

import cv2
import numpy as np

from cuttoedit import diagnostics, env, journey_edit, planstore
from cuttoedit.engine import journey as jy

KINDS = {  # first match wins
    "gaming": r"gam(e|es|ing|eplay)|reaction|bgmi|valorant|fifa|\bfc ?2\d",
    "youtube": r"youtube|horizontal|16:9|long video",
    "explainer": r"explain|talk|podcast|interview|tutorial|teach|lesson|educat|speech|tips|समझा",
    "travel": r"travel|trip|vacation|holiday|tour|journey|vlog|recap|montage|memor|wedding|birthday|day out|roadtrip|यात्रा|ट्रिप|सफर|प्रवास",
}
LABEL = {"travel": "Travel video", "explainer": "Explainer", "gaming": "Gaming video", "youtube": "YouTube video"}
READY = ("travel", "explainer")
STYLES = ("infotainment", "premium-launch", "split-screen", "notebook-explainer", "lime-spotlight", "paper-gold", "reaction")
NOT_TITLE = {"I", "Make", "Create", "Edit", "Please", "Reel", "Reels", "Instagram", "Youtube", "YouTube", "Shorts", "My", "Our", "The", "A", "An", "Video", "Travel", "Explainer", "Trip", "Cut", "AI", "HD"}
SMALL = set("a an the and or but so to of in on at for with from by is are was were be been it its this that these those i you he she we they my your our their me us him her them as if then than just very really "
            "do does did have has had will would can could should not no yes um uh like what when how why who which there here about into out up down all some more most also because".split())


def understand(sentence):
    """-> {kind, title}. The title is only ever words the user wrote: in quotes, or the names in the sentence."""
    text = re.sub(r"\s+", " ", str(sentence or "")).strip()[:300]
    kind = next((k for k, p in KINDS.items() if re.search(p, text, re.I)), None)
    quoted = re.search(r"[\"“']([^\"”']{2,40})[\"”'](?!\w)", text)
    if quoted: return dict(kind=kind, title=quoted[1].strip())
    words, best, run = re.findall(r"[^\W_][\w'’-]*", text), [], []
    for n, w in enumerate(words + [""]):
        name = bool(w) and n > 0 and (w[0].isupper() and w not in NOT_TITLE or (run and re.fullmatch(r"(19|20)\d\d", w)))
        if name: run.append(w)
        else: best, run = (run if len(run) > len(best) else best), []
    return dict(kind=kind, title=" ".join(best[:4]))


# ------------------------------------------------------------------ travel
# What each place in the video needs: pace, and the kinds of picture it prefers. M = the one moment the song waits for.
CALM, BURST, PEAK = "view people city", ["action detail city", "view road city", "people", "action view"], "people action view"
OPENING = {"view": [("hold", "view city"), ("normal", "people")], "hello": [("normal", "people"), ("hold", "view city")],
           "rush": [("flash", "people action"), ("flash", "view city"), ("flash", "action people"), ("flash", "view detail"), ("hold", "view city")]}
REST = [("normal", "people view"), ("short", "action road"), ("normal", "view city"), ("short", "people detail")]
END = [("normal", "view city"), ("short", "people"), ("hold", "people view")]
WHY = dict(place="shows where we are", person="a face in the picture", movement="keeps the energy up", breath="a quiet picture to rest on", detail="a closer look")
JOBS = dict(people="person", view="place", city="place", road="place", action="movement", detail="detail", dull="breath")


def story(opening="view", early=False, pictures=99):
    """The places of one video. early: the song peaks soon, so the moment comes after the first burst and the second burst follows it."""
    first, second = [("flash", k) for k in BURST], [("flash", k) for k in BURST[:3]]
    if opening == "rush": first = []
    body = first + ([REST[0]] if not early else []) + ([("M", PEAK)] + REST[1:] + second + [REST[0]] if early else REST[1:] + second + [("normal", "people view"), ("M", PEAK)])
    rows = OPENING[opening] + body + END
    while len(rows) > max(5, pictures):                                   # fewer pictures: whole bursts go first, then the loose shots; never the opening, the moment or the end
        fast = [i for i, r in enumerate(rows) if r[0] == "flash" and i >= len(OPENING[opening])]
        loose = [i for i, r in enumerate(rows) if r[0] in ("short", "normal") and i >= 1 and i < len(rows) - 1]
        gone = set(fast[-3:] if len(fast) >= 3 else fast or loose[-1:] or [1]); rows = [r for i, r in enumerate(rows) if i not in gone]
    return rows


def look(paths, say=lambda s: None):
    """Measure every clip, and when the picture model is here also see what is in it."""
    from cuttoedit.engine import composition, sight
    try: sight.fetch(say)
    except Exception as e: diagnostics.note("picture model", e)
    say(f"Looking at {len(paths)} clips"); seen = journey_edit.watch(paths, max(4, min(8, 64 // len(paths)))); eyes = sight.ready(); detector = composition.detector() if env.FACE_MODEL.is_file() else None
    for c, p in zip(seen, paths):
        cap = cv2.VideoCapture(str(p))
        def at(t):
            cap.set(cv2.CAP_PROP_POS_MSEC, 1000 * max(0, min(t, c["seconds"] - .1))); ok, im = cap.read()
            if not ok: return None
            k = min(1, 720 / min(im.shape[:2])); return cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) if k < 1 else im
        tiny = lambda im: cv2.cvtColor(cv2.resize(sight.upright(im), (6, 10), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2LAB).astype(np.float32)
        for r in c["stretches"]:
            a, b = r["start"], r["end"]; mid = at((a + b) / 2)
            if mid is None: continue
            r["look"] = tiny(mid); later = at(a + 2.2); r["stays"] = alike(r, dict(look=tiny(later))) if later is not None and a + 2.2 < c["seconds"] else 0.0
            if eyes:
                r["sees"] = sight.describe([sight.upright(mid)])[0]; found = []
                if detector is not None:
                    for im in (mid, at(a + .2), at(b - .1)):
                        if im is not None: found.append([e for f in sight.faces(im, detector)[:4] if (e := sight.expression(im, f))])
                r["people"] = max((len(f) for f in found), default=0); r["smile"] = max((e["smile"] * (e["eyes"] > .15) for f in found for e in f), default=0.0); r["face"] = max((e["size"] for f in found for e in f), default=0.0)
        cap.release()
    return seen


def alike(a, b):
    """0 = different pictures, 1 = the same one."""
    if a.get("look") is None or b.get("look") is None: return 0.0
    return float(np.clip(1.5 - np.abs(a["look"] - b["look"]).mean() / 12, 0, 1))


def kind(r):
    """people, view, city, road, action, detail or dull. Somebody in the picture always counts as people."""
    sees = r.get("sees")
    if not sees: return "people" if r["faces"] and r["face_size"] >= .05 else "action" if r["moving"] == "a lot" else "dull" if r["moving"] == "still" and not r["colour"] and r["light"] == "dark" else "view"
    if r.get("people") or sees["person"] + sees["joy"] >= .17: return "people"
    return max((k for k in sees if k not in ("person", "joy")), key=sees.get)


def hook(r):
    """How much somebody who doesn't know you wants to keep watching after this picture, 0 to about 1."""
    k, sees = r["kind"], r.get("sees") or {}; clear = .25 * min(1, r["score"] / 1.2) - (.2 if r["light"] == "dark" else 0)
    if k == "people": return clear + .2 + .55 * r.get("smile", 0) + .08 * min(3, r.get("people", r["faces"])) + min(.2, r.get("face", r["face_size"])) + .4 * sees.get("joy", 0)
    return clear + dict(view=.5, action=.55, city=.35, detail=.2, road=.1, dull=-.3)[k] * (.5 + .5 * sees.get(k, 1))


def pick(seen, rows, take=0):
    """Fill the places with pictures. The ones that matter choose first."""
    pool = [dict(r, clip=i) for i, c in enumerate(seen, 1) for r in c["stretches"]]
    for r in pool: r["kind"] = kind(r); r["hook"] = hook(r)
    if len(pool) < 5: raise ValueError("There is too little to cut. Add a few more clips, at least 5 different moments.")
    rows = rows[:len(pool)] if len(rows) > len(pool) else rows; luck = random.Random(take); chance = [luck.random() * .35 if take else 0 for _ in pool]
    for r, x in zip(pool, chance): r["luck"] = x
    n, last = len(rows), len(seen); got = [None] * n

    m = next(i for i, r in enumerate(rows) if r[0] == "M")

    def fill(i):
        pace, want = rows[i]; want = want.split(); long = pace in ("hold", "M"); near = [got[j] for j in (i - 1, i + 1) if 0 <= j < n and got[j]]; taken = [g for g in got if g]
        def fit(r):
            x = r["hook"] * (.3 if pace == "flash" else 1.6 if pace == "M" or i == 0 or i == n - 1 else .8) + r["luck"] + (.55 if r["kind"] in want else 0) + .2 * (r["kind"] == want[0])
            x -= dict(dull=.25 if pace == "flash" else .9, road=.1 if pace == "flash" else .3).get(r["kind"], 0)
            x -= .9 * max((alike(r, g) for g in taken), default=0) + .3 * sum(g["clip"] == r["clip"] for g in taken) + .35 * sum(g["kind"] == r["kind"] for g in taken if r["kind"] in ("dull", "road"))
            if i == n - 1 and m is not None and got[m]: x -= 1.0 * (got[m]["clip"] == r["clip"])      # the end must not repeat the peak
            x -= sum(.9 * (g["clip"] == r["clip"]) + .25 * (g["kind"] == r["kind"]) for g in near) + (.7 * (1 - r.get("stays", 1)) if long else 0)
            x -= .35 * abs(r["clip"] / last - i / n) if pace != "M" and i else 0                 # roughly the order of the day, never strictly
            return x - (1.5 if seen[r["clip"] - 1]["seconds"] - r["start"] < (2.3 if long else 1.3 if pace == "normal" else .5) else 0)
        got[i] = max((r for r in pool if not any(r is g for g in got)), key=fit)
    for i in [m, 0, n - 1] + [i for i in range(1, n - 1) if i != m]: fill(i)
    shots = [dict(clip=r["clip"], start=r["start"], job=JOBS[r["kind"]], pace="hold" if p == "M" else p, moment=p == "M", why="the strongest picture, where the song peaks" if p == "M" else WHY[JOBS[r["kind"]]])
             for (p, _), r in zip(rows, got)]
    fast = [i for i, s in enumerate(shots) if s["pace"] == "flash"]
    for i in fast:                                                        # one or two fast shots on their own look like a mistake
        if sum(abs(i - j) <= 3 and all(shots[k]["pace"] == "flash" for k in range(min(i, j), max(i, j))) for j in fast) < 3: shots[i]["pace"] = "short"
    return shots, got


def judge(shots, got):
    """Look at the cut as a stranger would. -> (score, what is wrong in plain words). Used to choose between many cuts before anything is shown."""
    bad, n = [], len(shots); moment = next(i for i, s in enumerate(shots) if s["moment"]); calm = [g for s, g in zip(shots, got) if s["pace"] != "flash"]
    first = float(np.mean([g["hook"] for g in got[:4]])) if shots[0]["pace"] == "flash" else got[0]["hook"]; score = 1.5 * first + 1.7 * got[moment]["hook"] + .8 * got[-1]["hook"] + .5 * float(np.mean([g["hook"] for g in got]))
    if first < .45: bad.append("The opening is weak.")
    if got[moment]["hook"] < .5: bad.append("The song peaks on an ordinary picture.")
    dull = sum(g["kind"] == "dull" for g in calm); score -= .3 * dull + .06 * max(0, sum(g["kind"] == "road" for g in calm) - 2)
    if dull > 1: bad.append(f"{dull} dull pictures stay on screen for long.")
    same = sum(alike(got[i], got[j]) > .75 for i in range(n) for j in range(i)); score -= .12 * same
    if same > 2: bad.append(f"{same} pictures look nearly the same.")
    touching = sum(a["clip"] == b["clip"] for a, b in zip(got, got[1:])); score -= .3 * touching
    if touching: bad.append("The same clip is used twice in a row.")
    if got[moment]["clip"] == got[-1]["clip"]: score -= .6; bad.append("It ends on the same scene as the peak.")
    score -= .08 * sum(a["kind"] == b["kind"] == c["kind"] for a, b, c in zip(got, got[1:], got[2:]))
    if any("people" == g["kind"] for g in calm): score += .3
    drift = sum(1 - g.get("stays", 1) for s, g in zip(shots, got) if s["pace"] == "hold"); score -= .35 * drift
    return round(score, 3), bad


def cuts(seen, music=None, tries=8):
    """Make many cuts, judge them all. -> the good ones, best first, each with a different opening picture. music = what beatmap heard, or None."""
    if sum(len(c["stretches"]) for c in seen) < 5: raise ValueError("There is too little to cut. Add a few more clips, at least 5 different moments.")
    size = sum(len(c["stretches"]) for c in seen); peak = music and music.get("drop"); made = []
    for opening in OPENING:
        for early in (False, True):
            if early and not (peak and peak < 8): continue                 # only when the song really peaks that soon
            for take in range(tries):
                shots, got = pick(seen, story(opening, early, size), take); score, bad = judge(shots, got); made.append(dict(shots=shots, score=score + (.35 if early else 0), bad=bad, opening=opening, first=got[0]))
    made.sort(key=lambda m: -m["score"]); out = []
    for m in made:
        if all(m["first"] is not o["first"] and alike(m["first"], o["first"]) < .8 or m["opening"] != o["opening"] for o in out): out.append(m)
        if len(out) == 6: break
    kinds = {m["opening"]: m for m in reversed(out)}; lead = sorted(kinds.values(), key=lambda m: -m["score"])      # the three ways to open come first
    return lead + [m for m in out if m not in lead]


def mood(shots, seen):
    """-> the design that suits the footage: what fills the chosen pictures decides."""
    where = {(i, r["start"]): r for i, c in enumerate(seen, 1) for r in c["stretches"]}; got = [where.get((s["clip"], s["start"])) for s in shots]; got = [g for g in got if g]; n = max(1, len(got)); share = lambda *k: sum(kind(g) in k for g in got) / n
    smiles = sum(g.get("smile", 0) > .5 for g in got)
    if share("city", "action", "detail") > .4: return "city"
    if smiles >= 4 and share("people") > .5: return "scrapbook"
    if share("view") > .5 and share("people") < .25: return "clean"
    return "diary"


def accent(seen, paths, shots):
    """A strong colour that is really in the footage, made bright enough to read on top of it."""
    votes = np.zeros(18)
    for s in shots[:10]:
        im = _frame(paths[s["clip"] - 1], s["start"] + .5)
        if im is None: continue
        h = cv2.cvtColor(cv2.resize(im, (96, 96), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2HSV).reshape(-1, 3); ok = (h[:, 1] > 110) & (h[:, 2] > 90); votes += np.bincount(h[ok, 0] // 10, minlength=18)[:18]
    warm = np.array([1.6, 1.8, 1.6, 1.0, 0, 0, 0, 0, 0, 0, 0, 0, 0, .8, 1.0, 1.1, 1.2, 1.5]); votes = votes * warm             # never sky blue or grass green: the colour has to stand out on them
    hue = int(votes.argmax()) * 10 + 5 if votes.sum() > 200 else 4; b, g, r = cv2.cvtColor(np.uint8([[[hue, 205, 250]]]), cv2.COLOR_HSV2BGR)[0, 0]; return f"#{r:02x}{g:02x}{b:02x}"


def _frame(path, t):
    from cuttoedit.engine import sight
    cap = cv2.VideoCapture(str(path)); cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000); ok, im = cap.read(); cap.release(); return cv2.resize(sight.upright(im), (360, 640), interpolation=cv2.INTER_AREA) if ok else None


def title_place(path, t):
    """The height (0 to 1920) where a title covers no face and as little detail as possible."""
    from cuttoedit.engine import composition, sight
    ims = [im for d in (.3, 1.0, 1.7) if (im := _frame(path, t + d)) is not None]
    if not ims: return 960
    edge = np.mean([cv2.blur(np.abs(cv2.Laplacian(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), cv2.CV_32F)), (9, 9)) for im in ims], 0); boxes = []
    if env.FACE_MODEL.is_file(): d = composition.detector(); boxes = [f[:4] for im in ims for f in sight.faces(im, d)]
    def cost(y): a, b = y - 55, y + 55; return float(edge[a:b].mean()) + 60 * sum(min(b, f[1] + f[3] * 1.1) > max(a, f[1]) for f in boxes) + abs(y - 290) * .012       # a little above the middle feels right
    return int(min(range(130, 450, 20), key=cost) * 3)


def landing(music, shots, lengths):
    """The second of the song that should fall on the moment: a strong first beat of a bar that lets the cuts fall on the music and leaves little of
    the video without the song."""
    bars, power = np.array(music["downbeats"]), np.array(music["bar_energy"]); jump = np.r_[0, np.diff(power)]; best, top = None, -1e9
    for t, e, j in zip(bars, power, jump):
        length, begin, cost = jy.lay_on([dict(s) for s in shots], lengths, music, float(t)); silent = max(0, -begin - .25) + max(0, begin + length - music["duration"])
        x = e + .5 * max(0, j) + (.45 if music.get("drop") is not None and abs(t - music["drop"]) < .05 else 0) - .45 * silent - .25 * cost
        if x > top: best, top = float(t), x
    return best


def hear(song):
    from cuttoedit.engine import beatmap
    return beatmap.analyse(song, fine=True)


def own_song(server, folder, seconds=30, mood="uplifting", bpm=104):
    """An original track from the built-in composer, made first so the video can be cut to it."""
    plan = folder / "song_plan.json"; out = folder / "original.wav"
    plan.write_text(json.dumps(dict(music_mood=mood, music_bpm=bpm, music_relief_at=seconds * .55))); server._run("music", plan, seconds, out)
    return out


def travel(server, paths, song=None, title="", take=0, graphics=None, seen=None, music=None, design=None):
    """-> (project id, notes, what was decided). song = a file or None. take = which of the judged cuts, 0 = the best.
    design = one of motiongfx.DESIGNS, or None to let the footage decide.
    graphics(shots, title, seconds, folder, design, accent) -> a see-through clip as long as the video, or None."""
    lengths = {i: env.duration(p) for i, p in enumerate(paths, 1)}; seen = seen or look(paths); music = music or (hear(song) if song else None); options = cuts(seen, music); chosen = options[take % len(options)]
    shots = [dict(s) for s in chosen["shots"]]; story_ = dict(feeling="chosen by measuring the clips, not by an AI", opening="hello" if chosen["opening"] == "hello" else "quiet", ending="look" if shots[-1]["job"] == "person" else "object")
    name_on = next((i for i, s in enumerate(shots[:6]) if s["pace"] == "hold" and s["job"] != "person"), next((i for i, s in enumerate(shots) if s["pace"] == "hold"), 0))
    if title: shots[name_on]["text"] = title
    clean, bad, _ = jy.check(shots, lengths, story_["feeling"], story_["opening"], story_["ending"]); notes = []
    if title: clean[name_on].update(least=2.1, title_y=title_place(paths[clean[name_on]["clip"] - 1], clean[name_on]["start"]))          # long enough to read, away from faces
    look_ = dict(design=design or mood(shots, seen), accent=accent(seen, paths, shots))
    for b in bad:
        if b.startswith("There is nobody in it"): notes.append("I couldn't find a clear face in these clips. A clip with people in it usually makes the video warmer.")
        elif b.startswith("Every shot has a similar length"): notes.append("There are few clips, so the pace is calm. More clips give a livelier video.")
        else: raise ValueError(b)
    hit = None
    if music: hit = landing(music, clean, lengths)
    made = journey_edit.make(server, dict(enumerate(paths, 1)), lengths, clean, story_, dict(truth="measured"), str(song) if song else None, hit, [], decided_by="rules",
                             beside=(lambda cut, seconds, d: graphics(cut, title, seconds, d / "media", **look_)) if graphics else None)
    pid = made["project_id"]; d = env.PROJECTS / pid; plan = planstore.load(d)
    plan["only_overlays"] = True; plan["look"] = "trip"; planstore.save(d, plan, "only a title is drawn")
    frames = round(json.loads((d / "meta.json").read_text())["duration"] * 30)
    if name := made.get("beside"):
        plan["overlays"] = []                                                                     # the graphics bring the title, so the simple one goes
        plan["layer_stack"] = dict(version=1, layers=[dict(id="graphics", asset=name, start=0, end=frames, z=10)]); planstore.save(d, plan, "travel graphics")
    _choices(d, music="own song" if song else "none", design=look_["design"]); return pid, notes, dict(design=look_["design"], opening=chosen["opening"], doubts=chosen["bad"], options=len(options))


# ------------------------------------------------------------------ somebody talking
def lines(words, most=5, pause=.45):
    """Words into short caption lines: a new one at a pause, the end of a sentence, or when it is full."""
    out, row = [], []
    for i, w in enumerate(words):
        row.append(w); text = str(w["w"]).strip(); gap = words[i + 1]["t0"] - w["t1"] if i + 1 < len(words) else 9
        alone = i + 1 < len(words) and str(words[i + 1]["w"]).strip().endswith((".", "?", "!", "।")) and len(row) == most        # the last word joins, never a line of its own
        if len(row) >= most and not alone or gap > pause or text.endswith((".", "?", "!", "।")) or (text.endswith(",") and len(row) > 2) or sum(len(str(x["w"])) for x in row) > 24: out.append(row); row = []
    return out


def explainer(server, paths, song=None, music="ours", style="infotainment"):
    """Cut the pauses, put every word on screen in the chosen style, and change the framing with the sentences."""
    pid, meta, words = server._prepare_footage([str(p) for p in paths]); d = env.PROJECTS / pid
    if len(words) < 4: raise ValueError("I couldn't hear anybody talking in this clip. An explainer needs a clip where somebody explains something.")
    rows = lines(words); caps, punch = [], []
    for i, row in enumerate(rows):
        t1 = min(rows[i + 1][0]["t0"] if i + 1 < len(rows) else 1e9, row[-1]["t1"] + .5, meta["duration"])
        key = max(row, key=lambda w: (re.sub(r"\W", "", str(w["w"])).lower() not in SMALL) * (len(str(w["w"])) + (3 if re.search(r"\d", str(w["w"])) else 0)))
        strong = len(re.sub(r"\W", "", str(key["w"]))) > 3 or re.search(r"\d", str(key["w"]))
        cap = dict(t0=round(row[0]["t0"], 3), t1=round(t1, 3), words=[dict(w=str(w["w"]), t=round(w["t0"], 3), **(dict(k="b", hl=True) if w is key and strong else {})) for w in row])
        if strong: cap["hero"] = re.sub(r"[^\w'%-]", "", str(key["w"]))
        caps.append(cap)
        if i and str(rows[i - 1][-1]["w"]).strip().endswith((".", "?", "!", "।")) and (not punch or row[0]["t0"] - punch[-1]["t0"] > 4): punch.append(dict(t0=round(row[0]["t0"], 3), t1=round(min(meta["duration"], row[0]["t0"] + 2.4), 3), scale=1.08, ease=0, drift=.1))
    plan = dict(template=style, captions=caps, punch=punch, cards=[], overlays=[], sfx=[], fx=[])
    _choices(d, style=style, music="none" if music == "none" and not song else "own song" if song else "ours"); server._plan_arg(d, plan, "prompt box")
    if song: server._fit_music_impl(pid, str(song)); _choices(d, style=style, music="own song")
    elif music == "none": plan["music_choice"] = "none"; planstore.save(d, plan, "no music")
    return pid, [f"Cut {meta['removed_pause_s']:.0f} seconds of pauses."] if meta["removed_pause_s"] >= 1 else []


def _choices(d, **more):
    f = d / "choices.json"; c = json.loads(f.read_text()) if f.exists() else {}
    c = {**dict(font="template", colors=[], media="none", extras="none"), **c, **more, "plan_at": time.time()}; f.write_text(json.dumps(c))
