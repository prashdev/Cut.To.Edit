"""PR1 regression fixtures. No video models or network required."""
import json
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path
from unittest.mock import Mock

import numpy as np

from cuttoedit import animation_match, auto_edit, planstore, server
from cuttoedit.engine import effects

from cuttoedit.engine import judge, remake


class ScoringTests(unittest.TestCase):
    def test_two_whips_cannot_share_one_detection(self):
        tl = {"shots": [{"d": 2}, {"d": .18, "in": "whip_left"},
                        {"d": 1, "in": "whip_left"}]}
        plan = {"transitions": [{"type": "whip_left", "t": 2.09}]}
        self.assertEqual(judge._trans(tl, [2, 2.18], plan, 1), 50)
        result = remake.closeness(tl, {"dur": 3.18, "cuts": [2, 2.18]}, plan)
        self.assertEqual(result["parts"]["transitions"], 50)

    def test_maximize_matches_before_distance(self):
        tl = {"shots": [{}, {"in": "flash"}, {"in": "flash"}]}
        plan = {"fx": [{"type": "flash", "t0": t} for t in (1.06, .8)]}
        self.assertEqual(judge._trans(tl, [1., 1.26], plan, 1), 100)

    def test_scope_panel_and_extras(self):
        tl = {"shots": [{}, {"in": "flash", "panel": "A"}, {"in": "unknown"}]}
        report = judge.transition_report(tl, [1., 2.], {"transitions": [
            dict(type="flash", panel="B", t=1)]}, 1)
        self.assertEqual(report["unsupported"], ["unknown"])
        self.assertEqual((report["skipped"], report["extra"], report["verified"]), (1, 1, 0))

    def test_duration_conventions(self):
        for kind, duration in [("punch_in", .2), ("dissolve", .4), ("freeze_flash", .2)]:
            with self.subTest(kind=kind):
                tl = {"shots": [{}, {"in": kind, "in_dur": duration}]}
                plan = {"transitions": [dict(type=kind, t=3, dur=.2)]}
                report = judge.transition_report(tl, [3], plan, 1)
                self.assertEqual((report["score"], report["verified"]), (100, 0))
                plan["transitions"][0]["dur"] = .1
                self.assertLess(judge._trans(tl, [3], plan, 1), 100)

    def test_no_effects(self):
        self.assertIsNone(judge._trans({"shots": [{}, {"in": "cut"}]}, [2], {}, 1))


class TimingTests(unittest.TestCase):
    def test_symmetric_dissolve(self):
        w = effects.interval(dict(type="dissolve", t=3, dur=.2))
        self.assertEqual((w.start, w.cut, w.end), (84, 90, 96))
        self.assertTrue(w.contains(84))
        self.assertFalse(w.contains(96))

    def test_post_cut(self):
        w = effects.interval(dict(type="punch_in", t=3, dur=.2))
        self.assertEqual((w.start, w.end), (90, 96))
        self.assertFalse(w.contains(89))

    def test_rational_rate(self):
        w = effects.interval(dict(type="spin", t=1001, dur=.25), Fraction(24000, 1001))
        self.assertEqual((w.cut, w.pre, w.post), (24000, 6, 6))

    def test_use_shorter_handle_and_skip_empty(self):
        event = dict(type="blend", t=3, dur=.2)
        plan = dict(effect_version=1, transitions=[event], cut_times=[2.9, 3, 4])
        _, adjusted, window = effects.schedule(plan, 150)[0]
        self.assertEqual((window.start, window.end), (87, 93))
        self.assertEqual(adjusted["dur"], .1)
        self.assertEqual(event["dur"], .2)
        self.assertEqual(effects.schedule(plan, 90), [])

    def test_unversioned_plan_untouched(self):
        event = dict(type="legacy_custom", t=3)
        self.assertEqual(effects.schedule(dict(transitions=[event]), 120), [(0, event, None)])
        with self.assertRaisesRegex(ValueError, "Unknown transition"):
            effects.schedule(dict(effect_version=1, transitions=[event]), 120)

    def test_validation_precedes_save(self):
        with tempfile.TemporaryDirectory() as folder:
            d = Path(folder)
            planstore.save(d, {"transitions": []}, "initial")
            for event in [dict(type="unknown", t=0), dict(type="flash", t=1, dur=0),
                          dict(type="nest", t=2, size=2), dict(type="portal", t=3, quad=[])]:
                with self.assertRaises(ValueError):
                    server._plan_arg(d, dict(effect_version=1, transitions=[event]))
            self.assertEqual(planstore.load(d), {"transitions": []})

    def test_change_invalidates_approval_fingerprint(self):
        with tempfile.TemporaryDirectory() as folder:
            d = Path(folder)
            (d/"words.json").write_text("[]")
            plan = {"transitions": [dict(type="dip", t=1)]}
            planstore.save(d, plan, "legacy")
            approved = auto_edit.fingerprint(server, d)
            planstore.save(d, dict(plan, effect_version=1), "opt in")
            self.assertNotEqual(approved, auto_edit.fingerprint(server, d))


