"""Versioned, frame-addressed visual layers. All media belongs to the current project."""
import hashlib
import re
import subprocess
from math import isfinite
from pathlib import Path

import cv2
import numpy as np

from cuttoedit import env


IMAGE = {".png", ".jpg", ".jpeg", ".webp"}
VIDEO = {".mov", ".mp4", ".m4v", ".mkv", ".webm"}
ANIMATED = {"rect", "crop", "rotation", "opacity"}


def _number(n):
    return type(n) in (int, float) and isfinite(n)


def _geometry(data):
    for field in ("rect", "crop"):
        if field not in data:
            continue
        rect = data[field]
        if not isinstance(rect, list) or len(rect) != 4 or not all(map(_number, rect)):
            raise ValueError(f"Expected [x, y, width, height] for {field}")
        x, y, w, h = rect
        if not (-4 <= x <= 4 and -4 <= y <= 4 and 0 < w <= 4 and 0 < h <= 4):
            raise ValueError(f"Invalid {field} dimensions")
        if field == "crop" and (min(x, y) < 0 or max(x+w, y+h) > 1.000001):
            raise ValueError("Crop outside source")
    alpha = data.get("opacity", 1)
    if not _number(alpha) or not 0 <= alpha <= 1 or not _number(data.get("rotation", 0)):
        raise ValueError("Invalid layer opacity or rotation")


def validate(stack):
    if not isinstance(stack, dict) or stack.get("version") != 1:
        raise ValueError("Expected layer_stack version 1")
    layers = stack.get("layers")
    if not isinstance(layers, list) or not 1 <= len(layers) <= 256:
        raise ValueError("Expected 1–256 layers")
    ids = set()
    edges = []
    for layer in layers:
        if not isinstance(layer, dict) or not isinstance(layer.get("id"), str) or not layer["id"]:
            raise ValueError("Each layer requires an ID")
        if layer["id"] in ids:
            raise ValueError("Duplicate layer ID")
        ids.add(layer["id"])
        extra = set(layer) - ANIMATED - {"id", "asset", "start", "end", "in_s", "speed",
                                          "z", "mask", "keys", "flash", "group"}
        if extra:
            raise ValueError(f"Unknown layer fields {sorted(extra)}")
        name = layer.get("asset", "project")
        if not isinstance(name, str) or (name != "project" and
                ("/" in name or "\\" in name or ":" in name or Path(name).suffix.lower() not in IMAGE | VIDEO)):
            raise ValueError("Use project or a local media filename")
        start, end = layer.get("start"), layer.get("end")
        if type(start) != int or type(end) != int or not 0 <= start < end:
            raise ValueError("Layer frame range must be nonempty and half-open")
        edges.extend([(start, 1), (end, -1)])
        if "flash" in layer and (type(layer["flash"]) != int or not start <= layer["flash"] < end):
            raise ValueError("Flash outside layer")
        if not all(_number(layer.get(k, 0)) for k in ("speed", "in_s", "z")):
            raise ValueError("Invalid layer timing or z index")
        if not 0 <= layer.get("speed", 1) <= 16 or layer.get("in_s", 0) < 0:
            raise ValueError("Invalid source time or speed")
        if layer.get("mask", "rect") not in ("rect", "ellipse"):
            raise ValueError("Unknown layer mask")
        _geometry(layer)
        last = start - 1
        if not isinstance(layer.get("keys", []), list):
            raise ValueError("Expected a keyframe list")
        for key in layer.get("keys", []):
            if not isinstance(key, dict) or set(key) - ANIMATED - {"frame"}:
                raise ValueError("Unknown keyframe field")
            if type(key.get("frame")) != int or not last < key["frame"] < end:
                raise ValueError("Keyframes must be ordered and inside the layer")
            _geometry(key)
            last = key["frame"]
    active = 0
    for _, delta in sorted(edges):
        active += delta
        if active > 16:
            raise ValueError("At most 16 simultaneous layers")


def _at(layer, frame, field, default):
    value, last = layer.get(field, default), layer["start"]
    for key in layer.get("keys", []):
        if field not in key:
            continue
        if key["frame"] > frame:
            u = (frame-last)/(key["frame"]-last)
            return np.asarray(value)*(1-u) + np.asarray(key[field])*u
        value, last = key[field], key["frame"]
    return value


