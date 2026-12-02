# Pull v3c combined study — saved-source audit

Candidate SHA-256 `49258f789a2c78b0bbd63a7462225057d08adccfbe5b66730c57c3da234f09fa`; rounded control `65c8c59aa0c7a9b6ea8c5ecd44c0e9dc62abd11f0e39b01b2597bc55d10d9c6c`; audited v3b `205c0a8fc8c58c5acbf12444f1848feab749aaf071a273b108c45cbbcd3bb1ad`. Blender 4.5.16 LTS (`3f6797307da5`). Saved-source only: no save, no asset or runtime export, no independent weights/socket/material/texture acceptance check. All measurements use evaluated Blender geometry, not the undeformed base mesh. A zero exit means the measurement completed, not that motion acceptance passed.

## Reproduction

From repository root (for a rerun, put output JSON and logs in a fresh scratch directory rather than replacing these records):

```sh
A=assets/characters/angler-minnow-fishing
D=$A/review/rough-pull-v3c/integrated-checks
C=$A/source/rough-pull-v3c/angler-minnow-rough-pull-v3c-study.blend
R=$A/source/rough-pull-v3c/rounded-thumb-base.blend
V3B=$A/source/rough-pull-v3b/angler-minnow-rough-pull-v3b.blend
S=$(mktemp -d /tmp/opencode/combined-pull.XXXXXXXX)
run() { n=$1; threads=$2; shift 2; OPENBLAS_NUM_THREADS=1 blender -b --factory-startup -t "$threads" --python-exit-code 1 "$@" > "$S/$n.log" 2>&1; printf '%s\n' "$?" >> "$S/$n.log"; }
sha256sum -c "$D/sha-before.txt"
run shoulder 3 --python "$A/source/rough-pull-shoulder-study/check_shoulder.py" -- --candidate "$C" --report "$S/shoulder.json"
run digits 4 --python "$A/review/rough-pull-v3c/digit-check/check_digits.py" -- --candidate "$C" --rounded "$R" --audited "$V3B" --results "$S/digits.json"
run fine 3 --python "$D/fine.py" -- "$S/fine.json" "$C" "$R" "$V3B"
run quick 3 --python "$D/quick.py" -- "$S/quick.json" "$C" "$R" "$V3B"
run limb 3 --python "$D/limb.py" -- "$S/limb.json" "$C" "$R"
run proof_fast 3 --python "$D/proof_fast.py" -- "$S/proof_fast.json" "$C" "$R" "$V3B"
run hood_surface 3 --python "$D/hood_surface.py" -- "$C" "$S/hood_surface.json"
sha256sum -c "$D/sha-before.txt"
```

## Fine digit replay — exit 0

- **Pass for the two line grazes at the tested resolution.** 769 poses per window per file, f252–255 and f287–290 at 1/256 frame. Candidate index skin and index glove sleeve had no triangle crossings with either line or the bail arch/hinges. Both controls had 38 inbound skin/spool-line poses f253.53125–253.67578125 and two outbound, f288.66015625 (8 pairs) and f288.6640625 (6 pairs). Candidate minimum vertex-to-surface skin gap in the near-graze ranges was `.001338905 BU` at f253.64453125 and `.000381956 BU` at f288.66015625. The outbound gap is still small: vertex-to-surface gaps are not exact triangle-to-triangle distances and discrete poses are not a continuous sweep. Candidate index local quaternion peak delta from rounded was `2.247713°` at f253.58203125 and `1.499076°` at f288.65625.
- **Pass for no early extra inbound shaft touch.** Candidate and both controls each had exactly 129 sampled index/shaft crossings, all f254.5–255; measured distal depth starts f254.50390625 (128 poses through f255). Candidate inbound peak `.005834052 BU` at f254.7421875. There was no earlier contact and no index cap crossing in either window. Outbound index contact has an inherited non-distal shaft recontact (triangle crossing f288.45703125–288.75390625, same interval and 77 samples in each file), not a new distal grip. One more pose in that recontact had a measurable interior depth in the candidate (75 vs 74), without adding a surface-hit pose. The historic extra early touch from the intermediate digit-only file is **not** present in this combined input.

## Limb endpoints and direct head/hood witness check — exit 0

1,409 collision poses, f250–294 inclusive at 1/32 frame. Actual bending arm, folded cotton and squared gauntlet tested against the cheek/face set and all four hood meshes. **Cheek clear on this grid; rolled hood not geometrically clear.** Only the `Hood • rolled throat 1` piece crosses these limb surfaces: 1,175 bending-arm poses (f252.5625–289.25, peak 60 triangle pairs at f270.8125) and 1,249 folded-cotton poses (intervals f250–250.4375, f252.0625–290.375, f293.8125–294, peak 70 at f259.84375); zero gauntlet/hood. All **174,966** sampled bending-arm/hood contact witnesses (triangle intersection edge hits plus centroids, duplicates counted) are inside the closed cotton mesh. Thus no sampled raw skin/hood crossing pokes through the cotton. That is not clearance of the exposed cotton surface or all possible points along each segment.

