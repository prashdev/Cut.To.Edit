"""The prompt box without an AI: it understands a sentence, always makes a valid cut, and lets nobody else in. Nothing is downloaded."""
import http.client
import json
import os
import subprocess
import threading
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import quote

import numpy as np

from cuttoedit import autopilot as ap, env, local_app as app, motiongfx
from cuttoedit.engine import camera, journey as jy, layers, sight


def clip(n, faces=0, stretches=3, seconds=9):
    return dict(clip=str(n), seconds=seconds, wide=True, stretches=[dict(start=k * 2.0, end=k * 2 + 1.2, score=.5 + .1 * ((n + k) % 5), faces=faces if k else 0, face_size=.2 if faces else 0,
                                                                         moving=("still", "some", "a lot")[(n + k) % 3], light="", colour="blue" if k else "") for k in range(stretches)])


class Sentence(unittest.TestCase):
    def test_kind_and_title(self):
        for text, kind, title in [("Make a travel video", "travel", ""), ("make a travel video of Goa 2026", "travel", "Goa 2026"), ("Make a explainer video", "explainer", ""),
                                  ("Edit our Ladakh roadtrip", "travel", "Ladakh"), ('reel of my trip "Last day of summer"', "travel", "Last day of summer"), ("Funny gaming reel", "gaming", ""),
                                  ("Edit this for YouTube", "youtube", ""), ("something nice", None, ""), ("", None, ""), ("मेरी गोवा यात्रा", "travel", "")]:
            self.assertEqual(ap.understand(text), dict(kind=kind, title=title), text)


SEEN = dict(people=dict(person=.8), view=dict(view=.9), road=dict(road=.9), dull=dict(dull=.95), city=dict(city=.8))


def sight_clip(n, what, smile=0.0, seconds=9):
    """A clip as look() describes it, with the picture model."""
    c = clip(n, 1 if what == "people" else 0, seconds=seconds); base = dict(joy=0, person=0, view=0, action=0, detail=0, city=0, road=0, dull=0)
    for k, r in enumerate(c["stretches"]): r.update(sees={**base, **SEEN[what]}, people=int(what == "people"), smile=smile if k == 1 else 0.0, face=.2 if what == "people" else 0, stays=1.0, look=np.full((10, 6, 3), 20 * n + 3 * k, np.float32))
    return c


TRIP = [sight_clip(1, "view"), sight_clip(2, "dull"), sight_clip(3, "people"), sight_clip(4, "road"), sight_clip(5, "people", .9), sight_clip(6, "view"), sight_clip(7, "dull"), sight_clip(8, "people")]


def music(gap=.5, seconds=40, drop=None):
    beats = np.arange(.3, seconds, gap); bars = beats[::4]; return dict(beats=list(beats), downbeats=list(bars), bar_energy=[.9 if drop is not None and abs(b - drop) < 1 else .5 for b in bars], drop=drop, duration=float(seconds))


