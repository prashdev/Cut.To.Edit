"""Run with python -m unittest scripts.composition_tests."""

import unittest
from unittest.mock import patch
import numpy as np
from cuttoedit.engine import composition as v
from cuttoedit import director


class CompositionTests(unittest.TestCase):
    def setUp(self):
        self.f = [0.5, 0.45, 0.2, 0.28, 0.19, 0.4, 0.98]
        self.p = dict(
            index=0,
            role="portrait",
            rect=[0, 0, 100, 100],
            reference_face=self.f,
            start=0,
        )
        self.rows = [
            dict(
                t=i / 10,
                i=i,
                face=self.f,
                light=128,
                sharp=210,
                movement=2,
                head=[128] * 9,
                colour=[128] * 9,
            )
            for i in range(20)
        ]
        self.s = dict(width=720, height=1280, frames=self.rows, duration=2, fps=10)

    def test_missing_face_fails(self):
        with patch.object(v, "face", return_value=None):
            report = v.audit(
                None, [self.p], 10, [(5, np.zeros((100, 100, 3), np.uint8))]
            )
        self.assertEqual(report["framing"], 0)
        self.assertEqual(report["verification_coverage"], 10)
        self.assertEqual(report["status"], "review")

    def test_no_evidence(self):
        result = v.summarize([self.p], [[]], 10)
        self.assertIsNone(result["framing"])
        self.assertEqual(result["status"], "review")

    def test_detail_review(self):
        result = v.summarize([dict(self.p, role="detail")], [[dict(issues=[])]], 10)
        self.assertIsNone(result["framing"])
        self.assertTrue(result["panels"][0]["manual"])

    def test_bounds(self):
        for role in v.ROLES:
            for x in [0, 0.5, 1]:
                l, t, w, h = v.view(
                    role, self.p["rect"], (720, 1280), [x, 0.1] + self.f[2:], self.f
                )
                self.assertTrue(
                    l >= 0 and t >= 0 and l + w <= 720.01 and t + h <= 1280.01
                )

    def test_tracking(self):
        self.rows[9]["face"] = None
        keys = v.track(self.s, self.p, dict(first=0, last=19))
        self.assertEqual(keys[8][1:], keys[9][1:])
        a = dict(
            self.p,
            role="product",
            anchor=[0.3, 0.5, 0.1, 0.1],
            anchor_track=[dict(u=0, x=0, y=0, scale=1), dict(u=1, x=0.3, y=0, scale=1)],
        )
        keys = v.track(self.s, a, dict(first=0, last=19))
        self.assertGreater(keys[-1][1], keys[0][1])

    def test_selection(self):
        ps = [self.p, dict(self.p, index=1)]
        picks, _ = v.rank([self.s, self.s], ps, 4)
        self.assertNotEqual(picks[0]["clip"], picks[1]["clip"])
        for p in ps:
            p["pick"] = picks[0]
        report = director.summary(
            dict(panels=ps), [self.s, self.s], v.summarize(ps, [[], []], 10)
        )
        self.assertEqual(report["overlapping_shots"], [[0, 1]])
        self.assertIsNone(report["scorecard"]["overall"])

    def test_no_evidence_for_portrait(self):
        for r in self.rows:
            r["face"] = None
        with self.assertRaises(ValueError):
            v.rank([self.s], [self.p], 4)

    def test_correction_preserves_locked_shot(self):
        self.p["locked"] = True
        self.p["pick"] = dict(clip=0, first=0, last=19)
        plan = dict(duration=2, panels=[self.p])
        before = dict(panels=[dict(index=0, failed=2, manual=False)])
        after = dict(panels=[dict(index=0, failed=0, manual=False)])
        with (
            patch.object(v, "detector"),
            patch.object(director, "verify", side_effect=[before, after]),
            patch.object(v, "compose", return_value=[]),
            patch.object(v, "audit", return_value=after),
        ):
            result, changes = director.correction([], [self.s], plan)
        self.assertEqual(result, after)
        self.assertEqual(changes[0]["clip"], 0)
        self.assertGreater(self.p["widen"], 1)
