# Minnow Pull — left-hand support wrap study v1

Rough-motion checkpoint only. [Editable candidate](../../source/rough-pull-wrap-study/angler-minnow-pull-wrap-study-v1.blend) SHA-256 `ba6f1427819c8f191ed31fd39a7a598bf2923390c8ddb435ef438df14d1d32a3`, built from [frozen Pull v2](../../source/rough-pull-v2/angler-minnow-rough-pull-v2.blend) SHA-256 `d55d9be6af156578e89f46f3527092951bdd7ba8ae64bd2cdd097d33e2b1a75d`. The approved lift timing, flex, feet, body arc and right grip are not part of this study. The two-digit left support pinch is superseded by the new wrap; the crank grip at departure and recovery stays as supplied.

- **Review stills:** [Dorsal and phases](matched-dorsal-phases.png) · [Underside](matched-underside.png) · [Gameplay-camera crops](matched-gameplay-details.png)
- **24 fps:** [Matched dorsal](../../preview/rough-pull-wrap-study/pull-wrap-matched-dorsal.mp4) · [Matched gameplay](../../preview/rough-pull-wrap-study/pull-wrap-matched-gameplay.mp4) · [Playback verification](../../preview/rough-pull-wrap-study/playback.json)
- **Audit:** [Before/after actual mesh samples](measurements.json) · [Outer-window merge probe](merge-probe.json) · [Head/clothing context diagnostic](context-crossings.json)

**Status: partial.** The whole-hand hold and bounded merge pass. Do not accept this as a clean Pull: the fingers still cross the spool-to-guide line briefly in transit, and the held left gauntlet crosses the cheek in the context diagnostic. This candidate is review evidence and a modular component, not an accepted replacement.

See the user’s [whole-hand grip reference](../../../../../concept%20art/minnow-rod/minnow-rod-grip-front-side-top.jpg) for the power-grip form, not a literal right-to-left mirror; the [bite brace](../../../../../concept%20art/minnow-rod/angler-cast-idle-bite-sequence.jpg) for the supported pull, and the [reel close-ups](../../../../../concept%20art/minnow-rod/minnow-rod-reeling-hand-cycle-close-ups.jpg) for the starting pinch only.

## What to review

- **f245–250:** original stationary-knob pinch and departure. Changes start strictly after f250, not at either boundary.
- **f251–254.875:** four fingers uncurl into an open cup. The middle/ring lead the closure, then the index and little finger, with the thumb folding across on the near side. The hand seats on the proximal bare blank ahead of the reel.
- **f255–287:** full-hand loaded hold. In the underside view the fingertips curl back toward the palm instead of continuing as long straight strands; the dorsal view shows the closed knuckle row. The palm tracks the evaluated blank’s local centerline and tangent while it flexes.
- **After f287:** thumb gives first and the fingers reopen into the cup as the palm leaves. The delta blends back to the input pose before f294. f294–303 is the original input return, including its known unresolved issues.

The stills and playback use matching cameras in both versions. Dorsal and underside are tied to the protected rod, not the revised hand. The gameplay inserts are equal-size crops of actual frames from the frozen gameplay camera, with identical per-phase crop centers derived from the unmodified equipment transform. Colors are grayscale render-only separation, not asset styling.

## Measured on the saved blend

Blender evaluated **465 poses per version** at one-eighth-frame intervals. The loaded rows below count a triangle crossing on the distal pad (not the end cap), with an interior point confirmed by ray parity against the closed, flexed blank. Depths are sampled surface distances, not exact maxima or a force estimate. Opposition is about the evaluated shaft centerline, relative to the mean direction of the four finger patches.

| Left surface | Frozen f255–287 | Study f255–287 | Study sampled depth (BU) |
|---|---:|---:|---:|
| Index | 257/257 | 257/257 | .00323–.00353 |
| Middle | 0/257 | 257/257 | .00242–.00256 |
| Ring | 0/257 | 257/257 | .00252–.00266 |
| Little | 0/257 | 257/257 | .00128–.00173 |
| Thumb | 257/257 | 257/257 | .00423–.00523 |
| Palm | 0/257 | 257/257 | .00415–.00434 |

