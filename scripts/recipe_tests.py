import json
import tempfile
import unittest
from pathlib import Path
from cuttoedit import recipes as r


class Recipes(unittest.TestCase):
    def setUp(self):
        self.plan = dict(layer_stack=dict(version=1,layers=[
            dict(id="right", group="hook", asset="secret.mp4", in_s=3, start=10,end=20,
                 keys=[dict(frame=13,opacity=.4)],flash=19),
            dict(id="left",group="hook",start=10,end=18,flash=17)]))
        self.recipe = r.extract(self.plan,"hook")

    def test_portability(self):
        self.assertNotIn("secret",json.dumps(self.recipe))
        self.assertEqual(self.recipe["steps"][1]["keys"][0]["frame"],3)
        self.assertEqual(r.bind(self.plan,"hook",self.recipe,30),self.plan)

    def test_keep_target(self):
        self.plan["layer_stack"]["layers"][0]["asset"]="new.mov"
        self.recipe["steps"][1]["opacity"]=.5
        changed=r.bind(self.plan,"hook",self.recipe,30)
        self.assertEqual(changed["layer_stack"]["layers"][0]["asset"],"new.mov")
        self.assertNotIn("opacity",self.plan["layer_stack"]["layers"][0])

    def test_reject_payload(self):
        for field in ("asset","path","code","id","in_s","group"):
            self.recipe["steps"][0][field]="bad"
            with self.assertRaises(ValueError):
                r.validate(self.recipe)
            del self.recipe["steps"][0][field]

    def test_interval(self):
        with self.assertRaises(ValueError):
            r.bind(self.plan,"hook",self.recipe,19)
        self.recipe["steps"][1]["end"]=43
        with self.assertRaises(ValueError):
            r.validate(self.recipe)

    def test_search(self):
        with tempfile.TemporaryDirectory() as d:
            key=r.digest(self.recipe)
            path=Path(d)/(key+".json")
            path.write_text(json.dumps(dict(id=key,recipe=self.recipe)))
            self.assertTrue(r.search(Path(d),self.recipe)[0]["same_order"])
            path.write_text("{}")
            self.assertEqual(r.search(Path(d),self.recipe),[])

    def test_mismatch(self):
        self.recipe["steps"].pop()
        with self.assertRaises(ValueError):
            r.bind(self.plan,"hook",self.recipe,30)
