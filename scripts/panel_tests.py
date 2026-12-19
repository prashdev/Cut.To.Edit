"""Comparison tracking, render and review regressions."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np

from cuttoedit import director
from cuttoedit.engine import composition as c, panel_motion as motion


def comparison(i, ambiguous=False):
    im = np.zeros((640, 360, 3), np.uint8)
    split = 180 + min(60, max(0, i-30)*3)
    a, b = (30, 45, 230), (230, 45, 30)
    if ambiguous:
        b = a
    if i >= 20:
        a, b = b, a
    im[80:560, 10:split-5] = a
    im[80:560, split+5:350] = b
    return im


def fixture(dest):
    writer = cv2.VideoWriter(str(dest), cv2.VideoWriter_fourcc(*"mp4v"), 30, (360,640))
    try:
        for i in range(75):
            writer.write(comparison(i))
    finally:
        writer.release()


class Panels(unittest.TestCase):
    def test_swap_expand_and_export_geometry(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/"ref.mp4"
            fixture(path)
            with patch.object(c, "face", return_value=None):
                info = c.read_reference(None, path, None, ["product", "detail"], None, True)
                static = c.read_reference(None, path, None, None, None)
            self.assertNotIn("rect_track", static["panels"][0])
            a,b = info["panels"]
            self.assertLess(motion.at(a,19,75)[0], motion.at(b,19,75)[0])
            self.assertGreater(motion.at(a,20,75)[0], motion.at(b,20,75)[0])
            widths = [motion.at(b,n,75)[2] for n in (30,40,50)]
            self.assertTrue(widths[0] < widths[1] < widths[2])
            for i,p in enumerate((a,b)):
                p.update(pick=dict(clip=i), keys=[[0,10+175*i,80,165,480],[15,10+175*i,80,165,480]])
            ids = [60, 19, 20, 40, 60]
            images = list(c.compose([path,path],[a,b],75,ids))
            np.testing.assert_array_equal(images[0],images[-1])
            for n,im in zip(ids,images):
                for p,channel in ((a,2),(b,0)):
                    x,y,w,h = motion.at(p,n,75)
                    self.assertEqual(im[y+h//2,x+w//2].argmax(),channel)
            report = c.audit(None,[a,b],75,zip(ids,images))
            self.assertEqual(report["panels"][0]["placements"][2], [20,motion.at(a,20,75)])
            self.assertEqual(report["panels"][1]["failed"],0)
            self.assertTrue({19,20,21}.issubset(director.indices(75,[a,b])))
            b["panel_id"] = a["panel_id"]
            with self.assertRaises(ValueError):
                motion.validate([a,b])

    def test_product_fit_preserves_whole_frame(self):
        scan = dict(width=1280, height=720, frames=[dict(i=0, t=0., face=None)])
        panel = dict(rect=[0,0,350,1200], role="product", rect_track=[{}])
        keys = c.track(scan,panel,dict(first=0,last=0))
        self.assertEqual(keys,[[0,0,0,1280,720]])

    def test_indistinguishable(self):
        with self.assertRaisesRegex(ValueError,"Ambiguous"):
            motion.measure([(n/5,comparison(n,True)) for n in range(5)],c.rectangles)

    def test_grid_is_not_pair(self):
        with self.assertRaisesRegex(ValueError,"two visible"):
            motion.measure([(0,np.full((640,360,3),90,np.uint8))],c.rectangles)

    def test_collapsed_track(self):
        with self.assertRaises(ValueError):
            motion.validate([dict(rect_track=[]),dict(rect_track=[])])

    def test_preserve_existing_auto_route_arguments(self):
        with patch.object(director,"index",return_value=("id",None,None,None)), patch.object(director,"start") as start:
            director.run(None, [], "ref", None, None, "none", None, [], "measured")
            start.assert_called_once_with(None,"id","ref",None,None,[], "none",None,"measured")
