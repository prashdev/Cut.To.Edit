"""Compositor, source lifetime, and reference compilation tests. No model downloads."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np

from cuttoedit import server
from cuttoedit.engine import layers, regional
from scripts.regional_tests import analyze, reveal


def timeline():
    tl = {"shots": [dict(i=0,t0=0,t1=.4,d=.4), {"i":1,"t0":.4,"t1":2,"d":1.6,"in":"blend"},
                    {"i":2,"t0":2,"t1":4,"d":2,"in":"cut"}]}
    regional.attach(tl, analyze(reveal(3, 3, [0,1,2,5,8,7,6,3,4]), fps=23.976))
    return tl


class LayerTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.d = Path(folder.name)
        (self.d/"media").mkdir()
        self.project = self.d/"cut.mp4"
        self.project.write_bytes(b"test")
        self.base = np.zeros((96, 96, 3), np.float32)
        self.red = dict(id="red", asset="red.png", start=0, end=4)
        for name, color in [("red",(0,0,255)),("blue",(255,0,0))]:
            cv2.imwrite(str(self.d/"media"/(name+".png")), np.full((24,24,3),color,np.uint8))

    def render(self, *items, frame=0):
        with layers.Compositor(dict(version=1, layers=list(items)), self.project) as compositor:
            return compositor.render(self.base, frame)

    def test_disabled_is_identity(self):
        self.assertIs(self.render(self.red,frame=4), self.base)
        self.assertIs(self.render(dict(self.red,start=1)), self.base)

    def test_z_order_and_opacity(self):
        blue = dict(self.red,id="blue",asset="blue.png",opacity=.5,z=2)
        result = self.render(blue,self.red)
        np.testing.assert_allclose(result[20,20],[.5,0,.5])
        self.assertFalse(self.base.any())

    def test_rotation_mask_and_keyframes(self):
        item = dict(self.red,rect=[0,0,.5,.5],mask="ellipse",keys=[
            dict(frame=2,rect=[.5,.5,.5,.5],rotation=90,opacity=.5)])
        result = self.render(item,frame=1)
        self.assertAlmostEqual(result[48,48,2],.75)
        self.assertEqual(result[24,24,2],0)
        self.assertEqual(result[90,90,2],0)

    def test_crop_and_source_alpha(self):
        tile = np.zeros((30,60,4),np.uint8)
        tile[:,30:] = (255,0,0,128)
        cv2.imwrite(str(self.d/"media"/"a.png"), tile)
        item = dict(self.red,asset="a.png",crop=[.5,0,.5,1])
        self.assertAlmostEqual(self.render(item)[12,20,0],128/255)

    def test_negative_coordinates_clip(self):
        result = self.render(dict(self.red,rect=[-.5,-.5,1,1]))
        self.assertEqual(result[:,:,2].sum(),48*48)

    def test_validation(self):
        for params in [dict(asset="../clip.mp4"),dict(asset="https://test/x.mp4"),
                       dict(start=4),dict(end=2,flash=2),dict(keys=[dict(frame=-1)]),
                       dict(speed=-1),dict(opacity=float("nan")),dict(mask="unknown"),
                       dict(crop=[.5,.5,1,1])]:
            with self.subTest(params=params), self.assertRaises(ValueError):
                self.render(dict(self.red,**params))
        with self.assertRaises(ValueError):
            self.render(self.red,self.red)

    def test_source_changes_require_review(self):
        stack = dict(version=1,layers=[self.red])
        old = layers.fingerprints(stack,self.d)
        (self.d/"media"/"red.png").write_bytes(b"replacement")
        (self.d/"words.json").write_text("[]")
        with patch.object(server,"_choices",return_value={"layer_hashes":old}), patch.object(server,"_todo",return_value=[]):
            result = server._queue_render(self.d,{},dict(layer_stack=stack),None,"none",None)
        self.assertIn("NOT RENDERED",result)

    def test_random_access_video_and_speed(self):
        path = self.d/"media"/"clip.mp4"
        writer = cv2.VideoWriter(str(path),cv2.VideoWriter_fourcc(*"mp4v"),30,(96,96))
        for i in range(12):
            writer.write(np.full((96,96,3),i*20,np.uint8))
        writer.release()
        item = dict(self.red,asset="clip.mp4",speed=2,in_s=1/30)
        with layers.Compositor(dict(version=1,layers=[item]),self.project) as c:
            seq = [c.render(self.base,i) for i in range(4)]
            self.assertGreater(seq[3].mean(),.5)
            for i in (2,0,3):
                np.testing.assert_array_equal(c.render(self.base,i),seq[i])
            c.render(self.base,4)
            self.assertFalse(c.readers)

    def test_complete_reveal_and_seamless_background(self):
        source = dict(asset="red.png")
        stack = layers.grid_stack(timeline(),[source],23.976)
        with layers.Compositor(stack,self.project,23.976) as c:
            for i in range(18):
                base = np.full_like(self.base, i/40)
                result = c.render(base,i)
                for item in stack["layers"]:
                    index = int(item["id"].split("-")[-1])
                    pixel = result[index//3*32+15,index%3*32+15]
                    if i == item["flash"]:
                        self.assertGreater(pixel.mean(),.6)
                    elif i >= item["end"]:
                        np.testing.assert_allclose(pixel, i/40)
                    else:
                        np.testing.assert_array_equal(pixel,[0,0,1])
            self.assertIs(result,base)

    def test_timing_mapping_and_conflicts(self):
        stack = layers.grid_stack(timeline(),[{}],30)
        self.assertEqual([item["flash"] for item in stack["layers"]],[0,3,5,8,10,13,15,18,20])
        self.assertEqual(stack["layers"][-1]["end"],21)
        with self.assertRaises(ValueError):
            layers.grid_stack(timeline(),[{}],5)

    def test_planning_preserves_original_evidence(self):
        tl = timeline()
        snapshot = copy.deepcopy(tl)
        plan = layers.montage_timeline(tl)
        self.assertEqual([item["d"] for item in plan["shots"]],[2,2])
        self.assertEqual(tl,snapshot)
        tl["shots"][1]["in"]="cut"
        with self.assertRaises(ValueError):
            layers.montage_timeline(tl)

    def test_different_shots_and_storyboard(self):
        stack = layers.montage_stack(timeline(),list(range(1,10)),10)
        self.assertEqual(len(set(int(i["in_s"]) for i in stack["layers"])),9)
        beats=server._beats(dict(layer_stack=stack),[],12)
        self.assertEqual([round(t*30) for t,label,_,_ in beats if label=="Layer preview"],[0,10,20])

    def test_skip_camera_setup_and_keep_stable_shots(self):
        stack = layers.montage_stack(timeline(), list(range(1,11)), 11,
                                     slots=[{"in": 0}] + [{"in": 1}]*10)
        self.assertTrue(all(item["in_s"] >= 1 for item in stack["layers"]))

    def test_opt_in_local_route(self):
        from unittest.mock import Mock
        from cuttoedit import auto_edit, director
        service = Mock()
        service._study.return_value = ("ref", {"timeline":timeline(), "speech":{"talking_share":1}}, {})
        service._remake_impl.return_value = json.dumps(dict(project_id="test", plan_base={}, self_check={}))
        service._project.return_value = (self.d, {})
        service._resolve_video.return_value = self.project
        with patch.object(director, "layout", return_value=({"panels":[{},{}]}, self.project, None)), \
             patch.object(auto_edit, "review", return_value="board"):
            result = auto_edit.reference_edit(service,"clip","ref",True,"none",None,None,None,None,True)
        self.assertEqual(result,"board")
        self.assertTrue(service._remake_impl.call_args.kwargs["layered_grids"])
        self.assertEqual(service._remake_impl.call_args.kwargs["music"],"none")

    def test_compiled_stack_changes_require_approval(self):
        from cuttoedit import auto_edit, planstore
        (self.d/"words.json").write_text("[]")
        plan = {"layer_stack": layers.grid_stack(timeline(),[{}])}
        planstore.save(self.d,plan,"grid")
        before = auto_edit.fingerprint(server,self.d)
        plan["layer_stack"]["layers"][0]["opacity"] = .7
        planstore.save(self.d,plan,"change")
        self.assertNotEqual(before,auto_edit.fingerprint(server,self.d))
