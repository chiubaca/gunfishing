# Pull v3c — digit-component saved-source check

Scope: index tuck and rounded open-thumb restoration only. See [v3c direction](../direction.md) and the [v3b technical audit](../../rough-pull-v3b/checks/README.md). `rounded-thumb-base.blend` is the isolation control for the index edit; audited v3b is the historical control for the thumb shape and index–line graze. The shoulder/arm path against head and hood is excluded (hand vs garment is still checked). This is neither a visual approval nor a whole-Pull or runtime-export signoff.

## Reproduce

From repo root, using Blender 4.5.16 LTS (`3f6797307da5`). These commands read the `.blend` files, never save them, and write the measurement outputs to a fresh scratch directory. Substitute `candidate` for another saved digit-only candidate as needed.

```sh
A=assets/characters/angler-minnow-fishing
D=$A/review/rough-pull-v3c/digit-check
S=$(mktemp -d /tmp/opencode/pull-digit-check.XXXXXXXX)
candidate=/tmp/opencode/pull-index-finish/index-test.blend
rounded=$A/source/rough-pull-v3c/rounded-thumb-base.blend
audited=$A/source/rough-pull-v3b/angler-minnow-rough-pull-v3b.blend
OPENBLAS_NUM_THREADS=1 blender -b --factory-startup -t 4 --python-exit-code 1 \
  --python "$D/check_digits.py" -- --candidate "$candidate" --rounded "$rounded" \
  --audited "$audited" --results "$S/measurements.json" > "$S/run.log" 2>&1
printf 'integrated exit: %s\n' "$?"
OPENBLAS_NUM_THREADS=1 blender -b --factory-startup -t 2 --python-exit-code 1 \
  --python "$D/probe_inbound.py" -- "$candidate" "$rounded" "$audited" > "$S/probe.log" 2>&1
printf 'inbound probe exit: %s\n' "$?"
OPENBLAS_NUM_THREADS=1 blender -b --factory-startup -t 2 --python-exit-code 1 \
  --python "$D/probe_outbound_line.py" -- "$candidate" "$rounded" "$audited" > "$S/outbound-line.log" 2>&1
printf 'outbound probe exit: %s\n' "$?"
```

An exit of 0 means measurement completed, not that the asset passed. Read the comparisons and metrics in the JSON and the independent triangle counts in the probe log. `--transit-rate` optionally increases the integrated scan to 128 or 256 samples/frame. The project Angler V4 export and walk validators do not target this asset and were not run.

## Method and limits

- Inclusive f250–255 and f287–294 transit windows sampled at **1/64 frame**; f245–303 elsewhere at 1/8. Separate crank scan adds the complete 1/32 grid. Independent f252–255 replay is at **1/256 frame**, triangle-only.
- Evaluated world-space triangles (including curve-to-mesh lines); BVH crossings plus vertex-inside-closed-mesh fallback by three-ray parity. Gaps are bidirectional vertex-to-surface minima, **not** exact triangle/triangle minimum distances. Finer than the requested frame rate is still discrete, not a continuous swept-volume test.
- The v3b shaft-depth metric uses barycentric pad samples (7 subdivisions on pads, 4 elsewhere) and parity testing of inward-facing nearest-surface candidates. Loaded target: six simultaneous distal contacts, per-pad sampled depth `.0001–.010 BU`, >95° opposition of thumb and palm to the other four, >`.035 BU` terminal setback on those four, and no terminal cap triangle crossings or interior samples on any of the five caps. Transit target: sampled depth `<.012 BU`; wrist `<45°`. Depth is a sampled geometric proxy, not a force or visual-read result. Near-zero values and a single grazing triangle are not robust contact onset; compare sustained contact order as well as the first threshold sample.
- Same pre-roll and identical frame sequence in all three files to avoid v3b's hidden-child evaluation-history artifact. Compared bone/scene-object matrices, viewport/render visibility flags, local evaluated vertex coordinates, triangulated topology, rod controls, corrective gate values and digit shape values (`B`, `M`, `V`, `X`, `T`, `C`, `K` in the JSON). IEEE signed zero is the only float32 normalization. Separately compared saved action curve/key/handle records, NLA timing, object/driver inventory and the rest/weights/socket and mesh/UV/slot/shape records. This is preservation evidence, not a new rig, weights, socket, or texture acceptance test, and it is not binary Blender ID equivalence.