- **Acquisition/release:** middle first at f254.0, ring f254.125, little f254.375, index and palm f254.5, opposing thumb f254.625. Thumb's last sampled contact at f287.25; remaining digits and palm release by the first sample at f288. Compare f252 → f254.5 → f255 and f287 → f288.5 → f289 in the dorsal sheet.
- **Closure:** thumb opposition **149.3–153.9°** and palm opposition **131.2–135.9°** across the hold. Four finger end caps stay clear, returning **0.078–0.104 BU toward the wrist** along the hand axis relative to their first exposed skin rings. The pad contacts occur on loft rings **4.20–9.57** ahead of the reel. There are no sampled crossings with other parts of the rod/reel in the hold. A glove sleeve grazes the blank by at most **0.00070 BU** in the sampled hold.
- **Wrist:** loaded peak falls from **37.5° to 25.8°**. The new bounded-window peak is **39.1° at f289.875**. Crank phase stays zero. Both videos were decoded with clock sync: **59 frames** at **24 fps**, **2.458 s**.
- **Scope:** exact protected curves, exterior left-quaternion keys and both handles, unchanged Pull model evaluation, outside-window left pose/mesh evaluation, original mesh/topology, weights, UVs, original shapes, materials, rest bones, socket, driver wiring, and scene/NLA timing match v2. Cast/Reel match by action and evaluated hashes (241 and 577 quarter-frame samples). Correctives are zero in the tested Cast/Reel/outside frames, including direct jumps from the loaded hold. The separate probe retained exact key/handle and sampled-mesh/pose hashes over **114** outer-window poses after synthetic f247.5, f248, f297 and f300 arm overrides.

### Stop condition and residual risks

The first full audit caught transient blank depth up to **0.0213 BU**, new bail and line overlaps, and shortened boundary tangents from Blender's insertion API. The retest preserves the tangents exactly, reduces peak transit blank depth to **0.00685 BU**, and removes the new bail crossings. The **no-new-equipment-crossing check failed again**: index tip × line **f253.625–253.75** and **f288.125–288.625**; index sleeve × line **f288.125–288.25**; middle tip × line **f288.375–288.625**. No further pose pass was made.

A separate first diagnostic against 55 nearby head/clothing meshes found new surface crossings at integer samples **f266–275** (left gauntlet × cheek/jaw) and **f251** (palm × vest brass fry). It is not a continuous clearance check. The original out-of-window vest/knob issues remain with the coordinator; those were not reworked here. Review the held grasp independently of these clearance misses. Do not merge the component as an accepted clip without the coordinator resolving or explicitly disposing of those misses.

## Merge / reproduce

Requires Blender 4.5.16 and the repository's neighboring `rough-pull-v2`, `rough-v1` and `rough-reel-v2` Python helpers. No export, handlers, external Python packages inside Blender, changes to the right hand, or changes to upstream assets.

From repo root (fresh scratch output; does not replace a checkpoint):

```sh
p=assets/characters/angler-minnow-fishing/source/rough-pull-wrap-study
b=assets/characters/angler-minnow-fishing/source/rough-pull-v2/angler-minnow-rough-pull-v2.blend
d=$(mktemp -d /tmp/opencode/minnow-wrap.XXXXXXXX)
blender -b --factory-startup -t 4 --python-exit-code 1 --python "$p/apply_wrap.py" -- \
  --input "$b" --output "$d/rebuild.blend"
blender -b --factory-startup -t 4 --python-exit-code 1 --python "$p/measure_wrap.py" -- \
  --candidate "$d/rebuild.blend" --results "$d/measurements.json"
blender -b --factory-startup -t 4 --python-exit-code 1 --python "$p/measure_wrap.py" -- \
  --merge-probe --results "$d/merge-probe.json"
blender -b --factory-startup -t 4 --python-exit-code 1 --python "$p/measure_wrap.py" -- \
  --context-probe --candidate "$d/rebuild.blend" --results "$d/context-crossings.json"
blender -b --factory-startup "$b" -t 4 --python-exit-code 1 --python "$p/render_wrap.py" -- "$d" old
blender -b --factory-startup "$d/rebuild.blend" -t 4 --python-exit-code 1 --python "$p/render_wrap.py" -- "$d" new
# This last command writes the assigned study's review/preview media only.
python3 "$p/pack_wrap.py" "$d" "$d/rebuild.blend"
```

Use `--input YOUR_MERGE_COPY.blend --output NEW_PATH.blend` instead of the frozen input path, or from a Blender integration script:

```python
import sys
import bpy
sys.path.insert(0, "/absolute/path/to/source/rough-pull-wrap-study")
from apply_wrap import apply_wrap
apply_wrap(bpy.context.scene)  # active "02 | Minnow rough motion" scene
```

Apply once, on a new copy of v2 with the original rig, motion scene names, Pull NLA strip, original left quaternion curves, and intact keys at scene f250 and f294 with FREE handles. Unrelated outer arm edits may end at f250 / start at f294; keep a valid keyed splice and do not add constraints that influence the interior solve. The function samples the input before changing any curve, restores the input scene frame, retains the exact boundary keys and both tangents, and writes 32 left-arm/digit quaternion components strictly inside `(250,294)`. The two reversible shape keys (open cup, support curl) live on only the nine left digit sleeve/tip meshes; the ten per-digit controls are keyed only in Pull with zero influence outside the window. The palm is posed, not reshaped. Blender file bytes may change on a re-save; use the evaluated audit rather than requiring byte-identical rebuilt `.blend` output.
