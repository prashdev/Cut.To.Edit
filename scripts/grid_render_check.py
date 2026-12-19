"""Reanalyze an exported opening. Compare its observed grid with a PR2 study."""
import argparse
import json
from pathlib import Path

import cv2

from cuttoedit.engine.regional import RegionalAnalysis


def check(timeline, path):
    reference = next(g for g in timeline["compounds_v2"] if g["kind"] == "grid_reveal")
    events = sorted((e for e in timeline["events_v2"] if e.get("group") == reference["id"]),
                    key=lambda e: e["frame"])
    capture = cv2.VideoCapture(str(path))
    fps = capture.get(cv2.CAP_PROP_FPS)
    if not fps:
        capture.release()
        raise ValueError("Cannot open video")
    analysis = RegionalAnalysis(fps)
    try:
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            analysis.add(frame, capture.get(cv2.CAP_PROP_POS_MSEC)/1000)
    finally:
        capture.release()
    measured = analysis.finish()
    grids = [g for g in measured["compounds"] if g["kind"] == "grid_reveal"]
    expected = [round(e["t"]*fps) for e in events]
    observed = next((g for g in grids if g["frame"] == expected[0]), None)
    if not observed:
        raise ValueError("No grid observed at the expected opening")
    tests = dict(
        dimensions=(reference["rows"], reference["cols"]) == (observed["rows"], observed["cols"]),
        order=reference["order"] == observed["order"],
        direction=reference["direction"] == observed["direction"],
        flash_frames=expected == observed["frames"],
        first_clear=observed["first_clear_frame"] == expected[-1]+1,
    )
    return dict(checks=tests, output_fps=fps, expected_frames=expected, observed=observed,
                clear_time_error_ms=round(1000*(observed["end_t"]-reference["end_t"]), 3),
                scope="Opening geometry and timing. Uses the PR2 detector on decoded output.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("analysis", type=Path)
    parser.add_argument("video", type=Path)
    args = parser.parse_args()
    result = check(json.loads(args.analysis.read_text())["timeline"], args.video)
    print(json.dumps(result, indent=2))
    if not all(result["checks"].values()):
        raise SystemExit("Grid timing or layout mismatch")