def _flash(bgr):
    # Cream film burn with inverted highlights. Keep enough luminance lift for pale clothing.
    lum = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    mask = np.clip((lum-.37)*6, 0, 1)[..., None]
    negative = np.clip((.94-bgr)*1.55, 0, 1)
    cream = np.array([.80, .90, .925], np.float32)
    burn = cream*(1-mask) + (.6*negative + .4*cream)*mask
    # A pale tile still needs a clear pulse. Retain the negative's contours.
    target = min(.94, max(.78, float(lum.mean())+.24))
    actual = float(cv2.cvtColor(burn, cv2.COLOR_BGR2GRAY).mean())
    lift = max(0., (target-actual)/max(.001, 1-actual))
    return burn + (1-burn)*lift


def _draw(out, source, layer, frame):
    """Transform premultiplied image and mask together, clipping to the visible ROI."""
    h, w = out.shape[:2]
    x, y, rw, rh = _at(layer, frame, "rect", [0, 0, 1, 1])
    left, top = round(x*w), round(y*h)
    width, height = round((x+rw)*w)-left, round((y+rh)*h)-top
    if min(width, height) < 1:
        return
    sx, sy, sw, sh = _at(layer, frame, "crop", [0, 0, 1, 1])
    ih, iw = source.shape[:2]
    x0, y0 = min(iw-1, round(sx*iw)), min(ih-1, round(sy*ih))
    pixels = source[y0:max(y0+1, round((sy+sh)*ih)), x0:max(x0+1, round((sx+sw)*iw))]
    # Cover the rectangle while preserving the selected source aspect ratio.
    ih, iw = pixels.shape[:2]
    cw, ch = max(1, min(iw, round(ih*width/height))), max(1, min(ih, round(iw*height/width)))
    cx, cy = (iw-cw)//2, (ih-ch)//2
    pixels = pixels[cy:cy+ch, cx:cx+cw]
    angle = float(_at(layer, frame, "rotation", 0))
    opacity = float(_at(layer, frame, "opacity", 1))
    if not opacity:
        return
    if pixels.shape == (h, w, 4) and (left, top, width, height) == (0, 0, w, h) and not angle and opacity == 1 and frame != layer.get("flash") and not layer.get("mask"):
        # a full picture of graphics: only the part that has something in it is mixed
        bx, by, bw, bh = cv2.boundingRect(pixels[:, :, 3])
        if bw:
            part = pixels[by:by+bh, bx:bx+bw]; a = cv2.cvtColor(part[:, :, 3], cv2.COLOR_GRAY2BGR); roi = out[by:by+bh, bx:bx+bw]
            over = cv2.multiply(part[:, :, :3], a, scale=1/65025, dtype=cv2.CV_32F); keep = cv2.subtract((1.0,)*4, cv2.multiply(a, 1/255, dtype=cv2.CV_32F))
            cv2.add(cv2.multiply(roi, keep), over, dst=roi)
        return
    # Work at most at canvas resolution, even when an animated layer extends offscreen.
    tw, th = min(width, w), min(height, h)
    tile = cv2.resize(pixels, (tw, th), interpolation=cv2.INTER_AREA).astype(np.float32)/255
    alpha = tile[:, :, 3].copy() if tile.shape[2] == 4 else np.ones((th, tw), np.float32)
    rgb = tile[:, :, :3]
    if frame == layer.get("flash"):
        rgb = _flash(np.ascontiguousarray(rgb))
    if layer.get("mask") == "ellipse":
        yy, xx = np.ogrid[:th, :tw]
        alpha *= ((2*xx+1-tw)/tw)**2 + ((2*yy+1-th)/th)**2 <= 1
    alpha *= opacity
    plane = np.dstack((rgb*alpha[..., None], alpha))
    if angle or tw != width or th != height:
        matrix = cv2.getRotationMatrix2D((left+(width-1)/2, top+(height-1)/2), angle, 1)
        matrix = matrix @ np.array([[width/tw, 0, left+(width/tw-1)/2],
                                    [0, height/th, top+(height/th-1)/2], [0, 0, 1]])
        plane = cv2.warpAffine(plane, matrix, (w, h))
        left = top = 0
    x1, y1 = max(0, left), max(0, top)
    x2, y2 = min(w, left+plane.shape[1]), min(h, top+plane.shape[0])
    if x1 < x2 and y1 < y2:
        part = plane[y1-top:y2-top, x1-left:x2-left]
        roi = out[y1:y2, x1:x2]
        roi[:] = part[:, :, :3] + roi*(1-part[:, :, 3:])


