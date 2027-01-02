# Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
# Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
# copy, redistribute, sell or publish modified versions of this code without written permission.
"""Eyes for the prompt box: what is in a picture, and is somebody smiling? Runs on this computer, nothing is sent.

- SigLIP 2 (Google, Apache 2.0) compares a picture with fixed phrases. Only its picture half is used (95 MB, downloaded once); the phrases were turned
  into numbers beforehand (models/phrases.npz).
- MediaPipe Face Landmarker (Google, Apache 2.0) measures smiles and open eyes (4 MB).
Without these files everything still works, with the older, simpler choice."""
import hashlib
import shutil
import urllib.request
import zipfile

import cv2
import numpy as np

from cuttoedit import env

HERE = env.ENGINE / "models"
VISION = env.MODELS / "siglip2-base-vision-int8.onnx"
FACE = env.MODELS / "face_landmarker.task"
FILES = {
    VISION: ("https://huggingface.co/onnx-community/siglip2-base-patch16-224-ONNX/resolve/dedd1e35000301332db9d8d769b3c0f9d5af72ad/onnx/vision_model_quantized.onnx",
             "5f2b401c1a4fc095702a5d45348e17ad46c4f87064085365b43c6e8eaa5c0070"),
    FACE: ("https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task",
           "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff")}
SHARPNESS = 100.0                       # SigLIP similarities sit close together; this spreads them into shares
SUBSET = [0, 1, 4, 5, 6, 7, 8, 10, 13, 14, 17, 21, 33, 37, 39, 40, 46, 52, 53, 54, 55, 58, 61, 63, 65, 66, 67, 70, 78, 80,
          81, 82, 84, 87, 88, 91, 93, 95, 103, 105, 107, 109, 127, 132, 133, 136, 144, 145, 146, 148, 149, 150, 152, 153, 154, 155, 157, 158, 159, 160,
          161, 162, 163, 168, 172, 173, 176, 178, 181, 185, 191, 195, 197, 234, 246, 249, 251, 263, 267, 269, 270, 276, 282, 283, 284, 285, 288, 291, 293, 295,
          296, 297, 300, 308, 310, 311, 312, 314, 317, 318, 321, 323, 324, 332, 334, 336, 338, 356, 361, 362, 365, 373, 374, 375, 377, 378, 379, 380, 381, 382,
          384, 385, 386, 387, 388, 389, 390, 397, 398, 400, 402, 405, 409, 415, 454, 466, 468, 469, 470, 471, 472, 473, 474, 475, 476, 477]
SMILE, BLINK, JAW = (44, 45), (9, 10), 25
_NET, _FACE = {}, {}


def ready(): return VISION.is_file() and FACE.is_file()


def fetch(say=lambda s: None):
    """Download what is missing, check it, and only then put it in place."""
    env.MODELS.mkdir(parents=True, exist_ok=True)
    for path, (url, digest) in FILES.items():
        if path.is_file(): continue
        say("Getting the picture model (about 100 MB, only the first time)"); tmp = path.with_suffix(".part"); h = hashlib.sha256()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "cut-to-edit"}), timeout=60) as r, tmp.open("wb") as f:
                while data := r.read(1 << 20): f.write(data); h.update(data)
            if h.hexdigest() != digest: raise RuntimeError("the picture model did not download correctly")
            shutil.move(tmp, path)
        finally: tmp.unlink(missing_ok=True)


def upright(im):
    """The part of a picture that a 9:16 video shows."""
    h, w = im.shape[:2]; k = min(w, h * 9 // 16); return im[:, (w - k) // 2:(w - k) // 2 + k]


def describe(images):
    """-> for every picture {group: share}: joy, person, view, action, detail, city, road, dull. Shares add up to 1."""
    if not images: return []
    if "net" not in _NET:
        _NET["net"] = cv2.dnn.readNetFromONNX(str(VISION)); d = np.load(HERE / "phrases.npz"); _NET["words"] = d["vectors"].astype(np.float32); _NET["groups"] = [str(g) for g in d["groups"]]
    net, words, groups = _NET["net"], _NET["words"], _NET["groups"]; names = list(dict.fromkeys(groups)); out = []
    for im in images:
        x = cv2.cvtColor(cv2.resize(im, (224, 224), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB).astype(np.float32) / 127.5 - 1
        net.setInput(x.transpose(2, 0, 1)[None]); v = net.forward("pooler_output").ravel(); v = v / np.linalg.norm(v); s = words @ v
        best = np.array([max(s[i] for i, g in enumerate(groups) if g == n) for n in names]); p = np.exp((best - best.max()) * SHARPNESS); p /= p.sum(); out.append({n: round(float(q), 3) for n, q in zip(names, p)})
    return out


def _landmarker():
    if "marks" not in _FACE:
        from ai_edge_litert.interpreter import Interpreter
        with zipfile.ZipFile(FACE) as z: a, b = z.read("face_landmarks_detector.tflite"), z.read("face_blendshapes.tflite")
        for name, data in (("marks", a), ("shapes", b)): _FACE[name] = Interpreter(model_content=data); _FACE[name].allocate_tensors()
    return _FACE["marks"], _FACE["shapes"]


def expression(im, row):
    """One face found by YuNet (x, y, w, h, eyes, nose, mouth) -> {smile, eyes, size}, each 0 to 1. None when it is no clear face."""
    marks, shapes = _landmarker(); x, y, w, h = (float(v) for v in row[:4]); rx, ry, lx, ly = (float(v) for v in row[4:8]); angle = np.degrees(np.arctan2(ly - ry, lx - rx)); side = max(w, h) * 1.5
    m = cv2.getRotationMatrix2D((x + w / 2, y + h / 2), angle, 256 / side); m[:, 2] += 128 - np.array([x + w / 2, y + h / 2])
    crop = cv2.cvtColor(cv2.warpAffine(im, m, (256, 256), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE), cv2.COLOR_BGR2RGB).astype(np.float32)[None] / 255
    marks.set_tensor(marks.get_input_details()[0]["index"], crop); marks.invoke(); out = {d["name"]: marks.get_tensor(d["index"]) for d in marks.get_output_details()}
    if float(out["Identity_1"].ravel()[0]) < .5: return None
    pts = out["Identity"].reshape(478, 3)[SUBSET, :2].astype(np.float32)[None]
    shapes.set_tensor(shapes.get_input_details()[0]["index"], pts); shapes.invoke(); b = shapes.get_tensor(shapes.get_output_details()[0]["index"]).ravel()
    return dict(smile=round(float(np.mean([b[i] for i in SMILE])), 2), eyes=round(1 - float(max(b[i] for i in BLINK)), 2), size=round(h / im.shape[0], 3))


def faces(im, detector, least=.6):
    """Every clear face in a picture, in YuNet rows, biggest first."""
    h, w = im.shape[:2]; detector.setInputSize((w, h)); f = detector.detect(im)[1]; return sorted([r for r in (f if f is not None else []) if r[-1] > least], key=lambda r: -r[3])
