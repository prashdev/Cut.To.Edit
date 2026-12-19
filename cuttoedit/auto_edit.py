"""Build, measure and review a reference-led edit before explicit export."""
import hashlib
import html
import json
import threading
import uuid
from pathlib import Path

from cuttoedit.engine import regional
from cuttoedit import animation_match as am, caption_layout, learned_style as ls, motion_match as mm, planstore

_LOCK = threading.Lock()


def save(d,state):
    tmp=d/"automatic.tmp"
    tmp.write_text(json.dumps(state,allow_nan=False))
    tmp.replace(d/"automatic.json")


def load(d):
    if not (d/"automatic.json").exists():
        raise ValueError("Use auto_edit to start an automatic project")
    return ls.read(d/"automatic.json")


def cues(words,duration,rows,target):
    groups=[]
    current=[]
    for i,w in enumerate(words):
        current.append(w)
        next_word=words[i+1] if i+1<len(words) else None
        if next_word and (len(current)<rows or len(words)-i-1<rows):
            continue
        if (not next_word or len(current)>=max(4,rows*3) or
            w["w"].endswith((".","!","?",",")) or next_word["t0"]-w["t1"]>.25 or
            next_word["t0"]-current[0]["t0"]>2.2 or
            sum(len(x["w"])+1 for x in current+[next_word])>23*rows):
            groups.append(current)
            current=[]
    result=[]
    for i,group in enumerate(groups):
        end=groups[i+1][0]["t0"] if i+1<len(groups) else duration
        end=min(end,max(group[-1]["t0"]+.35,group[-1]["t1"]+.25))
        tokens=[dict(w=w["w"],t=w["t0"]) for w in group]
        max(tokens,key=lambda x:len(x["w"]))["hl"]=True
        result.append(dict(t0=group[0]["t0"],t1=end,words=tokens,lines=1,
                           y=round(1920*target.get("y",.71)),size=round(2450*target.get("height",.028))))
    return result


def sample(plan,duration):
    times=set()
    for cue in plan.get("captions",[]):
        start=max([cue["t0"]]+[w.get("t",cue["t0"]) for w in cue.get("words",[])])+.14
        end=min(duration, cue["t1"])-.14
        if end<start:
            continue
        for t in (start,(start+end)/2,end):
            t=round(t*30)/30
            if not any(c["t0"]<=t<=c["t1"] for c in plan.get("cards",[])):
                times.add(t)
    times=sorted(times)
    if len(times)<=6:
        return times
    return [times[round(i*(len(times)-1)/5)] for i in range(6)]


def caption_profile(server,rid,study,words,notes):
    groups=caption_layout.layouts(study)
    for count in (3,2,1):
        if count>len(words):
            continue
        if count>1:
            pick=caption_layout.select(groups,count,None)
            if not pick or pick["y"]<.35:
                continue
        learned=ls.learn(server,"Auto captions "+rid,[rid],None,"",count)
        if learned["status"]=="learned":
            return learned,count
    notes.append("No stable subtitle band. Using a lower caption layout and checking it against default geometry.")
    return ls.save_profile(dict(name="Default captions "+rid,schema=1,target=dict(y=.71,height=.028),
                                defaults={},sources=[])),1


def draft(server,rid,study,words,duration,state):
    tl=study.get("timeline",{})
    settings=study.get("suggest",{})
    plan=dict(captions=[],big=[],transitions=[],caption_style="matched",
              look=settings.get("look") or "teal_orange",music_choice=state["music"],
              text_look=server._text_look(tl) or dict(weight=800,color="#ffffff",anim="word"))
    if settings.get("music_bpm"):
        plan["music_bpm"]=settings["music_bpm"]
    if words:
        profile,count=caption_profile(server,rid,study,words,state["notes"])
        state["captions"]=profile["profile_id"]
        target=profile["target"]
        plan["captions"]=cues(words,duration,count,target)
        if count>1:
            plan["caption_rows"]=caption_layout.initial(target["lines"])
        lane=target.get("y",target.get("lines",[{}])[0].get("y",.71))
        spacing=max(4.,min(10.,study.get("pace",{}).get("avg_shot_s",2)*3))
        after=0
        for c in plan["captions"]:
            if c["t0"]<after or duration-c["t0"]<1.2:
                continue
            word=max((w["w"].strip(".,?!") for w in c["words"]),key=len)
            if 3<=len(word)<=12:
                plan["big"].append(dict(word=html.escape(word.upper()),y=390 if lane>.45 else 1220,
                                        t0=c["t0"],t1=min(duration,c["t0"]+1.9)))
                after=c["t0"]+spacing
    else:
        state["notes"].append("No speech recognized. No captions or spoken keywords were added.")
    return plan


