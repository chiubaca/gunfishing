# Angler + Minnow — Reel left-hand v3

**Rough checkpoint.** This changes the working left hand only; it is not styling, export or approval. The v2 Normal stance, right support grip, rod and crank timing, Cast and Pull are retained. The shoulder/hood workstream remains with the coordinator.

[Editable v3](../../source/rough-reel-v3/angler-minnow-rough-reel-v3.blend) · SHA-256 `263839145673e5062080647aadaa316e62ce2c9e5e50e348bb21eaa04aa99382`  
[Frozen v2](../../source/rough-reel-v2/angler-minnow-rough-reel-v2.blend) · SHA-256 `c4793a6eac821630c4de4fb65db51553ff0520e8976f5a94b3792f734438b877`

## What to watch

- [Original art and matched crank view](reference-and-matched-crank.png). Compare f90 first: the dorsal glove crosses the front of the curled support fingers in v3, rather than the open palm carrying the handle from underneath. Thumb bears above the real knob; index curls opposite underneath. Other fingers travel folded, not perched. Then check physical top **f111**, descending side **f83.25**, and bottom **f92**. Phase is relative to projected world up in the actual axle plane (respectively **2.6°, 89.3°, 177.9°**; f90 is **158.2°**). The reference insets are not mirrored and are not a calibrated camera match. Both Blender rows reuse the exact v2 crank evidence camera.
- [Dorsal and contact-side views](dorsal-and-contact.png) and [stance / right grip](matched-context-and-support.png). The extra angles are fixed to the rod, not the hand or knob, and both versions use the same cameras. No geometry is hidden in the left-hand evidence. The explicitly labeled right contact-side pair isolates the right grip and cork in temporary render sessions so they can be inspected unobstructed.
- [Crank close-up, four turns](../../preview/rough-reel-v3/reel-crank-four-cycles.mp4) · [Gameplay context, four turns](../../preview/rough-reel-v3/reel-context-four-cycles.mp4) · [Decoded playback / frame hashes](../../preview/rough-reel-v3/playback.json). Both at 24 fps, six seconds, f81–224; f225 is the duplicate endpoint and is not encoded. The internal repeat seams are f117, f153 and f189.

## Saved-file checks

[Local before/after measurements and clearance rows](measurements.json) · [Independent checker and all left pad samples](independent-check.json).

The edits are confined to the eight existing left-arm and digit quaternion channels of `Reel` and a single Reel grip property. The nine reversible digit mesh shape keys follow that property's value; the keys are additive relative to the existing fit shape or Basis, have a saved default of zero, and affect neither Cast, Pull nor the gaps. The shape sweep retains the original meshes, topology and attached skin/glove rings; no joints, attachments or geometry outside those digits were added. The file opens at f1; seek to f90 or play the existing Reel preview range.

- **Dorsal orientation:** Evaluated dorsal glove landmark vector dotted with the actual crank axis toward the knob: v2 **−0.113**, v3 **+0.399** across 577 quarter-frame samples. Its dot to the unchanged crank camera goes from **−0.696…−0.032** to **+0.298…+0.515**. The landmarks are selected by anatomical rest position, not ring index order. The three supporting digits stack with decreasing reach, not in a perched row; their furthest skin points extend **0.090 / 0.057 / 0.032 BU** beyond the glove in the hand's long axis (middle/ring/pinky). This is a shape read, not a claim that each dimension is smaller than v2.
- **Actual knob:** Independent signed nearest-surface samples: index **−0.002446…−0.002009 BU**, thumb **−0.002449…−0.001866 BU**, radial opposition **162.22–178.95°**, no failures in **609** samples, **464** fractional. Locally the thumb contact stays **0.089–0.103 BU** above the index in world height. The index glove sleeve clears the knob by at least **0.00710 BU** in the sampled first turn; only the two exposed pad meshes touch it.
- **Wrist:** **0.06–26.15°** axis bend versus **9.33–37.12°** in v2, and **25.46°** versus **37.06°** at f90. The arm solves the moving wrist with fixed segment lengths. The wrist approaches straight at part of the return; this bone-axis measurement is not the posture line in the illustration.
- **Loop:** At f117, f153, f189 and f225→81 the largest endpoint translation delta is **0.000000030 BU** and largest extrapolated translation residual **0.00000196 BU**. Max one-sided velocity deltas at ±0.025-frame spacing are **0.01412 BU/s** and **1.261°/s** across tracked left bones, pads, support, body and crank. Independent checker also found no seam or wrap warnings.
- **Preservation:** Bitwise-equal non-left Reel curves and evaluated protected rig/mesh/rod/socket channels, including right grip and cork vertex positions (577 samples), feet and stance. Cast and Pull F-curve data and evaluated quarter-frame geometry/transforms match (241 Cast / 233 Pull samples). Rig rest, original shape data, weights, UVs, material slots, NLA/FPS and object wiring outside the nine new drivers match. The isolated right grip renders are pixel-identical. There are no linked libraries; the original atlas remains packed.

