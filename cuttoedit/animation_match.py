"""Transfer a tracked screen-space movement or an analyzed transition to one timeline item."""
import copy
import json
import math
import tempfile
from pathlib import Path

import cv2
import numpy as np

from cuttoedit import learned_style as ls, planstore
from cuttoedit.engine.effects import REGISTRY, interval

TRACKS = ("big","overlays","orbits","meters","chips","spoons","cards")
SAMPLES = 7


def track_region(path,start,end,box):
    if len(box)!=4 or not all(0<=v<=1 for v in box) or box[2]<=box[0] or box[3]<=box[1]:
        raise ValueError("Box must be normalized left, top, right, bottom on the first selected frame")
    if not 0<=start<end or not .25<=end-start<=12 or not math.isfinite(end):
        raise ValueError("Select 0.25 to 12 seconds within one shot")
    cap=cv2.VideoCapture(str(path))
    try:
        fps=cap.get(cv2.CAP_PROP_FPS)
        if not cap.isOpened() or fps<=0:
            raise ValueError("Unreadable reference video")
        first,last=round(start*fps),round(end*fps)
        total=int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if total and last==total:
            last-=1
        if last-first<SAMPLES-1 or (total and last>=total):
            raise ValueError("Select at least seven frames within the reference clip")
        indices=np.linspace(first,last,SAMPLES).round().astype(int)
        cap.set(cv2.CAP_PROP_POS_FRAMES,first)
        previous=None
        keys=[]
        for i in range(first,last+1):
            ok,im=cap.read()
            if not ok:
                raise ValueError("Reference ended during tracking")
            factor=min(1,960/max(im.shape[:2]))
            gray=cv2.cvtColor(cv2.resize(im,None,fx=factor,fy=factor),cv2.COLOR_BGR2GRAY)
            h,w=gray.shape
            if previous is None:
                x,y,r,b=[round(v*(h if j%2 else w)) for j,v in enumerate(box)]
                mask=np.zeros_like(gray)
                mask[y:b,x:r]=255
                pts=cv2.goodFeaturesToTrack(gray,160,.008,4,mask=mask)
                if pts is None or len(pts)<8:
                    return None
                initial=pts.copy()
                anchor=np.array([(x+r)/2,(y+b)/2])
                count=len(pts)
                keys.append(dict(u=0.,x=0.,y=0.,scale=1.,angle=0.,features=count))
            else:
                nxt,ok,_=cv2.calcOpticalFlowPyrLK(previous,gray,pts,None)
                if nxt is None:
                    return None
                back,valid,_=cv2.calcOpticalFlowPyrLK(gray,previous,nxt,None)
                if back is None:
                    return None
                good=(ok[:,0]>0)&(valid[:,0]>0)&(np.linalg.norm(back[:,0]-pts[:,0],axis=1)<1.5)
                pts,initial=nxt[good],initial[good]
                if len(pts)<max(6,count*.4):
                    return None
                if i in indices:
                    affine,inliers=cv2.estimateAffinePartial2D(initial,pts,method=cv2.RANSAC,ransacReprojThreshold=2.)
                    if affine is None or inliers.sum()<max(6,len(pts)*.65):
                        return None
                    scale=math.hypot(affine[0,0],affine[1,0])
                    angle=math.atan2(affine[1,0],affine[0,0])
                    offset=(affine[:,:2]@anchor+affine[:,2]-anchor)/(w,h)
                    if not .45<=scale<=2.2 or not np.isfinite(offset).all():
                        return None
                    keys.append(dict(u=round((i-first)/(last-first),6),
                                     x=round(float(offset[0]),6), y=round(float(offset[1]),6),
                                     scale=round(scale,6),angle=round(angle,6),features=int(inliers.sum())))
            previous=gray
        angles=np.unwrap([k["angle"] for k in keys])
        for k,angle in zip(keys,angles):
            k["angle"]=round(float(angle),6)
        return keys
    finally:
        cap.release()


def learn_graphic(server,name,ref_id,start,end,box):
    if not name.strip():
        raise ValueError("Provide a profile name")
    _,meta=server._ref(ref_id)
    if not meta.get("source"):
        raise ValueError("Analyze a local reference video first. Link downloads are not retained.")
    path=server._guard(Path(meta["source"]))
    if not path.is_file():
        raise ValueError("Local reference missing. Analyze it again.")
    keys=track_region(path,start,end,box)
    if not keys:
        return json.dumps(dict(status="review",reason="Tracking lost. Pick a tighter textured region or shorter interval."))
    record=dict(kind="graphic",schema=1,name=name.strip(),ref_id=ref_id,box=box,start=start,end=end,
                target=dict(keys=keys),scope="Screen movement includes any motion of the source camera")
    return json.dumps(ls.save_profile(record))


