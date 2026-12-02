# Pull upper-sleeve pressure — approved for rough motion with documented overlap

**Current Pull checkpoint:** The user approved the pressure study (right side of the matched playback) for rough motion with the known sleeve–hood overlap documented. This supersedes earlier pending-decision language, not the failed loaded-clearance result. See the [known-flaws register and exact approved source](../rough-pull-v3d/KNOWN-FLAWS.md). No styling or runtime export signoff.

[Saved study](../../source/rough-pull-sleeve-pressure/pull-sleeve-pressure-study.blend) ·
[Applier](../../source/rough-pull-sleeve-pressure/apply_pressure.py) ·
[Metrics](metrics.json) · [Dense frames](dense-frames.json.gz) ·
[Component test](ablation.json) · [Silhouette counts](still-silhouettes.json)

The study starts only from the verified wrist base, SHA-256
`f843ef3677de28b2472814941bbc3c1b345215dcc47fccd1915d4671c49e4db3`.
The published hood-only comparison is a **different source, based on v3c**, SHA-256
`1b966287c1699dcc06dd3a49952c027f1cb8f2bf2d445e9197923121eaed30f5`;
it was never used as a build input. Saved study SHA-256
`815f2e4c7fa07bca14bb5fea0f34ac54a20d50eb8988559ffd9558fcd0f0b11e`.
Blender 4.5.16 LTS (`3f6797307da5`).

## What changed

- `Sleeve • folded cotton.001` has one small proximal-sector corrective. A smooth spatial window flattens the immediate contact panel and sends the neighboring fold vertices to either side, with a small longitudinal bias. Neither cap, the distal cuff, the back/underside, nor the rest coordinates were changed.
- `Hood • rolled throat 1` has a short splice relief at f250/f294 and a reduced, localized loaded roll corrective. The folds were not cut or hidden; the clothing moves over the unchanged arm.
- Both meshes use private relative keys and smooth scene-time actions inside the existing Pull. No bones or sockets, other meshes, weighting, UVs, material slots, shading, render camera settings, or clip data were edited. Remove the private actions and correction keys to revert. The scene-time gates are **not retime-safe**: revalidate them if the Pull strip is moved.

The first saved trial's wider contact window produced 20 newly recorded patch/skin crossing poses and a raw skin–hood witness only `.000042 BU` inside the cotton. It was rejected. The saved study narrows the editable sleeve sector, fades off before the stock skin approaches the distal edge, and reduces the loaded roll amount. It is the second and final clearance attempt.

## Reopened validation

**Anchors and protected motion pass; loaded clearance fails.** At f250/f294 the verified wrist base has 12/6 cotton–hood triangle crossings, while this study has zero with surface gaps of `.00129594` and `.00521757 BU` and no containment. The earlier hood-only study had the same splice gaps. No pose, grip, rod, or other protected evaluated difference on the 1,505-pose f248.5–295.5 comparison; the original actions, all stock topology/rest/UV/weight/slot data and scene/rig/attachment contract hash identically. Fabric matches the verified wrist base on 481 Cast, 1,153 Reel and 90 exterior Pull samples, including zero correction weight. All 27 reverse, repeat and direct-jump checks passed.

| Reopened file | Crossing poses f250–294 | Crossing poses f259–287 | Peak surface burial (full window) |
|---|---:|---:|---:|
| Verified wrist base | 1,250 / 1,409 | 897 / 897 | `.125956 BU` at f272.5 |
| Published hood-only, on v3c | 1,223 / 1,409 | 897 / 897 | `.126084 BU` at f287.75 |
| Combined pressure, on wrist base | 1,223 / 1,409 | 897 / 897 | `.125761 BU` at f285.25 |

The combined patch has at most 68 cotton–hood triangle pairs in the full window (first at f253.65625) and in the hold (f270.09375). The maximum reconstructed intersection arc is `.950811 BU` at f253.6875, and `.785747 BU` in the hold at f259 (wrist base `.938619 BU` and published hood-only `.961958 BU` hold maxima). The arc includes buried portions.

