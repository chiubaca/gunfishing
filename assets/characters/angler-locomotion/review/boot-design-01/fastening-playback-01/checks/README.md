# Independent fastening export check

**Pass for diagnostic capture only.** The GLB carries the known fit failure, not an accepted fastening or a geometrically faithful substitute for native subframes. `checkFile` is `result.json`, relative to this directory. That result already contains the hashes and two pass fields expected by the coordinator’s handoff. Result SHA-256: `d03147ea08cc89dc877a6fae33cea3c2772f913e4e5c99716493bdc48fbe4e9c`.

```sh
D=assets/characters/angler-locomotion/review/boot-design-01/fastening-playback-01
blender -b --factory-startup -t 4 --python-exit-code 1 --python "$D/checks/verify.py"
```

Blender 4.5.16 LTS, exit 0, `PASS diagnostic capture gate, not fit acceptance`. Initial check exited 1 after the bare import: it erroneously counted the Blender-generated hidden, unskinned `Icosphere` bone-display helper as an export mesh. The corrected smoke checked the exact visible imported mesh names and armature modifiers, and classified that helper separately in both imports. No asset, source, export or runtime file was edited. No runtime was built, started or captured.

## Evidence

- Bare SHA-256 `b3d2c1a9b58366862d07f600ae13b1612ac330a14656546c616d21ebdedd0dfd`, fitted `9f423eabc348bcf8ee67c657c87edfb5920296bc03fda901e8409f88de79926c`. The shipped GLB and both pinned source files were also rehashed before and after.
- GLB decoder reads accessors, node TRS, inverse binds and LINEAR/STEP data directly; evaluates hierarchy, quaternion slerp and normalized vertex skin weights independently of the export/witness code. Compares against pinned native depsgraph and separately against the published witnesses. Blender glTF import was used only as a separate load smoke; both imports finished and decoded the shared 4096×4096 PNG.
- 8/12 visible mesh nodes, 11/15 skinned primitives, 19,215/20,575 triangles (bare/fitted). Complete oriented bind triangle multiset matched the 120/124 visible native meshes exactly after Y-up GLB/+Z forward → Z-up/−Y conversion (no scale factor); the 12 hidden native trim objects contributed no triangles. Only the two 584-triangle straps and two 96-triangle buckles are added. Native-to-GLB normalized per-part weight difference max `2.911028484931e-8`; raw weight-sum error max `2.980232238770e-8`; both under `2e-7`. Both buckles are rigidly foot-weighted.
- 3,803,212 bytes of protected BIN data identical within the pair. Shipped 31-joint skeleton/inverse binds, four clips with 93 TRS channels each (372 total), and 46 non-leg accessor payloads including both expression morphs and their zero defaults preserved. Idle/Walk/Run/Sprint exact tracks and decoded matrices match among bare/fitted/shipped at 289/129/65/49 quarter-frame times. Character atlas bytes and sampling/material reference matched shipped; diagnostic flats matched the specified opaque double-sided unlit tones (linear channel tolerance `1e-7`). No sockets, gear, cameras or lights apply. No moving-root travel/foot-contact signoff or gameplay camera review was requested.
- Upper, cap, sole and actual turned shorts cuff export positions and triangles matched across bare/fitted at all 65 Run quarter frames on each side. Native protected mesh coordinates and rig matrices matched A/B at 14 marked/neighboring poses. Native/GLB matched at the four sampled integer keys within `7.2825034467012e-6 BU` (limit `1e-5 BU`), but subframes differed by up to `0.09074377177225722 BU` (L f11.5). Published exported landmark reproduction max error `3.390266505308e-8 BU` (limit `1e-5 BU`); native landmarks matched exactly.

## Marked Run result

24 fps; `t=(frame−1)/24`, phase `(frame−1)/16`. Tested every quarter frame from f2.75–4.25 R and f10.75–12.25 L and the full exported cycle f1–17 on both sides. This table shows **independently verified strict crossing triangle pairs**; all listed counts also agree with zero-epsilon BVH results. For strict crossings, at least one segment passes through the other triangle interior (barycentric and segment epsilon `1e-8`, determinant cutoff `1e-13`).

| Foot / frame | Run s / % | Strap vs cuff native / GLB | Buckle vs cuff native / GLB |
|---|---:|---:|---:|
| R 3.5 | .104167 / 15.625% | 32 / 0 | 52 / 42 |
| R 3.75 | .114583 / 17.1875% | 70 / 0 | 70 / 44 |
| R 4 | .125000 / 18.75% | 54 / 54 | 46 / 46 |
| L 11.5 | .437500 / 65.625% | 30 / 0 | 52 / 42 |
| L 11.75 | .447917 / 67.1875% | 70 / 0 | 70 / 42 |
| L 12 | .458333 / 68.75% | 54 / 54 | 54 / 54 |

At f4 R/f12 L the upper/cuff has 62 crossings in **each** export; cap and sole have zero cuff crossings at every sampled Run quarter frame. Fitted strap minimum triangle area ratio at those keys is 0.33095046/0.33095091 of rest (minimum edge ratio 0.52373479/0.52373485); buckle edge and face area ratios remained approximately 1. In bind there were 102 strict strap/buckle crossing pairs per side and 13/16 unique vertices inside the opposing shell (strap-in-buckle/buckle-in-strap), vs zero crossing pairs and zero sampled inside vertices at all 14 marked/neighboring stressed-side samples. At f4/f12 the nearest **vertex-to-opposite-surface probe** was `0.0188446064 / 0.0188446455 BU`; this is not a continuous clearance bound. Outside these windows the components do re-engage: 16 R / 17 L of 65 exported quarter-frame samples had strict strap/buckle crossings. Both stressed keys are the only strap/cuff crossings sampled on their respective sides in the full exported cycle; buckle/cuff crosses at 10 samples per side. Do not describe the loss of seat as present throughout the cycle.

No pixel visibility, penetration depth, flip/self-crossing certification, continuous-time bound, action blending, Sprint fit or Riverside input/replay test was performed. Browser material conversion, angle and compression can hide the known defect. Capture may answer whether the **exported** defect is perceptible at normal camera and speed; no inference reverses the failed native fit.
