# Angler + Minnow — rough motion approval candidate

**Review rough motion only.** Frozen [editable source](../../source/rough-v1/angler-minnow-rough-v1.blend), SHA-256 `093110226fe2cf658678428ccb2d597c6d6d3a2e4097eeeed8b63720d88af4e4`. This reuses the approved [static fit V4](../../../../props/minnow-rod/review/fit-v4/review.md) as the starting hand hold, then establishes the feet for motion. Existing fishing takes are not inputs. No final styling, line flight/splash simulation, runtime export, or demo.

## Watch at normal speed

| Take | 24 fps MP4 | Scene frames | Review evidence |
|---|---|---|---|
| Cast | [Cast · 2.54 s](../../preview/rough-v1/cast.mp4) | 1–61 | [Matched beat strip](cast-pose.png) · [release grip](cast-right-grip-at-release.png) · [toe pivot at f36](cast-grounded-heel-lift.png) |
| Reel | [Full figure · 6 s](../../preview/rough-v1/reel-four-cycles.mp4) · [pad side · 6 s](../../preview/rough-v1/reel-pad-side-four-cycles.mp4) | 81–224 | [Full figure strip](reel-pose.png) · [pad and seam strip](reel-pads.png) · [wrist f94.25](reel-wrist-94-25.png) · [peak wrist bend](reel-worst-wrist.png) |
| Pull | [Pull · 2.46 s](../../preview/rough-v1/pull.mp4) | 245–303 | [Matched beat strip](pull-pose.png) · [peak load close-up](pull-peak-load.png) · [worst sampled support](pull-worst-support.png) |

The Cast and Pull strips match the beats in the [motion concept](../../../../../concept%20art/minnow-rod/angler-cast-idle-bite-sequence.jpg), not the illustrated character geometry or staging. Compare the Reel hand positions to the [primary grip](../../../../../concept%20art/minnow-rod/minnow-rod-grip-front-side-top.jpg) and [crank poses](../../../../../concept%20art/minnow-rod/minnow-rod-hand-reel-poses.jpg). The front-facing wide review camera stays fixed. The close-up tracks the **rod**, not the knob, so the knob's circular travel remains visible. Neutral grayscale separation is a temporary Workbench render override; no materials changed.

- **Cast:** ready, dip, high wind-up, forward stroke, follow-through, settle. Release is scene f31 (1.25 s into Cast). The short local line drop and lure are visible before f31 only. The line through the guides remains; outgoing line, lure flight and splash are gameplay-owned.
- **Reel:** starts at the V4 crank phase, then runs four uninterrupted 36-frame turns, 1.5 s/turn. Seam frames are 117, 153 and 189 (1.5/3.0/4.5 s); scene f225 is the duplicated start pose and not encoded. No cut, pause or duplicate endpoint between revolutions. The index and thumb ride the physical knob on its orbit while the knob bearing counterturns relative to the lever.
- **Pull:** bite, left hand transfers from the knob to the blank ahead of the reel, hips shift back over planted feet, sharp lift, loaded hold, recovery. This is a visible two-hand brace on a bent rod, not a gameplay force simulation.

## Technical evidence

- [Builder/source hashes and solver target adjustments](source-check.json)
- [Dense sampled contact, clearance, seams, velocity, sole drift, and overlap results](measurements.json)
- [Playback frame rate, durations, frame counts and checksums](../../preview/rough-v1/playback.json)

Signed gaps are Blender units; positive means clearance. Contact checks sample evaluated surfaces, not socket-to-wrist or wrist-to-pivot distances. Reel knob and Pull blank checks use 20 barycentric subdivisions per source triangle; the right gauntlet/cork check uses 12. The scan includes integer frames and quarter-frame samples. BVH triangle counts denote intersecting surface pairs, not penetration depth; specific lighting, occlusion and visual acceptability still require review.

The previous working candidate at `52f7d6a4…` already preserved the right forearm's fitted relation to the hand: targeted reruns gave about **+0.000307 BU**, no cuff/cork crossings at Cast 52–54 or Pull 259.5/261/262, unlike the earlier `1a6f8dc2…` snapshot. Its Cast right sole still crossed the review floor by **0.02818 BU** at f36, and the loaded Pull index floated about **0.01045 BU** at f261. The frozen version pivots the heel lift around actual outsole contact and refits the left support against the flexed blank; it does not alter the socket or base geometry to fix a pose. At f36 the final outsole is ~**+0.00200 BU** relative to the review plane, and at f261 the final index/thumb have **−0.00213 / −0.00232 BU** signed blank contact.

No arm or leg chain is reach-clamped at the authored keys. The right wrist target is intentionally projected to preserve the fitted cuff, and in Pull to let the left arm reach the brace without stretching: largest redirect **0.223 BU** at Cast f14 and **0.517 BU** at Pull scene f255. These are differences from authoring targets, not detached hands or new bones. Judge the resulting poses in the takes rather than expecting the provisional wrist targets to be preserved exactly.