| View | f250–294 mean: wrist / hood-only / combined (BU) | f259–287 mean: wrist / hood-only / combined (BU) | Combined worst hold `f : BU` |
|---|---|---|---|
| Saved full-figure oblique | .09686 / .08368 / .08149 | .08429 / .06695 / .07209 | `267.21875 : .14916` |
| 06 Gameplay scale | .01931 / .00941 / .00079 | .02906 / .01464 / .00098 | `263.40625 : .05590` |
| V3 Gameplay | .05971 / .05752 / .04745 | .03465 / .03874 / .02415 | `259.6875 : .20818` |
| V3 Front | .07225 / .06543 / .06896 | .10244 / .09421 / .09882 | `269.5 : .16324` |

Compared with the verified wrist base, average exposed hold arc is down **14.5% oblique, 96.6% in 06 Gameplay scale, 30.3% in V3 Gameplay and 3.5% front**. Compared with the published hood-only study, 06 and V3 Gameplay improve, while oblique and front hold means worsen. The combined Front peak is slightly higher than either reference. V3 Gameplay's release peak at f288.65625 (`.408995 BU`) is also slightly higher than the wrist-base peak (`.405708 BU`, f288.71875), despite the tighter hold. The seam is reduced, not invisible.

**Skin, shape and neighbors.** All 178,044 sampled raw skin–hood witnesses are inside the cotton, with no reconstructed exit segment. Minimum margin is `.00168427 BU` at f269.25 (wrist base `.01042293`; hood-only `.00182629` at the same frame). The independent arm sweep found zero new cotton-patch/skin pairs and zero possible skin hits across 18,864 padded polygon envelopes. The smallest edited-vertex-to-skin distance in the hold is `.01010176 BU` at f259.375 (unsigned vertex proxy, not the coverage test).

No new sampled garment counterpart starts, including cheek, other hood pieces, gear and clothing. Two **existing** seam contacts changed counts: left vest leaf `76 → 80` at f268.75 (increase on 101 samples); fitted linen `78 → 84` at f271.78125 (increase on 130 samples). This is not parity of pre-existing overlap counts. No increased cotton self-crossing count, new hood self-crossing, flipped or collapsed tested triangles. The sampled cotton self-overlap max remains the stock 12 pairs. The cotton retessellates in 70 of 1,505 poses, with unchanged saved polygon indices.

| Corrected mesh | Exact stock vertices | Max world delta (BU) | Min ring area / volume ratio to wrist base | Min triangle area ratio / normal dot | Max correction change per 1/32 frame (BU) |
|---|---:|---|---|---|---|
| Folded cotton | 87 / 96 | `.015866` f285.75 | `.97785` / `.99016` | `.93022` / `.96217` | `.000463965` f253.53125 |
| Rolled throat | 44 / 110 | `.030750` f264 | `.77921` / `.92423` | `.75636` / `.99168` | `.000576588` f252.90625 |

Exterior vertices are exact. Both action envelopes are monotone within each transition with continuous first derivatives; the largest gate-adjacent step is `.000017268 BU` at the hood. Volume is the evaluated closed-mesh volume proxy against stock, not a solid Boolean on the legacy self-intersection.

### Why the clearance work stopped

On the verified wrist base at f287, zero-based hood vertex 56 is `.11850545 BU` inside the closed cotton and `.08278033 BU` inside the raw arm. Any correction within the tested maximum world displacements (`.01586613 BU` cotton + `.03075028 BU` hood) still leaves at least **`.07188903 BU`** of burial at this witness: a continuous closed-cotton morph cannot move its boundary and the witness past each other if their combined displacement is less than the original nearest-surface distance. The evaluated study actually leaves this witness `.10120299 BU` inside the cotton and `.07169978 BU` inside the arm. This is independent of camera and of which crossings happen to be visible.

With either garment limited to the tested displacement budget, the other would need at least `.08775517 BU` (cotton) or `.10263932 BU` (hood) just to remove this single witness. The hood figure exceeds that ring's `.07682935 BU` minor principal span; even leaving the cotton out of the argument, moving this hood vertex clear of the immutable raw arm requires at least `.08278033 BU`. These are lower bounds, not clearance recipes. The first trial also shows why pushing the sleeve toward skin is not an acceptable substitute. A stronger correction is not supported by the slight-flattening authorization. Stop after the second failed loaded-clearance check; do not integrate or present as cleared.

## Matched evidence

