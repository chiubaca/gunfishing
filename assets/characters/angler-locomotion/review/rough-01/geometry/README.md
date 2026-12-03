# Angler locomotion — posed-geometry baseline

Baseline only. No source, GLB, rig, weights, materials, runtime, or movement tuning was changed. The `casual-walk.mp4`, `run-and-sprint.mp4` and `walk-poses.jpg` are framing/motion references, not collision tests. The conclusions below describe **full-weight individual clips**, not gait blends, travel, or turning.

**Evidence:** [Hand/gear stills](hands.jpg) · [Boot stills](boots.jpg) · [Held Walk f18](held-control.jpg) · [Sole/floor and gap CSV](clearance.csv) · [Part-pair evidence CSV.gz](crossings.csv.gz)

## What players are most likely to notice

Depths in Blender/demo units are distances from sampled inside vertices to the other mesh's nearest surface, not prescribed pose corrections. R and L are the character's own sides.

| Priority | Clip / phase | Evaluated GLB geometry and visible read |
|---|---|---|
| 1 | **Walk f27.50:** R support; L swing. **Walk f11.25:** L support; R swing. | L fingers partly disappear through the cream roll/denim beside the **L tackle case** at f27.50. L digit 3's tip mesh is fully inside denim at that sample (zero surface crossings for that tip, **0.185** sampled depth); adjacent tips actually cross denim and the cream roll (**0.090** into the roll). At f27 the L hand also crosses the L knee/thigh skin (**0.057**). At f11.25 the L wrist/gauntlet and palm cross the case and flap: **0.089** gauntlet depth into case, and a case vertex **0.108** inside the forearm. This makes the glove, roll and case read as one shape at hand height. |
| 2 | **Walk f10.25–11.50:** L support; R swing. **Walk f23.75:** R support; L swing. | R fingertips cross the **R utility sheath** and the shorts cuff/denim on the first pass (R digit 3 tip **0.108** into denim at f10.25; a fingertip **0.091** into the shorts roll at f11.50). Much shallower R hand vs exposed knee/thigh mesh near f10–11 (about **0.009**). At f23.75 the R thumb goes through the pouch face (**0.091**, 32 crossing triangle pairs) and the palm crosses the lid; the other fingers are still mostly readable in the gameplay-facing view. These are not the palm-to-gauntlet seam. |
| 3 | **Run f7.75 / 15.75:** airborne; R / L incoming foot respectively. **Run f1.25:** L support, R swing. | Both tucked fists eat into their own shorts, reaching **0.169** into denim (R f7.75 / L f15.75). R sheath pouch crosses the glove sleeve at f7 (**0.089**, both feet airborne); the L case crosses L digits at f1.25 (**0.091**). Both sides also cross their cream rolls (L up to **0.090** at f14.50, R **0.092** at f11.50 during R support). No hand-to-knee-skin hits sampled in Run. More fleeting at gameplay pace than the Walk instances; the rear arm silhouette is the useful cue. |
| 4 | **Sprint f3 / 9:** L / R support respectively, opposite swing. **f5–5.25 / 11–11.50:** airborne. | Both hands cross denim/roll; sampled denim depth **0.135** at f3 L / f9 R. Case/pouch hits survive on both sides (L case **0.091** at f2.50, intended L support but that sole is **0.021** above z=0; R sheath **0.090** at f5.25, both feet airborne). R at f5 and L at f11 also contact their knee/thigh skins (**0.043 / 0.044**). These are short and often hidden behind the bent arm/raised thigh at gameplay size. |
| 5 | **Sprint f1.50 / 7.50:** L / R loading after landing, opposite foot swings. | Largest sampled **runtime boot/floor** penetration: heel reaches **z = −0.0195**, **0.0255** below the main inset surface (z = 0.006), 10 boot vertices below z = 0. The worst Run heel dips are f1.50 L and f9.50 R, **z = −0.00669** (six vertices per boot below z = 0); Walk f14.50 L and f17.50 R are **−0.00153 / −0.00272**. Mostly subtle at gameplay scale; not a boot-on-boot hit or a travel-rate finding. |

**Where to start:** the Walk L clearance window f24.75–33 (wrapping to f1–1.75) and the R pass f8–14 are the strongest hand/shorts cases. The R sheath contact lasts f7.25–15.50 and f20.25–30.50; the L case contact lasts f7.50–15 and f24.25–30.50 (sampled envelopes, not onset/exit interpolation). Reported peaks are quarter-frame samples, not swept maxima.

## Controls and non-collisions

