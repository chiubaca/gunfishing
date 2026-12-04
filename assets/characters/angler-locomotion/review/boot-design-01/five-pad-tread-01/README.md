# Angler boots — five-pad tread 01

**Neutral underside review only.** [Saved Blender source](angler-boot-five-pad-tread-01.blend) · [Measurements](measurements.json) · [Stage script](stage.py) · [Checksums](SHA256SUMS)

| Matched evidence | Exact view and pose |
| --- | --- |
| [Floor-up](floor-up.png) | Bind, both boots, true −Z orthographic, toes up; same neutral clay in both panels. |
| [True side](true-side.png) | Bind, isolated L boot, true outer +X orthographic; the two raw RGB panels are pixel-identical. |

Control: `../collar-cap-02/angler-boot-collar-cap-02.blend`, SHA-256 `2bf0fcafaae0390251b6a4f1bc91ae0a3040828d8056264bb35b3c3ff0a609cb` (tapered cap approval checkpoint `28dbfe9`). The control's uppers and soles match Primary Shape 01 mesh snapshots exactly. The rejected collars are hidden for viewport and render in the candidate and the control evaluation, not deleted; the previous trim remains hidden. The pinned source was not saved over. No diagnostic ankle or band edit was transferred.

## Single tread pass

The smooth rebuild already has the approved rounded toe, inset waist, heel counter, spring and arch. The sole is rigid to its corresponding foot; nothing in this pass needs to deform or blend. Use the concept's broad moulded tread rhythm and the simplified chevrons in Sole 03, not the old square footprint or through-sidewall notches.

Four actual recessed channels define **three broad forefoot faces and two heel faces**. The toe and heel end faces follow the rounded footprint, the middle channel widens under the waist, and the heel chevron reverses the forefoot sweep. The channels terminate just inside the existing lower bevel. **The perimeter lip connects all five face regions**; they are not five separate islands. The wider waist channel deepens the interior only; the visible side arch does not move.

Each sole is one mesh: replace the 33 underside spans rather than adding a shell. Keep all original vertices and the 231 sidewall/chamfer/deck faces. Constrain new underside triangulation at channel rims, floors and original slope breaks only; no new sidewall loops or floating faces. Reopened BVH rays measure `.022`, `.023`, `.025`, `.022 BU` recesses (toe to heel) and match the original underside heights at one probe in each of the five pad faces within `1.2e−7 BU`. The clay override is for evidence only; no material, atlas or paint work.

## Saved Blender checks

| Check | Control → candidate, per boot unless stated |
| --- | --- |
| Evaluated sole | `524 → 680` triangles (+156; +29.8%); `264 → 342` vertices |
| Evaluated visible boot, including tapered cap | `1,884 → 2,040` triangles (+8.3%); the upper stays `1,024` and the cap stays `336`. Both visible boots: `3,768 → 4,080`. |
| Planform | `0.596778 BU²` projected area, unchanged; no plan-outline difference across 2,048 Y slices. |
| True side | Maximum Y-sliced Z outline delta `1.53e−8 BU`; perimeter toe-tip rise `.02408 BU`, waist peak `.04765 BU` and heel-tip rise `.00520 BU`, unchanged. |
| Top and seat | Original deck/chamfer/wall faces and their UVs unchanged; seat depths `0.02400–0.02413 BU` across 32 buried skirt probes, no change. |
| Bind support | Sole minimum `Z ≈ .004 BU` unchanged; fore/aft extent `Y −.587656 to .488664 BU` unchanged. Coplanar projected area **`.39275 → .33395 BU²` (−14.97%)**. Forefoot `.30432 → .26305 BU²`; heel `.08843 → .07090 BU²`. |
| Walk f18 | R heel `minZ −2.16e−7 BU`, Y `−.210620`, tangent X span `.18811 BU`; L forefoot `minZ −2.98e−8 BU`, Y `.037118`, tangent X span `.38732 BU`. Identical to control; these are edge contacts with no full coplanar face area within tolerance. |
| Run flat support witnesses | Run f3 L and f11 R: `≈.39275 → .33395 BU²` projected support on the flat stance boot, with unchanged minZ and tangent bounds. |

Both feet were evaluated at **243 native samples**, Walk f1–33, Run f1–17 and Sprint f1–13 in `.25`-frame steps at 24 fps, plus bind. Sole, heel-region and forefoot-region world minZ and near-minimum XYZ bounds are identical at every sample. The JSON lists paired measurements for Walk f2/f18, Run f3/f4/f11/f12 and Sprint f4/f4.25/f10/f10.25. These are geometric witnesses (area from triangles whose three vertices lie within `2e−6 BU` of minimum), not pressure, clearance, balance, foot drift, or runtime playback.

On reopen each sole was a single closed outward-oriented manifold, with no degenerate triangles or detected non-neighbor triangle crossings, and every vertex assigned exactly `1.0` to its own `foot` bone. Rebuilt sole snapshots matched the saved candidate. Protected snapshots matched for the upper, tapered caps, other objects/meshes, rig/action state and keys, sockets, materials/packed atlas, and inspected scene settings. Only Blender was checked; there is no GLB or demo.

**Trade-off for review:** retaining the continuous perimeter protects the approved profile and the loaded edges; it does not preserve all of the bearing area. The visible boot is 40 triangles over the concept sheet's indicative 2,000 upper figure; no reduction of the approved upper or cap was attempted. No alternate full candidate was needed. Through-sidewall cuts and separate pad shells were ruled out at design time, not built.

## Reproduce

From the repository root with Blender 4.5.16 and Python/Pillow. Keep a copy of the delivered artifacts if restaging: the Blender container hash can change, but the sole snapshot digest in `measurements.json` should remain stable.

```sh
B=assets/characters/angler-locomotion/review/boot-design-01/five-pad-tread-01
P=$(mktemp -d /tmp/opencode/five-pad-tread-01.XXXXXX)
(cd "$B" && sha256sum -c SHA256SUMS)
blender -b -t 5 --python-exit-code 1 --python "$B/stage.py" -- stage
blender -b -t 8 --python-exit-code 1 --python "$B/stage.py" -- render "$P"
python3 "$B/stage.py" sheets "$P"
```

**Decision requested:** review the five-face floor-up read and the connected lip against the unchanged side view. No styling or integration is proposed in this pass.