Read-only rerun with the coordinator's independent checker on this SHA: **609 Reel samples** (464 fractional, including seam neighbourhoods), zero index/thumb contact breaks. Least contact was **−0.000260 BU** for index (f99.5) and **−0.003281 BU** for thumb (f94.5); radial opposition was **159.66–159.69°**. All three internal seams and the synthetic preview wrap (225→81) reported no warnings. The same run reported zero right gauntlet/cork triangle crossings and at least **+0.0003066 BU** sampled clearance; no sole crossed the floor (minimum Cast right **+0.001032 BU** at f23.5). Reel sole displacement was <**0.000005 BU**, Pull <**0.000135 BU**, and the planted Cast left sole <**0.000114 BU** in that pass.

The local 1/4-frame scan also passed. Cast right toe anchor drift was at most **0.000194 BU** (f25.5) despite the raised heel; the minimum right sole gap was **+0.000942 BU** at f23.75. Pull pads remained in contact over scene **255–287**; the loosest points were **−0.000426 BU** index and **−0.002252 BU** thumb. Authored guide-tip deflection peaked at **0.552 / 0.121 / 0.948 BU** in Cast/Reel/Pull; evaluated line-to-guide centers matched within **0.000001 BU**. At the Reel seams, the independent checker estimated a jump under **0.000004 BU** and **0.0005°** for the knob, lever, wrist, forearm and chest at a 0.025-frame step. The largest before/after speed-vector change for that set was **0.030 BU/s**, with **0.51°/s** the largest angular velocity-vector change. These estimates are not zero, and include smooth acceleration over the measurement interval. The rendered seam steps do not read as a cut or stalled crank.

### Remaining rough issues

- At [Reel f94.25](reel-wrist-94-25.png), the crank-side cuff tucks into the vest as the pads roll through the low phase. The wrist reads bent (~46° here; ~50° peak), not disconnected or popping, and the pinch is still visible. The overlap is real: the cuff crosses the vest edge/zip pull at repeatable phases. Do not read the knob/cork clearance passes as a wardrobe clearance pass.
- In Cast, the reel knob briefly crosses the vest at [f13.75](cast-largest-equipment-overlap.png) and the blank crosses the cap slide around f28.5–28.75, during the fast stroke. The Cast highest wind-up is more upright than the concept panel; the take preserves the overhead-to-forward beat rather than its exact drawn silhouette.
- Pull makes a quick grab before the loaded pose (left wrist reaches ~76° during transfer at f251.5); the loaded pose remains braced, but [the cork and butt still cross the right vest panel](pull-largest-equipment-overlap.png). These are not the prior right gauntlet/cork defect. The scan does not certify continuous collision freedom. Use these points to decide whether another neutral motion pass is needed before any polish.

## Independent rough-motion review — user decision pending

The reviewer scored the frozen candidate **83/100** after inspecting decoded MP4 frames (weight/contact 24/30, arcs/timing 26/30, pose clarity 19/25, silhouettes/seams/endings 14/15). Browser playback was tested separately at 1× with all expected frame indexes, including repeated Reel file wraps. The reviewer judged the decoded sequences, not perceived speed from live playback. See the motion and grip references above.

Recommendation, not approval: accept **Cast and Reel as rough timing/poses**, retaining Cast f31 release, toe pivot, Reel's 36-frame revolution and knob pinch. Brief Cast cap/vest crossings and recurring Reel cuff/vest clipping remain cleanup items, not seam defects. **Hold Pull**: expose the left hand's transfer in the fixed gameplay view, ease the ~76° wrist bend at f251.5 and clear the cork/butt from the vest throughout the load. Preserve the dip/lift timing, planted feet and blank contact. No new revision or polish until the user confirms scope.

## Regenerate

Run from the repository root. Keep a copy of the frozen `.blend` before rebuilding; its hash identifies this exact handoff, not the bytes of a future save. Playback can be regenerated directly from the frozen source without rebuilding it.

```sh
p=assets/characters/angler-minnow-fishing/source/rough-v1
d=$(mktemp -d /tmp/opencode/minnow-rough-render.XXXXXXXX)
blender -b --factory-startup -t 4 --python-exit-code 1 --python "$p/build_rough.py"
blender -b --factory-startup -t 4 --python-exit-code 1 --python "$p/measure_rough.py"
blender -b --factory-startup "$p/angler-minnow-rough-v1.blend" -t 4 --python-exit-code 1 \
  --python "$p/render_rough.py" -- "$d" cast reel pull pad stills
python3 "$p/pack_review.py" "$d" all
```

Blender 4.5.16 Workbench; Python/Pillow; GStreamer with PNG decode, `x264enc`, `mp4mux`, and H.264 playback. Playback is H.264/MP4 at 24 fps, with no audio. Review files and video packaging do not write the source.
