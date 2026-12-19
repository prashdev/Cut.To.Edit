# Reference timing and scoring

The default reader and renderer keep legacy transition endpoints. To opt in, put
`"effect_version": 1` on a new plan. Keep the original unversioned plan for rollback.
Changing this field invalidates storyboard approval just like another plan edit.
Do not silently migrate a saved project. No new MCP calls or dependencies are needed.

```json
{
  "effect_version": 1,
  "cut_times": [1, 3, 5, 7],
  "transitions": [
    {"type": "dissolve", "t": 3, "dur": 0.2},
    {"type": "punch_in", "t": 5, "dur": 0.2}
  ]
}
```

Supply actual adjacent cut times for handle limits. At the existing 30 fps output
rate the dissolve spans [84,96) and the punch spans [150,156). A symmetric mix
shortens on both sides to fit its nearest known boundary. An empty interval
falls back to a cut. The adapter cannot infer unreported trims. Legacy effects
on the separate fx track keep their t0 and t1 timing.

## Evidence

* The registry in engine/effects.py describes plan.transitions and feeds the MCP
  playbook. Version 1 rejects unknown transition IDs. Use canonical IDs in plans.
* The study command writes effects.v1.json alongside analysis.json. The former
  preserves all measured events with stable indices within that study. Its frame
  values are estimates from study seconds, not original presentation timestamps.
  Transition learning still reads older studies. No new detector is implied.
* The Judge matches by family, panel or target, and time. It maximizes the
  number of chronological pairs then minimizes total absolute time error.
  Reported plan scores can change for old projects. Unknown types are disclosed
  separately. Extras are counted separately from the reference-based score.
  A planned transition or repeated detection cannot establish multiple visible cuts.
* Preview effect_checks.json separates unsupported IDs, unverified samples,
  visible changes, and cutout-to-flash adaptations. A full render also reports
  skipped events with no sample. render_status exposes compositor_visibility.
  Verified here means an observed pixel change at that stage of composition.
  It says nothing about final occlusion, semantic accuracy or reference likeness.
  Partial previews cannot establish that an unsampled effect was skipped.
* This change does not introduce moving panels, a freeze-anchor cache, native
  VFR rendering or automatic GRWM tile detection.

## Regression checks

Run from a checkout with the application dependencies installed.

```sh
python -m unittest scripts.reference_tests scripts.composition_tests scripts.style_tests scripts.effect_tests
PYTHONPATH=. python scripts/animation_smoke.py
```

The smoke test needs configured models and Chromium. For a legacy render check,
generate two seconds of FFmpeg testsrc2 at 1080x1920 and 30 fps with a sine audio
track. Use this identical unversioned plan on the base and candidate checkouts.

```json
{"transitions":[{"t":0.5,"type":"dissolve","dur":0.2},{"t":1.0,"type":"punch_in","dur":0.2},{"t":1.5,"type":"whip_right","dur":0.1}]}
```

Run `python -m cuttoedit.engine.compose input.mp4 plan.json output.mp4` in each.
Compare video and audio in the same environment. For preview parity also compare
PNG stills with CUTTOEDIT_STILLS=0.30,0.40,0.50,0.60,0.70,0.9667,1,1.1,1.2,1.50
and a directory as the output argument.

## Native regional observations (PR 2)

Study samples every decoded frame, before letterboxing, on the original OpenCV
decode pass. It keeps 12×12 luminance statistics and candidate boundary contrast
rather than retaining full-resolution frames. Times come from the decoder in
seconds. When a timestamp is missing, negative or non-increasing, the analyzer
advances by one nominal frame and counts the estimate. These timestamps do not
replace the existing source-to-output clock.

Three additional fields in analysis.json sit under timeline.

* regional_clock records decoded frame count, nominal rational fps and estimated timestamp count.
* events_v2 contains full_flash and tile_flash observations. Frames are zero-based,
  intervals exclude end_frame and end_t, and rect uses normalized x, y, width,
  height. Tile indexes run left to right from the top row. group links a tile to a grid.
* compounds_v2 contains grid_reveal sequences and flash_cut_candidate hypotheses.
  The latter flag a strong difference across a bright pulse. Motion can also
  produce this difference. No shot is inserted, removed or retimed by these fields.

The MCP tool inspect_reference_events(ref_id, offset=0, limit=50) pages through
observations and compounds. Previous studies remain usable and return unavailable
from this optional inspector. The regular summary includes counts and up to three
example grids. These observations do not imply that the plan or output reproduced
a detected transition. Legacy effect indexes, approval, route and export stay separate.

### Scope and limitations

Look for short, bracketed bright pulses and complete sequences of single-frame
tile flashes on equal, axis-aligned 2×2, 2×3, 3×2, 3×3 or 4×4 grids. Each tile
must fire once. Require localized peaks, changed content and a drop in internal
boundary contrast. Direction is inferred from the perimeter traversal. The first
clear frame is inferred as the frame after the final pulse. Partial, rotated,
overlapping, unflashed or irregular collages can go undetected. There is no
independent recovery of the original background or per-layer source identities.

### Reproduction

Run in a configured checkout. The GRWM integration test needs the original
501-frame MP4. It reads the generated study without redistributing any footage.
All fixture-specific frame numbers live in the test script.

```sh
python -m unittest scripts.reference_tests scripts.composition_tests scripts.style_tests scripts.effect_tests scripts.regional_tests
python -m cuttoedit.engine.study /path/to/reference.mp4 /path/to/new-study
python scripts/grwm_regression.py /path/to/new-study/analysis.json
```

For exact legacy comparisons use the same Python hash seed on both revisions,
normalize the study output directory and omit only the three added fields.
The existing text-style estimator may break equal-frequency colour ties differently
between Python processes. No changes to that estimator are required.
