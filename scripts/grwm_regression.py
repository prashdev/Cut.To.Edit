"""Check a local GRWM study without committing media. See REFERENCE_EFFECTS.md."""
import argparse
import json
from pathlib import Path


def check(timeline):
    expected = [46, 68, 80, 115, 125, 137, 161, 216, 227, 261, 271, 284, 300,
                308, 355, 363, 371, 379, 387]
    order = [0, 1, 2, 5, 8, 7, 6, 3, 4]
    clock = timeline["regional_clock"]
    events = timeline["events_v2"]
    compounds = timeline["compounds_v2"]
    tiles = [e for e in events if e["kind"] == "tile_flash"]
    flashes = [e for e in events if e["kind"] == "full_flash"]
    grids = [g for g in compounds if g["kind"] == "grid_reveal"]
    checks = {
        "source_clock": clock["frames"] == 501 and clock["fps"] == [2997, 125]
                        and clock["estimated_timestamps"] == 0,
        "full_flash_frames": [e["frame"] for e in flashes] == expected,
        "one_frame_duration": all(e["end_frame"] == e["frame"]+1 for e in flashes+tiles),
        "tile_frames": [e["frame"] for e in tiles] == list(range(0, 17, 2)),
        "tile_order": [e["tile"] for e in tiles] == order,
        "tile_exits": [e["exit_frame"] for e in tiles] == list(range(1, 18, 2)),
        "grid": len(grids) == 1 and grids[0]["order"] == order
                and grids[0]["rows"] == grids[0]["cols"] == 3
                and grids[0]["direction"] == "clockwise"
                and grids[0]["frame"] == 0
                and grids[0]["first_clear_frame"] == grids[0]["end_frame"] == 17
                and all(e["group"] == grids[0]["id"] for e in tiles),
        "time_mapping": all(abs(e["t"] - e["frame"]*125/2997) < .00001
                            and abs(e["end_t"] - e["end_frame"]*125/2997) < .00001
                            for e in events + compounds),
    }
    return dict(checks=checks, clock=clock, events=events, compounds=compounds,
                scope="Source analysis only. Cut candidates are hypotheses. No render verification.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("analysis", type=Path)
    args = parser.parse_args()
    report = check(json.loads(args.analysis.read_text())["timeline"])
    print(json.dumps(report, indent=2))
    if not all(report["checks"].values()):
        raise SystemExit("Native-frame regression failed")
