"""Global camera travel estimated from tracked features, in normalized frame coordinates."""
import math

import cv2
import numpy as np


def travel(a, b):
    if a is None or b is None or a.shape != b.shape:
        return None
    gray = [cv2.cvtColor(im,cv2.COLOR_BGR2GRAY) for im in (a,b)]
    h,w = gray[0].shape
    points = cv2.goodFeaturesToTrack(gray[0],240,.012,9)
    if points is None or len(points)<15:
        return None
    tracked,ok,_ = cv2.calcOpticalFlowPyrLK(*gray,points,None,winSize=(23,23),maxLevel=3)
    if tracked is None:
        return None
    valid = (ok[:,0]>0) & np.isfinite(tracked[:,0]).all(axis=1)
    start, end = points[valid,0], tracked[valid,0]
    if len(start)<14:
        return None
    matrix,keep = cv2.estimateAffinePartial2D(start,end,method=cv2.RANSAC,ransacReprojThreshold=1.8)
    if matrix is None or keep.sum() < max(12,.58*len(points)):
        return None
    spread = np.ptp(start[keep[:,0]>0],axis=0)
    if spread[0]<w*.38 or spread[1]<h*.38:
        return None
    scale = math.hypot(matrix[0,0],matrix[1,0])
    if not .76 < scale < 1.32 or abs(matrix[1,0])>.06:
        return None
    center = np.array([w,h])*.5
    delta = (matrix[:,:2] @ center + matrix[:,2]-center)/(w,h)
    if np.max(np.abs(delta))>.18:
        return None
    return np.array([math.log(scale), *delta])


def study(frames,times,cuts,duration):
    samples = []
    if duration <= 0:
        return samples
    pairs = np.linspace(0,len(frames)-2,min(160,max(0,len(frames)-1)),dtype=int)
    for i in pairs:
        a,b = times[i:i+2]
        if b<=a or any(a-.06<=cut<=b+.06 for cut in cuts):
            continue
        measured = travel(frames[i],frames[i+1])
        if measured is not None:
            samples.append([round(float((a+b)/2/duration),6),
                            *np.round(measured/(b-a),6).tolist()])
    return samples


def signature(samples,duration,sections):
    result = []
    for i in range(sections):
        rows = [r[1:] for r in samples if i/sections<=r[0]<(i+1)/sections]
        if len(rows)<2:
            return None
        motion = np.median(rows,axis=0)*duration/sections
        result.append(np.round(motion,5).tolist())
    return result


def make_path(steps,duration):
    values = np.vstack([np.zeros(3),np.cumsum(steps,axis=0)])
    values[:,1:] -= (values[:,1:].max(axis=0)+values[:,1:].min(axis=0))/2
    values[:,0] -= values[:,0].min()
    margin = float(np.max(np.abs(values[:,1:])))
    zoom = np.exp(values[:,0]) * (1+2.2*margin)
    if zoom.max()>1.32 or margin>.10 or not np.isfinite(zoom).all():
        return None
    return [dict(t=round(i*duration/len(steps),5), z=round(float(z),6),
                 x=round(float(x),6),y=round(float(y),6))
            for i,((_,x,y),z) in enumerate(zip(values,zoom))]


def at(path,t):
    if t <= path[0]["t"]:
        return path[0]
    for left,right in zip(path,path[1:]):
        if t <= right["t"]:
            u = (t-left["t"])/(right["t"]-left["t"])
            return {key:left[key]+u*(right[key]-left[key]) for key in ("z","x","y")}
    return path[-1]
