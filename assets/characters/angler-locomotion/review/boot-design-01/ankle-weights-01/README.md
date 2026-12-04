# Angler boots — Ankle Weights 01

**Rejected; keep the bare-upper control.** One native Blender weight-only diagnostic, not a production candidate. Both columns use the bare Primary Shape 01 upper and sole and the approved tapered cap from [Collar + Cap 02](../collar-cap-02/README.md). The rejected collars and original boot trim are hidden; no shaft band is present. Riverside's Boot Flex 02 is not the control and was not touched.

- [Matched Run close-ups](stress-run.png): f3/f4 R and f11/f12 L, fixed outer obliques matched to the shaft-band bare control.
- [Gameplay-scale sheet](gameplay-scale.png): full character, Run f4, fixed 41° Blender perspective from Primary Shape 01; not a runtime capture.
- [Blender measurements](measurements.json) · [Delta and evidence recipe](diagnostic.py) · [Checksums](SHA256SUMS)
- [Locked Collar + Cap 02 Blender input](../collar-cap-02/angler-boot-collar-cap-02.blend): `2bf0fcafaae0390251b6a4f1bc91ae0a3040828d8056264bb35b3c3ff0a609cb`
- Mirrored delta SHA-256: `124d4b73017eb165717162a3d0dbf45bcf35ea57a6d34d9402f71608209e3d81`; both resulting upper weight tables SHA-256: `d4554f6be721cd1986ce76c01464a801a1cc679924ee0acc752f4546f5da8831`

## Diagnosis and boundary

In the [bare control poses](../shaft-band-01/stress-run.png), the outer ankle narrows into a dark fold below the opening. This is not just a projected overlap, an intentional sole insertion, cap lift, or a drifting rim. The bare lower wall actually crosses the transition and rigid opening. [Baseline localization](baseline-localization.json) lists saved polygon IDs, band/sector indices, and the existing weights. The front/outer sectors of face bands 2–5 meet bands 5–11 and the inner closure. In Run f3 R and f11 L some of these contacts are between two rigid surfaces, which no permitted blend edit can remove. In f3 R, the longest actual crossing is `0.06628 BU`, between unchanged polygons `74` (foot-led band 2) and `363` (shin-led band 11); the segment endpoints in the trial are identical to the baseline.

| Saved vertex rows (32 vertices each, zero-based) | Role | Original shin weight |
|---|---|---:|
| 0–3, plus underside closure | Foot-led lower last, buried sole junction and forefoot | 0 |
| 4 at cap-support sectors 30–31 and 0–3 | Foot-led cap seat with its original small shin contribution; fixed | .08 |
| Remaining 4, plus rows 5–6 | Ankle transition | .08 / .35 / .75 |
| 7–12, plus inner closure | Shin-led wall, rim and facing; fixed | 1 |

The sole and cap, including the cap backing, are fixed. The one trial broadens the blend earlier outside the cap seat: shin weights become up to `.22` on row 4, `.43` on row 5 and `.69` on row 6, with `foot=1−shin`. Row 4 eases in with a four-sector smoothstep from the immutable cap-support columns. The field remains monotonic along each meridian and changes the same **90 existing vertices per boot**. The original maximum `.40` jump between consecutive rows is replaced by jumps of at most `.35`. This tests load distribution on existing loops, not a change to bind shape, construction, material, clip, or rig.

## Native results — not a repair

Both sides at all 65 Run samples (f1–17 inclusive, 0.25-frame steps at 24 fps), 22 Walk samples (including the prior f13/f17 overlap and f18 planted witnesses), 23 Sprint samples (including f3.75/f4/f4.25 R and f9.75/f10/f10.25 L), and bind. Exact frames and per-side values are in the measurements.

| Swing marks, mirrored | Non-neighbor segment pairs | Sum of crossing-segment lengths (BU) | Smallest ankle edge / bind |
|---|---:|---:|---:|
| Run f3 R / f11 L | 105 → 120 | .957 → 1.001 | 11.4% → 13.5% |
| Run f3.5 R / f11.5 L | 94 → 157 | .897 → 1.114 | 21.6% → 8.9% |
| Run f4 R / f12 L | 112 → 66 | .824 → .488 | 16.0% → 19.8% |
| Run f4.25 R / f12.25 L | 29 → 0 | .244 → 0 | 8.6% → 35.0% |
| Sprint f4 R / f10 L | 33 → 52 | .272 → .542 | 14.1% → 22.5% |

