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

## PR 3 • Opt-in compositing

Set `layered_grids=true` in remake_reel or auto_edit to compile complete
grid_reveal groups from a PR2 study. This explicitly selects montage editing.
The existing APIs default to false. Local reference audio requires
`music="reference"` in auto_edit. The compiler keeps the original timeline
rather than snapping the grid to another track. It rejects locks, a replacement
song, duration overrides and explicit static panel choices in this mode.
A new study is needed for projects without regional evidence.

The compiler combines a soft boundary inside the reveal into its underlying
shot before picking footage. It rejects conflicting hard cuts. It uses
independent time windows from the graded montage, assigning longest layers
first, preferring different shots and avoiding the start of raw takes when
possible. If few eligible shots exist some windows may repeat. Subject and
outfit similarity are not evaluated. The plan score does not certify the grid.

The PR2 order drives the reveal. Each flash is mapped from the measured
timestamp to the nearest output frame and lasts one frame. Each tile exits
on the next frame. If two flashes collapse onto one output frame, compilation
stops with a conflict. There is no hidden change to the project's 30 fps clock.

### Authoring a stack directly

Add this fragment to a plan. The layer is composited over the moving picture,
after the legacy picture layout and behind front graphics and captions.
Later entries win equal z ties. No layer audio is mixed.

```json
{
  "layer_stack": {
    "version": 1,
    "layers": [
      {
        "id": "detail",
        "asset": "project",
        "in_s": 2.4,
        "speed": 1,
        "start": 0,
        "end": 24,
        "z": 1,
        "rect": [0, 0, 0.5, 0.5],
        "crop": [0, 0, 1, 1],
        "rotation": 0,
        "opacity": 1,
        "mask": "rect",
        "keys": [
          {"frame": 15, "rect": [0.5, 0, 0.5, 0.5], "rotation": 5, "opacity": 0.85}
        ],
        "flash": 23
      }
    ]
  }
}
```

* Assets are the normalized project video or plain names in project/media.
  Use constant-rate MP4, MOV, MKV, M4V or WebM, or 8-bit PNG, JPEG or WebP.
  For variable-rate clips, normalize to constant cadence before binding.
  Independent readers seek by nominal frame rate. Speed zero holds a frame.
* Frame bounds and keyframe positions are integers on the output timeline.
  Each animated property interpolates linearly between its own keys. Rect
  controls position and size. Crop selects the source region, center-covered
  without stretching. Rotation uses degrees around the rectangle center.
  Masks are rect or ellipse and preserve embedded image transparency.
* Limits are 256 layers and 16 active at once. Short reads fail explicitly.
  Frame-based layers cannot be combined with post-approval pause insertion.
  Media hashes are saved with the storyboard and rechecked before export.
  A revision requires review through the normal storyboard flow.
* The core Compositor accepts another fps for isolated tests. The native
  GRWM sample used the PR2 grid_stack compiler and manually cropped moving
  assets at the reference cadence. The automatic sample uses the normal
  30 fps renderer and project shot windows from two selected raw clips.

### Repeat the checks

```sh
python -m unittest scripts.reference_tests scripts.composition_tests scripts.style_tests scripts.effect_tests scripts.regional_tests scripts.layer_tests
PYTHONPATH=. python scripts/grid_render_check.py /path/to/analysis.json /path/to/opening.mp4
```

The opening must begin at project time zero. The check decodes the output,
runs the existing regional detector, and checks dimensions, order, direction,
flash frames and first clear frame. This is a detector-based check, not an
independent visual quality score. A separate generated-pixel test checks each
tile against its expected source and the changing background on every frame.

## PR 4 • Moving comparisons

Use analyze_composition(reference_path, moving_panels=True) to inspect the
layout first. Then pass moving_panels=True to select_best_shots on the indexed
project with the same video. Supply roles and choices in initial reading order.
A product role keeps the full frame unless you explicitly set a crop anchor.
Check the storyboard, then use the existing review and approval flow.

This mode requires a pair of visibly distinct panels separated by dark gutters
throughout, with at least three consistent samples at both ends. Analysis uses
the existing sampled video clock, so short motions can be missed. Appearance
matching uses colour distributions, which can be confused by lighting changes
or similar subjects. Inspect identity manually. Ambiguous observations raise a
review error. No changes to the default route, static layouts or grid compiler.

Each panel retains a panel_id, its source pick and rect_track entries containing
normalized timeline position t, canvas rect in pixels, settled and cut flags.
Resize interpolates between observations. Opposite sides across a cut snap
to avoid crossing. Fitting may leave black margins. Preview and encoded checks
sample around changes. Automatic repair may widen the crop but cannot switch
a tracked source. Product and detail checks still need manual review.

Run python -m unittest discover -s scripts -p '*_tests.py' from the repository.
scripts/panel_tests.py generates a two-panel example. The GRWM opening is
a grid reveal and should remain on layered_grids. Use the PR 3 check above.

## PR 5 • Slot templates and targeted repairs

edit_slots is optional. It works on saved layer_stack v1 montages and Director
compositions. It does not change routing or automatically export. Inspect returns
the plan version, template revision, count, first 16 IDs, locks and a local
evidence path. Treat that evidence as private because it includes the full plan.
Use the returned version and revision on subsequent actions. Revision is null
until a policy exists.

