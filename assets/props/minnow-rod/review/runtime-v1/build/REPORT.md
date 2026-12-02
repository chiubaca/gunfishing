# Minnow runtime v1 — export candidate evidence

**Status: partial. Standalone published as a runtime candidate. Equipped held in private scratch** after two deformation-parity failures. No final acceptance, push, or integration. Neither the styled checkpoint nor the frozen optimized author copy was resaved. The stored author file is still the editable driver/shape-key version. Export sampling and conversion happen in memory.

| Item | SHA-256 |
|---|---|
| `source/styled-v1/minnow-styled-v1.blend` | `6da13c1cf60c28376510a844a83730c082b86d24bb0802609c4c6c9a1e31aa72` |
| `source/runtime-v1/minnow-runtime-v1.blend` | `78e471326ebfdb7b5b845288569799e59331be2e8db2ce6be2d7fceca7d33ae2` |
| [Standalone](../../../export/runtime-v1/minnow-rod.glb) | `d6621840a6cf4a58dbc90b44d7092a7769d391ac6a2c991e708b0f9aab11049e` |
| Equipped test bytes: `~/.cache/gunfishing-minnow-runtime/equipped-rebased.glb`, **not** at the delivery path | `dcb2d6211129ac1339e3466d265c6deecc58f50cb796faedc0182616717cf859` |

## Geometry and materials

- **1,953 indexed triangles per complete rod**, **39 rendered parts / one primitive per part**, in each actual GLB; includes drop and all lure hardware. Three.js GLTFLoader independently counts the same. Equipped total is 19,460 triangles including the Angler; 254 rod triangles are hidden (zero-area gated descendants, not removed draw calls) after the local drop. The standalone palm-origin node is identity at (0,0,0). The butt-to-tip span is 3.55 BU along runtime +Y. +X remains the reel side, −Z is the crank side. Runtime equipped hierarchy remains `Angler | skeleton` → `hand.R` → `Rod | grip socket` → `Minnow | fit-v3 attachment offset`. No cameras, review lights, ground, original net, other loadout, or unused clip. Only embedded textures are used.
- Source-to-runtime object name mapping is one-to-one, including `.001` equipped suffixes. [Per-node, material slot, primitive counts, UV samples and animation target map](metrics.json). The optimized author recipe uses the frozen profile vertices and analytic pigment projections, selective ring/row resampling and original evaluated bevel cross-section points. Dense sectors on the working contact side remain; open rings are actual tube geometry. The fin outlines are kept without their bevel. The eye lenses trim hidden backs. No repaint or baked lighting changes.
- Four rod material groups: **illustrated pigments** (blank, cork and reel profiles, guide saddles, painted lure parts); **guide graphite** (guide feet/rings, stem and lever); **warm hardware** (bail, lure eyelet and hook); **opaque filament** (feed and drop). Textured rod primitives use `TEXCOORD_0` mapped from `Minnow pigments`; `Paint atlas` supplies the unchanged Angler texture. The two embedded PNGs byte-match the packed sRGB input: Minnow `b1e06974921cdede70fb7817a51c1b39a893659a864e6d382a0e507a0e48a552`, Angler `558860e3ac2e8f165333771c803a709e45015e303e44a1008c48cf6b7e578031`.
- Native fallback: metallic-roughness rod materials with linear base factors or sRGB texture, opaque; `KHR_materials_unlit` for the accepted painted Angler so it is not lit twice. Renderer-specific rod treatment is **opt-in** via `material.extras.minnowApprovedToonV1`. [Reference Three.js renderer](engine_check.mjs) reproduces the frozen source's two effective bands with linear pigment multiplication at `dot(worldNormal, key)=.65`, not an invented third band. The GLB alone is not a promise of the stylized look in unsupported engines. The renderer consumes normal morphs on the rod. There is no gameplay demo or lighting baked into the rod pigments.

## Animation map

| Clip | Source frames | Runtime length | Constraint |
|---|---:|---:|---|
| Cast | 1–61 | 2.500 s | Local drop/lure fully visible to f31; `STEP` scale goes from 1 to 0 exactly at 1.25 s. Feed persists. One shot. |
| Reel | 81–117 | 1.500 s | Exactly one complete 36-frame revolution; endpoints physically identical, crank quaternion may change sign for path continuity. Repeat this clip. |
| Pull | 245–303 | 58/24 s | One shot; hook-set/load f262 (~0.7083 s); loaded wrap f255–287 (~0.4167–1.75 s). Return transit at f289, then knob return, not a second turn. |

- **95 synchronized channels per clip:** translations and rotations for all 30 joints plus rig root and 7 rod controls, weights for 18 mesh nodes, one scale gate. Constant values still receive two keys to reset on every clip switch. No animation of camera or scenery and no custom runtime driver dependencies. Cast source was sampled at 1/8 frame and 1/32 in fast windows, Reel at 1/16 frame, Pull at 1/16 with 1/32 in loaded/return windows and 1/128 around the wrist splices. Dense sample totals: Cast 1,153, Reel 577, Pull 2,849. Per-channel accessor counts and names are in the metrics.
- Reel crank uses the evaluated axle and independent bearing nodes. Load/recoil morphs drive the blank, each guide saddle+foot+open ring inherits its own tilt/translation, and the independent feed has 24 additive morph deltas reconstructed from the original poly-spline bevel at 1/8 signed-load intervals. The hanging proxy retains evaluated trajectory plus the separate static-drop/eyelet/fish/hook visibility group; only its eight descendants receive the scale gate. Cast cedes outgoing effects at the cue; flight, splash, and external line are not part of these assets.
- `export.py` converts 12 Blender relative morphs from their named non-Basis references into true additive glTF deltas. This fixes the first export's displaced left-finger shapes **without changing the author file**. Scalar channels come from the evaluated source, including curl, hand variants and Pull-only pressure/roll/splice. Do not linearly crossfade the discrete gate; the tested switch is a hard stop/seek/play. [Actual Three.js playback checks](engine.json) show pre-release and f31 gate values, arbitrary seeks, feed determinant, cloth reset, and exact Reel bearing repeat endpoints.