def record(state,label,result):
    checks=result.get("checks",[])
    item=dict(component=label,status=result["status"],saved=result.get("committed",False),
              measurements=len(checks))
    if result.get("profile_id"):
        item["profile_id"]=result["profile_id"]
    if result["status"]!="pass":
        item["reason"]=result.get("blocked") or result.get("reason") or (
            checks[-1].get("reason") if checks else None) or "No reliable match. Inspect the storyboard."
        if label=="captions" and checks:
            item["target"]=result["target"]
            item["saved_layout_frames"]=checks[0].get("frames",[])
        if result.get("times"):
            item["times"]=result["times"]
    state["checks"].append(item)


def captions(server,pid,d,state,action):
    if not state.get("captions"):
        return
    plan,_=server._prepare_plan(planstore.load(d),ls.read(d/"words.json"),d)
    times=sample(plan,ls.read(d/"meta.json")["duration"])
    if len(times)<3:
        record(state,"captions",dict(status="review",reason="Fewer than three clear caption frames."))
        return
    result=json.loads(ls.workflow(server,pid,state["captions"],times,action,planstore.version(d),action!="check"))
    record(state,"captions",result)


def match_title(server,pid,d,state,study):
    if not planstore.load(d).get("big"):
        return
    for event in study.get("timeline",{}).get("text",[]):
        if event.get("kind")!="title" or event["t1"]-event["t0"]<.6:
            continue
        x,y=event["x"],event["y"]
        w,h=event["w"]/2,event["line_px"]/3840
        a=event["t0"]+.1
        b=min(event["t1"]-.1,study["duration_s"]-.05,a+12)
        if b-a<.3:
            continue
        box=[max(0,x-w),max(0,y-h),min(1,x+w),min(1,y+h)]
        profile=json.loads(am.learn_graphic(server,"Auto title "+pid,state["ref_id"],a,b,box))
        if profile["status"]!="learned":
            record(state,"title",profile)
            return
        result=am.workflow(server,pid,profile["profile_id"],"big",0,None,None,"apply",True,planstore.version(d))
        record(state,"title",json.loads(result))
        return
    state["notes"].append("No trackable reference title. Used built-in keyword animation.")


def match_cuts(server,pid,d,state,duration):
    cutmap=d/"cutmap.json"
    kept=ls.read(cutmap)["keep"] if cutmap.exists() else []
    time=0.
    cuts=[]
    for a,b in kept[:-1]:
        time+=b-a
        cuts.append(round(time,3))
    events=am.transitions(server,state["ref_id"])
    supported=[(e,am.transition_spec(server,e)) for e in events]
    supported=[(e,s) for e,s in supported if s]
    if not cuts or not supported:
        state["notes"].append("No matching pause cuts and supported reference effects. Kept clean cuts.")
        return
    ref_duration=server._ref(state["ref_id"])[1]["duration"]
    mapped={}
    for event,spec in supported:
        position=event["t"]/ref_duration*duration
        t=min(cuts,key=lambda cut:abs(cut-position))
        if t not in mapped or abs(t-position)<mapped[t][0]:
            mapped[t]=(abs(t-position),event,spec)
    for t,(_,event,spec) in sorted(mapped.items()):
        half=spec.get("dur",.17)
        if not half<t<duration-half:
            continue
        profile=ls.save_profile(dict(kind="transition",schema=1,ref_id=state["ref_id"],name=f"Auto cut {pid} {t}",
                                     source=event,target=dict(transition=spec)))
        result=am.workflow(server,pid,profile["profile_id"],"transitions",0,t,None,"apply",True,planstore.version(d))
        record(state,f"cut {t}s",json.loads(result))

def fingerprint(server,d):
    data=[planstore.version(d),planstore.load(d),server._choices(d),ls.read(d/"words.json")]
    return hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()


