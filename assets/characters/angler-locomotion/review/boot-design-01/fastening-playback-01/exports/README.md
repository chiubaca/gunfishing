# Fastening playback 01 — locked diagnostic exports

These files compare Five-pad Tread 01 bare with the single saved A fastening fit. Neither is a production asset or a proposed repair. The two `.blend` inputs and the shipped GLB are pinned in [manifest.json](manifest.json) and were not modified. Use this exact pair for the independent check before Riverside capture:

| File | SHA-256 |
|---|---|
| [bare.glb](bare.glb) | `b3d2c1a9b58366862d07f600ae13b1612ac330a14656546c616d21ebdedd0dfd` |
| [fitted.glb](fitted.glb) | `9f423eabc348bcf8ee67c657c87edfb5920296bc03fda901e8409f88de79926c` |

## Export and visibility

- Both pinned Blender scenes have the same 120 visible protected character meshes, with byte-identical static snapshots and evaluated protected XYZ and bone matrices at all 14 sampled poses. The visible meshes were exported in memory in the ordinary locomotion batches. Per-file visibility matters: rejected structured collars, old boot cuffs, and legacy caps, straps, buckles and heel loops are absent from the GLB, not scene nodes that happen to start invisible. The approved tapered caps are present. No equipment, equipment sockets, camera, light, or environment is exported, as in the shipped locomotion GLB.
- The output uses the shipped `Angler | skeleton` hierarchy, 31 joints in their shipped order, inverse bind data, Y-up orientation (+Z forward), original 8 mesh-node names, Idle/Walk/Run/Sprint channels and sample bytes, and the packed character atlas. The expression's two morphs and defaults remain. Seven non-leg mesh batches also matched shipped geometry accessor payloads (including expression morph payloads); the legs batch is built from the pinned visible-source legs, socks and rebuilt boots.
- `fitted` appends four skinned mesh nodes: `Boot fit 01 • instep strap .R`, `Boot fit 01 • instep strap .L`, `Boot fit 01 • square buckle .R`, `Boot fit 01 • square buckle .L`, with 584 / 96 triangles per strap / buckle. The protected 3,803,212-byte BIN payload is exactly the same prefix in both. Existing accessors, buffer views, meshes, materials and node records are unchanged except the armature's four additional child references. The addition changes the GLB lengths and JSON, appends hardware geometry/accessors/materials and their buffer alignment, and does not reindex any protected node or accessor within the pair.
- The two GLBs share the shipped atlas on the body, legs, socks and turned shorts cuffs. In both, the rebuilt upper, cap and sole use flat neutral sRGB `#757575`, `#858585`, `#474747` respectively. Fitted-only strap and buckle use `#4f4f4f` and `#c5c5c5` for contrast. The grayscale assignments are export-only, opaque, double-sided and unlit, with no fake relief, glow, outline, polygon offset, depth override or garment removal. The runtime converts imported materials to `MeshBasicMaterial`; a light-gray buckle is not evidence of metal response. Unlit flat tones cannot show specular, shadows, or fine curvature, and do not guarantee that the hardware reads in motion at gameplay distance.

## Marked Run witnesses

[run-witnesses.json](run-witnesses.json) uses 24 fps, `t = (frame − 1) / 24`, and Blender Z-up world coordinates for both native and converted GLB points. It records quarter-frame samples from **f2.75–4.25 R** and **f10.75–12.25 L**. Each part row names the Blender object and the exact exported node, mesh, primitive and material, with source and GLB vertex indices for cuff hem, cap/toe, sole underside, upper and fitted hardware landmarks. Contact rows also supply an example exported triangle pair when detected. This lets the checker address the caps and soles inside `Legs and trail boots`, and the right `Turned cream cuff` and left `Turned cream cuff.001` inside `Shorts and utility belt`.

| Mark | Strap ↔ turned cuff native / GLB triangle pairs | Buckle ↔ turned cuff native / GLB triangle pairs |
|---|---:|---:|
| R f3.5 | 32 / 0 | 52 / 42 |
| R f3.75 | 70 / 0 | 70 / 44 |
| R f4 | 54 / 54 | 46 / 46 |
| L f11.5 | 30 / 0 | 52 / 42 |
| L f11.75 | 70 / 0 | 70 / 42 |
| L f12 | 54 / 54 | 54 / 54 |

The Three.js skin matrices are exactly the same between bare, fitted and shipped across these 14 phases. Native whole keys match GLB witnesses within `7.3e−6 BU`; fractional samples can differ by up to `0.09075 BU` because playback retains shipped interpolation and fractional support samples rather than rebaking the native action. Do not label the Blender f3.5/f3.75 or f11.5/f11.75 strap breakthroughs as observed GLB contacts. At f4/f12 the strap and buckle both cross the cuff in the saved GLB; the buckle crosses it at every sampled phase. No sampled strap/hoop surface crossing was found in Run, consistent with the prior loss of seat. Upper/cuff contact is inherited and is exactly matched across the two exports. Neither cap nor sole crosses the cuff at these samples.

Triangle pairs measure surface overlap, not pixel visibility, occlusion, penetration depth, or continuous contact. The known result from the [native fit review](../../fastening-fit-01/README.md) is not reversed here. A headless Three.js `GLTFLoader` check loaded 11 / 15 visible skinned primitives and resolved all 372 track targets in each file; it did not render pixels or run the movement demo. Riverside input timing, perceptibility and boot framing remain for the matched playback check.

## Rebuild

From the repository root with Blender 4.5.16 LTS, Node on `PATH` and this repo's installed Three.js:

```sh
D=assets/characters/angler-locomotion/review/boot-design-01/fastening-playback-01/exports
blender -b --factory-startup -t 4 --python-exit-code 1 --python "$D/export.py"
(cd "$D" && sha256sum -c SHA256SUMS)
```

A second rebuild reproduced both GLB hashes and the witness and manifest bytes. No rejected full export variant was saved. A preliminary duration assertion used a tolerance tighter than Walk's float32 rounding and was replaced with an exact float32 check. A preliminary native-vs-runtime check incorrectly assumed between-key parity; the locked shipped pose comparison established the distinction above. No geometry, weight, clip, source visibility or production change was made to improve the outcome.