## Independent inbound replay (exit 0)

769 poses per file at 1/256 frame. At the five historical index-skin/spool-to-tip-line hit frames, candidate triangle counts were **0/0/0/0/0**, versus **10/12/6/12/18** in both controls. The denser grid found **38** affected poses in each control (f253.53125–253.67578125) and **0** in the candidate. The candidate had no sampled index skin or sleeve crossing with either line, the bail arch/hinges, or another finger pad. The one intersecting tested pair was the inherited index-glove-sleeve/middle-glove-sleeve join: 769/769 in all three files, same peak of 30 pairs at f254.0625. See [probe.log](probe.log).

## Thumb and clock cross-checks (exit 0 each)

- A second triangle-only check of open thumb × four exposed tips and four glove sleeves reproduced **0/321** inbound and **0/449** outbound poses with crossings. The closest sampled counterpart was the index sleeve: `.001696914 BU` at f251.03125 and `.001625833 BU` at f292.921875, respectively. These are tighter than audited v3b's `.004335848` / `.004293219 BU`; retain as small-clearance review points, not failures. See [thumb-probe.log](thumb-probe.log).
- The candidate's 60-vertex exposed-thumb open-cup key matches rounded base exactly (`7d5c7a5dd2c4c6f71059e1ae4fd61f7e9bcd59a29f6b3976cd17dc39b1557ee3`, coordinate-record SHA-256), **not** the v3a key or v3b key. This is the designated rounded probe, not a bit-for-bit restoration of the v3a shape. The held-thumb support key is still the v3b/rounded-base key. See [thumb-shape.log](thumb-shape.log).
- An additional local-quaternion probe measured a peak **4.114677°** delta against rounded base at f253.625 on a 1/64-frame grid. At f255 the open-cup value was zero, with unchanged wrist head height (`2.56406331 BU`, armature space) and blank-load control (`.47999999`), rising by f256 (`2.61408472 BU`, `.62851852`). See [clock-probe.log](clock-probe.log).

## Integrated findings (exit 0)

Saved input SHA-256: candidate `f8cdbccb7e69336447fb8c65c0a724eecf7b1c2344187c8a9b5ffa7292bfe4fc`; rounded base `65c8c59aa0c7a9b6ea8c5ecd44c0e9dc62abd11f0e39b01b2597bc55d10d9c6c`; audited v3b `205c0a8fc8c58c5acbf12444f1848feab749aaf071a273b108c45cbbcd3bb1ad`. All three hashes were unchanged by the scan. See [measurements.json](measurements.json) and [run.log](run.log). The initial launch exited 1 on a checker import-path error before loading a file; the corrected rerun exited 0. Auxiliary probes shown here exited 0.