| Comparison to rounded base | Maximum on f245–303 at 1/32 |
|---|---|
| Clavicle rotation, world/armature pose | `12.652695°` at f289.5 (local `12.652693°`) |
| Clavicle head outboard, chest-local | `.050536701 BU` at f289.5; total head shift `.050571694 BU` |
| Clavicle tail / upper-arm head (actual shoulder endpoint) | `.094410650 BU` at f289.5; max outboard `.038203795 BU` at f274 |
| Upper-arm tail / forearm head (actual elbow endpoint) | `.177881144 BU` at f287.0625; max outboard `.152359385 BU` at f286.9375 |
| Forearm tail / wrist head | `.000203330 BU` at f254.46875 (exceeds shoulder checker's `.00005 BU` planting tolerance even before angular error); wrist tail `.000212702 BU` same frame |
| Left wrist bend | `44.254104°` at f247.28125; loaded `43.632044°` at f269; both below `<45°` |
| Right wrist bend | `23.038494°` at f259.8125 |

Absolute f250–294 world motion (not added offset): sampled shoulder, elbow and wrist path lengths `1.337118`, `2.785853`, `3.386175 BU`; farthest from their f250 positions `.609588`, `.972897`, `1.141318 BU`; net endpoint displacements `.266613`, `.233938`, `.248073 BU`, respectively. Saved arm and index exterior records match, and added clavicle curves are neutral at/outside f250/f294. `limb.json` also records the before/after 1/32 head steps at both edges.

## Full shoulder checker — exit 0, with failed acceptance checks

The checker compared 2,681 evaluated poses per file (1,857 at 1/32 across f245–303, 241 Cast, 577 Reel, six gap/exterior probes), with identical pre-roll/frame history; all protected signatures matched rounded base. This covers body, right hand/grip, feet, rod, the inclusive f250/f294 anchors, Pull exterior, and Cast/Reel on their tested grids. 1,409 poses were checked for collisions against the checker’s 168 obstacle-name inventory and internal limb combinations (hidden candidates are excluded per pose). The `protected_Pull_curves` warning in the stock shoulder-only checker includes the authorized index channels; it does not account for the combined scope. Its wrist/hand gate, however, **genuinely fails**: wrist transform displacement bound at `.25 BU` radius was `.000280201 BU` at f251.96875 against `<.00005 BU`. The loaded hand geometry alone stayed within that limit (`.000035065 BU` max at f286.96875). The all-hand maximum `.007956557 BU` at f253.5625 includes the intentional index arc and is not wrist drift.

- **Clear:** cheek/jaw vs bending arm `939 → 0` and folded cotton `964 → 0`; gauntlet had no cheek or hood pair. No limb pair with other hood pieces, right arm, or rig/rod geometry was found in this sweep.
- **Fail, absolute hood clearance:** bending arm vs rolled throat `1,225 → 1,175` poses and cotton vs rolled throat `1,409 → 1,249`. Parity-confirmed sampled maximum penetration proxies (quarter-frame vertices, centers and edge midpoints) `.125165597 BU` at f268.25 and `.123074554 BU` at f285.5, respectively. These maxima sample points on either mesh; they are not amounts poking out of the sleeve. The cotton/hood surface crossing exists even at the neutral splice boundaries. It cannot be excused by proving the raw skin is buried.
- **Warning, inherited garment construction:** arm and cotton vs left vest leaf and linen undershirt remain hit on all 1,409 poses; the arm/cotton, arm/gauntlet, arm/palm and gauntlet/palm construction joins likewise remain hit throughout. Cotton–gauntlet had 553 hits vs 414 in rounded base, **144 newly hit poses**, f253.125–253.1875, f276.96875–278.90625 and f283.34375–285.75 (some old poses also clear). Peak 38 triangle pairs and sampled peak depth `.079677790 BU` at f291.25. It is a retimed same-arm join, not a cheek/hood or rod pair; review its exposed cuff edge before accepting it.

## Is the residual visible? — `hood_surface.py` exit 0

Closest sampled raw-arm/hood intersection witness to the **inside** of the cotton surface was `.010422935 BU` at f269.25; none were found outside. The exposed **cotton/hood contact seam** is a different result: orthographic geometric occlusion checks with a `.00002 BU` surface exclusion found at least one in-frame, unobscured witness in **1,169** poses from the saved rough full-figure oblique (peak 91 witnesses at **f254.28125**), **297** from `06 • Gameplay scale` (peak 37 at **f264.34375**), **708** from `V3 • Gameplay` (peak 82 at **f259.75**), **1,076** from `V3 • Front` (peak 50 at **f268.46875**), and **0** from `V3 • Side`. Geometric camera exposure indicates where the garment surfaces can be seen intersecting; does not grade pixel salience or prove that the overlap looks bad in motion. Check those named views/frames in rough playback, rather than extrapolating the side view to all views.

## Numeric hold, return and static scope — `quick.py` exit 0 on rerun

- **Pass loaded:** six surfaces on **257/257** 1/8-frame poses f255–287; sampled depths `.000244718–.004498261 BU` within `.0001–.010 BU`; thumb `122.833316–152.618692°` and palm `130.549982–138.017728°` above `95°`; four tip setbacks `.077999763–.104000451 BU` above `.035 BU`; five caps had zero crossing or inside samples. The initial auxiliary run exited 1 on an optional missing opposition measurement: the corrected script records opposition only when this metric exists, as does the primary digit checker.
- **Pass single return:** 1,857 poses at 1/32 across f245–303. Index and thumb last touch crank f247.125, then return once, thumb f300.96875 and index f302.34375; both remain through f303. Opposition `162.717331–162.733068°` on 21 measurable poses; both crank controls exactly zero. At f255 the open cup is already zero, wrist height `2.56406331 BU` and blank load `.479999989`, then rise to `2.61408424 BU` and `.628518522` by f256; the grip/rod load clock is preserved despite the small wrist pose drift.
- **Pass saved edit scope:** candidate vs rounded base changed only **23 Pull curve channels**: 7 clavicle channels (3 location, 4 quaternion), 12 arm/hand quaternion channels and 4 `digit1.L` quaternion channels. Arm edited keys are within f250.0625–293.9375; each index channel has 66 changed key-time records (56 new), restricted to f253–254.25 and f288.25–289 including inward anchor handles. Unchanged action metadata, scene/NLA timing, object/driver contract, mesh/UV/material-slot inventory, rest/weights/socket and non-Pull actions. The candidate’s 60-vertex open-cup coordinate SHA-256 `7d5c7a5dd2c4c6f71059e1ae4fd61f7e9bcd59a29f6b3976cd17dc39b1557ee3` is exactly the rounded base, not v3b; only that key differs between the controls. Their held-thumb support key is unchanged, `f2436d5c6f0722db3f3e7e54fb0eca5b594c133a4982aded612416facadfcf7b`.

## Disposition

**Do not accept as a clear, hand-planted candidate.** Retain the two index fixes, the cheek clearance and the passing grip/return. Ask the coordinator to distinguish acceptable inherited hood/cotton construction overlap from visible surface interpenetration; strict clearance at f250/f294 conflicts with preserving those exact poses. Separately bring the wrist/contact transform below the agreed planting tolerance, then rerun the fine digit-contact and full limb checks. Review the worst cotton/hood and cotton/gauntlet moments and gameplay playback before accepting rough motion; no polish or runtime export yet.

At the exact splice samples the wrist origin, wrist-transform bound and hand-geometry comparison are all `0 BU` versus rounded base. Cotton/rolled-throat still crosses there as inherited: 12 triangle pairs at f250 and 6 at f294. These exact-identity checks do not imply the nearby interpolated poses are planted.

## Final cross-checks — digit audit and `proof_fast.py`, both exit 0

The digit audit (`digit-check/check_digits.py`, output `digits.json`) measured 1,137 primary poses per file (321 and 449 in the two full transfer windows at 1/64, 1/8 elsewhere); 2,241 crank samples on the union grid. Transit peak `.008385984 BU` on little pad f287.75, below `<.012 BU`. Sustained order middle → ring → little → index → thumb; six simultaneous f254.859375–287.109375. Inherited little-pad and palm recontacts remain. Inherited finger glove sleeve/shaft hit counts (index 302, ring 316, little 44) match both controls; middle sleeve, gauntlet, arm, cotton and cream cuff had zero shaft hits. No new hand/gear or cross-digit pair; all newly hit samples in the digit-context checker are the separately counted cotton/gauntlet join. Rounded thumb did not cross another digit pad or sleeve; the closest sampled index-sleeve gap was `.001625617 BU` at f292.921875. Inherited thumb/palm construction join persists.

The dense protection replay compared **4,025 sampled poses per file**, including **1,274 exterior poses** and the 1/256 inbound/outbound windows. No protected mismatch, both candidate vs rounded and rounded vs v3b. The denser replay found a larger maximum wrist-origin drift of `.000239873 BU` at **f288.515625**; the `.25 BU` transform bound still peaks at `.000280201 BU`, and **non-index hand vertices** move up to `.000258638 BU` (both f251.96875). Loaded-only transform bound `.000035265 BU` and non-index vertex movement `.000035065 BU` both peak at f286.96875 and pass the planting tolerance. Identical pre-roll/ordered traversal was used; only floating-point signed zero was normalized for evaluated equality. All three final source SHA checks passed (see `sha-after.log`).