def transitions(server,ref_id):
    folder=server._ref(ref_id)[0]
    sidecar=folder/"effects.v1.json"
    if sidecar.is_file():
        record=ls.read(sidecar)
        if record and record.get("version")==1:
            return [item["observed"] for item in record["events"]]
    report=ls.read(folder/"analysis.json")
    events=list(report["transitions"]["list"])
    for shot in report.get("timeline",{}).get("shots",[])[len(events)+1:]:
        events.append(dict(t=shot["t0"],type=shot["in"],dur=shot.get("in_dur"),
                           dir=shot.get("in_dir"),motion=shot.get("in_motion")))
    return events


def transition_spec(server,event):
    kind=event["type"]
    if kind=="flash":
        return dict(type="flash",dur=.10,strength=.8)
    tr,_,_=server._remake_plan_bits({},[(1.,kind,event)])
    if not tr:
        return None
    spec=tr[0]
    spec.pop("t")
    if event.get("strength") and kind.startswith("whip"):
        spec["strength"]=float(np.clip(event["strength"],.2,1.2))
    return spec


def silhouette(image):
    if image is None or image.ndim!=3 or image.shape[2]!=4:
        return None
    alpha=image[:,:,3]
    mask=(alpha>max(12,float(alpha.max())*.35)).astype("uint8")
    x,y,w,h=cv2.boundingRect(mask)
    if x<2 or y<2 or x+w>=1079 or y+h>=1919:
        return None
    m=cv2.moments(mask,True)
    if m["m00"]<80:
        return None
    mid=[m["m10"]/m["m00"],m["m01"]/m["m00"]]
    a,b,c=m["mu20"],m["mu02"],2*m["mu11"]
    return dict(center=mid,radius=math.sqrt((a+b)/m["m00"]),
                angle=.5*math.atan2(c,a-b),anisotropy=math.hypot(a-b,c)/(a+b))


def delta_angle(a):
    return (a+math.pi/2)%math.pi-math.pi/2


def score_graphic(frames,keys,strength):
    if len(frames)!=len(keys) or any(f is None for f in frames):
        return dict(status="review",reason="Missing, opaque full-frame or clipped layer. Select an isolated, visible item.")
    origin=frames[0]
    losses=[]
    path=[]
    for f,k in zip(frames,keys):
        center=np.array(f["center"])
        target=np.array(origin["center"])+strength*np.array([1080*k["x"],1920*k["y"]])
        scale=origin["radius"]*(k["scale"]**strength)/f["radius"]
        rotation=k["angle"]*strength
        previous=path[-1]["angle"] if path else 0.
        angle=previous+delta_angle(origin["angle"]+rotation-f["angle"]-previous)
        if min(f["anisotropy"],origin["anisotropy"])<.08:
            if abs(rotation)>.06:
                return dict(status="review",reason="Rotation is ambiguous on this symmetric layer")
            angle=0.
        if not .45<=scale<=2.2:
            return dict(status="review",reason="Layer size changes too much for safe transfer")
        losses.append(max(float(np.linalg.norm(target-center))/12,abs(scale-1)/.07,abs(angle)/.08))
        co,si=math.cos(angle),math.sin(angle)
        offset=target-scale*np.array([[co,-si],[si,co]])@center
        path.append(dict(u=k["u"],x=round(float(offset[0]),4),y=round(float(offset[1]),4),
                         scale=round(scale,6),angle=round(angle,6)))
    return dict(status="pass" if max(losses)<=1 else "adjust",worst=round(max(losses),4),
                frames=frames,path=path)


def render(server,d,plan,times,mode):
    with tempfile.TemporaryDirectory(dir=d) as folder:
        out=Path(folder)
        source=out/"plan.json"
        source.write_text(json.dumps(plan))
        server._run("compose",d/"cut.mp4",source,out,env_extra={
            "CUTTOEDIT_STILLS":",".join(map(str,times)), "CUTTOEDIT_MEASURE_"+mode:"1"})
        if mode=="LAYER":
            return [silhouette(cv2.imread(str(out/f"layer_{i:02d}.png"),-1))
                    if (out/f"layer_{i:02d}.png").exists() else None for i in range(len(times))]
        return ls.read(out/"motion_checks.json")


