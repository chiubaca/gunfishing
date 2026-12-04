# Angler boots — Collar + Cap 02 (blocked diagnostic)

**Not for acceptance or integration.** The scoped edit was executed on both boots, but the no-loss sock-clearance requirement failed twice. No further profile, locked-source or deformation changes were made. Keep [Collar + Cap 01](../collar-cap-01/angler-boot-collar-cap-01.blend) as the comparison control, not as a newly accepted shape.

- Pinned 01 SHA-256: `c22cfcec3f1ed3953b034d25428b270b21f00e3b8204a7fe2a7bdbd213b22b17`
- [Saved 02 diagnostic](angler-boot-collar-cap-02.blend) SHA-256: `2bf0fcafaae0390251b6a4f1bc91ae0a3040828d8056264bb35b3c3ff0a609cb`
- [Checksums](SHA256SUMS) · [Blender measurements](measurements.json) · [Recipe and evidence generator](stage.py)

| Matched 01 → 02 evidence | Pose, view and visibility |
|---|---|
| [Neutral orthos](neutral-orthos.png) | Bind, legacy 01 cameras: both boots front and three-quarter; isolated left boot outer side and top. |
| [Whole character](neutral-gameplay.png) | Bind, front oblique with the original 41° perspective approximation, not runtime. |
| [Neutral details](neutral-details.png) | Bind, left rim with sock/leg, open throat without sock/leg, cap corner seam and sole seat, rear three-quarter whole-character view with the original net visible. |
| [Run](bent-run.png) | f3/f4 R and f11/f12 L, matched outer obliques. |
| [Sprint](bent-sprint.png) | f4/f4.25 R and f10/f10.25 L, matched outer obliques. |

Original boot trim is hidden in both columns. Source-only rod/net are omitted from clay views except for the dedicated bind net panel. The saved detachable collection remains hidden for render and viewport in both source files; the dedicated panel enables it and tints only the net for inspection. Legacy pose rows include hidden collection probes, which are not data for a placed or equipped net.

## Static profile and clearance

- **Diagnosis and boundary:** 01's upper collar bevel and exposed host facing read as a pair of lips. The toe shell's steep rear bevel creates a physical silhouette peak and a dark corner seam, not a detached sole or an ankle-weight problem. The added collar stays rigid on its own shin, the cap stays foot-led with the existing sampled shin influences at its rear, and the upper's transition rings between foot and shin are unchanged. Only vertex positions on the four added meshes changed; topology, weights, slots and UVs are untouched. The existing atlas/material is not a style pass; clay is a render override.
- **Collar:** The outer wall is flatter and extends down the shaft. The section got taller and no wider: overall width × length × height changed from `.45846 × .55387 × .08789` to `.44652 × .54196 × .11689 BU` per boot. The inner bevel now feeds into the existing facing; the lower return sits inside the host. The upper inner-lip aperture is pointwise unchanged in XY, `.38566 × .48043 BU`. Inner-lip vertex clearance to the sock improved from `.01387` to `.01435 BU`, but that probe does **not** capture the closest point. Across vertices, edge midpoints and triangle centroids, the closest measured sock separation fell on both sides from `.01007963` to `.01000981 BU` (loss `.00006982 BU`, ~0.69%). There are no BVH bind sock/leg crossings in the second diagnostic. Minimum sampled leg clearance is `.03325 BU` vs `.03321 BU` in 01. These are sample witnesses, not a continuous surface bound.
- **Cap:** The offset feathers where the existing rear shell approaches the upper. The forward-most 13 shell vertices and all 85 backing vertices per boot remain point-identical. In bind, exposed cap samples sit `.00166–.01892 BU` outside the upper and the buried lower rim stays at least `.02352 BU` inside the sole. The cap stays seated at both junctions across the eight sampled poses, but the tightest posed exposed witness is only `.000272 BU` (R Run f4; L Run f12 is nearly identical). At 0.001 BU stations, the 01 rearward decline in projected side crown is `.01625 BU`; in 02 the remaining decline is `.00127 BU`. The numerical profile is not perfectly monotonic.
- **Net with source visibility:** The 01-style hidden-collection probe reproduces 18 L collar/net pairs in 01 and zero in 02, but Blender returns the unplaced mesh when that collection is viewport-disabled. With the collection enabled before evaluation, the net sits on the back at the exact same world coordinates in both files (lowest Z `2.07409 BU`) and crosses neither boot in visible bind. The hidden-source count is not a fit improvement on the visible net, and this is not a worn-net motion test.

