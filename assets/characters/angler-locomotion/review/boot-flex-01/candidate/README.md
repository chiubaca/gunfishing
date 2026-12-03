# Boot Flex 01 · bounded rough — retain Rough 01

**Do not promote this pair.** Trial B removes the marked exterior sock/upper
pokes without the rejected Ankle 01 opening at t0519. It also makes the boot
follow the shin. But the existing leather upper pinches and self-intersects at
native Sprint f4 R / f10 L. The deformation check failed in two weight-only
trials; no third fit, loops, or other edits were made. The accepted control was
not changed.

| Exact artifact | SHA-256 |
|---|---|
| Trial B [Blender](angler-boot-flex-01.blend) | `d3094f96f0263c55729fde31f01d6ef7ed2834a914f43144d5e534a99daf3905` |
| Trial B [GLB](angler-boot-flex-01.glb) | `b1dc92e7c517ab7912ff7b82d030b15e490790a9ea1e1722933dd98d7703bbf1` |
| Retained [Rough 01 GLB](../../rough-01/candidate/angler-locomotion-rough.glb) | `9485979dc7ff4356b282561756d71e045f4bf55fa4a78fa3861788c9980c083b` |

## Review

| Evidence | Read this first |
|---|---|
| [Native ROM](native-rom.jpg), [pinch data](pinch.json) | Red reticles in Sprint f4/f10 outer-side views indicate the projected pinched upper edge; inspect rear/3Q for the wrinkled counter. The four angles are matched A/B on each side. |
| [t314–320](walk-run-witnesses.jpg), [t519 / t606–610 / t628](run-and-opening-witnesses.jpg) | Same game camera and same posed GLB from a lower side angle. t316 shows the panel flex and removal of the cream sock poke; t519 does not repeat Ankle 01's hole. t608/628 show the more upright, still tapered dark cuff at the deep fold. |
| [Gameplay/full body](gameplay-full-body.jpg) · [rough B 1×](live-flex/candidate.webm) · [Rough 01 1×](../../rough-01/gameplay/candidate.webm) | Run both movies from 0:00. Real keyboard schedule, 1440×900, 606 frames at 30 fps verified by decoding; 20.2 s with no retiming. |
| [0–100% Walk → Run](walk-run-blend.jpg), [measurements](flex-measurements.json), [coverage](coverage.json), [browser parity](replay-parity.json) | Same normalized phase across the five blend amounts. Numeric scan: 96 phases per amount, 528 native quarter-frame poses and 1,020 actual gameplay locomotion ticks, both sides. |

## Rest diagnosis and exact change

- Blender joint center is the unchanged foot head / shin tail at
  `(±0.440, 0.110, 0.430)` u. It is **below** the cuff rim (z = 0.691–0.729 u),
  not at the seam. The rigid source had four 24-point cuff rings, a capped
  collar (not a hollow tube), fifteen 19-point upper sections across the
  foot profile, and two separate thin cuff trims per side. All those parts
  and the soles/rivets were 100% foot. The sock remains 100% shin and the
  rolled hem remains mostly thigh. Same-side collision with the wall, normal
  insertion through the cap, and visible cloth on the camera ray are separate.
- The lower leather and heel-counter weights grade up from foot to shin by
  height and fore/aft position, with the same field on both overlapping
  shells. Existing cuff centre splits and keepers follow the barycentric
  weights of their nearest cuff faces, not the rigid foot; no new trim.
  B retains a crisp shin-rigid cuff rim and rolls the fore-ankle transition
  into the existing vamp without touching the toe box (`Y ≤ −0.220`).
  The weight-only fit deliberately tested the existing sections first.
- The [exact vertex/split-row manifest](angler-boot-flex-01.json) lists
  **446 source vertices**: 109 upper + 96 cuff + 9 split + 9 keeper per side.
  Only GLB accessor **38 JOINTS_0** / **39 WEIGHTS_0** change (1,672 / 1,312
  rows; **11,521 BIN bytes**). JSON and all other bytes are unchanged,
  including geometry, normals, UVs/atlas, materials, joints and animations.
  The reproducibility check rebuilt the GLB byte-for-byte; the checked .blend
  is the exact SHA above. Rest profile, soles, toe box, toe rivets, leg, sock,
  hem, modifiers, rig/clips, Minnow and the demo were not edited.

## Acceptance results