def review(server,pid,state=None):
    from cuttoedit import director
    if server._project(pid)[1].get("composition"):
        return director.review(server,pid)
    d,meta=server._project(pid)
    refresh=state is None
    state=load(d) if refresh else state
    if state.get("job_id") and server.JOBS.get(state["job_id"],{}).get("stage") not in (None,"done","failed"):
        raise ValueError("Export is in progress. Use render_status first.")
    state.pop("storyboard_id",None)
    state["status"]="verifying"
    save(d,state)
    version=planstore.version(d)
    if refresh:
        state["checks"]=[]
        plan=planstore.load(d)
        state["captions"]=plan.get("learned_profile") or state.get("captions")
        if plan.get("motion_profile"):
            record(state,"camera",json.loads(mm.workflow(server,pid,plan["motion_profile"],"check",None,version,False)))
        for track in (*am.TRACKS,"transitions"):
            for index,item in enumerate(plan.get(track,[])):
                if item.get("animation_profile"):
                    result=am.workflow(server,pid,item["animation_profile"],track,index,None,None,"check",False,version)
                    record(state,f"{track} {index}",json.loads(result))
        captions(server,pid,d,state,"check")
    board=server._storyboard_impl(pid,None)
    choices=server._choices(d)
    if version!=planstore.version(d) or choices.get("storyboard_version")!=version or server._todo(choices):
        raise ValueError("Plan or choices changed. Call review_auto_edit again.")
    state.update(status="awaiting_approval",storyboard_id=uuid.uuid4().hex[:16],plan_version=version,
                 fingerprint=fingerprint(server,d))
    save(d,state)
    public={k:v for k,v in state.items() if k not in ("fingerprint","job_id")}
    final=planstore.load(d)
    public.update(duration=meta["duration"],removed_pause_s=meta.get("removed_pause_s",0),
                  caption_cues=len(final.get("captions",[])),caption_rows=len(final.get("caption_rows",[])) or 1,
                  transitions=[dict(at=e["t"],effect=e["type"]) for e in final.get("transitions",[])],
                  next="Check framing, moments, text and timing against the reference. Correct mismatches before showing the storyboard. After revisions use review_auto_edit. Report remaining limitations. Wait for explicit approval. After changes call review_auto_edit. Only after approval call approve_and_export.")
    return [json.dumps(public),*board]


def run(server,video_path,reference_path,remove_pauses,music,studied=None):
    if not video_path or not reference_path.strip() or music not in ("auto","none"):
        raise ValueError("Provide two local video files and choose auto or none for music.")
    names=video_path if isinstance(video_path,list) else [video_path]
    raw=[str(server._resolve_video(name).resolve()) for name in names]
    ref=server._resolve_video(reference_path).resolve()
    rid,study,_=studied or server._study(ref,{"source":str(ref)})
    pid,meta,words=server._prepare_footage(raw,remove_pauses)
    d,_=server._project(pid)
    state=dict(project_id=pid,ref_id=rid,music=music,notes=[],checks=[],status="preparing")
    evidence=regional.summary(study.get("timeline") or {})
    if evidence:
        state["regional"]=evidence
    save(d,state)
    try:
        duration=meta["duration"]
        plan=draft(server,rid,study,words,duration,state)
        server._plan_arg(d,plan,"Automatic reference edit")
        server.save_choices(pid,style="auto:matched",font="template",colors=[],media="none",
                            extras="none",music="ours" if music=="auto" else "none")
        seconds=min(duration,study["duration_s"])
        camera=mm.learn(server,"Auto camera "+pid,[rid],max(1,min(4,int(seconds/2))))
        if duration<.5:
            camera=dict(status="review",reason="Clip too short for camera verification.")
        if camera["status"]=="learned":
            camera=json.loads(mm.workflow(server,pid,camera["profile_id"],"apply",1.,planstore.version(d),True))
        record(state,"camera",camera)
        match_title(server,pid,d,state,study)
        match_cuts(server,pid,d,state,duration)
        captions(server,pid,d,state,"correct")
        return review(server,pid,state)
    except Exception as exc:
        save(d,state)
        raise RuntimeError(f"Automatic edit {pid} stopped before export. {exc}. Use review_auto_edit to inspect the saved draft.") from exc


