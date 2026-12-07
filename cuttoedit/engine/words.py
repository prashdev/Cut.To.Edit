# Cut To Edit - Copyright (c) 2026 Prasheek Kamble. All rights reserved.
# Source-available under the Cut To Edit Source-Available License (see LICENSE). You may use it; you may not
# copy, redistribute, sell or publish modified versions of this code without written permission.
"""Word-level timestamps with Parakeet-TDT (sherpa-onnx). usage: python3 words.py input.mp4 out.json"""
from cuttoedit.env import ffmpeg as _ff, duration as _dur, HOME as _HOME, PARAKEET_DIR as _PK, SEG_MODEL as _SEG, SFX as _SFXDIR, chrome as _chrome
FF = _ff()
import sys, json, subprocess, tempfile, os, soundfile as sf, sherpa_onnx
_TMPW = os.path.join(tempfile.gettempdir(), "cuttoedit_words.wav")
P = str(_PK) + "/"
subprocess.run([FF,"-v","error","-y","-i",sys.argv[1],"-ac","1","-ar","16000",_TMPW],check=True)
rec = sherpa_onnx.OfflineRecognizer.from_transducer(encoder=P+"encoder.int8.onnx", decoder=P+"decoder.int8.onnx",
      joiner=P+"joiner.int8.onnx", tokens=P+"tokens.txt", model_type="nemo_transducer", num_threads=2)
a, sr = sf.read(_TMPW, dtype="float32")
s = rec.create_stream(); s.accept_waveform(sr, a); rec.decode_stream(s)
r = s.result; words = []; cur = None
for tok, ts in zip(r.tokens, r.timestamps):
    if tok.startswith("▁") or tok.startswith(" ") or cur is None:
        if cur: words.append(cur)
        cur = {"w": tok.lstrip("▁ "), "t0": round(ts, 2)}
    else: cur["w"] += tok
    cur["t1"] = round(ts + 0.08, 2)
if cur: words.append(cur)
for i in range(len(words) - 1): words[i]["t1"] = round(min(max(words[i]["t1"], words[i]["t0"] + .1), words[i+1]["t0"]), 2)
json.dump(words, open(sys.argv[2], "w"), indent=0)
print(r.text); print(" ".join(f"{w['w']}@{w['t0']}" for w in words))
