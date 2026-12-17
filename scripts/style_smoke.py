"""Exercise the actual study engine, preview renderer and reversible plan update on generated media."""
import json
import os
from pathlib import Path
import shutil
import tempfile
import cv2
import numpy as np
from cuttoedit import server as s, env, learned_style as ls, planstore

with tempfile.TemporaryDirectory() as tmp:
    home = Path(tmp)
    for path in (env.SEG_MODEL,env.FACE_MODEL):
        if path.exists():
            (home/"models").mkdir(exist_ok=True)
            shutil.copy(path,home/"models")
    os.environ["CUTTOEDIT_HOME"] = str(home)
    env.HOME = home
    env.PROJECTS = home/"projects"
    d = env.PROJECTS/"demo"
    d.mkdir(parents=True)
    (d/"meta.json").write_text('{"duration": 5}')
    (d/"words.json").write_text("[]")
    for name in ("cut","reference"):
        video=cv2.VideoWriter(str(d/f"{name}.mp4"),cv2.VideoWriter_fourcc(*"mp4v"),30,(540,960))
        for n in range(150):
            im=np.full((960,540,3),35,np.uint8)
            if name=="reference":
                cv2.putText(im,"TEST WORDS",(135,666),cv2.FONT_HERSHEY_SIMPLEX,1.05,(255,255,255),2,cv2.LINE_AA)
            video.write(im)
        video.release()
    rid, result, short = s._study(d/"reference.mp4")
    assert "line_samples" not in short["text"]
    print(ls.bands(result),flush=True)
    profile=ls.learn(s,"Demo",[rid],.68,"")
    assert profile["status"]=="learned", str(profile)[:400]
    print(profile["target"],flush=True)
    pid=profile["profile_id"]
    ranking=json.loads(ls.match(s,rid,0,[.23,.66,.67,.71],"TEST WORDS"))
    assert len(ranking["candidates"]) >= 2
    print(ranking,flush=True)
    plan={"captions":[dict(t0=i,t1=i+1,text="TEST WORDS",y=1350) for i in range(4)], "text_shift_y":75}
    planstore.save(d,plan,"initial")
    response=json.loads(ls.workflow(s,"demo",pid,None,"apply",1,True))
    print(json.dumps(response),flush=True)
    assert response["committed"] and response["status"]=="pass"
    assert response["plan_version"]==2
    assert planstore.load(d)["learned_profile"]==pid
    assert json.loads(ls.workflow(s,"demo",pid,None,"check",None,False))["status"]=="pass"
    assert planstore.restore(d,1)[0]==plan
