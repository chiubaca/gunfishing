# Three.js r164 animated-bounds fix — frozen diagnostic pair

**Pass for the engine helper on the diagnostic pair, not final playback or release.** The Pull f270 eye and hair return without making the character uncullable. No change to GLBs, source, skeleton, weights, materials, demo, prior evidence or camera registration. The successor export was not accessed.

## Integration

[Helper and invocation instructions](../../../../../characters/angler-minnow-fishing/runtime/three/README.md). Install on the equipped root once. Call `update()` after mixing/seeking, morph/pose edits and root/ancestor placement, before culling or the first render of that pose. Reuse the result for all passes at that pose. The helper recalculates only opt-in skinned descendants, including current morphs, using r164's CPU vertex path. Local padding and a conservative shear correction cover nonuniform ancestor transforms; runtime culling flags are untouched. `dispose()` restores pre-existing spheres.

A dynamic update was chosen over a sampled clip envelope: discrete extrema would not prove coverage of interpolated poses, blends, changed roots, or future animation. The dynamic method does not pin an animation list and keeps the runtime change small, at a measurable CPU cost.

## Regression evidence

[Pull f270 before / after / no-skinned-cull reference](pull-f270-before-after.png). The test preserves the frozen renderer/camera registration; the comparison is engine-to-engine, not a new Blender colour comparison. Panels use the same two-band rod material, Angler atlas, 704×540 native dorsal camera and flat paper behind alpha.

The reference disables culling **only** on the equipped skinned meshes for the diagnostic pass. Measured on Chrome 158.0.8127.36, WebGL 2 SwiftShader, Three.js 0.164.1, viewport 1440×900 DPR 1; original buffers are 704×540 dorsal and 960×780 gameplay. Raw RGBA frame comparisons:

| Test | Frames/poses | Max fixed vs reference |
|---|---:|---:|
| Pull f245–303, moving dorsal camera | 59 | 0 changed pixels; 0 channel error |
| Same frames, native fixed gameplay camera | 59 | 0 changed pixels; 0 channel error |
| Fresh first draw at Pull f270, out-of-order seeks, Cast/Reel switches, and Pull re-dock subframes | 11 | 0 changed pixels; 0 channel error |
| Translated/rotated character parent, including visible nonuniform scale cases, each in both cameras | 8 | 0 changed pixels; 0 channel error |
| Cast/Reel warm-up | 2 | 0 changed pixels; 0 channel error |

No foreground/background support mismatches after the fix in any of the **139** comparisons; no residual raster differences to classify. By contrast, the default had **10,651** foreground/background support changes at f270, and the image visibly loses eye and hair, not just AA edges. All three prior failures repeat and clear:

| Dorsal pose | Default changed RGBA pixels vs reference | Fixed changed pixels | Draw calls default / fixed / reference |
|---|---:|---:|---|
| f255 | 279 | 0 | 89 / 96 / 149 |
| f270 | 16,748 | 0 | 105 / 92 / 149 |
| f287 | 23 | 0 | 107 / 94 / 149 |

Across all 59 dorsal frames, fixed **70–97** draw calls vs reference **149** (5,229 vs 8,791 total, **40.5% fewer**). Gameplay **167** in both paths. At f270 the fix submits 13,277 triangles vs 18,928 for reference. The reference still culls rigid meshes, as does the tested helper. This verifies the sampled images, not every possible camera or clip.

### Cost

For one equipped instance with 128 skinned meshes, 240 warmed `update()` calls across the actual Pull poses: **6.3 ms median, 10.9 ms p95, 12.6 ms max** on this AMD Ryzen 5 2500U host. Timing includes the helper's world-matrix and CPU bounds work, not pose evaluation, rendering, or readback. Inline capture timing also includes normal scheduling contention (worst single update 34.7 ms). This is not a shipping-hardware frame-rate or total-render benchmark. Avoid per-pass updates at the same pose; measure on target hardware, particularly for multiple characters or wide shots where nothing is culled. If needed, a validated conservative envelope with dynamic fallback is a separate optimization. No dynamic helper is needed for the static rod-only asset.

## Inputs and validation

| Frozen input | SHA-256 |
|---|---|
| `assets/props/minnow-rod/export/runtime-v1/minnow-rod.glb` | `d6621840a6cf4a58dbc90b44d7092a7769d391ac6a2c991e708b0f9aab11049e` |
| `assets/characters/angler-minnow-fishing/export/runtime-v1/angler-minnow-fishing.glb` | `3414e2d1a6609267c8d3f360391fb05d594f5c1f5b1e787f6f6d957d2d9cc0db` |
| `assets/props/minnow-rod/source/styled-v1/minnow-styled-v1.blend` | `6da13c1cf60c28376510a844a83730c082b86d24bb0802609c4c6c9a1e31aa72` |

Disk and browser response bytes were verified. All commands below passed (exit 0) in the successful run. Browser console/page/WebGL checks were clean. The unit test verifies moving nonuniform ancestors, attached binding, morph/skin bounds, sibling isolation, root validation and disposal. The suite uses a moderate nonuniform transform in the f303 dorsal test: a stronger preliminary fixture scaling slewed that inherited close-up off subject and produced a blank capture. No camera was adjusted; one stronger nonuniform case remains at f270. Project build had the existing chunk-size warning.

```sh
D=assets/props/minnow-rod/review/runtime-v1/bounds-fix
S=$(mktemp -d /dev/shm/minnow-bounds.XXXXXX)
export TMPDIR="$S"
node "$D/helper.test.mjs"
node "$D/run.mjs" "$S/regression"
python3 "$D/evidence.py" "$S/regression" "$S"
npm run build -- --outDir "$S/dist"
sha256sum -c "$D/SHA256SUMS"
```

[Browser log](browser.log) · [per-frame results/timing samples](browser-results.json) · [summary](summary.json) · [unit log](unit.log) · [build log](build.log). The adapter is injected only into the private regression page; no running demo, URL or playback replacement is published. Apply and rerun the checks on the final equipped export before claiming final playback.
