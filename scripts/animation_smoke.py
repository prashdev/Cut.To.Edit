"""Render and measure generated animation on a disposable project."""
import json
import os
import shutil
import tempfile
from pathlib import Path

import cv2
import numpy as np
from layout_motion_smoke import write_video
from cuttoedit import animation_match as am, env, learned_style as ls, planstore, server


def frames():
    image=np.full((960,540,3),38,np.uint8)
    image[365:435,135:265]=np.random.default_rng(7).integers(20,250,(70,130,3),dtype=np.uint8)
    for i in range(120):
        u=i/90
        transform=cv2.getRotationMatrix2D((200,400),12*u,1+.2*u)
        transform[:,2]+=[54*u,25*u]
        yield cv2.warpAffine(image,transform,(540,960),borderMode=cv2.BORDER_REPLICATE)


def exercise(home):
    for path in (env.SEG_MODEL,env.FACE_MODEL):
        if path.exists():
            (home/"models").mkdir(exist_ok=True)
            shutil.copy(path,home/"models")
    os.environ["CUTTOEDIT_HOME"]=str(home)
    env.HOME=home
    env.PROJECTS=home/"projects"
    d=env.PROJECTS/"test"
    d.mkdir(parents=True)
    (d/"words.json").write_text("[]")
    (d/"meta.json").write_text('{"duration":4}')
    write_video(d/"cut.mp4",frames())
    ref=home/"refs"/"12345678"
    ref.mkdir(parents=True)
    (ref/"meta.json").write_text(json.dumps(dict(source=str(d/"cut.mp4"))))
    learned=json.loads(am.learn_graphic(server,"move","12345678",0,3,[.25,.38,.49,.45]))
    key=learned["target"]["keys"][-1]
    print(key,flush=True)
    assert abs(key["x"]-.1)<.01 and abs(key["angle"]+.21)<.025 and abs(key["scale"]-1.2)<.025
    plan=dict(overlays=[dict(t0=0,t1=4,html='<div class="abs" style="left:320px;top:800px;width:220px;height:80px;background:red;transform:translateX(calc(20px * var(--p)))"></div>')],
              big=[dict(word="TITLE",t0=0,t1=4,y=650)])
    v=planstore.save(d,plan,"initial")
    spec=am.transition_spec(server,dict(type="flash"))
    flash=ls.save_profile(dict(kind="transition",name="flash",target=dict(transition=spec)))
    for track,profile in [("overlays",learned),("big",learned),("transitions",flash)]:
        for action in ("apply","check"):
            at=2 if track=="transitions" and action=="apply" else None
            result=json.loads(am.workflow(server,"test",profile["profile_id"],track,0,at,None,action,action=="apply",v))
            print(track,action,result["status"],flush=True)
            assert result["status"]=="pass",result["checks"][-1]
            assert result["committed"]==(action=="apply")
            v=result["plan_version"]
    changed=planstore.load(d)
    changed["overlays"][0]["motion_keys"][-1]["x"]+=72
    v=planstore.save(d,changed,"edit")
    for action,expected in [("check","adjust"),("correct","pass")]:
        result=json.loads(am.workflow(server,"test",learned["profile_id"],"overlays",0,None,None,action,action=="correct",v))
        assert result["status"]==expected and result["committed"]==(action=="correct"),result
        print(action,expected,flush=True)
    v=result["plan_version"]
    conflict=json.loads(am.workflow(server,"test",flash["profile_id"],"transitions",0,2.08,None,"apply",True,v))
    assert conflict["status"]=="review" and not conflict["committed"] and planstore.version(d)==v
    assert planstore.restore(d,1)[0]==plan


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp:
        exercise(Path(tmp))