def graphic(server,d,original,prepared,profile,track,index,action,strength,duration,report):
    if track not in TRACKS or not 0<=index<len(original.get(track,[])):
        raise ValueError("Select an existing track and zero-based index from inspect_motion_targets")
    item=prepared[track][index]
    if action=="correct" and item.get("animation_profile")!=profile["profile_id"]:
        raise ValueError("Apply this profile to the selected layer first")
    if strength is None:
        strength=item.get("animation_strength",1) if item.get("animation_profile")==profile["profile_id"] else 1
    if not 0<=strength<=1:
        raise ValueError("strength must be between 0 and 1")
    a,b=item["t0"],item["t1"]
    keys=profile["target"]["keys"]
    times=[round(30*(a+(.16+.68*k["u"])*(b-a)))/30 for k in keys]
    if len(set(times))!=len(keys) or min(times)<0 or max(times)>=duration:
        raise ValueError("Choose a longer item fully inside the clip")
    report.update(times=times,strength=strength,scope="Isolated layer geometry before compositing")
    item["measure_motion"]=True
    if action!="check":
        item.pop("motion_keys",None)
    baseline=render(server,d,prepared,times,"LAYER")
    result=score_graphic(baseline,keys,strength)
    report["checks"].append(result)
    if action=="check" or result["status"]=="review":
        return original,result["status"]
    path=result["path"]
    for point,t in zip(path,times):
        point["u"]=(t-a)/(b-a)
    item["motion_keys"]=path
    rendered=render(server,d,prepared,times,"LAYER")
    verified=score_graphic(rendered,keys,strength)
    report["checks"].append(verified)
    if verified["status"]!="pass":
        return original,"review"
    trial=copy.deepcopy(original)
    trial[track][index].update(motion_keys=path,animation_profile=profile["profile_id"],animation_strength=strength)
    return trial,"pass"

def transition(server,d,original,prepared,profile,index,action,at,duration,report):
    events=prepared.get("transitions",[])
    if at is None and not 0<=index<len(events):
        raise ValueError("Choose a transition index or provide a cut time in seconds")
    if at is not None:
        matches=[i for i,e in enumerate(events) if abs(e["t"]-at)<1/30]
        if len(matches)>1:
            raise ValueError("Select the exact transition index")
        index=matches[0] if matches else len(events)
    report["index"]=index
    current=events[index] if index<len(events) else {}
    if action=="correct" and current.get("animation_profile")!=profile["profile_id"]:
        raise ValueError("Apply the transition profile first")
    t=current.get("t",at)
    spec=profile["target"]["transition"]
    if spec.get("type") not in REGISTRY:
        report["blocked"]="Unsupported transition"
        return original,"review"
    window=interval(dict(spec,t=t))
    if window.start < 0 or window.end > round(duration*30):
        raise ValueError("Transition too close to the clip edge")
    for i,event in enumerate(events):
        if i == index or event.get("type") not in REGISTRY:
            continue
        other=interval(event)
        if other.start < window.end and window.start < other.end:
            report["blocked"]="Another transition overlaps this interval"
            return original,"review"
    fractions=(-.55,0,.55) if window.pre else (0,.33,.66)
    times=sorted({min(window.end-1,window.cut+round(q*window.post))/30 for q in fractions})
    report.update(times=times,scope="Transition type and parameters plus visible change at sampled frames")
    match=bool(current) and all(current.get(k)==v for k,v in spec.items())
    report["checks"].append(dict(previous_type=current.get("type"),parameters_match=match))
    if action=="check" and not match:
        return original,"adjust"
    trial=copy.deepcopy(original)
    if action!="check":
        new=dict(spec,t=t,animation_profile=profile["profile_id"])
        prepared["transitions"]=[*events]
        prepared["transitions"][index:index+1]=[new]
        target=trial.setdefault("transitions",copy.deepcopy(events))
        target[index:index+1]=[dict(new,t=target[index]["t"] if index<len(target) else t)]
    values=render(server,d,prepared,times,"TRANSITIONS")
    visible=len(values)==len(times) and any(delta>.002 and area>.01 for _,delta,area in values)
    report["checks"].append(dict(visible=visible,samples=values))
    if not visible:
        report["blocked"]="No clear visual change across the sampled frames"
    return (trial,"pass") if visible else (original,"review")