In the matched stills, the cap no longer has the prominent side peak and its seam is lighter, not invisible. The collar's large double roll is reduced to a flat outer face and a thin inner junction line; the isolated opening still reveals that line. The forefoot corner stays in place but its highlight is softer.

## Native regression screen — not a motion approval

Both boots were measured at all eight native samples (24 fps). Bone matrices and every upper/sole world vertex are bit-identical to the control at every compared pose and in bind. All protected snapshot categories match on reopen. The cap had no detected new garment/accessory contacts or self-crossings, and no added mesh crossed its opposite boot or the other addition on the same boot.

The existing Run ankle crush and Sprint shorts and accessory overlaps remain on the locked base. The longer collar still crosses the cuff and denim on 14 of 16 posed boot observations: `1,598 → 1,672` combined triangle pairs across both boots, not a penetration or visible-area measurement. At **Sprint f10 L**, the 02 collar additionally crosses the tackle case and flap (22 and 24 pairs, respectively). These two targets already intersect the bare boot at this pose, but did not intersect the 01 collar there. This is a sampled collar contact regression, not clearance. No boot motion, accessory, sock, upper or weight repair was attempted.

| Marked pose | Unchanged upper non-neighbor self-crossing pairs | Collar/cuff + denim pairs 01 → 02 |
|---|---:|---:|
| Run f3 R | 105 | 90 → 94 |
| Run f4 R | 112 | 114 → 114 |
| Run f11 L | 105 | 90 → 94 |
| Run f12 L | 112 | 118 → 116 |
| Sprint f4 R | 33 | 166 → 168 |
| Sprint f4.25 R | 26 | 150 → 160 |
| Sprint f10 L | 33 | 170 → 168 |
| Sprint f10.25 L | 26 | 158 → 164 |

## Rejections and reproduction

1. **First collar fit attempt — rejected:** wrapping the added collar down over the host's inner crown created 8 bind collar/sock triangle pairs on each boot. It was not retained as another source.
2. **Second fit attempt — blocked:** joining higher on the original facing removed the crossings but failed the minimum sampled sock clearance requirement above. Stopped per the two-failure rule. The cap coordinates were the same in both attempts.

From repository root, use Blender 4.5.16 and Python/Pillow. The first command below renders the exact saved diagnostic, without modifying any blend:

```sh
B=assets/characters/angler-locomotion/review/boot-design-01/collar-cap-02
(cd "$B" && sha256sum -c SHA256SUMS)
P=$(mktemp -d /tmp/opencode/collar-cap-02.XXXXXX)
blender -b -t 7 --python-exit-code 1 --python "$B/stage.py" -- render-diagnostic "$P"
python3 "$B/stage.py" sheets "$P"
```

`blender -b -t 5 --python-exit-code 1 --python "$B/stage.py" -- stage` rebuilds the same diagnostic into the 02 paths and is expected to exit nonzero on clearance. Back up the diagnostic and evidence before regenerating: a Blender container SHA may differ. The shape recipe was independently rebuilt in memory from 01 and matched the reopened 02 at added-mesh snapshot SHA-256 `351d775cc5431bed0b8d5a829830c2e8119ae85b0c39984a2f72bfedd3bb6eeb`. The recipe script was updated after the main fit check only for diagnostic evidence and reporting; both script hashes are recorded. `-- measure-visible-net` probes the two locked files and updates the dedicated net record without saving either blend. Checks were in Blender on the saved file. No GLB, runtime, browser, demo, or playback test was made.