| Check | Result |
|---|---|
| Check inventory | 1,137 poses per file (193 over f252–255), 38 rod/reel/line meshes or meshed curves plus the shaft, 55 comparison context meshes. |
| Index vs line, bail, other pads f252–255 | **Pass inbound:** zero candidate hit poses; 10 line-hit poses per control on the 1/64 grid. Separate 1/256 replay above confirmed the fix. Candidate vertex-to-surface gap at the former graze was `.004552798 BU` minimum for skin (f253.625; fine f253.25–254 near-graze grid). No new skin/pad or skin/sleeve pairs. Inherited index–middle skin hits outside the inbound fix: 252 poses in f249.125–251.4375 and f291.90625–296.125, identical in all files; middle skin × index sleeve also inherited (308 poses). The f252–255 index/middle *sleeve-to-sleeve* join gained +2 triangle pairs on four already-hit samples f254–254.046875, not a new intersection interval. |
| Outbound line | **Absolute clearance fail, inherited:** targeted 1/256 replay of 161 poses f288.375–289 found index-skin × spool-to-tip line at f288.66015625 (8 pairs) and f288.6640625 (6) in **all three** files; index sleeve 0/161. The older 1/32 and new 1/64 grids miss it. See [outbound-line.log](outbound-line.log). This is not a regression from the inbound edit. |
| Open thumb and garments | **Pass for cross-digit and new garment hits:** zero sampled thumb–finger pad/sleeve collisions across both transfer windows. No hand hit any of the 55 context meshes in any of the three inputs; no newly hit hand/garment pair or pose including same-arm targets. The continuous thumb–palm construction join remained present (1,137/1,137); the rounded target increased triangle-pair counts on 270 already-hit samples compared to v3b (peak 34 vs 32), identical vs rounded base. |
| Shaft depth and closure sequence | **Depth pass; extra index touch:** no depth above `.012 BU` in transit. Peak index inbound depth unchanged (`.005853631 BU` at f254.734375); overall transit peak `.008398402 BU` at f288.609375, little pad, unchanged. The tuck **does add** index depth at 18 poses f253.640625–253.90625, peak `.003859348 BU` at f253.75 vs no measured depth in either control. Nine poses f253.640625–253.765625 qualify as distal-pad contact, then release before the unchanged sustained index seat at f254.515625. So a strict unchanged/no-extra-touch acquisition sequence does **not** pass, though the sustained middle→ring→little→index→thumb order, f255 lift and loaded wrap do. Small palm/little recontacts on release are inherited. Existing finger-glove sleeve/shaft grazes remain (individual counts and depths in JSON); no new cap or cuff/gauntlet/forearm fabric/cream cuff shaft crossing. |
| Held and crank | **Pass numeric hold:** all six pads in 257/257 f255–287 samples, `.000244755–.004498596 BU` depth (`.0001–.010` target), five caps 0 hits, four tip setbacks `.077999912–.104000506 BU` (`>.035`), thumb opposition `122.829068–152.617299°`, palm `130.549558–138.019723°` (both `>95°`). Rounded thumb moves simultaneous acquisition/release from v3b f254.828125/f287.125 to f254.859375/f287.109375, still straddling the entire hold. Wrist peak `44.240197°` f247.25 (`<45°`). On 2,241 crank samples both pads last depart f247.125; only one return, thumb f300.96875 then index f302.34375, both stay through f303. Return opposition `162.717331–162.733068°` over 21 samples, and both crank controls stay exactly zero. |
| Edit boundary | **Pass:** candidate vs rounded base: four quaternion channels of `digit1.L` in `Pull`, at scene f253.25/253.5/253.75/254 only (16 key records; only value/handle Y changes). Of 822 evaluated fields per pose, only `digit1.L` matrix and evaluated position arrays for index skin and index sleeve differ on 79 poses f253.015625–254.234375. All fields match on the other 1,058 poses. No other saved action, NLA/timing, rig/control/gate, shape, rest/weights/socket or object/driver record differences. Rounded base vs v3b changes only the exposed-thumb open-cup key; evaluated thumb vertices differ on 750 poses and its triangulation on 532, all in transit. |

**Disposition: partial.** The inbound line fix and rounded thumb are viable as a bounded test, not a clean digit sequence or a clearance signoff. Review the brief new pad touch at f253.64–253.77; if a single seat is required, retime or redirect the tuck while retaining the verified inbound line gap and f255 hold. Track the newly detected but inherited outbound graze separately rather than blaming the inbound edit. Re-run on any future combined shoulder/digit candidate and review the close-ups and gameplay view before approval. Known shoulder blocker, whole-clip and runtime-export checks were not part of this assignment.