class EvidenceTests(unittest.TestCase):
    def test_visibility_is_scoped(self):
        v = effects.Visibility({"transitions": [dict(type=t) for t in
                                ("unknown", "spin", "flash", "cutout_pop", "dip")]})
        image = np.zeros((16, 16, 3))
        v.observe("transitions", 2, 3, image, image+1)
        v.observe("transitions", 3, 3, image, image+1, adapted=True)
        v.observe("transitions", 4, 3, image, image)
        self.assertEqual(v.report()["counts"]["skipped"], 0)
        self.assertEqual(v.report(True)["counts"], dict(
            unsupported=1, skipped=1, verified=1, adapted=1, unverified=1))

    def test_full_study_and_old_reader(self):
        events = [dict(type="dip_to_black", t=i) for i in range(45)]
        with tempfile.TemporaryDirectory() as folder:
            d = Path(folder)
            client = Mock()
            client._ref.return_value = (d, {})
            (d/"analysis.json").write_text(json.dumps({"transitions": {"list": events[:2]}}))
            self.assertEqual(animation_match.transitions(client, "test"), events[:2])
            record = effects.study_record(events, 30)
            (d/"effects.v1.json").write_text(json.dumps(record))
            self.assertEqual(record["events"][-1]["effect"], "dip")
            self.assertEqual(animation_match.transitions(client, "test"), events)

    def test_playbook_from_registry(self):
        for name in effects.REGISTRY:
            self.assertIn(name, server.get_playbook())


class VisibilityTests(unittest.TestCase):
    def test_one_physical_peak(self):
        from unittest.mock import patch
        delta = np.zeros(90)
        delta[32] = 80
        with patch.object(remake, "frame_diffs", return_value=(delta, 30)):
            found, missed = remake.verify_cuts("test", [1, 1.1])
        self.assertEqual(len(found), 1)
        self.assertEqual(missed, [1])

    def test_soft_plan_is_not_visual_evidence(self):
        tl = dict(shots=[dict(d=1), dict(d=.1, **{"in":"blend"}), dict(d=1)])
        plan = dict(transitions=[dict(t=1, type="blend")])
        result = judge.judge(tl, plan, [1, 1.1], [1.05, 1.05])
        self.assertEqual(result["parts"]["cuts_visible"], 50)
        self.assertEqual(result["invisible_cuts"], 1)

    def test_distinct_peaks_inside_both_windows(self):
        from unittest.mock import patch
        delta = np.zeros(90)
        delta[30], delta[33] = 50, 80
        with patch.object(remake, "frame_diffs", return_value=(delta, 30)):
            found, missed = remake.verify_cuts("test", [1, 1.1])
        self.assertEqual((found, missed), ([1, 1.1], []))
