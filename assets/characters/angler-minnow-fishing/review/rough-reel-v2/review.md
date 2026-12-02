# Angler + Minnow — Reel-only Normal-tension rough revision

**Partial; rough checkpoint only.** The left cuff clears the vest and zip throughout the sampled cycle. Two new shoulder/hood joins still intersect in the saved candidate. No more pose iterations were made after the garment-clearance check failed on both attempts. No styling, runtime export, changes to Cast/Pull, or approval implied.

[Editable candidate](../../source/rough-reel-v2/angler-minnow-rough-reel-v2.blend) SHA-256 `c4793a6eac821630c4de4fb65db51553ff0520e8976f5a94b3792f734438b877`. Rough v1 SHA-256 still `093110226fe2cf658678428ccb2d597c6d6d3a2e4097eeeed8b63720d88af4e4`. This revises the user-approved **Normal** stance (not Strong Pull), using the original stance turnaround, hand-cycle close-ups and approved grip orthos linked in the [Minnow brief](../../../../props/minnow-rod/README.md#reel-only-rough-revision--normal-tension-approved).

## Watch and compare

- **24 fps playback:** [front](../../preview/rough-reel-v2/reel-front-four-cycles.mp4) · [left side](../../preview/rough-reel-v2/reel-side-four-cycles.mp4) · [crank-side pad view](../../preview/rough-reel-v2/reel-crank-four-cycles.mp4). Each decodes to 144 equally spaced frames, 6.000 s, scene f81–224. The 36-frame revolution takes 1.500 s; f117/153/189 are continuous repeat boundaries. The duplicate f225 is not encoded. The crank camera follows the rod, not the knob, so it retains the knob’s on-screen orbit. For file and ordered render-frame hashes see [playback.json](../../preview/rough-reel-v2/playback.json).
- **Matched stills:** [gameplay/stance, old and new at the same scale](matched-gameplay-stance.png) · [low phase, peak wrist and closest cuff](matched-cuff-clearance.png) · [front/side phases](reel-front-side-phases.png) · [pad phases, fractional seam and preview wrap](crank-phases-and-seams.png) · [flagged garment joins](garment-joins.png). Evidence uses temporary neutral Workbench value overrides, no material changes.

The front sheet shows the widened stance; the side makes the slight stagger and hips-back posture clearer. At f94.25 the v1 cuff disappears into the torso; in v2 the elbow follows the crank and the cuff silhouette stays exposed. In strict front the steeper blank crosses the face in projection; the matched gameplay and side views separate them. The crank-side view shows the right overhand wrap and the moving pinch around f81/f90. Inboard parts of the knob and one pad are occluded by the reel at parts of the orbit, notably around f99–108, so judge continuous contact from the measured surfaces as well. At f89.75 the working wrist still has an angle beyond the reference’s illustrated ~15–30° and the V4 free fingers can look stepped at close range. This is not a final hand polish pass.

## Saved-file checks

[Matched dense measurements](measurements.json) · [Independent checker results and per-sample left contacts](independent-check.json).

- **Preservation:** Cast and Pull action data hashes match, including channel paths, keys and handles. Quarter-frame evaluated hashes also match on **241 Cast and 233 Pull samples**, covering pose transforms, equipment controls, visibility and evaluated scene mesh/curve vertices. Rest bones, V4 shape data/weights, UV and material slot names, socket, equipment offset, scene object/driver wiring, NLA timing and preview ranges matched. Only `Reel` action data changed. V1 and fit V4 source hashes matched before and after.
- **Pinch:** independent Blender 4.5.16 checker, **609 samples** including **464 fractional**. Actual knob-mesh signed gap: index **−0.000274 to −0.000255 BU**, thumb **−0.003303 to −0.003279 BU**; radial opposition **159.65–159.70°**. No pad contact or opposition failures. Measured crank radius ~**0.20287 BU**. Signed samples use nearest outward normals on the evaluated closed knob, not wrist/socket distances.
- **Overhand support:** right palm **0.0871–0.0873 BU above** cork; all four distal pads touch and lie below the shaft, all end caps stay outside (>**0.01195 BU**), right cuff shows ~**+0.000307 BU** sampled cork clearance and no triangle crossings. Right wrist remained ~**23.04°**. Left wrist axis angle (forearm-to-hand) went from **9.76–49.55°** in v1 to **9.33–37.12°** in v2; at the original f94.25 concern it fell from **46.12° to 27.69°**. The peak shifts earlier to f89.75. Left elbow bend **69.15–82.13°**, right **25.20°**; angles are zero at straight.
- **Brace/load:** ankle lateral spread **0.965→1.151 BU**, stagger **0.407→0.455 BU**; rear/right turnout and slight lead-foot turnout keyed in the take. Soles remain ~**0.002 BU above** the reference plane (within **0.000006 BU** max per-vertex movement). Hips sit **0.075 BU farther back at f81**, and **0.054 BU lower** there; both knees remain bent, v2 **46.0–49.8°** across sides. Existing load channel gives **0.131–0.266 BU** tip deflection versus v1 max **0.121 BU**. At f81 the tip guide moves **0.112 BU forward** along −Y, though the support wrist itself is not translated forward in world space. The incline and the increased bend carry the tension read; no new line dynamics were made.
- **Loop:** independent checker returned no warnings for internal seams or `225→81`. Local one-sided finite differences at 0.025 frames give <**0.0000013 BU** extrapolated boundary residual, at most **0.01274 BU/s** linear and **1.25°/s** angular before/after velocity deltas over tracked crank, wrists, body and feet. At `224→81→82`, consecutive knob movements are **0.03991 / 0.03900 BU**, left wrist **0.03721 / 0.03844 BU**, hips **0.00236 / 0.00236 BU**, and both planted feet less than **0.0000003 BU** per interval. The finite step includes curvature; this is not a claim of mathematically zero acceleration.

## Clearance findings — not a blanket pass

Local scan: **145 quarter-frame samples**, first cycle f81–117 inclusive, **10,707** actor/actor and actor/equipment mesh pairs. Frame windows below repeat every 36 frames in the strip. Counts are BVH intersecting triangle pairs (not depth); quoted positive gaps are bidirectional vertex/triangle-centroid samples (not certified exact mesh distances). No new equipment-mesh crossing pair was found.

| Pair | V2 result / consequence |
|---|---|
| Left glove cuff vs vest/zip/torso | **0 crossings**. Closest sampled near vest badge eye at **f102.25**, **0.00745 BU**; closest vest leaf at f103.25 **0.06853 BU**; zip pull at f103.75 **0.21226 BU**. V1 cuff hit bound vest edge (46 pairs at f99.5) and zip pull (42 pairs at f97). |
| Rod equipment vs vest/zip/torso | **0 crossings**. Closest sampled was the knob to zip pull at **f97**, **0.34965 BU**. |
| Left arm mesh vs left vest leaf | **Inherited** shoulder-side join, still present at all samples (v1 peak 100 pairs; v2 **62 at f102**). The working glove cuff is a different mesh; it no longer enters the panel. |
| Right arm mesh vs right rolled hood | **New**, all 145 samples, **14 pairs** at f81. Under the right shoulder/hood join; no obvious silhouette break in the matched peak view, but there is actual mesh crossing. |
| Left sleeve vs left rolled hood | **New**, **f81–82.75 and f93–117**, peak **42 pairs at f107**. The sleeve tucks into the rolled hood edge at the shoulder, especially as the crank comes back up. This is separate from the eliminated cuff/zip issue and remains a garment acceptance blocker. |

## Reopen or reproduce

**Independent review and playback checkpoint:** The motion reviewer provisionally scored v2 88/100 (weight/contact 27, arcs/timing 28, pose clarity 20, silhouette/loop 13). The reference targets are `concept art/minnow-rod/angler-reeling-stance-turnaround.jpg` and `concept art/minnow-rod/minnow-rod-reeling-hand-cycle-close-ups.jpg`. The stance and freer elbow improved; the wrist still hinges at f89–91. A separate 1× browser playback check showed every expected frame for all three MP4s over two full passes, without skipped or held frames at the internal seams. The slight wait at native file restart is player transport, not a crank reset. The shoulder crop at f105–108 confirms the left sleeve tucks under the rolled hood. Garment clearance remains unresolved; pose edits stopped after the second failed check. The user has not yet approved v2.

The builder imports the read-only V4 fit to reconstruct source pose matrices, then writes just an editable quaternion/controls `Reel` action onto a copy of rough v1. No per-clip changes via shared drivers. Use the saved candidate for independent checks; Blender saves may yield a new file hash on rebuild. Keep the frozen handoff copy before running the builder.

```sh
p=assets/characters/angler-minnow-fishing/source/rough-reel-v2
old=assets/characters/angler-minnow-fishing/source/rough-v1/angler-minnow-rough-v1.blend
new="$p/angler-minnow-rough-reel-v2.blend"
d=$(mktemp -d /tmp/opencode/minnow-reel-review.XXXXXXXX)
blender -b --factory-startup -t 4 --python-exit-code 1 --python "$p/build_reel.py"
blender -b --factory-startup -t 4 --python-exit-code 1 --python "$p/measure_reel.py"
blender -b --factory-startup -t 4 "$old" --python-exit-code 1 \
  --python "$p/render_reel.py" -- "$d" old stills joins
blender -b --factory-startup -t 4 "$new" --python-exit-code 1 \
  --python "$p/render_reel.py" -- "$d" new stills joins front side crank
python3 "$p/pack_reel.py" "$d" stills video
# Independent checker, where the coordinator's temporary install is available:
/tmp/opencode/minnow-diag.ALgMx7xR/check-minnow "$new" "$d/independent.json"
```

Blender 4.5.16, Workbench, Pillow, GStreamer (`pngdec`, `x264enc`, `mp4mux`, H.264 decode and Python GI). Coordinator: review the stance/hand read at 1×, then decide whether to accept the documented shoulder join risk for rough review or authorize a separate correction. Do not advance to styling or integration on this report.
