"""MCP tools for trips, days out and recaps: look at the clips, decide the feeling, cut, then review with the same review as every edit."""
import json
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

from cuttoedit import env
from cuttoedit import reaction_edit as re_
from cuttoedit.engine import comedy
from cuttoedit.engine import direct as dr
from cuttoedit.engine import journey as jy
from cuttoedit.engine import reactions as rx

SONGS = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg"}


def rules():
    return json.loads((env.PKG / "journey.json").read_text(encoding="utf-8"))


def hear_song(server, song, fine=False):
    from cuttoedit.engine import beatmap
    p = server._resolve_file(song, SONGS, "song"); m = beatmap.analyse(p, fine); loud = m.get("drop")
    if loud is None: loud = m["downbeats"][max(range(len(m["downbeats"])), key=lambda i: m["bar_energy"][min(i, len(m["bar_energy"]) - 1)])]
    return p, m, float(loud)


def watch(paths, most=5):
    """Look at every clip: its usable stretches, measured."""
    model = env.FACE_MODEL.is_file()
    def one(p):
        if model:
            from cuttoedit.engine import composition
            return jy.look(p, composition.detector(), most)
        return jy.look(p, None, most)
    with ThreadPoolExecutor(3) as ex: return list(ex.map(one, paths))


def find(server, clips, song):
    paths = [server._resolve_file(c, server.VIDEO_EXT, "clip") for c in clips]
    if not 2 <= len(paths) <= 60: raise ValueError("Give 2 to 60 clips")
    seen = watch(paths)
    frames = []
    for i, c in enumerate(seen, 1):
        for r in c["stretches"]:
            im = re_.frame(c["clip"], (r["start"] + r["end"]) / 2)
            if im is None: continue
            h, w = im.shape[:2]; k = min(150 / w, 200 / h); import cv2; import numpy as np
            b = np.zeros((200, 150, 3), np.uint8); s = cv2.resize(im, (max(1, int(w * k)), max(1, int(h * k)))); b[(200 - s.shape[0]) // 2:][:s.shape[0], (150 - s.shape[1]) // 2:][:, :s.shape[1]] = s
            frames.append((b, f"{i}: {r['start']:.1f}s"))
    info = dict(clips=[dict(c, number=i, clip=str(p.name)) for i, (c, p) in enumerate(zip(seen, paths), 1)], jobs=jy.JOBS, pace=jy.PACE, openings=jy.OPENINGS, endings=jy.ENDINGS,
                learned=rules(), score_each_angle=jy.SCORES)
    if song:
        _, m, loud = hear_song(server, song); info["song"] = dict(seconds=m["duration"], bpm=m["bpm"], biggest_moment=round(loud, 1), sections=m["sections"][:12])
    info["next"] = ("Look at every picture. Do not list places. 1) Read learned. 2) Finish the sentence 'this felt like ...' three different ways: these are your angles. "
                    "3) Give the clips that help the best one a job, and leave the others out. 4) Order them: place, person, detail; group pictures that look alike; link shots by shape or "
                    "colour; rest on a face after a burst. 5) Choose the one moment the song lands on. 6) Call cut_journey. The user may know nothing about editing: do not ask them how to edit. "
                    "At most ask what the trip felt like, or who the people are.")
    return [json.dumps(info, ensure_ascii=False)] + ([re_.sheet(server, frames, 10, 150)] if frames else [])


def build(server, clips, feeling, angles, opening, ending, shots, song, song_hit, dry_run):
    paths = {i: server._resolve_file(c, server.VIDEO_EXT, "clip") for i, c in enumerate(clips, 1)}; lengths = {i: env.duration(p) for i, p in paths.items()}
    angle, weak = comedy.choose(angles, jy.SCORES, ("feeling", "people"))
    clean, bad, notes = jy.check(shots, lengths, feeling, opening, ending); bad = weak + bad
    if bad: return json.dumps(dict(status="decide_again", problems=bad, notes=notes), ensure_ascii=False)
    return json.dumps(make(server, paths, lengths, clean, dict(feeling=feeling, opening=opening, ending=ending), angle, song, song_hit, notes, dry_run), ensure_ascii=False)


def operate(s, path, persons, ratio):
    """Follow a face, take out small shakes, and set light and colour for one shot. Left out wherever a measurement is unsure."""
    from cuttoedit.engine import camera
    long = s["t1"] - s["t0"] > .6; fr, _ = dr.small(path, s["start"], s["end"] + .1, 30 if long else 5, 240)
    if not len(fr): return
    biggest = max(persons, key=lambda p: dr.where(p, s["start"], s["end"])[2]) if persons else None; face = None
    if biggest: x, y, size = dr.where(biggest, s["start"], s["end"])[:3]; face = (x - size / ratio * .4, y - size * .45, size / ratio * .8, size * .9)
    s["tone"], s["light"] = camera.tone(fr, face)
    if long and s["speed"] == 1:
        if biggest and (way := camera.follow(biggest, s["start"], s["end"], ratio, rx.W / rx.H)) is not None: s["follow"] = way; s["r1"] = s["r0"]
        elif (still := camera.shake(list(fr), 30)) is not None: s["steady"] = still


def make(server, paths, lengths, clean, story, angle, song, song_hit, notes, dry_run=False, decided_by="ai", beside=None):
    """Lay the chosen shots on the song, frame them and cut. decided_by: "ai" must review its own cut first; "rules" goes straight to the user's storyboard.
    beside(shots, seconds, folder): work that only needs the timing, done while the clips are cut. Its answer comes back as "beside"."""
    track = m = None
    if song:
        track, m, loud = hear_song(server, song, decided_by == "rules"); song_hit = loud if song_hit is None else song_hit
    total, offset = jy.lay_on(clean, lengths, m, song_hit)[:2] if m and decided_by == "rules" else jy.lay(clean, lengths, m["beats"] if m else (), song_hit if song else None)
    moment = next(s for s in clean if s["moment"]); shown = 0.0
    if not 10 <= total <= 75: notes.append(f"{total:.0f} s long. 15 to 40 s works best for a Reel.")
    if not any(s["job"] == "person" and s["t0"] < 3 for s in clean): notes.append("Nobody appears in the first 3 seconds.")
    if song and offset < 0: notes.append(f"The song starts {-offset:.1f} s in, so that its big moment lands on yours. The real sound carries the opening. Or choose a later song_hit.")
    if not song: notes.append("There is no song. The real sound of the clips carries it. Ask once if they have a song they want.")
    sizes = [s["t1"] - s["t0"] for s in clean]
    rhythm = dict(length_s=round(total, 1), shots=len(clean), shortest=round(min(sizes), 2), longest=round(max(sizes), 2), moment_at=round(moment["t0"], 2),
                  cuts_on_the_beat=None if not m else round(sum(min(abs(b - (offset + s["t0"])) for b in m["beats"]) < .05 for s in clean[1:]) / (len(clean) - 1), 2))
    report = lambda: dict(angle=angle["truth"], feeling=story["feeling"], rhythm=rhythm, notes=notes, song_from=None if not song else round(max(0, offset), 2),
                  shots=[f"{s['t0']:.2f}-{s['t1']:.2f} clip {s['clip']} {s['job']} {s['pace']}{' MOMENT' if s['moment'] else ''}" for s in clean])
    if dry_run: return dict(status="checked", **report())
    pid = uuid.uuid4().hex[:8]; d = env.PROJECTS / pid; d.mkdir(parents=True); model = None
    helper = ThreadPoolExecutor(1); extra = helper.submit(beside, [dict(s) for s in clean], total, d) if beside else None; helper.shutdown(wait=False)
    if env.FACE_MODEL.is_file():
        from cuttoedit.engine import composition
        model = composition.detector()
    readers = ThreadPoolExecutor(4); motion = [readers.submit(dr.small, paths[s["clip"]], s["start"], s["end"], 8, 96) for s in clean]; readers.shutdown(wait=False)
    for n, s in enumerate(clean, 1):
        persons, ratio = dr.people(paths[s["clip"]], [(s["start"], s["end"])], model) if model is not None else ([], None)
        fr, ratio2 = motion[n - 1].result(); shift = [abs(a.astype(int) - b).mean() for a, b in zip(fr, fr[1:])]
        if j := jy.jumps(fr): notes.append(f"Shot {n}: clip {s['clip']} already has a cut inside it, {j[0] / 8:.1f} s after your start. Start later or choose another stretch.")
        jy.frame_up(s, persons, ratio2, bool(shift) and sorted(shift)[len(shift) // 2] > 6)
        if decided_by == "rules": operate(s, paths[s["clip"]], persons, ratio2)
    jy.cut(clean, paths, d / "cut.mp4", music=bool(song))
    plan = dict(template="reaction", captions=[], cards=[], overlays=[], sfx=[], shake=[], fx=[], music_choice="none")
    for i, s in enumerate(clean):
        if s["text"]: plan["overlays"].append(jy.title(s["t0"], max(s["t1"], min(total, s["t0"] + 1.4)), s["text"], 960 if s["job"] != "person" else 1320))
    beats = []
    for i, s in enumerate(clean):
        beats.append(dict(t0=s["t0"], t1=s["t1"], h=s["t0"], job=s["job"], tension=10 if s["moment"] else 5, why=s["why"], text=s["text"])); s["beat"] = i
    plan["moments"] = [dict(t=round((s["t0"] + s["t1"]) / 2, 2), label=f"{s['job']}: {s['why']}"[:90]) for s in clean if s["pace"] != "flash" or s["moment"]]
    if song:
        a = max(0.0, -offset); rx.music(track, [(a, total, max(0.0, offset))], total, d / "journey_music.wav", [(s["t0"], s["t1"]) for s in clean if s["sound"]], level=-16)
        plan.update(music_file=str(d / "journey_music.wav"), music_vol=1.0)
    (d / "words.json").write_text("[]")
    (d / "meta.json").write_text(json.dumps(dict(source=str(paths[1]), clips=[str(p) for p in paths.values()], duration=round(total, 2), width=rx.W, height=rx.H, removed_pause_s=0, words=0)))
    (d / "reaction.json").write_text(json.dumps(dict(kind="journey", story=story, angle=angle, beats=beats, rhythm=rhythm, song_from=round(float(offset), 3) if song else None, notes=notes,
        shots=[{k: (k == "steady" and round(v[1], 3)) or v for k, v in s.items() if k not in ("tone", "follow")} for s in clean]), ensure_ascii=False, default=float))
    (d / "choices.json").write_text(json.dumps(dict(style="reaction", font="template", colors=[], media="none", extras="none", music="own song" if song else "none", plan_at=time.time(), reaction_review="open" if decided_by == "ai" else "not needed")))
    server._plan_arg(d, plan, "journey decisions")
    return dict(status="cut", project_id=pid, **report(), **(dict(beside=extra.result()) if extra else {}), next="Do not show this yet. Call review_reaction(project_id), look at every frame as somebody who was not there, and be hard on it.")


def register(server):
    @server.mcp.tool()
    def find_shots(clips: list[str], song: str | None = None):
        """Start here for a trip, a day out, a recap or any set of clips without one person talking to camera. Looks at every clip and returns
        its best stretches with pictures (sharp, steady, faces, movement, light, colour), the song's biggest moment, and what good travel
        films do. Then decide the feeling and call cut_journey. May return a pending task_id."""
        return server._bounded("looking at the clips", find, server, clips, song)

    @server.mcp.tool()
    def cut_journey(clips: list[str], feeling: str, angles: list[dict], opening: str, ending: str, shots: list[dict], song: str | None = None,
                    song_hit: float | None = None, dry_run: bool = False):
        """Cut a trip or recap from a feeling. You choose the pictures and what each is for; lengths, music timing, 9:16 framing, real sound
        and colour follow. feeling: "it felt like the last day of summer". angles: at least 3 ideas, best one is used: {"truth": "...",
        "line": "title or first picture", "scores": {"feeling": 4, "people": 4, "pictures": 4, "surprise": 3, "ending": 4}}.
        opening: quiet, mystery or hello. ending: faces, object, circle or look.
        shots, in order: {"clip": 3, "start": 4.2, "job": "person", "pace": "short", "why": "her laugh answers the empty beach"}. clip = number
        in clips, from 1. job: place, person, detail, movement, breath. pace: flash (3 to 6 together), short, normal, hold. Exactly one shot has
        "moment": true: the song's biggest hit lands on it. Optional: speed, focus [x, y] for wide clips, sound true (a laugh or a wave is heard
        over the song), text (a place, a date, a word somebody said). song_hit = second of the song for the moment.
        Then call review_reaction. May return a pending task_id."""
        return server._bounded("cutting the journey", build, server, clips, feeling, angles, opening, ending, shots, song, song_hit, dry_run)