### Clearance: inherited vs new

At 145 quarter-frame samples of the first turn (1,833 left-involved mesh pairs), no new left equipment crossing and no nonadjacent triangle self-crossing within any corrected mesh. The left glove cuff stays clear of vest/zip/torso (closest sampled **0.07973 BU at f98.75**, compared with **0.00745 BU** in v2) and equipment (**0.22715 BU**). These are sampled surface gaps, not certified minimum separations.

| Pair | Measured outcome |
| --- | --- |
| Right arm / right rolled hood | **Inherited and unchanged** from v2. The protected right/body evaluations match; v2 peak was 14 triangle pairs. |
| Left sleeve / left rolled hood | **Inherited.** Present f81–83.5 and f98.25–117, peak 42 triangle pairs at f105.75 (v2 also peaked at 42). |
| Left arm mesh / left vest leaf | **Inherited.** Present throughout; peak 62 pairs at f106.75 (v2 also peaked at 62). This is not the cuff. |
| Left sleeve / slanted vest welt | **New.** f87.75–92.75 around the downstroke, peak 15 pairs at f90. No garment geometry was edited; no garment correction was attempted. |
| Between left hand pieces | **New.** Thumb/index glove web (43 pairs), middle glove/ring skin (16), ring skin/palm (22), and pinky skin/palm (10). These are inter-mesh overlaps, distinct from internal self-crossings. The v2 index skin/middle glove overlap was removed. |

See `measurements.json` for each pair and sample. Counts are intersecting triangle pairs, not penetration depth.

## Limitations and decision

The reference has simpler, rounder gloves. This rough Angler retains separated glove sleeves and a larger thumb; the index can be partly occluded by the spool and the thumb still reads broad in tight close-up. Use the matched crank and dorsal views for the glove read and the independent mesh measurements for contact through occlusion. The project has not advanced to styling or export.

**Human checkpoint: approved.** In response to “Do you approve v3’s left-hand motion as shown?”, the user replied “Approved”. Lock the left-hand Reel motion in the frozen v3 source identified above, including the outward-facing glove, thumb-over/index-under pinch, forearm path and 36-frame cycle. Preserve the existing right grip and stance. This does not approve hand/garment intersections, Cast, Pull, styling, or final export.

**Independent review evidence:** Compared with `concept art/minnow-rod/minnow-rod-reeling-hand-cycle-close-ups.jpg`, the reviewer found that the matched f90 downstroke resolves the palm-up read (provisional motion rubric 91/100 based on stills, not a likeness percentage). The separate playback check ran both frozen videos at 1× through two browser restarts: every expected frame presented, no dropped frames or waits at internal seams. Coordinator inspection of decoded f88–92, f104–107 and f224→81 shows the outward glove and closed grip carried through those intervals with no visible flip or reset. Contact through occlusion is supported by the sampled mesh checks above, not inferred from pixels.

## Reopen / reproduce

From the repo root with Blender 4.5.16, Pillow and GStreamer/Python GI:

```sh
p=assets/characters/angler-minnow-fishing/source/rough-reel-v3
v2=assets/characters/angler-minnow-fishing/source/rough-reel-v2/angler-minnow-rough-reel-v2.blend
v3="$p/angler-minnow-rough-reel-v3.blend"
d=$(mktemp -d /tmp/opencode/minnow-reel-v3.XXXXXXXX)
blender -b --factory-startup -t 4 --python-exit-code 1 \
  --python "$p/build_hand.py" -- --output "$d/rebuilt.blend"
blender -b --factory-startup -t 3 --python-exit-code 1 --python "$p/measure_hand.py"
blender -b --factory-startup -t 3 "$v2" --python-exit-code 1 \
  --python "$p/render_hand.py" -- "$d" v2 stills
blender -b --factory-startup -t 3 "$v3" --python-exit-code 1 \
  --python "$p/render_hand.py" -- "$d" v3 stills crank context
python3 "$p/pack_hand.py" "$d" stills video
# Existing independent checker, when the coordinator's temporary install is present:
/tmp/opencode/minnow-diag.ALgMx7xR/check-minnow "$v3" "$d/independent-full.json"
python3 "$p/pack_hand.py" "$d" --independent "$d/independent-full.json"
```

The builder refuses to overwrite a saved candidate. The review commands measure and render the frozen v3 path; the separately rebuilt file is not substituted. A rebuild can differ in Blender serialization bytes.
