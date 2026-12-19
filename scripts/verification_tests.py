import unittest

from scripts.regional_tests import analyze, reveal, frame
from cuttoedit.engine import verification as v


class Verify(unittest.TestCase):
    def setUp(self):
        self.order = [0,1,2,5,8,7,6,3,4]
        self.frames = reveal(3,3,self.order)
        self.obs = analyze(self.frames)
        self.grid = self.obs["compounds"][0]
        self.tl = dict(compounds_v2=[self.grid],events_v2=self.obs["events"])

    def test_order(self):
        for order,expected in ((self.order,"verified"),(self.order[::-1],"mismatch")):
            self.assertEqual(v.compare_grid(self.tl,self.grid,analyze(reveal(3,3,order)),30)["status"],expected)

    def test_missing(self):
        for count,expected in ((5,"unverified"),(30,"mismatch")):
            self.assertEqual(v.compare_grid(self.tl,self.grid,analyze([frame(40)]*count),30)["status"],expected)

    def test_repair(self):
        plan = dict(layer_stack=v.layers.grid_stack(self.tl,[dict(in_s=2)]))
        del plan["layer_stack"]["layers"][2]["flash"]
        fixed = v.correction(plan,self.tl,self.grid)
        self.assertEqual(v.planned(fixed,self.tl,self.grid)["status"],"matched")
        self.assertEqual(fixed["layer_stack"]["layers"][2]["in_s"],2)
        self.assertNotIn("flash",plan["layer_stack"]["layers"][2])
        plan["layer_stack"]["layers"].pop()
        with self.assertRaises(ValueError):
            v.correction(plan,self.tl,self.grid)

    def test_flash_accounting(self):
        events = [dict(kind="full_flash",t=i/30,end_t=(i+1)/30) for i in (4,6,14)]
        got = v.flashes(dict(events_v2=events),[dict(events[0],t=5/30,end_t=6/30),events[-1]],30,10)
        self.assertEqual(got["matched"],1)
        self.assertEqual(len(got["extras"]),1)
        self.assertEqual(got["events"][-1]["status"],"unverified")

    def test_duration(self):
        event = dict(kind="full_flash",t=.2,end_t=.3)
        got = v.flashes(dict(events_v2=[event]),[dict(event,end_t=.24)],30,20)
        self.assertEqual(got["events"][0]["status"],"duration_mismatch")