**Primary improvement.** At the representative marked ticks the rigid rim's
mean error relative to the shin is 0.352 u (t316), 0.307 (t519), 0.396 (t606),
0.383 (t608) and 0.383 (t628 left). B's error is 0, with identical toe and sole
positions. Signed native pitch spans approximately −19.0° to +63.1° on each
side; combined relative rotation peaks at 73.9°. Cuff/upper overlap remains
present, with largest native/phase increase in the maximum lower-cuff-ring
distance to the upper about 0.0025 u and largest trim attachment offset
increase 0.0063 u. These are seam proxies, not a claim of continuous welds.

**Cloth and gap.** At t316 R the geometric sock/upper results are 34 → 0
crossing pairs, sock/cuff 31 → 0, skin/upper 14 → 0 and skin/cuff 64 → 0.
At t608 the unchanged roll's collar pairs drop 23 → 2 and its upper pairs
54 → 42; neither wall has a candidate strict gameplay witness at that tick.
The posed-shell witness filter finds no candidate visible sock or skin wall
witness across 1,020 replay ticks. It finds residual roll/collar witnesses:
L 4 → 10 ticks (area proxy 23.7 → 28.3 summed); R 89 → 3 (2,440.9 → 6.7).
Those are witness counts, not all-angle clearance, and the deformed-wall
filter is not the archived rigid-wall classifier. Pixel-centre lower-body
rays at the marked ticks find no newly enclosed empty rays formerly occupied
by sock. At t316 normal upper-band exposure is 340 → 340 pixels; at t519 it
is 195 → 241 and at t608 49 → 49 on the marked leg. This isolated ray test
does not include hand occlusion; review the paired native frames too.

**Failed: no new pinch/shear.** [Trial A at t316](trial-a/t0316-side-flex.png)
removed the marked poke but left a pointed, over-stretched front cuff: the
rigid collar foil became a flap, with a 3.52× longest normalized edge in
native Run and only 2.2% of rest length on its shortest Walk blend edge.
B better supports the rim and fixes much of A's cuff distortion. The heel
counter is still a hard failure: native Sprint f4 R / f10 L compresses upper
edge **214–215** (rest y = +0.400, z = 0.481–0.510 u) from **0.04220 → 0.00218 u**
(5.17% of rest), minimum triangle area around 3.8% of rest, with **0 → 3**
intersecting non-neighbor triangle pairs on each marked side. The diagnostic
found this on the native grid, not in the archived 60 Hz Riverside trace.
Marked deep-fold Run also reaches ~2.38× on a posterior upper edge. This is
a real material deformation trade-off, not fixed by preserving total volume
or passing the gameplay wall test. The evidence identifies where further
counter work would belong, but does not establish that extra loops by
themselves would solve it.

**Protected export and playback pass.** Exact posed soles on both sides across
all 2,028 sampled locomotion/native/blend poses, plus identical 1,212 browser
rows (including support probes, camera and route); peak independent Three.js
reconstruction error against logged low soles was 0.00000556 u. Source
Armature vs GLB maximum at authored integer frames over all sampled lower
parts was 0.00000933 u. Both real Cast entries still release at **+1.250 s**
(t1011 and t1167, same world tip); all four checked Cast stills are
byte-identical. No new console/page/request errors; already-known Rough 01
contact and swap limitations remain.

## Reproduce

Blender 4.5.16, Node 22, Chrome 158, repo npm dependencies, Python/Pillow and
GStreamer. Commands run from repo root and write only inside this candidate.
The locked previous matrix replay, source snapshot and render schedule are
imported read-only. Intermediate camera PNGs/JPEGs can be regenerated.

```sh
D=assets/characters/angler-locomotion/review/boot-flex-01/candidate
export OPENBLAS_NUM_THREADS=1 LP_NUM_THREADS=4
blender -b --factory-startup -t 4 --python-exit-code 1 --python "$D/build.py" -- --verify-rebuild
# Omit -- --verify-rebuild only to intentionally regenerate the rejected local pair.
blender -b --factory-startup -t 4 --python-exit-code 1 --python "$D/check.py" -- --full
for script in stress coverage details; do
  blender -b --factory-startup -t 4 --python-exit-code 1 --python "$D/$script.py"
done
node "$D/replay.mjs" control
node "$D/replay.mjs" flex --movie
python3 "$D/sheets.py"
```