The f4/f12 crossing region shrinks (world bounding-box diagonal `.398 → .215 BU`), but its longest remaining segment grows `.0244 → .0327 BU`. The fold remains visible in the outer close-ups; f3/f11 add a crease below the opening. The matched gameplay-scale still does not show a useful improvement. The shortest edge at f3.5/f11.5 moves from row 4→5, sector 12, to row 5→6, sector 9: compression moved into a different strip. Signed section volume between rows 3–7 falls up to **6.54%** in Run (f3 R); row 4's area-vector magnitude there falls `.2431 → .2248 BU²`. The sampled whole-boot silhouette area moved little (maximum absolute change in Run `.00328 BU²`), so the near-constant outline area does not imply that the ankle kept its section.

Across Run, the number of pose/side samples with crossings fell from 26 to 19, yet the worst sample worsened and the rigid f3/f11 crossing remained. Walk's two affected samples cleared (f21/f25 L); Sprint's affected samples fell from 15 to 10, but the marked f4/f10 poses worsened. No previously crossing-free sampled upper began self-crossing. That does not offset the local regressions.

**Coverage:** Depth-tested outer-view samples show newly visible sock and shorts cuff in Run, and denim in Sprint. At Run f3.5 R and f11.5 L, respectively, eight sock samples and one cuff sample switch from boot to garment (`.00141 BU²` of projected sample area per boot). The deepest of those sock witnesses is `0.12007 BU` ahead of the trial boot on that view ray, not a normal penetration depth. The measurements include the garment witness coordinates and the opposite-boot sock revealed at Walk f9. No newly visible bare leg was found on the three sampled views. No new contact *target* was found in the mesh overlaps; these visibility changes can occur within existing contacts.

**Protected checks:** Stored bind mesh coordinates, topology, UVs/materials, all out-of-scope weights, rig/actions, sockets and other checked source state are unchanged. Blender rest evaluation differs by at most `1.49e−8 BU` in edited upper vertices (float32 rounding); bind remains crossing-free. Bone matrices, protected visible meshes, all sole positions/minZ, cap vertices and the entire shin-led rim are point-identical at the sampled poses. Bind sole minZ is `.003999991 BU` on both sides; Walk f18 remains `−2.16e−7` R and `−2.98e−8 BU` L. No sampled rim clearance loss. Cap-to-upper and cap-to-sole contact counts are unchanged; backing stays buried and the exterior stays positive. The tightest exposed-shell witness stays `.00027201 BU` (Run f4 R); the largest local reduction in a per-pose minimum is `.00000348 BU` (Run f3.5 L), with no detected breakthrough or unseating.

**Stop:** No second weight profile or topology change. Retain the bare upper with the approved caps. If reopened, the rigid-to-rigid crossing and the relocated compression strip need separate consideration; this diagnostic does not authorize edits beyond the blend rows.

Intersection segments are actual noncoplanar triangle/triangle line segments after shared-vertex exclusion; length sums and world extents are not penetration depth. Ring area and fan-closed signed volume are shape witnesses, not physical enclosed volume once the walls cross. Coverage uses fixed orthographic samples on a `.0125 BU` grid with all placed visible meshes as occluders; small unsampled patches or other angles can differ. Cap and rim checks are surface samples, not continuous clearance bounds.

## Reproduce

From the repository root, with Blender 4.5.16 and system Python/Pillow:

```sh
B=assets/characters/angler-locomotion/review/boot-design-01/ankle-weights-01
(cd "$B" && sha256sum -c SHA256SUMS)
P=$(mktemp -d /tmp/opencode/ankle-weights-01.XXXXXX)
blender -b -t 6 --python-exit-code 1 --python "$B/diagnostic.py" -- diagnose
blender -b -t 6 --python-exit-code 1 --python "$B/diagnostic.py" -- compare
blender -b -t 6 --python-exit-code 1 --python "$B/diagnostic.py" -- render "$P"
python3 "$B/diagnostic.py" sheets "$P"
```

The comparison checks the locked inputs before applying the same one in-memory delta. It writes only evidence; no `.blend`, GLB, or demo is built. No user acceptance, playback, swept-motion, runtime, or export result is implied.
