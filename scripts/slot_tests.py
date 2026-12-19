import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

from cuttoedit import planstore as ps, slots


class SlotTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.d = Path(temp.name)
        self.plan = dict(captions=[dict(text="private")], music_file="song.wav",
                         cut_times=[1], layer_stack=dict(version=1, layers=[
                             dict(id=name, start=0, end=10, flash=9, asset="original.mov",
                                  rect=[x,0,.5,1]) for name,x in (("left",0),("right",.5))]))
        ps.save(self.d,self.plan,"base")
        self.policy = slots.configure(self.d,self.plan,["left"])
        self.server = Mock()
        self.server._project.return_value = self.d,dict(duration=2)
        self.server._plan_arg.side_effect = lambda d,p,n: (p,ps.save(d,p,n))

    def trial(self, commit=False):
        return json.loads(slots.run(self.server,"p","repair",1,self.policy["revision"],None,
                                    None,"right",dict(in_s=2),commit,None))

    def test_one_slot_only(self):
        p = slots.repair(self.plan,"right",dict(in_s=2))
        ps.save(self.d,p,"trial")
        self.assertEqual(p["layer_stack"]["layers"][0],self.plan["layer_stack"]["layers"][0])
        self.assertEqual(p["captions"],self.plan["captions"])
        self.assertEqual(p["music_file"],self.plan["music_file"])
        self.assertNotIn("in_s",self.plan["layer_stack"]["layers"][1])

    def test_generic_edits_locked(self):
        for path,v in (("captions[0].text","new"),("music_file","other"),("cut_times[0]",2),
                       ("layer_stack.layers[0].in_s",1),("layer_stack.layers[1].end",12),
                       ("layer_stack.layers[1].flash",4),("layer_stack.layers[1].id","new")):
            with self.subTest(path=path), self.assertRaises(ValueError):
                ps.save(self.d,ps.apply(self.plan,dict(set=path,value=v))[0],"change")
        self.assertEqual(ps.version(self.d),1)

    def test_restore_respects_lock(self):
        ps.save(self.d, slots.repair(self.plan,"right",dict(in_s=1)),"source")
        slots.configure(self.d,ps.load(self.d),["right"])
        with self.assertRaises(ValueError):
            ps.restore(self.d,1)

    def test_transfer_omits_content(self):
        encoded = json.dumps(self.policy)
        for secret in ("private","song.wav","original.mov"):
            self.assertNotIn(secret,encoded)
        target = self.d/"target"
        target.mkdir()
        p = slots.repair(self.plan,"right",dict(asset="new.mov"))
        ps.save(target,p,"base")
        self.assertEqual(slots.configure(target,p,[],self.d)["locks"],["left"])
        self.assertEqual(ps.load(target),p)
        p["layer_stack"]["layers"][1]["end"] += 2
        with self.assertRaises(ValueError):
            slots.configure(target,p,[],self.d)

    def test_unknown_and_bad_source(self):
        for changes in (dict(asset="../other.mp4"),dict(in_s=-1),dict(flash=3),dict(crop=[0,0,2,1])):
            with self.assertRaises(ValueError):
                slots.repair(self.plan,"right",changes)

    def test_preview_and_stale_commit(self):
        with patch.object(slots,"motion",return_value={}):
            self.assertEqual(self.trial()["version"],1)
            self.assertEqual(ps.load(self.d),self.plan)
            self.assertEqual(self.trial(True)["version"],2)
            with self.assertRaises(ValueError):
                self.trial(True)

    def test_concurrent_lock_change(self):
        with patch.object(slots,"motion",side_effect=lambda *args: slots.configure(self.d,self.plan,["right"])):
            with self.assertRaises(ValueError):
                self.trial(True)
        self.assertEqual(ps.version(self.d),1)

    def test_failure_never_saves(self):
        with patch.object(slots,"motion",side_effect=ValueError("missing")):
            with self.assertRaises(ValueError):
                self.trial(True)
        self.assertEqual(ps.version(self.d),1)

    def test_right_panel_reframe(self):
        panel = dict(role="product",start=0,rect=[0,0,400,600],pick=dict(clip=0,first=0,last=4))
        p = dict(layout_source="video",duration=2,panels=[panel,dict(panel,rect=[500,0,400,600])])
        scans=[dict(width=500,height=720,frames=[dict(i=1,t=.1,face=None)])]
        slots.configure(self.d,p,["panel-0"])
        new=slots.repair(p,"panel-1",dict(widen=.8),scans)
        slots.guard(self.d,p,new)
        self.assertEqual(new["panels"][0],panel)
        self.assertEqual(new["panels"][1]["widen"],.8)

    def test_replace_right_source(self):
        left = dict(index=0,role="product",start=0,rect=[0,0,400,600],pick=dict(clip=0,first=0,last=4))
        right = dict(left,index=1,rect=[500,0,400,600])
        p = dict(layout_source="video",duration=2,panels=[left,right])
        scan = dict(width=500,height=720,frames=[dict(i=1,t=.1,face=None)])
        options = [[],[dict(clip=i,first=0,last=4,utility=1) for i in range(2)]]
        with patch.object(slots.composition,"rank",return_value=([],options)):
            new=slots.repair(p,"panel-1",dict(clip=1),[scan,scan])
            self.assertEqual(new["panels"][0],left)
            self.assertEqual(new["panels"][1]["pick"]["clip"],1)
            with self.assertRaises(ValueError):
                slots.repair(p,"panel-1",dict(clip=0),[scan,scan])
            right["locked"]=True
            with self.assertRaises(ValueError):
                slots.repair(p,"panel-1",dict(clip=1),[scan,scan])

    def test_no_policy_preserves_legacy(self):
        (self.d/"plans"/"constraints.json").unlink()
        ps.save(self.d,dict(captions=[]),"legacy")
        self.assertEqual(ps.load(self.d),dict(captions=[]))