class Choosing(unittest.TestCase):
    def test_every_cut_passes_the_rules_of_the_engine(self):
        for clips in (2, 3, 5, 8, 20, 40):
            for faces in (0, 1):
                seen = [clip(n, faces) for n in range(1, clips + 1)]; lengths = {i: 9 for i in range(1, clips + 1)}
                for o in ap.cuts(seen, music(drop=4.3), 2):
                    shots = [dict(s) for s in o["shots"]]; clean, bad, _ = jy.check(shots, lengths, "chosen by measuring", "quiet", "object")
                    self.assertEqual([b for b in bad if not b.startswith("There is nobody") and not b.startswith("Every shot")], [], (clips, faces, o["opening"]))
                    self.assertEqual(len({(s["clip"], s["start"]) for s in shots}), len(shots), "a picture is never used twice"); self.assertEqual(sum(s["moment"] for s in shots), 1)
                    runs = "".join("f" if s["pace"] == "flash" else "-" for s in shots).split("-"); self.assertTrue(all(len(r) == 0 or len(r) >= 3 for r in runs), runs)

    def test_a_smile_is_the_peak_or_the_opening(self):
        best = ap.cuts(TRIP)[0]; where = [i for i, s in enumerate(best["shots"]) if s["clip"] == 5 and s["start"] == 2.0]
        self.assertTrue(where and (where[0] == 0 or best["shots"][where[0]]["moment"] or where[0] == len(best["shots"]) - 1), best["shots"])

    def test_dull_pictures_never_stay_long(self):
        for o in ap.cuts(TRIP)[:3]: self.assertEqual([s for s in o["shots"] if s["clip"] in (2, 7) and s["pace"] == "hold"], [])

    def test_the_end_is_not_the_peak_again(self):
        s = ap.cuts(TRIP)[0]["shots"]; self.assertNotEqual(next(x["clip"] for x in s if x["moment"]), s[-1]["clip"])

    def test_different_ways_to_begin_and_repeatable(self):
        a, b = ap.cuts(TRIP), ap.cuts(TRIP); self.assertEqual([x["shots"] for x in a], [x["shots"] for x in b]); self.assertEqual(len({x["opening"] for x in a[:3]}), 3); self.assertEqual(a[0]["score"], max(x["score"] for x in a))

    def test_only_claims_what_was_measured(self):
        self.assertNotIn("person", {s["job"] for o in ap.cuts([clip(n) for n in range(1, 9)]) for s in o["shots"]})

    def test_too_little(self):
        with self.assertRaisesRegex(ValueError, "Add a few more clips"): ap.cuts([clip(1, stretches=2)])

    def test_mood(self):
        for what, design in (("view", "clean"), ("city", "city")):
            seen = [sight_clip(n, what) for n in range(1, 8)]; self.assertEqual(ap.mood(ap.cuts(seen)[0]["shots"], seen), design)
        self.assertEqual(ap.mood(ap.cuts(TRIP)[0]["shots"], TRIP), "diary")


