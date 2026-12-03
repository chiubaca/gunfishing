# Boot Design 01 — first neutral construction blockout

**For silhouette and scale review only. Bent-pose clearance did not pass.** Boot Flex 02 remains the shipped control. No production export, material work, or runtime integration was attempted.

- [Candidate Blender file](angler-boot-design-01.blend): `a469c3e6e3be3d60cf04f899bc93035641c660c39604da546b956be9cc19b0af`
- [Front / side / rear / front 3Q](stance.png) — matched bind stance. [Full character at gameplay distance](gameplay.png) — Walk f18, Riverside’s non-bank desktop camera framing for home facing, rendered in Blender, not captured in the live demo.
- [Bent Run/Sprint comparison](bent-fit.png) — Run f3 R / f11 L; Sprint f4 R / f10 L, at 24 fps with matched outer and heel views.
- [Clearance failures](clearance.png), [measured samples](measurements.json), [checksums](SHA256SUMS).

## Construction and kept motion

From the approved turnaround, block in the broad chamfered toe cap, heavy sole wall with front/heel/side bites, a narrower upper, padded ring cuff, diagonal instep strap, square-ish buckle and short back loop. The shipped boot looked softer at the toe, with a flat slab/one small arch break and most trim riding high on the cuff. Retain its cuff shape rather than transplant the taller concept shaft or reduce sock overlap. Keep the sole and forefoot foot-led, the proven upper/cuff blend exactly as shipped, and the rim shin-led. No new bone or socket. New parts: rigid foot-led cap, surface-weighted strap, constant-blend buckle, compact cuff-led loop; the old collar embellishments and rivets are retired in the review file.

Unit-scale measurements are world-space XYZ extents. Both bind boots: `0.70881 × 1.08500 × 0.72500` → `0.70881 × 1.08686 × 0.72500`. The extra `0.00186` is toe-cap reach ahead of the original overall bound; the outsole footprint itself is unchanged (`0.69600 × 1.08500`). Sole rise: `0.17500` → `0.20100` (about 28% of boot height); the bind floor remains `Z = 0.00400`. Walk f18 right: `0.70032 × 1.14346 × 0.81679` → `0.70032 × 1.18082 × 0.81679`. Left: `0.70112 × 1.06231 × 1.09221` → `0.70112 × 1.12137 × 1.12218`. Both f18 soles still reach `Z ≈ 0`. All 28 original sole contact witnesses per foot survive and evaluated sole min-Z is pointwise unchanged across 243 Walk/Run/Sprint poses at quarter-frame steps. This measures retained support witnesses, not equal rubber contact area: the lug recesses remove area at the perimeter.

Saved-file Blender comparisons confirm matching skeletons/rest transforms, all four action definitions and keys, sockets, non-boot geometry/state, materials/packed atlas and scene settings. Both uppers retain all 343 weight rows; 95 forefoot positions are reshaped and upper rows 95+ and the whole cuff evaluate identically at all 243 samples. At native Sprint f4 R / f10 L the antecedent 214–215 heel edge length is unchanged (about `0.01608`). New hard pieces are closed; 2,246 triangles per boot, above the reference’s indicative 1,200–2,000 (includes the unmodified supporting upper, sole and cuff). New construction UVs are placeholders, the existing atlas is untouched, and cut faces still need proper atlas treatment if styling is authorized. Clay, view camera, pose, and staged equipment visibility are **render-session overrides only**.

## Stopped variants / risk

1. **First local construction trial (not retained):** conforming cap lacked a closed front down to the sole, flat grid edges dominated, the full-height pull loop and larger buckle entered clothing in bent poses. This was boot-only geometry, not a reweight or animation trial.
2. **Saved review blockout:** closes the toe and reduces the loop and hardware; shifts strap/buckle forward and lowers their profile. This improves the neutral read and cuts accessory overlap counts, but **does not solve clearance**. These are evaluated triangle overlaps with separate mesh surfaces, not inferred from projected overlap. In Run f3 R/f11 L the buckle still crosses sock, leg and shorts cuff; by Run f4 R/f12 L the strap and cap also meet the folded cream shorts cuff. In Sprint f4 R/f10 L and f4.25 R/f10.25 L the pull loop meets the denim seat; the raised sole also adds denim overlaps at the adjacent subframes where the control sole has none. The control already has some upper/cuff and exact-frame sole overlap in deep Sprint; that does not clear the new parts. Some intersections are partly occluded in the clay views; counts are not a penetration-depth or severity metric. At the 16 marked exact/adjacent fit samples there were no new accessory-vs-opposite-boot triangle overlaps. Do not infer clearance over blends or playback from these stills.

Stopped after the second clearance miss. Review the main construction direction before commissioning another geometry-only clearance pass or revising the amount of exposed hardware. Do not retime, adjust the rig, reopen the approved heel patch, or promote this file as a runtime asset.

## Rebuild

Run from the repo root with Blender 4.5.16 and Python/Pillow. The build pins the source `.blend` and the shipped `.glb` hashes. The GLB was hash-checked (its manifest has Run, Sprint, Walk and Idle); no candidate GLB exists. `check.py -- --verify-only` checks the saved candidate and a fresh in-memory rebuild for matching boot snapshots, not binary-identical Blender saves.

```bash
B=assets/characters/angler-locomotion/review/boot-design-01/blockout
blender -b -t 6 --python-exit-code 1 --python "$B/build.py"
blender -b -t 6 --python-exit-code 1 --python "$B/check.py" -- --verify-only
blender -b -t 6 --python-exit-code 1 --python "$B/review.py"
python3 "$B/sheets.py"
```
