import asyncio
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
from cuttoedit import caption_layout as layout, motion_match
from cuttoedit.engine import motion_style as motion

from cuttoedit import env, server, learned_style as ls, planstore


def frame(y=.7, h=.03):
    return dict(height=h,y=y,low_contrast=False)


class Learning(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name)
        ctx=patch.multiple(env,HOME=self.home, PROJECTS=self.home/"projects")
        ctx.start()
        self.addCleanup(ctx.stop)
        self.ids=["a1234567","b1234567"]
        for rid in self.ids:
            d=self.home/"refs"/rid
            d.mkdir(parents=True)
            (d/"meta.json").write_text('{"stills":[]}')
            self.write(rid,.7)

    def write(self, rid, y):
        (self.home/"refs"/rid/"analysis.json").write_text(json.dumps({
            "text":{"line_samples":[[t,y,.03,.4] for t in range(5)]}}))

    def profile(self):
        return ls.learn(server,"sample",self.ids,None,"")

    def test_roundtrip(self):
        p=self.profile()
        self.assertEqual(ls.load(p["profile_id"])["target"],{"height":.03,"y":.7})

    def test_mismatch(self):
        self.write(self.ids[0],.5)
        self.assertEqual(self.profile()["status"],"review")
        self.assertFalse(ls.directory().exists())

    def test_ambiguous(self):
        self.write(self.ids[0],.2)
        self.assertEqual(ls.learn(server,"high",self.ids[:1],None,"")["status"],"review")
        self.assertEqual(ls.learn(server,"high",self.ids[:1],.2,"")["status"],"learned")

    def test_reject_bad_id(self):
        with self.assertRaises(ValueError):
            ls.load("../anything")

    def test_review(self):
        for bad in [{"issue":"missing"},frame(.98),frame(h=.01),dict(frame(),low_contrast=True)]:
            self.assertEqual(ls.evaluate([frame(),frame(),bad] if "issue" in bad or bad.get("low_contrast") else [bad]*3,frame())["status"],"review")

    def test_commit_guards(self):
        pid=self.profile()["profile_id"]
        d=env.PROJECTS/"demo"
        d.mkdir(parents=True)
        (d/"words.json").write_text("[]")
        (d/"meta.json").write_text('{"duration":5}')
        planstore.save(d,{"text_scale":1},"test")
        def run(commit=True):
            return json.loads(ls.workflow(server,"demo",pid,[1,2,3],"correct",1,commit))
        with patch.object(ls,"render_check",return_value=dict(status="adjust",scale_ratio=1.1,shift_px=20,worst=2)):
            self.assertFalse(run()["committed"])
        with patch.object(ls,"render_check",side_effect=[dict(status="adjust",scale_ratio=1.1,shift_px=20,worst=2),dict(status="pass",worst=.3)]):
            self.assertFalse(run(False)["committed"])
        self.assertEqual(planstore.version(d),1)
        def change(*args):
            planstore.save(d,{"text_scale":1.3},"another editor")
            return dict(status="pass",worst=.2)
        with patch.object(ls,"render_check",side_effect=change):
            with self.assertRaisesRegex(ValueError,"changed"):
                run()
        with self.assertRaisesRegex(ValueError,"changed"):
            run()
        self.assertEqual(planstore.load(d)["text_scale"],1.3)

    def test_concurrent_rows_only(self):
        def detect(samples):
            return layout.layouts({"text":{"line_samples":samples}})
        first=[[i,.55,.03,.4] for i in range(5)]
        second=[[i,.62,.04,.3] for i in range(5)]
        self.assertEqual(detect(first+[[t+10,*rest] for t,*rest in second]),[])
        group=layout.select(detect(first+second),2,None)
        self.assertEqual(group["samples"],5)
        self.assertEqual(layout.select(detect(first+second),3,None),None)

    def test_three_rows_and_separation(self):
        target=[frame(.52),frame(.61),frame(.70)]
        def score(items):
            return layout.evaluate([dict(lines=items) for _ in range(3)],target)
        self.assertEqual(score(target)["status"],"pass")
        self.assertEqual(score(target[:2])["status"],"review")
        self.assertEqual(score([target[0],frame(.551),target[2]])["status"],"review")
        self.assertEqual(score([target[0],dict(target[1],low_contrast=True),target[2]])["status"],"review")
        moved=score([frame(.54),frame(.60),frame(.70,.025)])
        self.assertEqual(moved["status"],"adjust")
        self.assertEqual([a["shift_px"] for a in moved["adjustments"]],[-38,19,0])

    def test_ink_and_clipping(self):
        ink=np.zeros((640,360,4),np.uint8)
        ink[200:220,60:300,:]=255
        ink[250:273,90:270,:]=255
        frame=ink[:,:,:3].copy()
        self.assertEqual(len(ls.measure(ink,frame,2)["lines"]),2)
        self.assertIn("issue",ls.measure(ink,frame,1))
        ink[250:273,:10]=255
        self.assertIn("issue",ls.measure(ink,frame,2))

    def test_motion_crop_and_interpolation(self):
        self.assertIsNone(motion.make_path([[.6,0,0]],4))
        self.assertIsNone(motion.make_path([[0,.4,0]],4))
        p=motion.make_path([[-.06,.02,-.03],[.03,-.01,.01]],6)
        self.assertLess(p[1]["z"],p[0]["z"])
        self.assertGreater(p[1]["x"],p[0]["x"])
        self.assertAlmostEqual(motion.at(p,1.5)["y"],(p[0]["y"]+p[1]["y"])/2)

    def test_no_tracking(self):
        blank=np.zeros((640,360,3),np.uint8)
        self.assertIsNone(motion.travel(blank,blank))
        self.assertIsNone(motion.signature([[.1,.01,0,0]],4,1))
        self.assertEqual(motion_match.learn(server,"test",self.ids,2)["status"],"review")

    def test_conflicting_camera_profiles(self):
        for rid,velocity in zip(self.ids,[-.04,.04]):
            (self.home/"refs"/rid/"analysis.json").write_text(json.dumps({
                "duration_s":4,"camera":{"travel_samples":[[i/8,velocity,0,0] for i in range(8)]}}))
        self.assertEqual(motion_match.learn(server,"test",self.ids,1)["status"],"review")
        pid=motion_match.learn(server,"test",self.ids[:1],1)["profile_id"]
        self.assertEqual(ls.load(pid)["target"]["steps"],[[-.16,0,0]])

    def test_manifest(self):
        async def compare():
            manifest=json.loads((Path(__file__).resolve().parents[1]/"bundle/manifest.json").read_text(encoding="utf8"))
            tools=await server.mcp.list_tools()
            self.assertEqual({t.name for t in tools},{t["name"] for t in manifest["tools"]})
            for prompt in manifest["prompts"]:
                r=await server.mcp.get_prompt(prompt["name"])
                self.assertEqual(r.messages[0].content.text,prompt["text"])
        asyncio.run(compare())


if __name__=="__main__":
    unittest.main()
