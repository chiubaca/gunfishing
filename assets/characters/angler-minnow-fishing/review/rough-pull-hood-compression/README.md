# Pull-local hood compression — rough study, not an acceptance candidate

[Pinned study](../../source/rough-pull-hood-compression/angler-minnow-rough-pull-hood-compression.blend) ·
[Apply script](../../source/rough-pull-hood-compression/apply_hood.py) ·
[Geometry metrics](metrics.json) · [Gate audit](gates.json)

Baseline v3c SHA-256 `49258f789a2c78b0bbd63a7462225057d08adccfbe5b66730c57c3da234f09fa`. Hood study SHA-256 `1b966287c1699dcc06dd3a49952c027f1cb8f2bf2d445e9197923121eaed30f5`. Blender 4.5.16 LTS (`3f6797307da5`). No wrist rebake, runtime export, or approval of the rough animation is implied.

## Change

Only `Hood • rolled throat 1` has new relative shape keys and a private Key action. `Pull pressure — loaded` offsets the cross-section centers inward and slightly up, and flattens them mildly along the pressure axis. The front falloff is shallower than the outer shoulder to keep the skin contact below the cotton cap. `Pull pressure — splice` moves just three neighboring cross-sections up by at most `.006 BU` at f250 and f294. Both caps, the far rings, the Basis, the sleeve, the skeleton and all other objects are protected. No visibility edits or scene/rig timing edits are saved. Removing the corrective keys/action or disabling that action and zeroing both shapes restores the original hood.

The action is keyed in the **scene frame clock** of the existing timed Cast/Reel/Pull study, not added to the rig or its Pull strip. It is zero at and outside f248.5–295.5 (within the f245–303 Pull segment). Both curves use monotone Bézier transitions with horizontal first derivatives at their keys and constant zero extrapolation. The splice relief and loaded patch do not overlap in time. This does not authorize retiming the rig, shifting the Pull strip, or reuse with a different shoulder pose.

## Reopened-source results

**Pass: both fixed-pose anchors.** Cotton/hood went from 12 triangle pairs to none at f250, and from 6 to none at f294. Minimum evaluated surface gaps are `.001296 BU` and `.005218 BU`, respectively; no containment at either anchor. All rig pose matrices, including the wrist, match the v3c input in 1,857 frames/subframes; the other evaluated objects match at integer and direct-jump samples. Saved original actions, scene clock and NLA, rest rig/socket, topology, UVs, weight and material-slot data also match. The v3c wrist drift is intentionally retained in this component study.

**Pass: local shape, timing, and buried skin.** The loaded key changes 66 of 110 vertices (six rings, including falloff); the splice key changes 33 of those. The other 44 match exactly in evaluation. Maximum displacement is `.051288 BU`; the smallest evaluated ring area ratio is `.752`, minimum triangle area ratio `.748`, and worst triangle normal dot `.9837` against v3c. No nonadjacent hood self-intersection or new sampled hood counterpart collision. Maximum corrective step is `.001131 BU` per 1/32 frame, with `.000018 BU` or less at the exterior gate boundary steps. Hood shape/visibility match exactly on 481 Cast poses, 1,153 Reel poses and 90 exterior Pull poses. The evaluated hood is history-independent on the tested reverse/repeated direct jumps. Across f250–294, none of the 148,659 raw-skin/hood witnesses lies outside the cotton, and no reconstructed skin/hood contact segment exits the cotton. The closest witness is `.001826 BU` inside at f269.25 (v3c `.010423 BU`), a tighter margin that should be rechecked on the arm rebake.

**Fail: loaded external seam clearance.** Cotton still intersects the collar on 1,223/1,409 poses at 1/32 frame (v3c 1,249); all 897 f259–287 samples still intersect. The table reports estimated camera-exposed seam length, averaged over all sampled poses including zeros. Lower is better. One gameplay angle worsens under load, even though whole-window means improve.

| View | f250–294 mean BU, v3c → study | f259–287 mean BU, v3c → study | Loaded hit poses out of 227, v3c → study |
|---|---:|---:|---:|
| Saved full-figure oblique | .09778 → .08434 | .08469 → .06710 (−21%) | 225 → 224 |
| 06 Gameplay scale | .01994 → .00976 | .02996 → .01518 (−49%) | 71 → 45 |
| V3 Gameplay | .05965 → .05748 | .03507 → .03921 (**+12%**) | 102 → 105 |
| V3 Front | .07219 → .06543 | .10245 → .09429 (−8%) | 227 → 226 |

The study's worst exposed oblique arc is `.39082 BU` at f254, and its worst V3 Gameplay arc is `.37047 BU` at f259 (loaded v3c peak `.31874 BU` at f259). Both side-biased views had no exposed seam in either file. The baseline hood point on triangle `(53,65,54)` with barycentrics `(3,1,2)/6` is `.125956 BU` inside the unchanged cotton at f272.5. Independently of tessellation, baseline hood vertex `56` (zero-based) is `.118505 BU` inside the cotton at f287 (world-space BVH nearest distance and closed-cotton parity, as used in `measure.py`). Under **any** hood-only displacement bounded by this study's `.051288 BU` maximum, at least `.067218 BU` of that vertex's burial is unavoidable. The refined study's sampled depth peak is `.126084 BU` at f287.75. This is a lower bound for strict geometric separation, not a claim that every exposed part of the seam is unavoidable.