def export(server,pid,storyboard_id,approved):
    if not approved:
        raise ValueError("Wait for explicit approval of the final storyboard.")
    d,meta=server._project(pid)
    state=load(d)
    plan=planstore.load(d)
    if (state.get("status")!="awaiting_approval" or not storyboard_id or
        storyboard_id!=state.get("storyboard_id") or state.get("fingerprint")!=fingerprint(server,d) or
        state.get("plan_version")!=planstore.version(d)):
        raise ValueError("Missing, changed or already exported storyboard. Call review_auto_edit and ask again.")
    source=server._guard(Path(state.get("output_source",meta["source"])))
    destination=source.with_name(f"{source.stem}_edited_{storyboard_id}.mp4")
    if destination.exists():
        raise ValueError("Output already exists. Request a new storyboard before exporting.")
    if meta.get("composition"):
        from cuttoedit import director
        director.paths_for(server,meta)
        result=director.queue(server,d,meta,plan,state["music"],destination)
    else:
        result=server._queue_render(d,meta,plan,None,state["music"],str(destination))
    if result.startswith("NOT RENDERED"):
        raise ValueError(result)
    state.update(status="export_queued",job_id=json.loads(result)["job_id"])
    save(d,state)
    return result


def serialized(fn,*args):
    with _LOCK:
        return fn(*args)


def reference_edit(server,video_path,reference_path,remove_pauses,music,layout_reference,roles,duration,choices,layered_grids=False):
    """Decide from the reference. A single path and a one-element list are equivalent."""
    from cuttoedit import director
    clips=video_path if isinstance(video_path,list) else [video_path]
    if not clips or any(not c.strip() for c in clips):
        raise ValueError("Please share the footage you want edited.")
    measured=director.layout(server,reference_path,layout_reference,roles,duration)
    info,video,image=measured
    if layered_grids and (image or layout_reference or roles or choices or duration is not None):
        raise ValueError("Layered grids use a video reference at original timing without static layout overrides")
    if not layered_grids and (image or roles or choices or duration is not None or len(info["panels"])>1):
        return director.run(server,clips,reference_path,layout_reference,roles,music,duration,choices,measured)
    studied=server._study(video,{"source":str(video)})
    rid,study,_=studied
    shots=(study.get("timeline") or {}).get("shots") or []
    talk=(study.get("speech") or {}).get("talking_share")
    if not layered_grids and music!="reference" and ((talk or 0)>=.5 or (talk is None and len(clips)==1 and (study.get("speech") or {}).get("error"))):
        return run(server,clips,str(video),remove_pauses,music,studied)
    if not layered_grids and len(shots)<2:
        return director.run(server,clips,reference_path,None,None,music,None,None,measured)
    if music not in ("auto","none","reference"):
        raise ValueError("Choose auto, none or reference for music.")
    if music=="reference":
        server._keep_sound(rid,video)
    result=server._remake_impl(rid,clips,music={"auto":"ours","none":"none","reference":"reel"}[music],
                               layered_grids=layered_grids)
    head=json.JSONDecoder().raw_decode(result)[0]
    pid=head["project_id"]
    d,_=server._project(pid)
    plan=head["plan_base"]
    server._plan_arg(d,plan,"Automatic shot sequence")
    if not server._choices(d).get("music"):
        server.save_choices(pid,music="none" if music=="none" else "ours")
    state=dict(project_id=pid,ref_id=rid,output_source=str(server._resolve_video(clips[0]).resolve()),music="none" if music=="none" else "auto",
               status="preparing",checks=[head["self_check"]],notes=[
                   "Inspect each shot for subject framing and intent. Timing similarity alone does not verify framing."],
               text_slots=head.get("text_slots",[]))
    save(d,state)
    return review(server,pid,state)


def register(server):
    @server.mcp.tool()
    def auto_edit(video_path: str | list[str], reference_path: str, remove_pauses: bool=True, music: str="auto",
                  layout_reference: str | None=None, roles: list[str] | None=None, duration: float | None=None,
                  choices: list[dict] | None=None, layered_grids: bool=False):
        """Default for 'make mine like this' with local footage and a reference. Supply just video_path and reference_path. Infer layout and timing, pick moments, track portrait crops in collages, verify and correct, then show the storyboard for approval. Set layered_grids=True for a detected moving grid reveal on a montage at the original timing."""
        return server._bounded("matching the reference",serialized,reference_edit,server,video_path,reference_path,
                               remove_pauses,music,layout_reference,roles,duration,choices,layered_grids)

    @server.mcp.tool()
    def review_auto_edit(project_id: str):
        """Recheck an automatic project after changes and issue a fresh storyboard for user review without exporting."""
        return server._bounded("rechecking the storyboard",serialized,review,server,project_id)

    @server.mcp.tool()
    def approve_and_export(project_id: str, storyboard_id: str, approved: bool):
        """Only after the user explicitly approves the displayed storyboard, submit its exact ID with approved=true. Follow with render_status."""
        return serialized(export,server,project_id,storyboard_id,approved)
