"""Render and remeasure two- and three-row captions on disposable project timelines."""
import json
import os
import shutil
import tempfile
import sys
from pathlib import Path

import cv2
import numpy as np

from cuttoedit import env, learned_style as ls, motion_match as mm, planstore, server


def write_video(path, frames):
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"),30,(540,960))
    assert writer.isOpened()
    for image in frames:
        writer.write(image)
    writer.release()


def captions(d, count, style="lit"):
    image = np.full((960,540,3),32,np.uint8)
    for i, word in enumerate(["GOOD WORK","MORE TIME","NEXT STEP"][:count]):
        cv2.putText(image,word,(140,540+i*80),cv2.FONT_HERSHEY_SIMPLEX,
                    1.05 if i==0 else 1.3,(255,255,255),2,cv2.LINE_AA)
    write_video(d/"reference.mp4",[image]*120)
    rid,_,_=server._study(d/"reference.mp4")
    learned=ls.learn(server,"Stack",[rid],None,"",count)
    assert learned["status"]=="learned", learned
    pid=learned["profile_id"]
    print("learned", learned["target"],flush=True)
    plan={"caption_style":style,"captions":[dict(t0=i,t1=i+1,text="GOOD WORK MORE TIME NEXT STEP") for i in range(4)],
          "caption_rows":[dict(center=1100+i*160,size=52) for i in range(count)]}
    v=planstore.save(d,plan,"initial")
    result=json.loads(ls.workflow(server,"test",pid,[.75,1.75,2.75],"correct",v,True))
    print("correction",result["status"],result.get("proposed"),flush=True)
    assert result["committed"] and len(result["checks"])>=2, result
    again=json.loads(ls.workflow(server,"test",pid,[1.78,2.78,3.78],"check",None,False))
    assert again["status"]=="pass", again
    assert planstore.restore(d,v)[0]==plan


def motion(d):
    rng=np.random.default_rng(34)
    image=np.full((960,540,3),65,np.uint8)
    for x,y in rng.integers([0,0],[540,960],(600,2)):
        cv2.circle(image,(int(x),int(y)),6,(230,180,220),-1)
    def frames(amount):
        for i in range(120):
            u=i/120
            m=cv2.getRotationMatrix2D((270,480),0,1+amount*.12*u)
            m[0,2]+=amount*20*u
            yield cv2.warpAffine(image,m,(540,960),borderMode=cv2.BORDER_REFLECT)
    write_video(d/"reference.mp4",frames(1))
    write_video(d/"cut.mp4",frames(.25))
    rid,_,_=server._study(d/"reference.mp4")
    learned=mm.learn(server,"Slow push",[rid],2)
    print(learned,flush=True)
    assert learned["status"]=="learned"
    assert all(z>.03 and dx>.009 for z,dx,dy in learned["target"]["steps"])
    pid=learned["profile_id"]
    plan={"camera":{"drift":0,"sway":0}}
    version=planstore.save(d,plan,"original")
    def run(action,commit=False):
        return json.loads(mm.workflow(server,"test",pid,action,None,planstore.version(d),commit))
    trial=run("apply")
    print(trial,flush=True)
    assert trial["status"]=="pass" and not trial["committed"] and planstore.version(d)==version
    saved=run("apply",True)
    assert saved["committed"] and len(saved["checks"])>=2,saved
    assert run("check")["status"]=="pass"
    assert run("correct")["status"]=="pass"
    assert planstore.restore(d,version)[0]==plan


def main():
    with tempfile.TemporaryDirectory() as tmp:
        home=Path(tmp)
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
        write_video(d/"cut.mp4",[np.full((960,540,3),35,np.uint8)]*120)
        if "styled" in sys.argv:
            captions(d,2,"pop")
            return
        if "motion" not in sys.argv:
            captions(d,2)
            captions(d,3)
        if "captions" not in sys.argv:
            motion(d)


if __name__=="__main__":
    main()
