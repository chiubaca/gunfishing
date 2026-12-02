# Runtime v2 — independent technical retest

**Status: success for the sampled technical gate.** Exact equipped v2 `66c306154fd2de27c2de41351e31d4ac0c2a1e7c2b8fdd1eeff01b8a941ceb27` and unchanged standalone v1 `d6621840a6cf4a58dbc90b44d7092a7769d391ac6a2c991e708b0f9aab11049e`. Prior equipped spec and deformation blockers did not reproduce. Not a browser, visual, integration, or release approval.

## Files changed or inspected

Only new evidence in this directory and private scratch. All [seven pins](pins.sha256) matched [after the check](pins-after.log): both equipped GLBs, standalone GLB, approved styled and optimized author blends, and both concept JPGs. Read the runtime direction, prior final audit, peel evidence, exporter refinement, styled technical report and concept refs. The pinned styled file is the direct source for evaluated-pose comparisons; original rough approval preservation into that file is documented in the styled report, not retested separately here.

## Results

- **Spec and inventory — pass.** Previously completed `spec.cjs` and `inventory.py`, both exit 0, are retained here without rerunning. Khronos validator v2.0.0-dev.3.10: standalone **0 errors / 0 warnings / 1 info**; equipped **0 / 128 / 19**. Forbidden specular+unlit pairing gone; legitimate rod specular and Angler unlit remain. Equipped warnings are all `NODE_SKINNED_MESH_NON_ROOT`: node-parent transforms are not a substitute for joint-world skinning. The tested hierarchy uses the joints to drive its skinned meshes. Warnings remain a portability note, not an observed deformation failure. Infos: **18** overridden mesh default weights and **1** NPOT atlas (also the standalone info).
- **Static payload, budget, scale — pass.** The first **4,116,860 BIN bytes are identical** between equipped v1 and v2; after separating animation accessors/views, the only static JSON difference is removal of Angler material `KHR_materials_specular` (`specularFactor` previously 0.24). Meshes, hierarchy, rest state, indices, skin/IBMs, all morph positions and normals (including blank/feed), UVs, rod materials/toon metadata, and embedded PNGs unchanged byte-for-byte. **39** rod primitives, **1,953** indexed triangles in both GLBs (budget **1,200–2,000**); equipped **167** mesh primitives, **19,460** triangles total, one 30-joint skin on **128** meshes, **33,303** skinned vertices (max weight-sum error **0**), **18** morph mesh nodes / **66** position+normal targets. One scene and root per asset; no editor cameras/lights, ground, external images or other loadout; no standalone skin/morph/animation. Identity palm pivot, butt-to-tip **3.55000004 BU** along runtime **+Y** (tol. ±0.00001 BU), cork **0.432000 BU**, spool **+0.2670 X**, knob **−0.2455 Z**. Equipped offset hangs off `Rod | grip socket` → `hand.R` → `forearm.R` in parent order. Packed pigments **1024×832** plus equipped Angler atlas **4096×4096**, opaque PNGs read as sRGB for base color; renderer-specific approved two-effective-band lighting is still opt-in.
- **Animation content and timing — pass.** All **95** channels per clip remain on the same targets with the same interpolation. Every old sample time remains, and decoded shared-key transform/morph component delta is **0**. All Reel animations are byte-equal as accessor data (including its clock). Longest clocks **1,153→3,841** Cast / **577→577** Reel / **3,233→8,417** Pull; Cast **1/64** frame, Pull **1/128** with **1/256** at f245–251 and **1/1024** at f288.375–288.625. Durations unchanged: Cast f1–61 **2.5 s**, Reel f81–117 **1.5 s**, Pull f245–303 **2.416666746 s** (**7.95e-8 s** from 58/24, tolerance **2e-7 s**). Reel one turn **360.0000000008°**, largest vertex seam **2.812e-7 BU**, max transform matrix delta **3.984e-7** vs **2e-6**.
- **Handoff, flex and reset — sampled pass.** Identical STEP channel gates exactly eight descendants at **1.25 s**, not the feed. Eight independent direct-accessor seeks/switches show gate 1 just before and 0 at/after, rearmed at Cast start; Pull pressure positive on load and all three channels zero after Cast/Reel selection. Feed determinant within **7.51e-7** of 1 vs **1e-4** limit. Existing exact-file grid gives feed-center deviation from 4 guide origins **≤1.511e-6 BU**; Pull tip guide reaches **0.82779 BU** rod-local radial bend; sampled source-to-runtime optimized blank/feed surface differences **0.007658 / 0.001122 BU** (retessellation included, distinct from skin parity).
- **Peel evidence checked, not rerun.** `verify.json` embeds exact v2/solo hashes; `midgrid.json` lacks its own hash field. Retained staged `equipped.glb` matches the delivery file by SHA-256 and `cmp` (exit 0); its export log reports that same hash, and its dense clock counts, sampled pose counts and frozen source agree with the two evidence reports. Verified **433/1,297/553** base-grid and **3,849/578/8,423** midpoint poses (Cast/Reel/Pull). In the midpoint report, **0** vertex exceedances at strict **<0.000050 BU** and **0** grip mismatches, maxima **7.982e-6 / 6.965e-6 / 4.101e-5 BU**; full wardrobe sampled at **54/9/117** poses. Base-grid right cork **2,283/2,283** per pad; Reel thumb/index **1,297/1,297** each plus **578/578** in midpoint grid; Pull loaded thumb+four fingers **4,097/4,097** each in midpoint grid (base-grid minimum opposition proxy **144.370°** vs Reel **177.281°**). Sampled transit pad/gear crossings **0/5,560**. Both Pull pads separately leave and then re-dock once in the whole-clip report.

