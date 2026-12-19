import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from cuttoedit import reference_gate as gate, planstore as ps
from cuttoedit.engine import verification as v


class Gate(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.d=Path(temp.name)
        self.server=Mock()
        self.plan=dict(remake_of="abc",layer_stack=dict(version=1,layers=[
            dict(id="a",start=0,end=1)]))
        ps.save(self.d,self.plan,"initial")
        self.server._plan_arg.return_value=self.plan,1
        self.server._project.return_value=self.d,dict(duration=2)
        self.server._prepare_plan.return_value=self.plan,[]
        self.server._choices.return_value=dict(storyboard_full_at=1,storyboard_at=1,
                                                storyboard_version=1,layer_hashes={})
        for name,data in (("words",[]),("plan_storyboard",self.plan),("meta",dict(duration=2))):
            (self.d/(name+".json")).write_text(json.dumps(data))
        self.stage=self.d/"stage.mp4"
        self.output=self.d/"output.mp4"
        self.output.write_bytes(b"original")
        self.stage.write_bytes(b"new")
        self.data=dict(status="ready",grids={"g":"verified"},reference="abc",targets=1)
        self.report=dict(grids={"g":dict(status="verified")},extra_grids=[],
                         clock=dict(fps=[30,1],frames=60),full_flashes=dict(matched=0,extras=[]))

    def test_default_off(self):
        self.assertIsNone(gate.check(self.server,self.d,{}))
        self.server._choices.assert_not_called()

    def test_blocked_and_disable(self):
        gate.write(self.d,dict(status="blocked"))
        with self.assertRaises(ValueError):
            gate.check(self.server,self.d,self.plan)
        gate.preflight(self.server,"project","disable",1)
        self.assertFalse(gate.state(self.d).exists())

    def test_stale(self):
        with patch.object(gate.layers,"fingerprints",return_value={}),patch.object(gate,"study",return_value={}):
            self.data["snapshot"]=gate.snapshot(self.server,self.d,self.plan,{})
            gate.write(self.d,self.data)
            self.assertEqual(gate.check(self.server,self.d,self.plan),self.data)
            (self.d/"song.wav").write_bytes(b"new")
            with self.assertRaises(ValueError):
                gate.check(self.server,self.d,self.plan)

    def publish(self,valid=True):
        job={}
        with patch.object(gate,"study",return_value={}),patch.object(v,"inspect_file",return_value=self.report),patch.object(gate,"check",return_value=self.data if valid else None):
            gate.publish(self.server,self.d,self.data,self.stage,self.output,job)
        return job

    def test_preserve_previous_file(self):
        self.report["grids"]["g"]["status"]="mismatch"
        with self.assertRaises(ValueError):
            self.publish()
        self.assertEqual(self.output.read_bytes(),b"original")

    def test_truncated(self):
        self.report["clock"]["frames"]=30
        with self.assertRaises(ValueError):
            self.publish()
        self.assertEqual(self.output.read_bytes(),b"original")

    def test_approval_changed(self):
        with self.assertRaises(ValueError):
            self.publish(False)
        self.assertEqual(self.output.read_bytes(),b"original")

    def test_publish_with_advisory(self):
        job=self.publish()
        self.assertEqual(self.output.read_bytes(),b"new")
        self.assertTrue(job["warnings"])

    def test_flash_trial(self):
        ref=dict(events_v2=[dict(kind="full_flash",frame=9,end_frame=10,t=.3,end_t=.333)])
        plan=dict(fx=[dict(type="pulse",t0=.6)])
        trial=v.flash_proposal(ref,plan,60)
        candidate,_=ps.apply(plan,[trial["operation"]])
        self.assertEqual(candidate["fx"][0],plan["fx"][0])
        self.assertEqual(v.flashes(ref,candidate["fx"],30,60,planned_fx=True)["matched"],1)
        self.assertEqual(v.flash_proposal(ref,plan,8)["status"],"review")