All four sheets show f250, 254, 259, 270, 280, 287 and 294, in that order, with the verified wrist baseline above the combined study and the published hood-only comparison below. Same saved camera and neutral Workbench settings within each view; only the ground-registration plane was omitted for alpha-silhouette comparison. No character or gear was hidden and nothing was saved during render.

- [V3 Front](matched-front.png)
- [Saved full-figure oblique](matched-oblique.png)
- [06 Gameplay scale](matched-06-gameplay.png)
- [V3 Gameplay](matched-v3-gameplay.png)
- [Extrema — V3 Front](extrema-matched-front.png) and [V3 Gameplay](extrema-matched-v3-gameplay.png), including worst f269.5 front hold, f259.6875 V3 gameplay hold, deepest sampled burial f285.25, and f288.65625 release.

The largest 704×572 silhouette XOR against the verified wrist base, at alpha ≥128, is 74 pixels out of 322,267 (Front f294), 3 out of 31,723 (oblique f294), 0 in 06 Gameplay scale, and 4 out of 48,958 (V3 Gameplay f259). The maxima against the **published hood-only** meshes are 9, 2, 0 and 5 pixels in those same views, respectively; see `still-silhouettes.json` for per-still reference coverage and difference bounds. The Front close-up still shows cotton–roll contact in the hold.

The 16-pose [component test](ablation.json) measures the loaded roll on the exact same wrist-based setup. With cotton unchanged between variants, enabling the loaded roll changes mean exposed arc from `.13285` to `.11261 BU` in the oblique and from `.11587` to `.08578 BU` in V3 Gameplay. With the roll unchanged, enabling the narrower cotton patch changes the mean in 06 Gameplay scale from `.03304` to `.00045 BU`, with a small oblique tradeoff (`.10984` to `.11261 BU`). This is why the reduced loaded roll was retained alongside the anchor splice. The ablation probes target both contact and transition frames; they are not whole-window statistics.

## Method and replay

```sh
bash assets/characters/angler-minnow-fishing/review/rough-pull-sleeve-pressure/replay.sh
# Or use --rebuilt after replay.sh to audit the freshly regenerated blend.
```

The script recreates a scratch copy and audits the pinned study by default; `--rebuilt` audits the copy. Blender needs NumPy (bundled), and packing the PNGs needs system Python with Pillow and DejaVu Sans. The report labels the measured study SHA; a rebuilt `.blend` need not have identical file metadata.

- Geometry and occlusion: every 1/32 frame through f250–294 (inclusive; 1,409 samples), including all 897 f259–287 hold poses. BVH triangle pair counts are not volumes. Exposed arc uses four rays along each reconstructed intersection segment, in the same four saved orthographic cameras, with .00002 BU self-exclusion. It is a geometric visibility estimate, not pixel salience or a guarantee in other views. Hull contact, coplanar degeneracy and between-sample events are not inferred from this ray test. Depth uses a parity-checked 1/6 barycentric grid on the hood every 1/4 frame. Disjoint anchor gaps use vertex/face and interior edge/edge witnesses, with containment tested separately.
- Coverage: test skin–hood intersection edge witnesses and segment midpoints against the closed cotton, and ray-test each segment for exits. Independently compare raw arm/cotton crossings in the edited region and clip each raw arm triangle against the padded convex envelope of each moved cotton polygon between its stock and corrected vertices at every pose. A disjoint envelope means that morph cannot make the unchanged skin pass through the moved patch at this pose, regardless of triangulation; it does not claim the entire legacy sleeve/skin system is disjoint.
- Scope and timing: both sources reopened, all original actions and stored stock data compared, then evaluated rig, controls, protected objects (including hand/digits, rod, line and gear), and garment object transforms and visibility compared on the dense sweep. Compare protected evaluations across files with **the same frame traversal**, as a few stock secondary evaluations differ by visit history. Fabric itself must also match between ordered evaluation and repeated/reversed jumps, including zeroed weights outside the Pull gate.
- Self-intersections are reported relative to the wrist base, which contains pre-existing cotton overlaps around the cap. Triangle area and normal ratios compare corresponding triangles by using the baseline diagonal on both vertex sets. Volume uses each file’s evaluated tessellation. Blender can choose a different diagonal on deformed quads; the saved polygon topology is unchanged.