- **Walk f13:** L is supporting; R is swinging through with **0.2103** sole clearance above z = 0. Boot silhouettes overlap in the gameplay D heading, but the boots have at least **0.1523** lateral surface separation.
- **Walk f17:** R heel landing / trailing L toe support; both meet nominal z = 0 with at least **0.0984** lateral separation. The less-readable second landing in the accepted review is not a geometric boot collision. The inset plane can hide the lowest **0.006** because of its modeled height, not because the boots touch.
- **Held Walk f18:** both boots are in contact to within **0.000002** of z = 0; at least **0.0984** lateral separation. No hand or forearm crosses either case, shorts/rolls, thigh skin, or belt trim in the held pose. This does not imply clean clearance when blending out of it.
- **All cycles:** no opposite-boot surface or volume intersection at any sample. Positive L-minus-R X separation settles the question independently of tri tests: minima **0.0984 Walk / 0.3362 Run / 0.3328 Sprint** in the GLB. It is a lower bound on 3D distance between the whole boot assemblies, including the trim.
- **Construction joins (bind control + held/posed):** palm seated into its own gauntlet; upper seated on its own sole; turned shorts roll on denim; knee/thigh skin extends under the roll and denim. All cross in bind as well as posed. Same-boot upper-to-sole penetration is ~**0.029** unchanged; own palm-to-gauntlet ~**0.039** at bind and held. Cuff/denim overlap varies under knee flexion (Sprint more than Walk); do not make these interfaces completely disjoint. This does not excuse the separate hand-to-shorts-roll hits.

## Sampling and reproducibility

```sh
OPENBLAS_NUM_THREADS=1 blender -b --factory-startup -t 4 --python-exit-code 1 \
  --python assets/characters/angler-locomotion/review/rough-01/geometry/audit.py -- --stills
```

Blender 4.5.16; still-sheet assembly uses system Python with Pillow and DejaVu Sans. For CSVs only, omit `-- --stills`. Script loads the accepted `.blend` without saving, samples its evaluated surfaces, and reconstructs the accepted GLB's skinned positions from its actual STEP/LINEAR channels (quaternion SLERP) at the same times. Source part identity is transferred via matching exported bind positions and weights (3,844 points and 7,407 matching indexed triangles). 129 Walk / 65 Run / 49 Sprint samples **per representation**, inclusive of duplicate loop endpoints, at `0.25` source-frame spacing at 24 fps. `f1` maps to GLB time zero. `L/R_sole_min_z` and `L/R_boot_min_z` agree for these samples; floor counts use tolerance `0.00001`.

The checks use triangulated BVH overlap plus sampled vertex containment against closed components (ray parity). A fully contained part can have zero triangle crossings; a blank depth indicates an open target. A nonzero `crossing_tri_pairs` is a surface witness, not a severity measure. The coordinate columns in `crossings.csv.gz` point to whichever of the two directions yielded the larger sampled depth. The images use the landscape demo's camera angle, perspective and chosen headings on an isolated platform, not screenshots of live moving inputs. Closeups use orthographic diagnostic cameras; witness dots can be drawn through surfaces so the buried points are visible. Audited parts in the stills use the exported poses; the remaining parts use the matching source action for context.

Integer-frame source-to-GLB maximum vertex deltas are **0.000003 Walk / 0.000004 Run / 0.000006 Sprint** (rounded). Between keys the source has Bézier interpolation, while the GLB interpolates exported keys, so their peaks differ: source floor minima are **−0.00780 Walk R f17.50 / −0.02086 Run L f2.75 / −0.06404 Sprint R f7.50**. Do not cite the larger source-only dips as gameplay penetrations or clear a candidate from keyed values alone.

## Pose-only handoff

1. Start Walk with a modest outward forearm arc and wrist rotation through the **near-side** clearance windows; keep the shoulder quiet and preserve relaxed counter-swing. Check fingertips against the same-side roll/thigh on the way in and the case lip on the way out. Do not solve this solely by curling fingers farther inward or shortening both swings.
2. Give Run/Sprint a small elbow/wrist offset during rear-to-forward recovery rather than changing the hip/boot phases to solve a hand hit. Build the quiet Idle from a two-boot grounded stance while keeping the clean held f18 clearance as a control.
3. For Sprint (then Run), adjust local support ankle/foot interpolation or add corrective keys so the landing-to-roll clears the floor **in the rough GLB**. Preserve the authored plant and test support drift separately at runtime pace. Avoid widening Walk's tracks to “fix collision”; try swing/landing silhouette or timing only if it improves the f13/f17 screen read without moving the planted boot.

Residual risks: sampled geometry is not a continuous collision proof; pits between quarter samples, blend-induced contact, live camera occlusion, and longitudinal skating are outside this result. Keep the accepted baseline untouched and compare the next pose-only candidate at matched camera/pace before considering any mesh or weight edits.