def workflow(server,project_id,profile_id,track,index,at,strength,action,commit,expected_version):
    with ls._LOCK:
        d,meta,original,version=ls.snapshot(server,project_id,expected_version,commit)
        profile=ls.load(profile_id)
        prepared,warnings=server._prepare_plan(copy.deepcopy(original),ls.read(d/"words.json"),d)
        report=dict(profile_id=profile_id,plan_version=version,committed=False,
                    warnings=warnings,checks=[],track=track,index=index)
        duration=float(meta["duration"])
        if profile.get("kind")=="transition" and track=="transitions":
            if strength is not None:
                raise ValueError("Transition profiles use their measured strength")
            trial,status=transition(server,d,original,prepared,profile,index,action,at,duration,report)
        elif profile.get("kind")=="graphic" and at is None:
            trial,status=graphic(server,d,original,prepared,profile,track,index,action,strength,duration,report)
        else:
            raise ValueError("Use a graphic profile with a layer index or a transition profile with track=transitions")
        report["status"]=status
        result=json.loads(ls.finish(server,d,original,trial,version,action,commit,report,"animation"))
        if result.get("proposed"):
            result["proposed"]={"track":track,"index":report["index"],"profile_id":profile_id}
        return json.dumps(result)


def register(server):
    tool=server.mcp.tool

    @tool()
    def inspect_motion_targets(project_id: str):
        """List timed graphic layers and transitions by zero-based index on a saved project."""
        d,_=server._project(project_id)
        plan=planstore.load(d)
        if not plan:
            raise ValueError("Save a storyboard first")
        prepared,_=server._prepare_plan(plan,ls.read(d/"words.json"),d)
        return json.dumps(dict(plan_version=planstore.version(d),tracks={
            key:[dict(index=i,**{k:v for k,v in item.items() if k in
                 ("type","style","t","t0","t1","layer","animation_profile")})
                 for i,item in enumerate(prepared.get(key,[]))]
            for key in (*TRACKS,"transitions") if prepared.get(key)}))

    @tool()
    def learn_graphic_motion(name: str, ref_id: str, start: float, end: float, box: list[float]):
        """Track one textured graphic from a local analyzed video. Give seconds and a tight normalized [left,top,right,bottom] on the starting frame."""
        return server._bounded("tracking screen motion",learn_graphic,server,name,ref_id,start,end,box)

    @tool()
    def extract_transition_styles(ref_id: str):
        """List reference cut times, detected transition types and available renderer settings."""
        return json.dumps([dict(index=i,at=e["t"],detected=e["type"],settings=transition_spec(server,e))
                           for i,e in enumerate(transitions(server,ref_id))])

    @tool()
    def learn_transition_style(name: str, ref_id: str, index: int):
        """Save one supported transition from extract_transition_styles by zero-based index."""
        events=transitions(server,ref_id)
        if not name.strip() or not 0<=index<len(events):
            raise ValueError("Provide a name and valid transition index")
        spec=transition_spec(server,events[index])
        if not spec:
            return json.dumps(dict(status="review",reason="Plain cut or unsupported transition"))
        return json.dumps(ls.save_profile(dict(kind="transition",schema=1,ref_id=ref_id,
                          name=name.strip(),source=events[index],target=dict(transition=spec))))

    @tool()
    def apply_animation_style(project_id: str, profile_id: str, track: str, index: int = 0,
                              at: float | None = None, strength: float | None = None,
                              commit: bool = False, expected_version: int | None = None):
        """Preview and verify one graphic or transition. Use track and index from inspect_motion_targets. Only transitions accept at seconds. Pass commit and expected_version after review."""
        return server._bounded("matching animation",workflow,server,project_id,profile_id,track,index,at,strength,"apply",commit,expected_version)

    @tool()
    def check_animation_style(project_id: str, profile_id: str, track: str, index: int = 0,
                              at: float | None = None, strength: float | None = None):
        """Measure an existing layer path or check a transition against a saved profile without writing."""
        return server._bounded("checking animation",workflow,server,project_id,profile_id,track,index,at,strength,"check",False,None)

    @tool()
    def correct_animation_style(project_id: str, profile_id: str, track: str, index: int = 0,
                                commit: bool = False, expected_version: int | None = None):
        """Recalculate a previously applied animation after an edit. Trial first, then commit a passing version."""
        return server._bounded("correcting animation",workflow,server,project_id,profile_id,track,index,None,None,"correct",commit,expected_version)
