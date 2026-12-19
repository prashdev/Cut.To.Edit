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