## Equipped validation and blocker

- [Actual GLB-accessor surface audit](metrics.json) sampled 433 Cast, 1,297 Reel and 553 Pull poses, including off-key times. Both Reel pads cross the knob in 1,297/1,297 poses, runtime pad opposition centroid proxy ≥177.28°. All five left pads cross the loaded shaft in 161/161 audited poses, with a minimum runtime opposition proxy of 144.37° between thumb and pooled four fingers. All five right pads cross the cork at every sampled pose. Pull knob return matches the source sampled crossing states for both pads; no index/thumb/pad crosses the tested crank lever, bail, spool or feed in the sampled Pull transits. These are triangle-surface tests, not a full-contact or collision-clearance waiver.
- Feed-to-guide center deviation ≤0.00000122 BU. At integer frames, the worst sampled symmetric surface deltas are 0.007658 BU on the blank and 0.001122 BU on the feed in Pull. [Cast trajectory check](trajectory.json) uses 247 poses, including f30.999/f31/f31.001; hanging control origin deviation ≤0.00001565 BU, hook surface deviation ≤0.007836 BU, and drop surface deviation ≤0.001127 BU. Pose differences and retessellation both contribute to these surface deltas.
- **Stopped after the second deformation-parity failure.** The first export's left fingertips deviated by up to 0.24389 BU and lost index contact in Reel, because Blender's stock exporter assumed all glTF targets referenced Basis. The additive rebase recovered all sampled discrete grip states. However, the worst remaining off-key index vertex error is **0.000051939 BU at Pull f300.015625**, above the strict **<0.000050 BU** audit target. Left thumb ≤0.00003464 BU, loaded cotton ≤0.00002922 BU, and hood ≤0.00000176 BU in Pull. The published standalone is unaffected. The rebased equipped bytes and matched review plates are retained for diagnosis, not delivery. Proposed next step for the coordinator: authorize independent evaluation of the rebased export or densify the Pull return window (f299–303 currently 1/32; trial 1/128), rerun off-key distances and knob return, and publish the equipped candidate only if that gate passes.

## Matched review plates

Same camera matrices/projection and native render size; approved Eevee on the left or top, reimported GLB in Three.js on right or bottom. Ground removed only in evidence. [Anchor matrices](anchors.json) and [half-opacity mask overlap](raster.json). Measured overlap is 94.64–96.84% for standalone and 99.21–99.77% for the equipped views. This is silhouette coverage, not a likeness or collision score.

- [Profile](profile-matched.png) · [Three-quarter](three-quarter-matched.png) · [Crank/cork/spool](crank-matched.png) · [Lure/eye/hook](lure-matched.png)
- [Cast f30](cast-f30-matched.png) · [Cast f31](cast-f31-matched.png) · [Reel gameplay f90](reel-f90-matched.png) · [Reel pad f90](reel-f90-pad-matched.png) · [Pull loaded f270](pull-f270-pad-matched.png)

The crank hub and thin trim have a more faceted outline; the brass step and blue winding still read, as do cork rings and the lure's blue/cream separation, cream eye rim and painted glint. Close views expose sparser guide/bail arcs, a noticeably angular hook, and sharper fin edges. Fine filament coverage is renderer/AA sensitive. Some sampled symmetric surface maxima compare now-omitted end faces underneath adjoining parts (notably the spool, butt cap and cork), so use the separate pad contact evidence and plates when judging exterior fit. Existing Cast bend/projection, Reel construction overlaps and loaded Pull sleeve–hood overlap/peel recontact remain inherited limitations; this is not a claim of continuous clearance or pose polish.

## Reproduce exports and evidence

Run from repository root, Blender 4.5.16 LTS, local Three.js from `node_modules`, Google Chrome (or `CHROME=/path/to/chrome`) and Pillow. Use fresh private outputs; exporter refuses overwrites, including symlink paths.

```sh
P=assets/props/minnow-rod
S="$P/source/runtime-v1"
R="$P/review/runtime-v1/build"
scratch=$(mktemp -d "$HOME/.cache/minnow-export.XXXXXX")
export TMPDIR="$scratch"
B() { blender -b --factory-startup -t 6 --python-exit-code 1 --python "$@"; }
B "$S/export.py" -- solo "$scratch" "$scratch/minnow-rod.glb"
B "$S/export.py" -- equipped "$scratch" "$scratch/angler-minnow-fishing.glb"
B "$S/verify.py" -- "$scratch/minnow-rod.glb" "$scratch/angler-minnow-fishing.glb" "$scratch/metrics.json"
B "$S/trajectory.py" -- "$scratch/angler-minnow-fishing.glb" "$scratch/trajectory.json"
B "$R/anchor_views.py" -- "$scratch/views" --render
node "$R/engine_check.mjs" "$scratch/views" "$scratch/minnow-rod.glb" "$scratch/angler-minnow-fishing.glb"
mkdir "$scratch/plates"
python3 "$R/compare.py" "$scratch/views" "$scratch/views" "$scratch/plates"
```

Both GLBs reproduced byte-for-byte from fresh scratch destinations.
