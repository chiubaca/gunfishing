# Pull v3b — independent saved-source audit

Input: `source/rough-pull-v3b/angler-minnow-rough-pull-v3b.blend`, SHA-256 `205c0a8fc8c58c5acbf12444f1848feab749aaf071a273b108c45cbbcd3bb1ad`. Blender 4.5.16 LTS (`3f6797307da5`). Read-only. This is neither visual approval nor runtime export signoff. The user approved v3a’s opening, four-finger closure and lift timing, not its clipping or the full Pull.

Controls: frozen Pull v2 `d55d9be6af156578e89f46f3527092951bdd7ba8ae64bd2cdd097d33e2b1a75d` for the protected middle, transition-only `017a9c53a6fd32677986034ecfe79d2a9ffbd792a9c0f85cf8081522ae41911d` for the exterior, wrap-study `ba6f1427819c8f191ed31fd39a7a598bf2923390c8ddb435ef438df14d1d32a3` for the corrective gates, and v3a `724b70640a21275171c34dcc7a9db4cd6ac2c82baa838ba6d7a39774bff7a472` for the static correction boundary.

## Reproduction and interpretation

From the repository root, using the read-only scratch scripts adapted from `/tmp/opencode/pull-v3a-check.3ZVmcklO/`:

```sh
d=/tmp/opencode/pull-v3b-check.dYHPy85a
blender -b --factory-startup -t 4 --python-exit-code 1 --python "$d/check.py"
for s in gates outer static caps knob target lure; do
  blender -b --factory-startup -t 2 --python-exit-code 1 --python "$d/$s.py"
done
python3 "$d/report.py"
python3 "$d/outer-summary.py" "$d"
```

Full Pull mesh evaluation at 1/8 frame; added 1/32-frame sampling within f250–255 and f287–294. Actual evaluated triangles, including curve-to-mesh geometry for both line objects. Triangle BVH overlaps and closed-mesh containment test the collision candidates; parity-classified barycentric pad samples measure shaft depth. Loaded opposition is measured to the mean of the four fingers’ radial contact directions about the flexed shaft. Thresholds: `.0001–.010 BU` loaded sampled depth, `>95°` thumb and palm opposition, `>.035 BU` diagnostic return of the terminal cap toward the wrist (four fingers; not a thumb-curl test), no end-cap crossing or containment, `<.012 BU` transit sampled depth, and `<45°` wrist bend. Gaps and depths are sampled measurements; a clear result cannot exclude events between frames or sampling points, and the method does not estimate force. Inclusive frame intervals below refer to sampled centers.

Protection compares identically named fields, sorted across files, including bone and object matrices, evaluated vertex coordinates and topology, visibility and rod controls. Float hashes are canonicalized only for IEEE `−0.0` to `+0.0`; any raw-byte mismatch removed by this step is reported separately, not as a geometry change. F-curve and clip hashes are separate from these per-field comparisons.

## Supplementary checks

- **Static preservation (exit 0):** rest/mesh/weight/socket signature and object/driver contract unchanged vs v3a. The only per-mesh/UV/slot/shape record differences are the two gated corrective shapes on the left exposed thumb (`left open cup`, `left support wrap`). Both the spool-to-tip and static-drop lines are rod-child curves. This is preservation evidence, not a separate weights, material, texture, or export acceptance test.
- **Gate contract (exit 0):** 10 Pull gate F-curves and all 18 gate driver mappings match the wrap-study exactly. Hashes in `gates.log`.
- **Exterior (exit 0):** scene/NLA timing equals both controls. 226 evaluated poses at 1/16-frame spacing across f245–250 and f294–303. Against 18 wardrobe meshes and 31 rod meshes, only the intended left index/thumb pairs with the winding knob cross. Both leave after f247.125 on this grid. Re-dock begins with thumb at f301.0, then index at f302.375; neither releases again through f303. Peak exterior wrist 44.240197° at f247.25. See `outer-evidence.txt`.
- **Caps (exit 0):** 0/257 loaded poses with either a cap–shaft triangle pair or an interior sample on any of the five caps. At f287, minimum sampled cap gaps for index, middle, ring, little, thumb are respectively `.034563/.031078/.029945/.024303/.002558 BU`. No shaft crossings by gauntlet, cream cuff, forearm fabric or cotton sleeve on the full combined grid. See `caps.log`.
- **Single crank return (exit 0):** independent 1/32-frame scan of all 1,857 Pull poses. Both pads leave after f247.125 (no crossing from f247.15625); thumb recontacts at f300.96875 and index at f302.34375. Both stay in contact through f303, with measured opposition 162.717331–162.733068° over 21 simultaneous return poses. Both `Crank phase` and `Knob free spin` remain exactly zero on these samples. See `knob.log`.

The existing generic project export and walk commands were not run: `tools/check_angler_export.py` targets the Angler V4 export and `tools/check_angler_walk.py` targets locomotion. An export, runtime scale/orientation, material/texture load and any future playback or art approval are outside the saved-source assignment.