def asset_path(project, asset):
    if asset == "project":
        return project
    folder = project.parent/"media"
    path = folder/asset
    if folder.is_symlink() or path.is_symlink() or not path.is_file():
        raise ValueError(f"Missing or invalid project asset {asset}")
    return path


def fingerprints(stack, folder):
    """Bind storyboard approval to the actual layer media, including the base shot."""
    validate(stack)
    names = {"project"} | {layer.get("asset", "project") for layer in stack["layers"]}
    digests = {}
    for name in names:
        digest = hashlib.sha256()
        with asset_path(folder/"cut.mp4", name).open("rb") as source:
            for block in iter(lambda: source.read(1024*1024), b""):
                digest.update(block)
        digests[name] = digest.hexdigest()
    return digests


def see_through(path):
    """The decoder that keeps a WebM's or MOV's transparency, or None when it has none. OpenCV always drops it."""
    if path.suffix.lower() not in (".webm", ".mov"): return None
    said = subprocess.run([env.ffmpeg(), "-hide_banner", "-i", str(path)], capture_output=True, text=True, errors="replace").stderr
    line = next((x for x in said.splitlines() if " Video: " in x), "")
    if re.search(r"alpha_mode\s*:\s*1", said, re.I): return {"vp8": "libvpx", "vp9": "libvpx-vp9"}.get((re.search(r"Video: (\w+)", line) or [0, ""])[1])
    return "" if re.search(r"yuva|argb|rgba|bgra", line) else None


class Frames:
    """Reads a see-through video frame by frame with ffmpeg, as BGRA."""
    def __init__(self, path, decoder, fps, size):
        self.path, self.decoder, self.fps, self.size, self.pipe, self.at = path, decoder, fps, size, None, -1

    def read(self, target):
        w, h = self.size; ahead = target - self.at - 1
        if self.pipe is None or not 0 <= ahead <= 30:
            self.close(); cmd = [env.ffmpeg(), "-v", "error", *(["-c:v", self.decoder] if self.decoder else []), *(["-ss", f"{(target - .5) / self.fps:.5f}"] if target else []), "-i", str(self.path), "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "bgra", "-"]
            self.pipe = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL); ahead = 0
        for _ in range(ahead + 1): data = self.pipe.stdout.read(w * h * 4)
        self.at = target
        return np.frombuffer(data, np.uint8).reshape(h, w, 4) if len(data) == w * h * 4 else None

    def close(self):
        if self.pipe is not None: self.pipe.stdout.close(); self.pipe.kill(); self.pipe.wait(); self.pipe = None


class Reader:
    def __init__(self, path):
        self.cap = None
        self.frames = None
        self.last = -1
        if path.suffix.lower() in IMAGE:
            self.image = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
            if self.image is None or self.image.dtype != np.uint8:
                raise ValueError(f"Expected an 8-bit image for {path.name}")
            if self.image.ndim == 2:
                self.image = cv2.cvtColor(self.image, cv2.COLOR_GRAY2BGR)
        else:
            self.cap = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
            self.fps = self.cap.get(cv2.CAP_PROP_FPS)
            if not self.cap.isOpened() or not self.fps > 0:
                self.close()
                raise ValueError(f"Cannot decode {path.name}")
            decoder = see_through(path)
            if decoder is not None:
                self.frames = Frames(path, decoder, self.fps, (int(self.cap.get(3)), int(self.cap.get(4))))

    def read(self, seconds):
        if self.cap is not None:
            target = round(seconds*self.fps)
            if self.frames is not None:
                if target != self.last:
                    self.image, self.last = self.frames.read(target), target
                    if self.image is None:
                        raise ValueError(f"Layer source too short at {seconds:.3f}s")
                return self.image
            if target != self.last:
                if target != self.last+1 and not self.cap.set(cv2.CAP_PROP_POS_FRAMES, target):
                    raise ValueError("Cannot seek to layer frame")
                ok, self.image = self.cap.read()
                if not ok:
                    raise ValueError(f"Layer source too short at {seconds:.3f}s")
                self.last = target
        return self.image

    def close(self):
        if self.cap is not None:
            self.cap.release()
        if self.frames is not None:
            self.frames.close()


