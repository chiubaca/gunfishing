# Minnow runtime-v2 — exact-byte Three.js review

**Result: tested pair passes the sampled runtime and culling checks with the integration helper enabled.** This is headless review evidence, not device performance, a vanilla viewer claim, or release approval.

## Review media

[Rod hero](three-quarter.png) · [Reel close-up](reel-detail.png) · [Lure](lure.png) · [Profile](profile.png) · [Gameplay f90](gameplay-f090.png) · [Reverse grip f90](reel-grip-f090.png) · [Cast f31](cast-31.png) · [Pull f270 culling proof](pull-f270-culling.png)

Corrected 1× playbacks: [Cast](../../../preview/runtime-v2/cast-24fps.mp4) · [Reel + reverse grip](../../../preview/runtime-v2/reel-24fps.mp4) · [Pull + dorsal grip and return](../../../preview/runtime-v2/pull-24fps.mp4). These are paired **engine views**, not split-screen Blender vs engine video. The stills provide Blender comparisons at native camera dimensions, without per-frame refit. Gameplay Blender shots include the original stage and shadows; the GLBs use paper behind transparency. The close-up and hero panels distinguish native Eevee, portable glTF PBR under neutral review lights, and the custom two-band rod treatment. The already painted Angler uses its unlit texture in both engine modes.

## Measurements and residuals

- **Exact pair and inventory.** Chrome hashed the successful HTTP response bodies and passed those same bytes to GLTFLoader. Standalone: **1,953 triangles**. Equipped: **1,953 rod + 17,507 character = 19,460**, within the 1,200–2,000 rod budget. Four opaque rod materials; equipped adds one opaque `KHR_materials_unlit` character material without specular extension. Images are embedded, and no external resource, camera or light was found. Grip hierarchy is `hand.R → Rod | grip socket → Minnow | fit-v3 attachment offset`; close-ups use that same live anchor. Cast/Reel/Pull have 95 tracks each and lengths 2.5/1.5/58÷24 s.
- **Culling.** The existing helper runs after `AnimationMixer` pose and world matrix evaluation, immediately before each equipped draw. Against the same posed draw with **only skinned-mesh culling disabled**, **134** checks had **0 changed RGBA pixels, 0 channel error and 0 foreground support differences**. These include every f245–303 frame in both native gameplay and moving dorsal cameras, first draw direct to f270, reversed-order f287/f255, clip switches and return/peel subframes. Eye and hair are present at f270. Dorsal uses 70–97 calls vs 149 for the reference; gameplay uses 167 in both. f270 uses 92 calls / 13,277 submitted triangles vs 149 / 18,928. Culling is not disabled in any delivered playback.
- **Motion and switching.** Cast STEP scale is `[1,1,1]` at f30.999 and zero at f31/f31.001, reappears on rewind, and stays hidden in tested Reel/Pull samples. Feed transform remains live. Repeated Cast f30/f31 renders are byte-identical after switching away and back. Reel f81/f117 match byte-for-byte after out-of-order seeks, and each of 108 later samples per view matches the corresponding first-turn sample. The exported hood/sleeve pressure channels tested read full on f255/f270/f287, sleeve is 0.36635 at peel f288.50390625, and both are zero at the tested re-dock phases and when switching to Cast/Reel. Grip and return are visible in the paired views; the [independent sampled geometry audit](../../runtime-v1/equipped-refinement/peel/verify.json) and [off-key audit](../../runtime-v1/equipped-refinement/peel/midgrid.json) for this hash show no sampled contact mismatch or vertex-error threshold exceedance. Those contact tests are not inferred from raster poses or a claim of continuous clearance.
- **Appearance.** The painted colour group and single-knob silhouette survive. Portable PBR looks darker and more graded on cork and blue winding; with the two-band renderer treatment same-pixel samples are close to Blender, e.g. cork RGB **169/125/72 native**, **127/92/50 portable**, **167/124/71 two-band**. The reel housing/hub, seat transitions, bail, hook and lure eyelet remain more angular at close range in both modes; shader choice does not fix the silhouette. Isolated profile [filament](mask-profile-filament.png) alpha-weighted coverage is **2605→2629** equivalent full pixels (native→GLB), and [guides](mask-profile-guides.png) **1184→1006** (−15%). MSAA vs Eevee AA affects those counts; thinner details may alias differently on device. Inherited Cast elbow bend, Reel index occlusion and Pull sleeve/hood overlap remain. No skin or source correction was made here.
- **Cost.** One equipped instance, 128 skinned meshes: **5.8 ms median / 5.9 ms p95 / 9.3 ms max** across 150 warmed bounds updates on the AMD Ryzen 5 2500U test host, excluding mixer, draw and readback. Chrome 158, SwiftShader WebGL 2, viewport 1440×900 DPR 1, native buffers. This is not target-device or whole-frame performance. Use one update per changed pose in the integration, not once per pass. f1 in the Cast clip is a headless captured start pose, not a device test.

## Pins, evidence and reproduction

| Input | SHA-256 |
|---|---|
| `A/export/runtime-v2/angler-minnow-fishing.glb` | `66c306154fd2de27c2de41351e31d4ac0c2a1e7c2b8fdd1eeff01b8a941ceb27` |
| `P/export/runtime-v1/minnow-rod.glb` | `d6621840a6cf4a58dbc90b44d7092a7769d391ac6a2c991e708b0f9aab11049e` |
| `P/source/styled-v1/minnow-styled-v1.blend` | `6da13c1cf60c28376510a844a83730c082b86d24bb0802609c4c6c9a1e31aa72` |

`P=assets/props/minnow-rod`, `A=assets/characters/angler-minnow-fishing`. [Hashes](SHA256SUMS) also pin the original art references, helper, camera registration and evidence. [Per-frame browser report](browser-results.json.gz) · [test summary](measurements.json) · [raster metrics](raster.json) · [Chrome log](chrome-log.txt) · [Blender log](native-log.txt) · [decoded video clocks](ffprobe-log.txt) · [build](build-log.txt). Successful steps exited 0; no page, console or WebGL failures. The initial DevTools-body method exceeded its inspector cache for the larger v2 GLB; the successful run instead hashes the HTTP body in Chrome before loading it from a blob. The measurement script uses the exported inventory (two hood targets and one sleeve target).

```sh
P=assets/props/minnow-rod
E="$P/review/runtime-v2/engine"
S=$(mktemp -d /dev/shm/minnow-v2-engine.XXXXXX)
export TMPDIR="$S"
node "$E/run.mjs" "$S/capture"
blender -b --factory-startup -t 4 --python-exit-code 1 \
  --python "$P/review/runtime-v1/final-engine/native.py" -- "$S/native"
node "$E/measure.mjs" "$S/capture/results.json"
mkdir "$S/plates" "$S/movies"
python3 "$E/package.py" "$S/capture" "$S/plates" "$S/movies"
npm run build -- --outDir "$S/dist"
sha256sum -c "$E/SHA256SUMS"
```

Encoding used `/usr/lib/jellyfin-ffmpeg/{ffmpeg,ffprobe}`; playback sample timestamps and durations were decoded at exact 24 fps (61/144/59 frames). The private runner injects the adapter into the existing harness on loopback; no deployment or preview URL. Neither the earlier equipped bytes nor their engine evidence were rerun.
