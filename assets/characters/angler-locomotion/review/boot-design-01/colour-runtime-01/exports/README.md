# Riverside boot colour 01 — isolated diagnostic export

**Review colour only.** [coloured.glb](coloured.glb) · [Manifest and pose measurements](manifest.json) · [Checksums](SHA256SUMS)

| Locked file | SHA-256 |
|---|---|
| [Approved Blender colour study](../../colour-preview-01/angler-boot-colour-preview-01.blend) | `4a9c7930c81204f4e2f324bce8fb5a17e600ec821ef01b557ee3b90e8eb72b4d` |
| [Fitted neutral control](../../fastening-playback-01/exports/fitted.glb) | `9f423eabc348bcf8ee67c657c87edfb5920296bc03fda901e8409f88de79926c` |
| Coloured diagnostic | `d2df2c21becfc1d5201cfb9d75df2817d933e301202f8842e9fd0db3c8a42d46` |

## Palette and renderer

The script reads the actual polygon material slots of the ten visible Blender boot meshes. Each triangulated face maps to the fitted GLB by exact bind positions, with winding and multiplicity checked. No mesh is re-exported. The five neutral materials are replaced in place; navy is appended. Every boot triangle retains its fitted index triplet and vertex attributes.

| Approved swatch | sRGB midtone | Blender faces per boot | GLB triangles per boot |
|---|---|---:|---:|
| Leather upper | `#805237` | 463 | 926 |
| Navy instep | `#3C4B65` | 49 | 98 |
| Dark leather strap | `#5F3B2A` | 292 | 584 |
| Ochre toe cap | `#DDA055` | 219 | 336 |
| Rubber sole | `#BD854B` | 451 | 680 |
| Brass buckle | `#D9A65E` | 48 | 96 |
| **Total** | | **1,522** | **2,720** |

Hex channels are decoded from sRGB to linear for glTF `baseColorFactor`: for a normalized channel `c`, use `c / 12.92` up to `0.04045`, otherwise `((c + 0.055) / 1.055)^2.4`. Alpha remains `1`. Materials retain the neutral export’s opaque, double-sided `KHR_materials_unlit` settings. The Three.js probe uses Riverside’s stock `unlitAsset` function (`MeshBasicMaterial`, no fog or tone mapping on the character); all six colors round-trip to the expected sRGB hex. The stock renderer has sRGB output and no tone mapping. Expect **flat midtones**, not the Eevee study’s normal-driven bands, leather response or brass glints. There is no new baked shading, texture, or light. Sampling an antialiased boundary in the eventual browser capture need not return a literal palette hex.

## Protected data and marked poses

- The saved candidate retains the fitted control’s entire **3,861,916-byte BIN prefix** and all original accessors and buffer views. The only new binary data is **12,288 bytes of triangle indices**. In `Legs and trail boots` (mesh index `5`), the leather remains at primitive `1` and the navy is primitive `4`, with all vertex streams shared. Cap, sole, strap and buckle retain their original streams and primitive indices; body, socks, turned shorts cuffs, atlas/material, expression morph names, deltas and defaults, node hierarchy, 31-joint skin and all Idle/Walk/Run/Sprint samples and bindings are unchanged.
- The approved `.blend` still has the rejected collar, old boot cuffs and legacy trim hidden. The GLB preserves the fitted visibility contract: those objects are absent, not disabled nodes. The exact node list and atlas triangles match the fitted control, and all 5,440 fitted boot triangles were assigned to the ten approved source objects.
- Three.js r164 `GLTFLoader` loaded 15 → 16 skinned primitives, resolved 372 bone tracks per file, and returned exactly equal skin matrices and **470,554 posed world vertex comparisons** (including repeated rows from the split) across the 14 Run samples. This is a headless load/CPU check with image decoding stubbed, not a browser pixel or playback check.
- Blender evaluated Run **f2.75–4.25 R** and **f10.75–12.25 L** by quarter-frame at 24 fps. Saved-GLB witnesses use Three’s original fitted interpolation, `t = (frame − 1) / 24`, then conversion back to Blender world coordinates. Exact `f4R` (`0.125 s`) and `f12L` (`0.4583333333 s`) cuff/boot landmarks and triangle references are in the manifest. At these two marks the largest native–GLB part-vertex deltas were `5.32e−6 BU` and `5.20e−6 BU` respectively (rounded up). All sampled GLB landmarks agree with the locked neutral witnesses within `1e−12 BU`; native–GLB deltas at fractional poses reach `0.09075 BU`, inherited from the original shipped interpolation.

| Run mark | Strap ↔ turned shorts cuff, native / GLB triangle pairs | Buckle ↔ turned shorts cuff, native / GLB triangle pairs |
|---|---:|---:|
| f4R | 54 / 54 | 46 / 46 |
| f12L | 54 / 54 | 54 / 54 |

All sampled intersection counts match the fitted review, including unchanged upper/cuff contact and zero cap/cuff or sole/cuff hits. These are surface triangle intersections, not visibility, penetration depth, or contact approval. The known turned-cuff crossing and strap/hoop seating loss remain accepted **only for preview**.

## Reproduce

From the repository root, with Blender 4.5.16 LTS, Node, and the repository’s Three.js dependency:

```sh
D=assets/characters/angler-locomotion/review/boot-design-01/colour-runtime-01/exports
blender -b --factory-startup -t 4 --python-exit-code 1 --python "$D/export.py"
(cd "$D" && sha256sum -c SHA256SUMS)
```

The script only writes identical or new artifacts; it refuses to replace a differing artifact. No failed or rejected export variant was staged. No demo, production asset or input was modified. Independent export review and the matched Riverside browser capture (served response hash, 1440×900, stock camera and real-input schedule) are separate from this handoff.