class Compositor:
    def __init__(self, stack, project, fps=30):
        validate(stack)
        self.layers = sorted(stack["layers"], key=lambda layer: layer.get("z", 0))
        self.project = Path(project)
        self.fps = fps
        self.readers = {}

    def render(self, base, frame):
        active = [item for item in self.layers if item["start"] <= frame < item["end"]]
        keep = {item["id"] for item in active}
        for uid in self.readers.keys()-keep:
            self.readers.pop(uid).close()
        if not active:
            return base
        out = base.copy()
        for item in active:
            uid = item["id"]
            if uid not in self.readers:
                asset = item.get("asset", "project")
                path = asset_path(self.project, asset)
                self.readers[uid] = Reader(path)
            seconds = item.get("in_s", 0)+(frame-item["start"])*item.get("speed", 1)/self.fps
            image = self.readers[uid].read(seconds)
            if image.shape[2] == 4 and not image[:, :, 3].any(): continue      # nothing to see in this frame
            _draw(out, image, item, frame)
        return out

    def close(self):
        for reader in self.readers.values():
            reader.close()
        self.readers.clear()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


def grid_stack(timeline, sources, fps=30):
    """Bind PR2 events to row-major source specs. A flash occupies one output frame."""
    result = []
    for grid in timeline.get("compounds_v2", []):
        if grid["kind"] != "grid_reveal":
            continue
        events = sorted((e for e in timeline["events_v2"] if e.get("group") == grid["id"]
                         and e["kind"] == "tile_flash"), key=lambda e: e["frame"])
        count = grid["rows"] * grid["cols"]
        if sorted(e["tile"] for e in events) != list(range(count)) or not sources:
            raise ValueError("Missing grid observations or footage")
        start = round(grid["t"]*fps)
        last = start-1
        for event in events:
            tile = event["tile"]
            flash = round(event["t"]*fps)
            if flash <= last:
                raise ValueError("The output frame rate cannot separate these tile flashes")
            last = flash
            source = sources[tile % len(sources)]
            result.append({**source, "group": grid["id"], "id": f"{grid['id']}-{tile}",
                           "start": start, "end": flash+1, "flash": flash, "rect": event["rect"]})
    stack = dict(version=1, layers=result)
    validate(stack)
    return stack


def montage_timeline(timeline):
    """Remove only the spurious soft boundary inside a detected reveal. Never mutate the study."""
    grids = [g for g in timeline.get("compounds_v2", []) if g["kind"] == "grid_reveal"]
    if not grids:
        raise ValueError("No complete reference grid detected")
    shots = []
    for original in timeline["shots"]:
        shot = original.copy()
        if shots and any(g["t"] < shot["t0"] < g["end_t"] for g in grids):
            if shot["in"] not in ("blend", "mask", "dissolve"):
                raise ValueError("A cut inside the reveal needs manual review")
            shots[-1]["t1"] = shot["t1"]
            shots[-1]["d"] += shot["d"]
        else:
            shot["i"] = len(shots)
            shots.append(shot)
    return {**timeline, "shots": shots}


def montage_stack(timeline, cuts, duration, fps=30, slots=None):
    """Choose independent moving windows on the graded project, avoiding cuts where possible."""
    spans = [0, *[round(t*fps) for t in cuts], round(duration*fps)]
    stack = grid_stack(timeline, [{}], fps)
    # Deprioritize camera setup at the head of raw takes when other shots fit.
    setup = {a for a, slot in zip(spans, slots or []) if slot.get("in", 1) < .75}
    used = set()
    for item in sorted(stack["layers"], key=lambda s: s["end"]-s["start"], reverse=True):
        length = item["end"]-item["start"]
        if item["end"] > spans[-1]:
            raise ValueError("Reveal exceeds project duration")
        options = [(a, (a+b-length)//2) for a,b in zip(spans, spans[1:]) if b-a >= length]
        if not options:
            raise ValueError("No continuous shot long enough for the grid")
        shot, pick = min(options, key=lambda pair: (pair[0] in used, pair[0] in setup, pair[0]))
        used.add(shot)
        item["in_s"] = pick/fps
    return stack