1. Inspect the project and choose stable IDs. For the GRWM grid the middle-right
   cell is grid-0-5. For Director use panel-0, panel-1 in initial reading order.
2. Author with locks listing every slot to keep fixed. Author immediately saves
   a project-local policy. Re-authoring replaces locks. The active policy
   protects all plan fields except unlocked visual source and framing fields.
   Ordinary plan saves and undo also enforce it. Release explicitly to remove
   the policy before changing pacing, captions, audio or layout.
3. Use preview with slot and optional absolute frame. Repair with changes and
   commit=false to inspect a proposed edit. A layer accepts asset (project or
   local media filename), in_s, crop, opacity and rotation. A panel accepts
   widen or an indexed clip. A clip replacement uses the best non-overlapping
   eligible moment. Manually selected or anchored shots need manual review.
4. Repeat repair with commit=true and matching versions to save. Recheck the
   storyboard and obtain new approval through the existing project flow.
   These silent previews cover up to 45 frames at 30 fps before final grading,
   captions and sound. They cannot approve an export.

Example after inspect and author, replacing the version and revision below
with the values returned by the project.

    edit_slots(project_id="PROJECT", action="repair", expected_version=1,
               revision="REVISION", slot="grid-0-5", changes={"in_s":19.4})

The reusable schema 1 constraints in plans/constraints.json contain ordered
geometry, fixed frame timing, panel roles where present and locks. Author with
source_project to transfer constraints to an existing compatible plan. The
destination retains its own sources. Mismatched timing or layout is rejected.
This is a fixed-layout template. It does not synthesize new effects, retime
speech, infer rights or change external media. Locks apply to saved plan
fields, not external file replacement or export-time options. Use normal
media checks. Release policies before downgrading to an older client.

Run python -m unittest discover -s scripts -p '*_tests.py' from the repository.

## PR 6 • Reference verification and repair

Call verify_reference(project_id, ref_id) on an original-timing layered remake.
It compares the plan with the reference, decodes a silent preview for one group
(default first reveal) and optionally inspects a local video beginning at zero.
Pass group to select another event. Reports in plans/evidence distinguish
planned, preview and supplied file evidence. A supplied file is user-selected,
so its provenance is independent of the plan. Use constant-rate output. Missing
context is unverified. Detection uses the same regional model as analysis.
These results cannot establish storytelling quality, crop quality, sound sync,
speaker identity, or whether an unknown effect is visually identical.

Set repair=true to try up to two local remedies, timing first, then layout.
The first fully matching plan with a verified preview wins. To save, repeat with
commit=true and expected_version. No invented slots or changes to footage.
Active slot constraints may block repairs. A commit requires a fresh storyboard.
The summary describes the initial state and trials separately. Recheck after edits.

## PR 7 • Reusable transition recipes

Use transition_recipe(project_id, group) to inspect the layers sorted by ID.
For matching groups it lists the five closest local recipes by slot count,
geometry, order and duration. Propose changes to the returned version 1 steps
with relative 30 fps frame numbers. Keep 1–16 layers and at most 42 frames.
Allowed fields are start, end, flash, rect, opacity, rotation, keys, mask and z.
The target supplies its own sources, speed, crops and in-points. Check the
returned slot mapping before reuse. No paths, generated code or plugins.

Call action="preview" with the recipe or recipe_id and expected_version.
View the silent motion clip. Require explicit visual review for manual_review.
After confirmation, repeat the same proposal and version with review_id and
action="save" for local reuse or action="apply" for a plan revision.
A failed grid check cannot be promoted. If a reference interval has no matching
layer group, review it manually. This library does not automatically decompose
arbitrary footage into layers or invent a new renderer.

## PR 8 • Optional staged grid checks

After reviewing a full storyboard, call reference_preflight(project_id,
action="check", expected_version=N) on a layered remake. This explicitly enables
the guard, even when the check fails. The default is off. The status action
reads the last check. Export rechecks plan, study, storyboard, layer media and
project song fingerprints. It requires all reference grid previews to pass.
Normal storyboard approval remains necessary. Export encodes to a temporary
file beside the destination. Unexpected cadence, duration, grid mismatches or
stale evidence prevent publication. Check render_status for the evidence and
staged file. Inspect failures and refresh the storyboard and preflight.
Use action="disable" with the current version to return to ordinary checks.

Full-screen flash checks are advisory. For unlocked original-timing remakes,
verify_reference evidence includes flash_trial when applicable. Inspect the
proposed edit_plan operation before using it. It replaces ordinary flash FX
and may introduce rapid flashing. Respect requests for reduced motion. Leave it
unapplied unless requested. Review the final encoded result including captions,
grading, transitions, competing effects and audio. The guard does not certify
all effects, captions or music. Avoid concurrent renders of the same project.

### Validation and rollback

Run python -m unittest discover -s scripts -p '*_tests.py' in the project
environment. The unit fixtures are generated locally. The GRWM evidence JSON
is a separate integration record. To repeat on private footage, study the
original, build a layered montage, then test a copy with two rect values swapped
and a second copy missing one flash. Verify the mismatch before repair. Compare
a shortened encode with a complete one. Confirm failed checks keep an existing
destination intact. Never include local evidence folders in public packages.
Before rolling back, disable the guard, release active policies and retain a
copy of saved plans. Restore an older compatible plan and renew approval.
