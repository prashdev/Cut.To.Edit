"""Run the local Windows editing pipeline with generated narration and footage."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

import cv2
import numpy as np
from cuttoedit import auto_edit as ae, env, planstore, server
from layout_motion_smoke import write_video


def exercise(home):
    speech = """Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$s.SetOutputToWaveFile((Join-Path (Get-Location) 'speech.wav'))
$s.Speak('Here are three simple ideas. Save time by planning your next project today.')
$s.Dispose()"""
    subprocess.run(["powershell","-NoProfile","-Command",speech],cwd=home,check=True)
    env.PROJECTS=home/"projects"
    env.HOME=home
    for model in (env.PARAKEET_DIR,env.SEG_MODEL,env.FACE_MODEL):
        dest=home/"models"/model.name
        dest.parent.mkdir(exist_ok=True)
        if model.is_dir():
            shutil.copytree(model,dest)
        else:
            shutil.copy(model,dest)
    background=np.full((960,540,3),36,np.uint8)
    for x,y in np.random.default_rng(7).integers([0,0],[540,960],(500,2)):
        cv2.circle(background,(int(x),int(y)),3,(60,80,110),-1)
    ref=background.copy()
    cv2.putText(ref,"MAKE TIME",(135,640),cv2.FONT_HERSHEY_SIMPLEX,1.35,(255,255,255),3,cv2.LINE_AA)
    write_video(home/"ref.mp4",[ref]*165)
    write_video(home/"silent.mp4",[background]*240)
    raw=home/"raw.mp4"
    subprocess.run([env.ffmpeg(),"-v","error","-i",str(home/"silent.mp4"),"-i",str(home/"speech.wav"),
                    "-c:v","copy","-c:a","aac","-shortest",str(raw)],check=True)
    board=ae.run(server,str(raw),str(home/"ref.mp4"),True,"auto")
    data=json.loads(board[0])
    print(data,flush=True)
    assert data["status"]=="awaiting_approval" and len(board)==3 and not server.JOBS
    pid=data["project_id"]
    d,_=server._project(pid)
    plan=planstore.load(d)
    assert plan["captions"] and plan["big"]
    token=data["storyboard_id"]
    def blocked(fn,*args):
        try:
            fn(*args)
        except Exception as exc:
            assert "storyboard" in str(exc).lower() or "review_auto_edit" in str(exc),exc
            return
        raise AssertionError("Export should be blocked")
    blocked(server.render,pid)
    blocked(ae.export,server,pid,token,False)
    blocked(ae.export,server,pid,"wrong",True)
    server._plan_arg(d,dict(plan,bg_dim=.32),"revision")
    blocked(ae.export,server,pid,token,True)
    reviewed=json.loads(ae.review(server,pid)[0])
    blocked(ae.export,server,pid,token,True)
    assert not server.JOBS
    token=reviewed["storyboard_id"]
    job=json.loads(ae.export(server,pid,token,True))["job_id"]
    blocked(ae.export,server,pid,token,True)
    print("Approval checks passed",flush=True)
    while server.JOBS[job]["stage"] not in ("done","failed"):
        time.sleep(1)
    status=server.JOBS[job]
    assert status["stage"]=="done",status
    cap=cv2.VideoCapture(status["output"])
    assert cap.read()[1].shape[:2]==(1920,1080)
    cap.release()
    print("Verified MP4",status["duration"],flush=True)


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as folder:
        exercise(Path(folder))
