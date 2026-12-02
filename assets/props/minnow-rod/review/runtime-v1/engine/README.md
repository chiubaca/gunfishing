# Minnow local runtime test harness

This is a private review runner for Three.js **0.164.1**, not a product demo, pipeline change or runtime signoff. It launches disposable headless Chrome and loopback Vite. It neither publishes a URL nor edits GLBs. Browser requests to other origins are blocked.

## Synthetic smoke (safe before freeze)

From repo root, with the existing Node dependencies, Chrome, Python 3 + Pillow and FFmpeg with `libx264`:

```sh
E=assets/props/minnow-rod/review/runtime-v1/engine
S=$(mktemp -d /tmp/opencode/minnow-engine.XXXXXX)
node "$E/run.mjs" smoke "$S/smoke"
node "$E/run.mjs" build "$S/build"
npm run build -- --outDir "$S/project-build"
```

Use an adequately sized private scratch location; this machine's `/tmp` quota may require `S=$(mktemp -d /dev/shm/minnow-engine.XXXXXX); export TMPDIR="$S"` for the small smoke/build. Full playback has hundreds of native PNGs; use larger disk-backed scratch for that. Every runner output directory must be new and outside the repository. The Node runner resolves repo paths relative to the script, not the working directory.

`CHROME` defaults to `/usr/bin/google-chrome`. The browser uses headless SwiftShader WebGL. Set `PYTHON` to the Python executable with Pillow if `python3` is not the right one. Encoder search order: `FFMPEG`, executable `ffmpeg` on `PATH`, `/usr/lib/jellyfin-ffmpeg/ffmpeg` (installed here). You can explicitly use `FFMPEG=/usr/lib/jellyfin-ffmpeg/ffmpeg`. Inspect the smoke attachment with `/usr/lib/jellyfin-ffmpeg/ffprobe -v error -show_streams "$S/smoke/fixture-step-24fps.mp4"` if the matching probe is installed.

Smoke intercepts one HTTP request and supplies synthetic GLB bytes from `fixture.mjs`. It must not access either Minnow export path. It checks original/normalized node identities, embedded sRGB texture × linear factor × both tints, an unchanged unlit control, fixed and moving-anchor cameras, a subframe immediately before a STEP gate and the exact gate key, endpoint/rewind, disjoint clip switching/reset and H.264 encoding. Look for `report.json`, `fixture-browser.png`, `fixture-compare.png`, native `fixture-*.png`, and `fixture-step-24fps.mp4`. None are evidence about Minnow.

## Only after the two actual GLBs are frozen and separately assigned

Create a private `plan.json` with actual independently recorded SHA-256 pins for both files:

- `sha256.solo`: `assets/props/minnow-rod/export/runtime-v1/minnow-rod.glb`
- `sha256.equipped`: `assets/characters/angler-minnow-fishing/export/runtime-v1/angler-minnow-fishing.glb`

```sh
node "$E/run.mjs" capture "$S/frozen-pair-evidence" "$S/plan.json"
```

This verifies both files and the pinned Blender source before opening Chrome, and verifies the actual HTTP response body for each GLB after `GLTFLoader` loads it. It renders both modes, overlays nothing on the native stills, and makes source | portable | toon strips for matching pinned PNGs. It emits 24 fps native PNG sequences plus H.264 MP4s for Cast, Reel (four loops omitting duplicate endpoints), and Pull, with separate reverse-grip Reel and dorsal Pull. Cast/Pull playback include their final source frame. Use the raw PNG sequences for exact frame and thin-line checks; MP4 is 8-bit YUV420 without alpha.

Optional plan fields:

| Field | Use |
|---|---|
| `playback: false` | Stills-only; do not invoke encoder. |
| `stills` | Replace the default list. Entries have `name`, `view`, optional `reference` (basename of a pinned PNG with the same framing), and `clip` plus either `frame` (including fractional source frames) or clip-local `seconds`. Omit clip for rest/static. Requests are run in list order; inserting a static equipped still exercises reset. |
| `options.equipped.clipIndices` | Map `Cast`, `Reel`, `Pull` to raw glTF animation indices only when necessary. Defaults to an exact case-insensitive role name. |
| `options.equipped.anchorNode` | Raw glTF node index, only if the exported node corresponding to `Minnow \| fit-v3 attachment offset` uses another name or is ambiguous. It must use the same coordinate frame. Default resolves the original glTF name via loader associations, not the sanitized Three.js name. |
| `options.solo.rodMaterials` / `options.equipped.rodMaterials` | Override the four exact rod material names with verified raw glTF material indices. **Do not include Angler materials.** |
| `probes.solo` / `probes.equipped` | Raw glTF node indices to sample world matrix, local scale, hierarchy visibility and descendant morph weights each frame. Use the inventory in `report.json` to choose them. |

`cameras.json` records native sizes, exact orthographic frusta (including aspect), world poses/directions and rod-relative transforms from pinned Blender SHA `6da13c1cf60c28376510a844a83730c082b86d24bb0802609c4c6c9a1e31aa72`. Gameplay and standalone cameras are fixed; pad/reverse-grip and transfer follow the exported attachment offset without refitting the camera. Views and supported dimensions are listed in that file. If someone needs to audit the cache, extract to a **fresh scratch path**, not in place:

```sh
blender -b --factory-startup -t 2 --python-exit-code 1 \
  --python "$E/extract-cameras.py" -- "$S/cameras-check.json"
```

Clip clocks are local at 24 fps: Cast starts at f1, Reel at f81, Pull at f245. For instance Cast f31 is 1.25 s, and Reel f117 is sampled as the actual endpoint, not wrapped. Arbitrary jumps use `AnimationMixer` with one active clip for all bindings; changing clips or resetting stops the previous action and restores its bindings. No guessed gates, animation overlays, corrective remeshing, omitted parts or geometry scaling are introduced by the harness.

## Reading the evidence

- **Portable:** Material objects from GLTFLoader, with neutral harness lighting for PBR. **Renderer-side toon:** only the selected rod material outputs change. Linear pigment is multiplied by the frozen world-normal tint: dark below `.65`, bright at/above `.65`, with a neutral endpoint at `1.0`. There is no `.25` band. Normals and the fixed Blender key are compared in Three.js Y-up world space. The renderer emits sRGB, no tone mapping. No toon tint or material conversion is applied to the Angler; `KHR_materials_unlit` stays unlit. If the Angler arrives as PBR, the runner flags it and leaves it as exported (neutral test lights, not an Eevee match).
- Native PNGs stay transparent outside the exported asset. Source gameplay stills contain the Eevee review ground and shadows; it is intentionally not recreated. WebGL multisample AA/texture filtering, GLB tessellation/normal export and browser GPU precision can change thin guides and filament; raw pixel parity with Eevee is not expected. The neutral portable lights are not the authoring light rig. No Minnow rendering difference has been measured yet.
- Inspect `report.json`: response hashes, loader vs original names, clip metadata, material/primitive inventory, camera transforms, triangle and pixel coverage indicators, console and failures. Hierarchy-visible counts include zero-scaled gates and meshes outside the frustum; actual `renderedTriangles` is whole draw submissions, not per-part raster coverage. The inventory separates rod/other per rendered mesh instance; it is not itself a contact, scale, silhouette, material or budget signoff. Inspect the native frames and specific probes for those. Missing optional metadata, unexpected clip counts/durations and unsupported fallback are visible as warnings/errors. Loading, blank captures, WebGL errors, browser console errors and encoder failures yield a nonzero run; already-written files remain for debugging.