class Music(unittest.TestCase):
    def test_cuts_sit_on_the_music(self):
        for gap in (.35, .5, .62, .85):
            m = music(gap, drop=.3 + gap * 8); clean, _, _ = jy.check([dict(s) for s in ap.cuts(TRIP, m)[0]["shots"]], {i: 9 for i in range(1, 9)}, "chosen by measuring", "quiet", "object"); hit = ap.landing(m, clean, {i: 9 for i in range(1, 9)})
            length, begin, _ = jy.lay_on(clean, {i: 9 for i in range(1, 9)}, m, hit); half = np.arange(-20, 400) * gap / (1 if gap <= .38 else 2) + .3
            for s in clean[1:]: self.assertLess(np.abs(half - s["t0"] - begin).min(), .02)
            self.assertAlmostEqual(next(s["t0"] for s in clean if s["moment"]) + begin, hit, delta=.02); self.assertTrue(all(abs(a["t1"] - b["t0"]) < 1e-9 for a, b in zip(clean, clean[1:]))); self.assertTrue(all(s["end"] <= 9.05 for s in clean)); self.assertTrue(6 < length < 40)

    def test_hears_a_song_that_slows_down(self):
        import wave
        from cuttoedit.engine import beatmap
        sr = 22050; rng = np.random.default_rng(4); x = np.zeros(sr * 31); t, n, beats, bars = .37, 0, [], []
        while t < 30:
            beats.append(t); bars += [t] if n % 4 == 0 else []; i = int(t * sr); k = np.arange(int(.18 * sr)) / sr
            x[i:i + len(k)] += np.sin(2 * np.pi * (50 + 90 * np.exp(-k * 40)) * k) * np.exp(-k * 18) * (1.1 if n % 4 == 0 else .8) if n % 2 == 0 else rng.normal(size=len(k)) * np.exp(-k * 28) * .5
            g = 60 / (120 - 24 * t / 30); q = np.arange(int(g * sr)) / sr; part = x[i:i + len(q)]; part += .3 * np.sin(2 * np.pi * (110, 131, 98, 117)[(n // 4) % 4] * q)[:len(part)]
            for h in (0, .5): j = i + int(h * g * sr); z = np.arange(int(.04 * sr)) / sr; x[j:j + len(z)] += .12 * rng.normal(size=len(z)) * np.exp(-z * 90)
            t += g; n += 1
        with TemporaryDirectory() as d:
            f = Path(d) / "s.wav"
            with wave.open(str(f), "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((np.clip(x[:sr * 30] / 1.8, -1, 1) * 32000).astype(np.int16).tobytes())
            m = beatmap.analyse(f, fine=True)
        for heard, real in ((m["beats"], beats), (m["downbeats"], bars)): self.assertGreater(sum(np.abs(np.array(heard) - r).min() < .07 for r in real) / len(real), .9); self.assertLess(abs(len(heard) - len(real)), 3)

    def test_falls_back_when_the_model_cannot_run(self):
        from cuttoedit.engine import beatmap, pulse
        with patch.object(pulse, "hear", side_effect=RuntimeError("no")), patch.object(beatmap, "_load", return_value=np.random.default_rng(1).normal(size=22050 * 10).astype(np.float32)), patch.object(beatmap, "beat_times", return_value=list(np.arange(.2, 9.8, .5))):
            self.assertAlmostEqual(beatmap.analyse("x", fine=True)["bpm"], 120, delta=3)


class Camera(unittest.TestCase):
    def frames(self, move):
        rng = np.random.default_rng(3); big = np.kron(rng.integers(40, 220, (30, 20, 3)), np.ones((18, 18, 1))).astype(np.uint8); return [big[40 + round(float(y)):40 + round(float(y)) + 400, 40 + round(float(x)):40 + round(float(x)) + 240] for x, y in move]

    def test_takes_out_a_shake_and_leaves_the_rest(self):
        t = np.arange(50) / 30; shaky = np.stack([4 * np.sin(2 * np.pi * 3.3 * t), 3 * np.cos(2 * np.pi * 2.9 * t)], 1); off, zoom = camera.shake(self.frames(shaky), 30)
        rough = lambda z: np.abs(np.diff(z, 2, axis=0)).mean(); self.assertLess(rough(off - np.round(shaky) / (240, 400)), .45 * rough(np.round(shaky) / (240, 400))); self.assertTrue(1 < zoom < 1.1)
        self.assertIsNone(camera.shake(self.frames(np.zeros((50, 2))), 30)); self.assertIsNone(camera.shake(self.frames(np.stack([t * 20, t * 0], 1)), 30), "a slow pan is meant")

    def test_light(self):
        dark, fine = np.full((60, 40, 3), 50, np.uint8), np.full((60, 40, 3), 120, np.uint8); self.assertGreater(camera.tone([dark])[0][50].mean(), 60); self.assertLess(abs(camera.tone([fine])[0][120].mean() - 120), 8)
        sky = np.zeros((60, 40, 3), np.uint8); sky[:] = (220, 150, 70); self.assertEqual(camera.tone([sky])[1][1], [1.0, 1.0, 1.0], "blue stays blue")
        table = camera.tone([dark])[0]; self.assertTrue((np.diff(table, axis=0) >= 0).all())

    def test_window_never_leaves_the_picture(self):
        s = dict(t0=0, t1=2, start=0, speed=1, ease="hold", r0=[.3, 0, .32, 1], r1=[.3, 0, .32, 1], follow=np.linspace(0, 1, 11), steady=(np.full((60, 2), .03), 1.07))
        for t in np.arange(0, 2, .05): x, y, w, h = jy.moved(s, t); self.assertTrue(x >= 0 and y >= 0 and x + w <= 1 + 1e-9 and y + h <= 1 + 1e-9)


class Sight(unittest.TestCase):
    def test_a_damaged_download_is_never_used(self):
        import io
        with TemporaryDirectory() as t, patch.object(env, "MODELS", Path(t)), patch.object(sight, "FILES", {Path(t) / "m.onnx": ("https://example.org/m", "0" * 64)}), patch.object(sight.urllib.request, "urlopen", side_effect=lambda *a, **k: io.BytesIO(b"bad")):
            with self.assertRaises(RuntimeError): sight.fetch()
            self.assertEqual(list(Path(t).iterdir()), [])

    def test_works_without_the_picture_model(self):
        seen = [dict(clip="x", seconds=9, wide=False, stretches=[dict(r) for r in clip(1)["stretches"]])]
        with patch.object(sight, "fetch", side_effect=OSError("offline")), patch.object(sight, "ready", return_value=False), patch.object(ap.journey_edit, "watch", return_value=seen), patch.object(env, "FACE_MODEL", Path("none")): self.assertEqual(len(ap.look([Path("x.mp4")])), 1)


class Captions(unittest.TestCase):
    def test_caption_lines(self):
        words = [dict(w=w, t0=i * .3, t1=i * .3 + .25) for i, w in enumerate("This is how you save money. Spend less than you earn every single month".split())]
        rows = ap.lines(words); self.assertEqual([w for r in rows for w in r], words); self.assertTrue(all(len(r) <= 6 for r in rows)); self.assertEqual(rows[1][0]["w"], "Spend")


class Graphics(unittest.TestCase):
    def test_remotion_is_off_for_users(self):
        with patch.dict(os.environ): os.environ.pop("CUTTOEDIT_TEST_REMOTION", None); self.assertFalse(motiongfx.allowed("remotion")); self.assertRaises(ValueError, motiongfx.add, "remotion")
        self.assertFalse(motiongfx.allowed("../x"))

    def cut(self):
        lengths = {i: 9 for i in range(1, 9)}; shots = [dict(s) for s in ap.cuts(TRIP)[0]["shots"]]; k = next(i for i, s in enumerate(shots) if s["pace"] == "hold"); shots[k]["text"] = "Goa"; shots, _, _ = jy.check(shots, lengths, "chosen by measuring", "quiet", "object"); total, _ = jy.lay(shots, lengths); return shots, total

    def test_every_graphic_follows_the_cut(self):
        shots, total = self.cut(); page = motiongfx.travel_page(shots, "Goa 2026", total); peak = next(s for s in shots if s["moment"])
        self.assertEqual(page.count('class="photo"'), 1); self.assertIn(f"slam 0.340s ease-out {peak['t0']:.3f}s", page); self.assertEqual(page.count('class="count"'), sum(len(range(a, b + 1)) for a, b in motiongfx.bursts(shots)))
        few = [dict(s, pace="short" if s["pace"] == "flash" else s["pace"]) for s in shots]; self.assertNotIn('class="count"', motiongfx.travel_page(few, "", total))

    def test_every_design(self):
        import re
        shots, total = self.cut(); pages = {d: motiongfx.travel_page(shots, '<img src=x onerror=1>&"', total, d, "#FFAA00") for d in motiongfx.DESIGNS}; self.assertEqual(len(set(pages.values())), 4)
        for d, page in pages.items():
            self.assertNotIn("<img", page); self.assertNotRegex(page, r"__[A-Z]+__"); self.assertIn("#FFAA00", page)
            for name in set(re.findall(r"animation:([\w]+)", page)) | set(re.findall(r",([a-z]\w*) [\d.]+s ", page)): self.assertIn(f"@keyframes {name}{{", page, d)
            body = motiongfx.travel_page(shots, "", total, d).split("<body>")[1]; self.assertEqual(re.sub(r"[\d/\s]", "", re.sub(r"<[^>]*>", "", body)), "", "only words of the user")
        self.assertIn("#FF4B33", motiongfx.travel_page(shots, "x", total, "city", "red;}</style>")); self.assertRaises(KeyError, motiongfx.travel_page, shots, "x", total, "../x")

    def test_one_picture_too_many_is_fine(self):
        for drawn, ok in ((31, True), (30, True), (20, False)):
            def fake(engine, cmd, cwd, out): out.mkdir(); [(out / f"frame_{i:06d}.png").write_bytes(b"") for i in range(drawn)]
            class Pipe: stdin = type("S", (), {"write": lambda *a: None, "close": lambda *a: None})(); wait = lambda self: 0
            def packer(out): out.write_bytes(b"x"); return Pipe()
            with TemporaryDirectory() as t, patch.object(env, "HOME", Path(t)), patch.object(motiongfx, "ready", return_value=True), patch.object(motiongfx, "_call", fake), patch.object(motiongfx, "_packer", packer), patch.object(motiongfx, "travel_page", return_value="x"):
                if ok: self.assertEqual(motiongfx.travel([], "", 1, Path(t) / "m", "hyperframes"), "travel-hyperframes.mov")
                else: self.assertRaises(RuntimeError, motiongfx.travel, [], "", 1, Path(t) / "m", "hyperframes")

    def test_a_broken_engine_never_costs_the_video(self):
        calls = []
        def broken(shots, title, seconds, folder, engine="", design="", accent=""):
            calls.append(engine)
            if engine: raise RuntimeError("no")
            return "x.mov"
        with TemporaryDirectory() as t, patch.object(env, "HOME", Path(t)), patch.object(motiongfx, "ready", return_value=True), patch.object(motiongfx, "travel", broken):
            w = dict(graphics="travel", stage="", notes=[]); self.assertEqual(app.graphics(w)([], "", 1, t), "x.mov"); self.assertEqual(calls, ["hyperframes", ""]); self.assertEqual(w["notes"], [])
            with patch.object(motiongfx, "travel", side_effect=RuntimeError("no")): self.assertIsNone(app.graphics(w)([], "", 1, t)); self.assertEqual(len(w["notes"]), 1)
            self.assertIsNone(app.graphics(dict(graphics="none")))

    def test_the_same_picture_is_not_shown_twice(self):
        same, other = np.full((10, 6, 3), 90, np.float32), np.full((10, 6, 3), 190, np.float32); self.assertEqual(ap.alike(dict(look=same), dict(look=same)), 1); self.assertEqual(ap.alike(dict(look=same), dict(look=other)), 0); self.assertEqual(ap.alike({}, {}), 0)

    def test_video_layers_keep_their_transparency(self):
        with TemporaryDirectory() as t:
            f = Path(t) / "a.mov"; raw = np.zeros((6, 32, 32, 4), np.uint8); raw[:, 8:24, 8:24] = (0, 0, 255, 255)
            for i in range(6): raw[i, 8:24, 8:24, 1] = i * 40
            subprocess.run([env.ffmpeg(), "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", "32x32", "-r", "30", "-i", "-", "-c:v", "qtrle", str(f)], input=raw.tobytes(), check=True)
            r = layers.Reader(f)
            try:
                for i in (0, 1, 4, 2): im = r.read(i / 30); self.assertEqual((im.shape[2], int(im[0, 0, 3]), int(im[16, 16, 3]), int(im[16, 16, 1])), (4, 0, 255, i * 40))
                with self.assertRaises(ValueError): r.read(2)
            finally: r.close()


class Speed(unittest.TestCase):
    """The fast ways must show exactly what the slow ones did."""
    def test_graphics_are_mixed_the_same(self):
        rng = np.random.default_rng(2); base = rng.random((192, 108, 3), np.float32); image = rng.integers(0, 256, (192, 108, 4), np.uint8); image[:40] = 0; image[:, 90:] = 0
        fast, slow = base.copy(), base.copy(); layer = dict(id="a", start=0, end=9); layers._draw(fast, image, layer, 0); layers._draw(slow, image, dict(layer, opacity=1 - 1e-12), 0)
        self.assertLess(float(np.abs(fast - slow).max()), 1e-5); self.assertTrue((fast[:40] == base[:40]).all())

    def test_balance_table(self):
        import cv2
        im = np.random.default_rng(3).integers(0, 256, (50, 40, 3), np.uint8); gain = np.float32([.93, 1.01, 1.07]); table = np.clip(np.arange(256, dtype=np.uint8)[:, None] * gain, 0, 255).astype(np.uint8)[:, None]
        self.assertTrue((cv2.LUT(im, table) == np.clip(im * gain, 0, 255).astype(np.uint8)).all())

    def test_anything_else_in_the_plan_takes_the_full_way(self):
        text = (env.ENGINE / "compose.py").read_text(encoding="utf-8"); rule = text[text.index("PLAIN_KEYS = {"):text.index("STILLS = [float(x)")]
        def plain(**more): space = dict(plan=dict(template="reaction", transition_style="cut", only_overlays=True, vignette=dict(shape="none"), captions=[], grain=0, **more)); exec(rule, space); return space["PLAIN"]
        self.assertTrue(plain()); self.assertTrue(plain(layer_stack=dict(version=1), fade_out=.5))
        for more in (dict(overlays=[1]), dict(cards=[1]), dict(fx=[1]), dict(bg_dim=.4), dict(dot_grid=.1), dict(punch=[1]), dict(something_new=1), dict(frame=dict(aspect=1.3))): self.assertFalse(plain(**more), more)

    def test_the_graphics_are_drawn_beside_the_cut(self):
        with TemporaryDirectory() as t, patch.object(env, "HOME", Path(t)), patch.object(env, "PROJECTS", Path(t) / "projects"), patch.object(env, "FACE_MODEL", Path(t) / "none"), patch.object(sight, "fetch"), patch.object(sight, "ready", return_value=False):
            paths = []
            for n, c in enumerate(("red", "blue", "green", "orange")):
                f = Path(t) / f"{n}.mp4"; subprocess.run([env.ffmpeg(), "-v", "error", "-f", "lavfi", "-i", f"color={c}:s=180x320:r=30:d=6", "-vf", "noise=alls=20:allf=t", "-pix_fmt", "yuv420p", str(f)], check=True); paths.append(f)
            asked = []
            def draw(shots, title, seconds, folder, design, accent): asked.append((shots, title, seconds)); folder.mkdir(parents=True); (folder / "g.mov").write_bytes(b"x"); return "g.mov"
            from cuttoedit import planstore, server
            pid, _, _ = ap.travel(server, paths, None, "Goa", 0, draw); d = env.PROJECTS / pid; plan = planstore.load(d); shots, title, seconds = asked[0]
            self.assertEqual((title, plan["layer_stack"]["layers"][0]["asset"], plan["layer_stack"]["layers"][0]["end"], plan["overlays"]), ("Goa", "g.mov", round(seconds * 30), []))
            self.assertEqual([s["t0"] for s in shots], [s["t0"] for s in json.loads((d / "reaction.json").read_text(encoding="utf-8"))["shots"]])


class Page(unittest.TestCase):
    def setUp(self):
        t = TemporaryDirectory(ignore_cleanup_errors=True); self.addCleanup(t.cleanup); p = patch.object(env, "HOME", Path(t.name)); p.start(); self.addCleanup(p.stop); app.FILES.clear(); app.WORK.clear()
        self.httpd, address = app.serve(); self.addCleanup(self.httpd.server_close); self.addCleanup(self.httpd.shutdown); threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.port = self.httpd.server_address[1]; self.key = address.split("key=")[1]; self.ok = {"Cookie": f"cte{self.port}={self.key}", "Origin": f"http://127.0.0.1:{self.port}"}

    def call(self, method, path, body=None, head=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=20); c.request(method, path, body, self.ok if head is None else head); r = c.getresponse(); data = r.read(); c.close(); return r, data

    def test_nobody_else_gets_in(self):
        for method, path, head in [("GET", "/", {}), ("GET", "/?key=wrong", {}), ("GET", "/api/about", {"Cookie": f"cte{self.port}=wrong"}), ("GET", "/api/about?key=" + self.key, {}), ("GET", "/", {**self.ok, "Host": "evil.test"}),
                                   ("POST", "/api/start", {**self.ok, "Origin": "https://evil.test"}), ("POST", "/api/start", {"Cookie": self.ok["Cookie"]})]:
            self.assertEqual(self.call(method, path, "{}" if method == "POST" else None, head)[0].status, 403, (method, path, head))
        r, _ = self.call("GET", "/?key=" + self.key, head={}); self.assertEqual((r.status, r.headers["Location"]), (303, "/")); self.assertIn("HttpOnly", r.headers["Set-Cookie"])
        self.assertEqual(self.call("GET", "/")[0].status, 200); self.assertEqual(self.call("GET", "/fonts/../../server.py")[0].status, 404)

    def test_a_sentence_from_the_website_opens_the_page_and_starts_nothing(self):
        site = {"Cookie": self.ok["Cookie"], "Sec-Fetch-Site": "cross-site"}; self.assertEqual(self.call("GET", "/?say=Make%20a%20travel%20video", head=site)[0].status, 200); self.assertEqual(app.WORK, {})
        self.assertEqual(self.call("GET", "/?say=hello", head={})[0].status, 403); self.assertEqual(self.call("POST", "/api/start", "{}", {**site, "Origin": "https://cuttoedit.pages.dev"})[0].status, 403)

    def test_a_taken_port_is_no_problem(self):
        other, address = app.serve(self.port); self.addCleanup(other.server_close); self.assertNotEqual(other.server_address[1], self.port)

    def test_wrong_files_and_missing_answers_are_explained(self):
        r, data = self.call("POST", "/api/upload?name=notes.txt", b"hello" * 2_000_000); self.assertEqual(r.status, 400); self.assertIn("notes.txt", json.loads(data)["error"])
        r, data = self.call("POST", "/api/upload?name=broken.mp4", b"not a video"); self.assertEqual(r.status, 400); self.assertIn("damaged", json.loads(data)["error"]); self.assertEqual(list(app.uploads().glob("*")), [])
        app.FILES.update({c: dict(path=Path(c), kind="clip") for c in "abc"})
        for body, said in [({}, "Drop your clips"), (dict(clips=["a"], sentence="nice"), "what kind"), (dict(clips=["a", "b"], sentence="my trip"), "Which song"), (dict(clips=["a"], sentence="my trip", song="none"), "2 to 60"),
                           (dict(clips=["a"], sentence="gaming reel", song="none"), "inside ChatGPT")]:
            r, data = self.call("POST", "/api/start", json.dumps(body)); self.assertEqual(r.status, 400); self.assertIn(said, json.loads(data)["error"])

    def test_nothing_is_rendered_before_the_storyboard_and_no_path_is_shown(self):
        app.FILES.update({c: dict(path=Path("/home/me/secret") / c, kind="clip") for c in "ab"}); go = threading.Event()
        def cut(w): go.wait(10); w.update(state="storyboard", stage="Ready", frames=["/home/me/secret/1.png"], seconds=12, version=1, project="p")
        with patch.object(app, "cut", cut), patch.object(app, "render") as render:
            w = json.loads(self.call("POST", "/api/start", json.dumps(dict(clips=["a", "b"], sentence="trip to Goa", song="none")))[1]); self.assertEqual(w["title"], "Goa")
            self.assertEqual(self.call("POST", "/api/render?id=" + w["id"], "{}")[0].status, 400); render.assert_not_called(); go.set()
            for _ in range(100):
                _, data = self.call("GET", "/api/job?id=" + w["id"])
                if json.loads(data)["state"] == "storyboard": break
                time.sleep(.02)
            self.assertNotIn(b"secret", data); self.assertEqual(json.loads(data)["frames"], 1)

    def test_many_clips_with_real_names(self):
        f = env.HOME / "c.mp4"; subprocess.run([env.ffmpeg(), "-v", "error", "-f", "lavfi", "-i", "color=red:s=64x64:d=1", str(f)], check=True); ids = set()
        for name in ("WhatsApp Video 2026-01-01 at 10.00.00.mp4", "IMG_0001.MOV", "गोवा & me #1.mp4", "a+b=c?.mp4"):
            r, data = self.call("POST", "/api/upload?name=" + quote(name, safe=""), f.read_bytes()); got = json.loads(data); self.assertEqual((r.status, got.get("name"), got.get("kind")), (200, name, "clip")); ids.add(got["id"])
        self.assertEqual(len(ids), 4); self.assertEqual(len(list(app.uploads().iterdir())), 4)

    def test_video_can_be_scrubbed(self):
        f = env.HOME / "v.mp4"; f.write_bytes(bytes(range(100))); app.WORK["x"] = dict(id="x", output=str(f))
        r, data = self.call("GET", "/api/video?id=x", head={**self.ok, "Range": "bytes=10-19"}); self.assertEqual((r.status, data, r.headers["Content-Range"]), (206, bytes(range(10, 20)), "bytes 10-19/100"))
        r, data = self.call("GET", "/api/video?id=x", head={**self.ok, "Range": "bytes=-5"}); self.assertEqual(data, bytes(range(95, 100))); self.assertEqual(self.call("GET", "/api/video?id=x", head={**self.ok, "Range": "bytes=200-"})[0].status, 416)


if __name__ == "__main__":
    unittest.main()
