import asyncio
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
from cuttoedit import animation_match as am, auto_edit as ae, caption_layout as layout, motion_match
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

    def test_auto_caption_groups(self):
        for rows in (1,2,3):
            for length in range(rows,21):
                words=[dict(w=f"word{i}.",t0=i*.35,t1=i*.35+.15) for i in range(length)]
                groups=ae.cues(words,10,rows,{})
                self.assertTrue(all(len(c["words"])>=rows for c in groups))
                self.assertEqual([w["w"] for c in groups for w in c["words"]],[w["w"] for w in words])
                self.assertTrue(all(a["t1"]<=b["t0"] for a,b in zip(groups,groups[1:])))

    def test_auto_approval(self):
        d=env.PROJECTS/"test"
        d.mkdir(parents=True)
        (d/"meta.json").write_text('{"source":"raw.mp4","duration":5}')
        (d/"words.json").write_text("[]")
        v=planstore.save(d,dict(captions=[]),"draft")
        def board(*args):
            (d/"choices.json").write_text(json.dumps(dict(storyboard_version=v,storyboard_at=1,style="auto",
                font="template",colors=[],music="none",extras="none",media="none")))
            return ["board","picture"]
        state=dict(project_id="test",checks=[],music="none")
        with patch.object(server,"_storyboard_impl",side_effect=board),patch.object(server,"_queue_render",return_value='{"job_id":"abc"}') as queue:
            token=json.loads(ae.review(server,"test",state)[0])["storyboard_id"]
            with self.assertRaises(ValueError):
                ae.export(server,"test",token,False)
            with self.assertRaises(ValueError):
                ae.export(server,"test","stale",True)
            server.save_choices("test",font="custom")
            with self.assertRaises(ValueError):
                ae.export(server,"test",token,True)
            fresh=json.loads(ae.review(server,"test")[0])["storyboard_id"]
            with self.assertRaises(ValueError):
                ae.export(server,"test",token,True)
            queue.assert_not_called()
            ae.export(server,"test",fresh,True)
            with self.assertRaises(ValueError):
                ae.export(server,"test",fresh,True)
            queue.assert_called_once()

    def test_auto_cut_alignment(self):
        d=self.home/"refs"/self.ids[0]
        (d/"meta.json").write_text('{"duration":8}')
        (d/"cutmap.json").write_text('{"keep":[[0,2],[3,5],[6,8],[9,11]]}')
        (d/"analysis.json").write_text(json.dumps(dict(transitions=dict(list=[
            dict(type="flash",t=2.1),dict(type="dip_to_black",t=2.4),dict(type="cut",t=4),
            dict(type="whip_right",t=5.9)]))))
        state=dict(checks=[],ref_id=self.ids[0])
        with patch.object(am,"workflow",return_value='{"status":"pass"}') as match:
            ae.match_cuts(server,"demo",d,state,8)
        self.assertEqual([c.args[5] for c in match.call_args_list],[2,6])
        self.assertEqual([ls.load(c.args[2])["target"]["transition"]["type"]
                          for c in match.call_args_list],["flash","whip_right"])

    def test_ambiguous_layer(self):
        key=dict(x=0,y=0,angle=.3,scale=1,u=1)
        frame=dict(center=[540,960],radius=50,angle=0,anisotropy=0)
        for sample in (None,frame):
            self.assertEqual(am.score_graphic([sample],[key],1)["status"],"review")
        self.assertIsNone(am.silhouette(np.full((1920,1080,4),255,np.uint8)))

    def test_transition_mapping(self):
        self.assertIsNone(am.transition_spec(server,dict(type="cut")))
        self.assertEqual(am.transition_spec(server,dict(type="mask",dir="from_right",dur=.6)),
                         dict(type="mask",dir="from_right",dur=.3))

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
