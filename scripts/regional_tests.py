"""Native-frame fixtures are generated locally. No user media or models needed."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import numpy as np

from cuttoedit import server
from cuttoedit.engine import regional


def frame(value):
    return np.full((192, 108, 3), value, dtype=np.uint8)


def analyze(frames, fps=30, times=None):
    scan = regional.RegionalAnalysis(fps)
    for i, image in enumerate(frames):
        scan.add(image, i/fps if times is None else times[i])
    return scan.finish()


def reveal(rows, cols, order, gap=2, replace=True):
    board = frame(0)
    height, width = 192//rows, 108//cols

    def tile(i):
        r, c = divmod(i, cols)
        return np.s_[r*height:(r+1)*height, c*width:(c+1)*width]

    for i in range(rows*cols):
        board[tile(i)] = 55 if sum(divmod(i, cols)) % 2 else 135
    frames = []
    for i in order:
        bright = board.copy()
        bright[tile(i)] = 235
        frames.append(bright)
        if replace:
            board[tile(i)] = 16
        frames.extend([board.copy() for _ in range(gap-1)])
    return frames + [board.copy() for _ in range(4)]


class GridTests(TestCase):
    def test_grid_and_first_clear_frame(self):
        order = [0, 1, 2, 5, 8, 7, 6, 3, 4]
        result = analyze(reveal(3, 3, order), fps=23.976)
        self.assertEqual(len(result["compounds"]), 1)
        grid = result["compounds"][0]
        self.assertEqual(grid["direction"], "clockwise")
        self.assertEqual(grid["order"], order)
        self.assertEqual(grid["first_clear_frame"], 17)
        self.assertEqual(grid["frames"], list(range(0, 17, 2)))
        self.assertEqual(result["events"][-1]["exit_frame"], 17)
        self.assertAlmostEqual(grid["end_t"], 17/23.976, places=6)

    def test_reversed_mid_video_and_variable_cadence(self):
        order = [1, 0, 3, 4, 5, 2]
        prefix = [frame(75)] * 13
        result = analyze(prefix + reveal(2, 3, order, gap=3), fps=60)
        grid, = result["compounds"]
        self.assertEqual(grid["frame"], 13)
        self.assertEqual(grid["direction"], "counterclockwise")
        self.assertEqual(grid["order"], order)
        self.assertEqual((grid["rows"], grid["cols"]), (2, 3))

    def test_multiple_grids_keep_separate_ids(self):
        a = reveal(2, 2, [0, 3, 1, 2])
        result = analyze(a + a)
        self.assertEqual([g["direction"] for g in result["compounds"]], ["custom", "custom"])
        self.assertEqual(len(set(e["group"] for e in result["events"])), 2)

    def test_no_reveal_from_stationary_chase(self):
        self.assertEqual(analyze(reveal(2, 2, [0, 1, 3, 2], replace=False))["events"], [])

    def test_supported_layouts_at_different_cadences(self):
        for rows, cols in regional.GRIDS:
            for gap in (1, 2, 3):
                with self.subTest(rows=rows, cols=cols, gap=gap):
                    order = list(range(rows*cols))
                    grid, = analyze(reveal(rows, cols, order, gap=gap))["compounds"]
                    self.assertEqual((grid["rows"], grid["cols"]), (rows, cols))
                    self.assertEqual(grid["order"], order)
                    self.assertEqual(grid["first_clear_frame"], (rows*cols-1)*gap+1)

    def test_incomplete_grid(self):
        self.assertEqual(analyze(reveal(3, 3, [0, 1, 2]))["compounds"], [])


class FlashTests(TestCase):
    def test_single_and_multi_frame(self):
        result = analyze([frame(x) for x in [30, 230, 30, 30, 212, 214, 80]])
        self.assertEqual([(e["frame"], e["end_frame"]) for e in result["events"]], [(1, 2), (4, 6)])
        self.assertEqual([g["frame"] for g in result["compounds"]], [4])

    def test_no_flash_from_hard_cut_or_exposure_ramp(self):
        for sequence in ([20]*8+[220]*10+[35]*6, [20, 125, 165, 182, 196, 165, 145],
                         [240, 30, 30, 240], [55], []):
            self.assertEqual(analyze(map(frame, sequence))["events"], [])

    def test_isolated_highlight(self):
        images = [frame(40) for _ in range(10)]
        images[4][:80, :40] = 240
        self.assertEqual(analyze(images)["events"], [])

    def test_native_timestamps_and_fallback(self):
        images = [frame(x) for x in [20, 235, 88, 88, 88]]
        result = analyze(images, times=[0, .053, .089, .089, float("nan")])
        self.assertEqual(result["clock"]["estimated_timestamps"], 2)
        self.assertEqual(result["events"][0]["t"], .053)
        self.assertEqual(result["events"][0]["end_t"], .089)
        json.dumps(result, allow_nan=False)


class CompatibilityTests(TestCase):
    def test_legacy_reference_and_paging(self):
        with TemporaryDirectory() as temp:
            path = Path(temp)/"analysis.json"
            path.write_text('{"timeline":{}}')
            with patch.object(server, "_ref", return_value=(path.parent, {})):
                self.assertEqual(json.loads(server.inspect_reference_events("test"))["status"], "unavailable")
                timeline = {"shots": [{"in":"start", "d":1}]}
                regional.attach(timeline, analyze(reveal(2, 2, [0, 1, 3, 2])))
                path.write_text(json.dumps({"timeline":timeline}))
                result = json.loads(server.inspect_reference_events("test", limit=2))
                self.assertEqual((result["total"], result["next_offset"]), (5, 2))
                self.assertEqual(timeline["shots"], [{"in":"start", "d":1}])
                with self.assertRaises(server.ToolError):
                    server.inspect_reference_events("test", limit=0)

    def test_summary_retains_full_local_evidence(self):
        timeline = {"shots": []}
        regional.attach(timeline, analyze(reveal(2, 2, [0, 1, 3, 2])))
        payload = dict(duration_s=1, stills=[], text={}, camera={"seconds_by_move":{}},
                       transitions={"counts":{}, "list":[]}, timeline=timeline)
        with TemporaryDirectory() as temp:
            def study(_, src, folder):
                folder.mkdir(parents=True)
                return json.dumps(payload)
            with patch.object(server.env, "HOME", Path(temp)), patch.object(server, "_run", study):
                _, full, short = server._study("fixture")
        self.assertEqual(short["regional"]["grid_count"], 1)
        self.assertNotIn("events_v2", short["timeline"])
        self.assertEqual(full, payload)