### Independent focused off-grid retest

Compared symmetric nearest-vertex distances from evaluated Blender meshes and decoded GLB; compared triangle-surface crossing states for right cork in Cast and left thumb/index knob in Pull. **606** poses, including **527** probes at 23%/77% of actual new key intervals and additional offset return probes. No exceedances and no contact-state mismatches.

| Window | Poses | Max error (BU) | Anchor checks |
|---|---:|---:|---|
| Cast prior misses | 51 | **9.414e-6** | Right index f22.9375 **3.919e-4→9.405e-7** (v1→v2); f7.9375 and 8.0625 bracketed too. |
| Cast cue | 15 | **4.326e-6** | f30.99999/f31/f31.00001 handoff and cork. |
| Pull prior misses | 139 | **3.906e-6** | Left index f247.53125 **8.625e-4→4.951e-7**; f247.96875 and f297.59375 covered. |
| Pull peel | 204 | **4.308e-5** | Former f288.5039067 left middle **1.174e-6** in v2 (was **5.39e-5** in the interim refinement). Highest confirmed residual: gauntlet near f288.753906, ~**6.92e-6 BU** inside limit. |
| Pull f299–303 | 197 | **4.701e-6** | Old f300.015625 index **8.801e-7**. First sampled re-dock thumb f**300.954921**, index f**302.329921**, same in source and GLB; each stays docked to end on this grid. These are sampled detections, not exact contact instants. |

### Cost and caveats

Equipped file grows from **9,879,212 to 18,675,208 bytes** (**+8,795,996**, **+89.04%**, now **17.81 MiB**); **8,795,888** additional BIN bytes are animated data. More raw download/decode/track-memory cost; not a measured browser startup or frame-time regression. Static draw inventory is unchanged: up to **167 primitives** before renderer culling/batching, including **8** gated nodes (**254** triangles) made zero area by scale; the gate does not promise those draws disappear. No browser or media made in this gate (separate owner), no device performance or cross-fade claim. Sampling does not prove continuous clearance or deformation bounds. Known inherited Cast elbow/read, garment seams and Pull sleeve–hood overlap and peel recontact are not fixed by refinement or cleared here. Outgoing effects and interactive demo are not applicable. Other loaders and real device budgets remain unverified.

## Commands and exit codes

From repository root, use Blender **4.5.16 LTS** and Python/NumPy. `$X` is private scratch (used `/dev/shm`); runtime inputs are read-only. `spec.log` and `inventory.log` record the initial completed runs (0); no need to repeat them to resume this audit.

```sh
P=assets/props/minnow-rod; A=assets/characters/angler-minnow-fishing
D=$P/review/runtime-v2/technical; E=$P/review/runtime-v1/equipped-refinement/peel
solo=$P/export/runtime-v1/minnow-rod.glb
v1=$A/export/runtime-v1/angler-minnow-fishing.glb
v2=$A/export/runtime-v2/angler-minnow-fishing.glb
X=$(mktemp -d /dev/shm/minnow-v2-check.XXXXXX)
sha256sum -c "$D/pins.sha256"                                  # 0, 7/7
cmp "$v2" "$(cat "$E/scratch.txt")/equipped.glb"                 # 0
python3 "$D/byte_diff.py" "$v1" "$v2" > "$X/byte_diff.json"       # 0
TMPDIR="$X" blender -b --factory-startup -t 4 --python-exit-code 1 \
  --python "$D/focused.py" -- "$solo" "$v1" "$v2" "$X/focused.json" # 0
```

Supporting evidence: [byte diff](byte_diff.json), [focused metrics](focused.json), [focused log](focused.log), [provenance](evidence-provenance.log), [inventory](inventory.json). Existing Angler-only tools were not applicable.

## Recommended next action

Coordinator can record **technical pass for these pins**, with the remaining validator warnings, sampled peel margin, and increased download/track size noted. Keep the files pinned and use separate exact-v2 engine/media and user review for final acceptance. No release or integration done here.