## Main checks (exit 0; acceptance failures found)

`evidence.txt` records the exact frame sets, measured contacts and comparison hashes. There are 753 actual evaluated Pull samples (465 on the 1/8 grid, plus 288 on the 1/32 transfer grids); collision inventory is 38 gear meshes/meshed curves excluding the separately tested shaft, and 55 context meshes. A successful command exit indicates that the measurements were produced, not that the pose passed.

| Check | Result |
|---|---|
| Loaded grip f255–287 | **Pass**: all four distal pads, thumb and palm contact in 257/257 poses; all six established by f254.84375 and remain simultaneous through f287.125. Loaded depths `.000245–.004499 BU` across the six contact surfaces. Thumb opposition `122.829–152.617°`; palm `130.550–138.020°`. Four finger setbacks `.078000–.104001 BU`; all five caps are clear. |
| Transit and wrist | **Pass** against the numeric targets: deepest contact `.008386 BU`, little-finger tip f287.75, below `.012 BU`; wrist peaks `44.240197°` f247.25 and `39.891686°` loaded f269.25, below `45°`. **Warning:** light little-tip recontact f288.5625–288.6875 and palm recontact f287.84375–288.53125 after initial release. |
| Bail, lines, thumb–index and cross-finger | **Bail and thumb–index pass:** zero crossings in 753 samples. No new cross-digit pair or hit sample vs frozen in the middle; same-arm/finger sleeve joins remain. **Line fails:** index tip × spool-to-tip line f253.53125–253.65625, five 1/32 poses, peak 18 triangle pairs at f253.65625. Static-drop line: no sampled crossing. |
| Cheek and hood | **Fail:** bending arm × cheek/jaw mesh on 281 poses, f258.5–260.5, f261.375–282.75 and f283.25–288.90625 (peak 70 triangle pairs at f287.5); cotton sleeve × cheek/jaw on 286 poses, f258.375–286.5 and f287.0625–288.90625 (peak 24 at f269.25). Bending arm × right rolled-throat hood on 457 poses, f252.0625–290.3125 (peak 70 at f288.1875). These are absent from the frozen control at the hit poses. The v3a gauntlet–hood pair is gone; the arm is now the blocker. |
| Vest and garment joins | **Not clear; inherited warning:** bending arm and cotton sleeve both intersect left vest leaf and undershirt throughout sampled f250–294, already present in frozen. Cotton sleeve–hood likewise baseline-present; these are not evidence of clearance. Cotton sleeve–gauntlet same-arm join has 35 newly timed poses f279–283.25. Detailed counts and peaks are in `evidence.txt`. |
| Crank return and gates | **Pass:** single re-dock, see above. 0 of 1,755 exterior/Cast/Reel gate samples activate any tested gate or corrective key; five gates positive at f270. All gate key records and bindings preserved. |
| Cast/Reel, body, right hand, both feet, protected curves | **Pass:** Cast/Reel saved-action and evaluated signatures match frozen at 241/577 quarter-frame samples; protected Pull curves and exterior left-arm/hand curves match. Frozen body, right grip, both sole/boot fields and visible rod geometry/pose agree on all tested middle samples; see the separately reconciled hanging-set fields below. |

Independent triangle-only confirmation (exit 0) of the named cheek, hood and line pairs is in `target.log`.

### Exterior and hidden hanging-set reconciliation

The sorted per-field scan found 664/672 matching fields in all 353 protected middle samples and 724/732 matching fields in all 114 inclusive exterior samples, with **zero signed-zero-only mismatches**. The eight differing records were world matrices of the hidden static-drop line and seven lure child meshes only; their visibility, topology, evaluated local vertices, and the registered rod controls matched. No body, right-hand, sole, main rod, or exterior left-hand differences were found.

The focused replay (`lure.py`, exit 0, `lure-final.log`) evaluates the **same pre-roll and frame sequence in all three files**. All eight child matrix fields and the parent now match at all 353 middle and 114 exterior samples. A mixed-history f250 check reproduces the eight hidden-child matrix differences without a parent or visibility change. These are Blender evaluation-history artifacts on hidden children, not v3b edits and not IEEE signed-zero differences. With that reconciliation, the sampled exterior is unchanged vs transition-only, including the f250 and f294 boundaries.

## Recommendation

**Do not accept v3b yet.** Retain the passing hand seat, six-surface grip, wrist and one re-dock. Fix the upper-/forearm and cotton sleeve path around the cheek and hood while holding the hand pose, then clear the index-tip/line graze near f253.625 without changing the f255 lift or re-dock. Treat inherited vest/undershirt joins separately from the new blockers and confirm whether those inherited overlaps may remain. Repeat the same read-only scan on a new saved candidate and present close-up plus gameplay playback for the rough-motion checkpoint. Do not change Cast, Reel or the protected body/rod/feet, and do not proceed to polish or export based on this audit.