**Disposition:** stop hood-only clearance iteration. Retain the splice key as a viable small correction; do not treat the loaded key as a clearance fix. The smallest scope expansion worth testing is a Pull-only corrective on the contacting **proximal folded cotton** in addition to the hood, preserving the outer sleeve read, skin coverage, and all approved rig poses. It would need separate authorization and actual evaluated seam checks; a deep hood-only displacement would contradict the requested slight roll compression.

## Matched proof

- [Shoulder against the prior rod-space camera](matched-shoulder.png) — gate exterior f248 and f296, both anchors, and loaded shoulder/roll shape.
- [Saved full-figure oblique](matched-oblique.png) and [V3 Gameplay](matched-gameplay.png) — same cameras, framing and neutral Workbench settings in each before/after pair. Compare f254.28125 for the incoming overlap, then f259.75, f264.34375 and f287 for the loaded read.
- [V3 Front](matched-front.png) — close angle with the residual sleeve line. Check f268.46875 and f285.5; the compressed roll still reads as a continuous collar. The side-biased shoulder view alone does not establish seam clearance.
- [Alpha silhouette comparison](still-silhouettes.json) — thresholded at alpha 128 at the original still resolution. In the six samples each, the full-figure oblique outer silhouette changes by at most 3 pixels (of 31,723 covered pixels at f294), and V3 Gameplay by 10 (of 48,686 at f259.75), both at 704×572. The rod-space shoulder masks match at all eight samples, and both full RGBA buffers match at f248 and f296. The registration floor was suppressed in both render passes only, to read the silhouette. No clothing, skin, or gear was isolated or hidden.

## How to reproduce

From the repository root, with Blender 4.5.16 and Python with Pillow and DejaVu Sans. The apply script refuses both an existing output and a second application to the hood. Reruns recreate the authored data; the published pin identifies the exact study file used for review.

```bash
set -e
A=assets/characters/angler-minnow-fishing
D="$A/source/rough-pull-hood-compression"
R="$A/review/rough-pull-hood-compression"
B="$A/source/rough-pull-v3c/angler-minnow-rough-pull-v3c-study.blend"
C="$D/angler-minnow-rough-pull-hood-compression.blend"
S=$(mktemp -d /tmp/opencode/pull-throat-replay.XXXXXXXX)
export OPENBLAS_NUM_THREADS=1
run() { blender -b --factory-startup --disable-autoexec -t 3 --python-exit-code 1 "$@"; }
sha256sum "$B" "$C"
run --python "$D/apply_hood.py" -- --output "$S/rebuilt.blend"
run --python "$R/measure.py" -- --candidate "$C" --report "$S/metrics.json"
run --python "$R/measure.py" -- --candidate "$C" --gates-only --report "$S/gates.json"
run "$B" --python "$R/stills.py" -- "$S/stills" --render base
run "$C" --python "$R/stills.py" -- "$S/stills" --render compression
python3 "$R/stills.py" "$S/stills" --pack "$S"
sha256sum "$B" "$C"
```

The same applier can take the coordinator's separately rebaked same-shoulder study as `--input "$REB" --expect-sha "$REB_SHA" --output "$S/arm-plus-hood.blend"`, where `REB_SHA` is that study's pinned SHA. It verifies the private hood object, rest coordinate/topology digest and Pull scene clock, not arm trajectory equivalence. The callable `apply(scene)` only adds hood keys/action in memory. A scratch apply and exterior gate replay passed against `source/rough-pull-v3d/wrist-corrected-base.blend` (`f843ef3677de28b2472814941bbc3c1b345215dcc47fccd1915d4671c49e4db3`, unchanged). Saved scope hashes and nine evaluated rig/other-object snapshots matched the input. This is input compatibility, not integrated clearance. For integration, rerun `measure.py --base "$REB" --candidate "$S/arm-plus-hood.blend"` and the separate wrist/contact checks.

### Metric definitions

- Collision/shape sweep at 1/32 frame in f248–296. Pair counts are overlapping evaluated BVH triangles, not volumes. Raw skin is checked separately: parity against closed cotton for all triangle intersection edge hits and centroids, plus a cotton-surface ray test along each reconstructed skin/hood intersection segment. Segment reconstruction excludes numerically point-length segments and does not cover coplanar degeneracy.
- Exposed collar/sleeve seam uses four in-frame occlusion rays per crossing segment, with a `.00002 BU` self exclusion. Reported arc length is an estimate of **camera-visible geometric interpenetration**, not pixel salience or proof that any untested viewing direction is clear. Sampling is 1/8 frame plus the explicitly probed fractional extrema. Exact splice surface gaps use bidirectional vertex-to-surface distances and interior edge-to-edge minima.
- Penetration is a 1/6-triangle barycentric hood surface grid against closed cotton, at 1/4 frame. It is not the distance visibly protruding from the cotton. Frame/pose sweeps are sampled, not a continuous collision solve.
