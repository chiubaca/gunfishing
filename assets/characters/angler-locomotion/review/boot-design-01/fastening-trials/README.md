# Angler boot fastening diagnostics — no winner

[Neutral front / three-quarter and Walk f18](neutral-context.png) · [Run right](run-r.png) · [Run left](run-l.png) · [Measurements](measurements.json) · [Checksums](SHA256SUMS)

**Stop after A and B.** Both center the buckle more convincingly above the toe in neutral, but neither clears the clothing. Keep Boot Flex 02 live and retain Sole 03 unchanged as the diagnostic control. Neither trial is a full candidate.

## What was tested

Control: [`angler-boot-sole-03.blend`](../sole-03/angler-boot-sole-03.blend), checkpoint `a374fb2`, SHA-256 `88398be27120b7e490609ba382a62423a75e8f307fad3847965a779a7acb8511`. The supplied outer views hide part of the fastening behind the folded shorts cuff. On this exact control, Run f3 R / f11 L has real buckle crossings with the sock, leg, denim and folded shorts cuff; the strap overlaps them **in projection only**. At f4 R / f12 L, the strap itself also crosses the sock, denim and folded shorts cuff. The cuff visibly breaks through the fastening in the late poses; some other intersections are hidden behind the cuff, hardware or surrounding geometry.

- **Common strap:** Shift the diagonal wrap towards the front of both feet, following the protected upper. The front follows the foot; the wing rows inherit the upper’s local foot/shin blend with barycentric weights. The buried underside is intentional seating, not a garment collision. The sole, cap, upper, boot cuff and heel loop are not changed.
- **A — shallow raised:** One closed beveled square hoop, rigidly foot-led, seated over the strap. The bright edges in clay give the clearest separation between the hoop and leather in three-quarter view.
- **B — partly inset:** Identical strap, buckle footprint, loop topology and weights. Shift only the hoop by `.013` BU down along bind Z. Most evident as a lower-relief bezel in three-quarter; the hole remains backed by the strap. No cut into the upper or leather and no added material.

Both are closer to the approved turnaround’s centered frontal hoop and diagonal wrap in bind. The front projected inner-rim area is `.00489` BU² on each foot vs `.00299` control (+64%); of 224 aperture rays per foot, the intended strap backing is first on 17 control, 86 A and 142 B. The low-profile B still has a readable opening at close range, but its border competes more with the strap bevel. Neither gains meaningful clarity in the unchanged Walk f18 gameplay-distance clay still. The boot’s bind XYZ bounds are unchanged within `2e−6` BU; this is an extents check, not a claim of identical pixels on the changed fastening.

## Clearance outcome

The table gives the **number of distinct garment meshes intersected** by each part, `strap / buckle`. Counts do not measure severity. Denim seat, leg, sock and folded shorts cuff are separate meshes.

| Marked poses, both sides | Sole 03 | A raised | B inset |
|---|---:|---:|---:|
| Run f3 R / f11 L | 0 / 4 | 1 / 4 | 1 / 4 |
| Run f4 R / f12 L | 3 / 4 | 4 / 4 | 4 / 4 |

- **Strap:** A/B add a hidden sock crossing at f3/f11 and new leg crossings at f4/f12. Late fold-cuff crossing is exposed in the matched views: at f4/f12 the control has 25/19 exposed seam probes, compared with 55/59 for each trial. These sample counts depend on triangulation; they support the visual diagnosis, not a ratio of damage. The deepest sampled garment point within the strap is `.01776` BU on control (folded cuff f3.5 R), `.02010` BU on A/B (folded cuff f12 L).
- **Buckle:** All four garment crossings persist at every marked key. Insetting reduces some early contact compared with A (e.g. f3 R denim: ~`.0133` to `.0060` BU; control ~`.0036`). It also reduces some late exposed buckle/cuff seam probes, but not the strap breakthrough. At f3.75/f11.75 B instead samples 134 folded-cuff points inside on either side vs A’s 49/52 and control’s 16/31. Peak sampled buckle depth over the schedule is `.01183` BU control (sock, f3.75 R), `.01609` A and `.01598` B (folded cuff, f3.25 R for both). None clears the tested failures.
- **Adjacent trim:** Both trials add real toe-cap crossings in bind (strap and buckle; none on control there), and both contact the padded **boot** cuff in bend. B also passes deeper into the leather/upper; only the strap-to-upper and buckle-to-strap underside seating were intended. These are separate from the changed fastenings crossing the **shorts** cuff. Bind and Walk f18 show no fastening-vs-wardrobe contact. No fastening contact with the opposite boot, no other tested garment hits beyond those four groups, and no nonadjacent fastening self-crossing pairs detected.

## Evidence definitions and scope

Evaluated world-space triangle intersections plus a fixed 12-subdivision barycentric lattice on the *garment* triangles test for surfaces inside each closed fastening, without treating socks or cuffs as sealed volumes. Distance is sampled point to nearest fastening boundary, not separation needed to repair. Marked-side outer-oblique rays distinguish exposed intersection edges from occluded ones; when 3D contact is absent, shared rays separately flag projected overlap. The test is discrete and view-dependent: visible crossing is not inferred from silhouette, missing a crossing probe does not prove clear pixels, and unsampled shallow contact may exist. No real-input or interpolated playback was requested or inferred.

Locked axes, exact camera settings and Run centers are in `measurements.json`: bind front `(0, −7, .28)` and 3Q `(−4.2, −7, 2.2)`, target `(0, −.075, .54)`, orthographic scale `2.56`; Walk f18 non-bank Riverside framing approximation in Blender, 41° vertical FOV, target `(0, 0, 1.96)` and offset `(9.7, 6, 4.84)`; Run outer obliques, scale `1.56`, centered on the marked-side evaluated upper bounds. The schedule is native 24 fps, Run f2.75–4.25 R and f10.75–12.25 L at `.25` frames, with *both* boots measured at every pose. Gray Workbench and render-only camera/equipment overrides match the existing review pipeline.

All protected static snapshots match the control: objects/mesh coordinates, topology, weights, UVs, materials, packed images, sockets, armatures and action keys. Protected evaluated mesh XYZ and bone matrices are byte-identical at all 16 poses, including the soles and floor witnesses. Existing fastening object wrappers, material and UV layer identities are retained; changed fastening meshes reuse the underlying diagnostic placeholder UV. **Blender only.** No new `.blend`, GLB, styling, demo, export, Sprint fit or follow-up geometry. No claim about existing cap/shorts, heel-loop/cuff Sprint, or other nonfastening contacts.

## Rebuild

Run from the repository root with Blender 4.5.16 LTS and system Python/Pillow. The script checks the pinned Sole 03 bytes, rebuilds each geometry in a new in-memory load, measures it before rendering, then verifies all three geometry hashes again in fresh loads for the 51 render panels. Hashes cover the named fastening mesh snapshots (including coordinates, topology, weights, UV/material identity), not a Blender file container. Full variant and per-part hashes are in `measurements.json`.

```sh
B=assets/characters/angler-locomotion/review/boot-design-01/fastening-trials
P=$(mktemp -d /tmp/opencode/angler-fastening.XXXXXX)
blender -b -t 8 --python-exit-code 1 --python "$B/trials.py" -- measure
blender -b -t 10 --python-exit-code 1 --python "$B/trials.py" -- render "$P"
python3 "$B/trials.py" sheets "$P"
(cd "$B" && sha256sum -c SHA256SUMS)
```
