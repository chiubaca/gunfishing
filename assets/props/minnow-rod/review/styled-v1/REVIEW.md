# Minnow rod — first styled candidate

**For look review only. No runtime export, motion changes, new effects, or final approval.**

- [Editable Blender candidate](../../source/styled-v1/minnow-styled-v1.blend), SHA-256 `6da13c1cf60c28376510a844a83730c082b86d24bb0802609c4c6c9a1e31aa72`. Switch between `01 | Minnow standalone` and `02 | Minnow rough motion`. The latter retains the original scene name, timeline and cameras. Most rod data remain shared across the two scenes. The moving blank and the moving spool-to-tip line retain their own data as in the approved source.
- [Approved input](../../../../characters/angler-minnow-fishing/source/rough-cast-elbow-isolation/left-only.blend), SHA-256 `55f0740ea79b96f42c3ed86fa47d2d81dc758efebf6f5dbf5610149b41df6374`, verified before and after. The Standalone cameras in this file are inherited from [blockout v1](../blockout-v1/contact-sheet-form.png). The [fit v4 sheet](../fit-v4/contact-sheet-fit.png) and grip reference provide context only; the equipped scene uses the approved **motion** fit, not that older static frame.
- Source visuals: [approved proportions and details](../../../../../concept%20art/minnow-rod/minnow-rod-modeling-reference.jpg), [approved single-knob direction](../../../../../concept%20art/minnow-rod/minnow-rod-three-quarter.jpg), [grip context](../../../../../concept%20art/minnow-rod/minnow-rod-grip-front-side-top.jpg). The [Angler V4 technique notes](../../../../characters/angler-v4/ART-NOTES.md) were colour/finish calibration, not a Minnow palette.

## Look and playback

| Evidence | Read |
|---|---|
| [Solo form plate](form-sheet.png), [profile](profile.png), [top](top.png), [reel end](reel-end.png), [three-quarter](three-quarter.png), [crank side](reel-detail.png) | Same blockout lens, aim and framing. Warm faceted blank, connected graphite seat/reel, warm brass steps/bail and blue wound spool. Contrasting turned cork and dark end faces. |
| [Lure detail](lure.png) | Painted blue/cream body, cream eye rim and dark pupil, gold hardware; all on the original lure meshes/curves. This is a new **render-only** camera. |
| [Neutral → styled at identical framing](matched-comparison.png), [equipped gameplay f90](gameplay-f090.png), [reverse/pad-side grip f90](reverse-grip-f090.png), [Reel phase sheet](reel-phase-sheet.png) | Existing approved cameras; the close-up shows the real knob and actual glove, not a replacement or isolation. Neutral is the saved rough source presentation; styled uses the actual V4 illustrated character material/atlas in Eevee. |
| [Cast, 1×](../../preview/styled-v1/cast-24fps.mp4), [f31](gameplay-f031.png) | f1–61 on the original gameplay camera. The local drop/lure go away on f31; the feed line inside the guides stays. No flight, splash or other effects. |
| [Reel, 1× + reverse grip](../../preview/styled-v1/reel-24fps.mp4) | f81–224, four complete 36f turns. Includes native adjacent frames at f117, f153 and f189 seams. f225 is the duplicate endpoint and is left out; looping the video tests the f224→81 step. |
| [Pull, 1× + dorsal transfer](../../preview/styled-v1/pull-24fps.mp4), [gameplay release and transfer sheet](handoff-transfer-sheet.png), [dorsal transfer detail](pull-transfer-detail.png) | f245–303. The rod-relative dorsal insert reproduces the existing `render_wrap.py` review angle in memory, with no grip/character parts hidden. f289 is return **transit**, not the knob recontact. |

Gameplay renders keep the original ground geometry and all inherited overlaps. Only its **review** material and the three review lights are new. The ground is omitted in close-ups, as in the earlier rough grip views; no part of the character or equipment is omitted. The source character’s materials, UVs, object colours and mesh data are unchanged. The three-quarter, close-ups and mask evidence have a transparent film; paper behind assets on the sheets and MP4s is composited in post.

## Part/material map

Four rod materials in each scene; one packed 1024×832 opaque sRGB [pigment atlas](../../source/styled-v1/minnow-pigments.png). All old rod data slots remain in place (one slot, index zero); neutral clay is replaced in that slot. All existing UV layers remain as they were. `Minnow pigments` is added only on rod meshes. No alpha blend; filament coverage comes from real bevel geometry and AA.

| Named parts | Material | Pigment or function |
|---|---|---|
| `Blank \| bowed taper`, `Exposed neck` | `Minnow v1 \| illustrated pigments` | Rosewood/oxblood adjacent faces; dark blank end/neck. |
| `Cork profile proxy`, `Single winding knob`, `Butt cap` | `Minnow v1 \| illustrated pigments` | Caramel cork, four pressed butt rings, a few shaped cork marks; darker contact and end faces. A small warm fish stamp sits only on the flat butt-cap end. |
| `Rear collar`, `Ring seat`, `Reel foot`, `Reel housing`, `Bail hinge ±1`, `Crank axle` | `Minnow v1 \| illustrated pigments` | Graphite/steel body and seat, brass axle accent. |
| `Spool \| stepped flange`, `Spool \| front hub` | `Minnow v1 \| illustrated pigments` | Saturated blue winding, brighter contrasting hub, stepped warm flange faces with understated dark marks. |
| `Forward ferrule`, `Guide 1–4 \| saddle` | `Minnow v1 \| illustrated pigments` | Warm brass/bronze bands, dark ends. |
| `Lure \| plump fish proxy`, `Lure \| forked tail`, `Lure \| dorsal fin`, `Lure \| eye proxy ±1` | `Minnow v1 \| illustrated pigments` | Blue body and fins, cream belly with short gill mark, cream rim / ink pupil / warm catchlight on both sides. |
| `Guide 1–4 \| foot`, `Guide 1–4 \| open ring`, `Reel stem`, `Crank lever` | `Minnow v1 \| guide graphite` | Cool dark wire housing accents; guides and crank stay distinct from brass. |
| `External bail arch`, `Lure \| nose eye`, `Lure \| single hook` | `Minnow v1 \| warm hardware` | Gold on the curved hardware, no metallic shine. |
| `Line \| spool to tip guide`, `Line \| static drop` | `Minnow v1 \| opaque filament` | Muted warm neutral. |

Rod texture stores local pigment patterns only. Eevee uses a three-step world-direction ramp at evaluation time. The generic material output is Principled with direct pigment texture or a flat base colour. The Eevee preview bands are Blender presentation, not exported bands. No GLB or engine check was run. Separate stage material is not counted as a rod material.

## Checks and limitations

- [Parity and named part counts](checks.json): both independently reopened scenes preserve topology, coordinates, original UVs and face slot indices, weights, material sharing, shape keys/drivers, rig/bones, socket/offset/parents, constraints, action/NLA and camera data. All 198 pre-existing equipped objects checked at all 303 integer frames plus 29 targeted subframes; exact evaluated geometry, poses/transforms and visibility. No new collision clearance claim. Character material graph and packed 4096² atlas also matched accepted Angler V4 directly (atlas SHA-256 `558860e3ac2e8f165333771c803a709e45015e303e44a1008c48cf6b7e578031`).
- **11,088 evaluated rod triangles per scene** at f1: 6,744 from meshes, 4,344 from editable bevel curves. This exceeds the concept’s future 1,200–2,000 triangle target; counts are inherited exactly. No geometry reduction was authorized. Diagnose this separately before runtime integration.
- [Raster proof](raster-checks.json): opaque spool/cork/cream/dark glove colour samples from the reopened stills. Standalone line mask has 367 opaque and 4,836 partially covered pixels; guide mask has 782 opaque and 927 partial. The f31 local drop/lure mask is entirely clear, while the narrow feed line still has 852 covered pixels at the same camera and frame. Thin upper sections may soften/alias on lower resolutions or with a different background; the line is not painted into the rod and was not made thicker.
- [MP4 frame and seam proof](playback-checks.json) verifies the actual movie clocks, decoded frame counts, sampled decoded colour in the footage and seam samples. The selected camera can hide portions of the pinch at individual phases. The dark reel housing remains deliberately subordinate to the spool and knob. At gameplay scale the little emblem/eye are mostly close-up details.
- The [inherited motion register](../../../../characters/angler-minnow-fishing/review/rough-pull-v3d/KNOWN-FLAWS.md) still applies: Cast sharp right bend f41–43 and f48 projected free glove/blank crossing; Reel clothing/hand construction overlaps and index occlusion; Pull upper sleeve–rolled hood overlap, narrow transfer margins and shaft recontact on peel. No overlap was hidden or corrected in this task.
- The frozen `.blend` contains the atlas bytes and opens without external files. Blender remembered an old relative source path for the packed Minnow image; to revise the pigment image externally, repoint/reload to the sidecar and repack in a copy, or rebuild to a fresh path. The rebuild script now suppresses save-time relative remapping; this does not change the packed pixels or frozen candidate.

## Reproduce from the repo root

Blender 4.5.16 LTS. Still/video packaging uses system Python 3 + Pillow, DejaVu Sans, and GStreamer with PNG/H.264/MP4 plugins. Use a private writable scratch folder with temporary-file space (the original run used a private `/dev/shm` directory because `/tmp` hit its user quota).

```sh
src=assets/props/minnow-rod/source/styled-v1
python3 "$src/paint.py"
# No --output is needed on first build. Use a fresh private path to keep the frozen file.
blender -b --factory-startup -t 4 --python-exit-code 1 \
  --python "$src/build.py" -- --output "$scratch/rebuild.blend"
blender -b --factory-startup -t 4 --python-exit-code 1 \
  --python "$src/check.py" -- --candidate "$scratch/rebuild.blend" --report "$scratch/rebuild-checks.json"
blender -b --factory-startup -t 4 --python-exit-code 1 --python "$src/check.py"
# The review renders reopen the frozen candidate; run the rough stills separately.
blender -b --factory-startup -t 4 --python-exit-code 1 \
  --python "$src/render.py" -- "$scratch" neutral
blender -b --factory-startup -t 4 --python-exit-code 1 \
  --python "$src/render.py" -- "$scratch" stills masks cast reel pad pull transfer
python3 "$src/package_review.py" "$scratch" stills motion
sha256sum -c assets/props/minnow-rod/review/styled-v1/SHA256SUMS
```

`SHA256SUMS` pins the exact candidate and delivered stills/motion, not every independently rerendered file; Blender container bytes, codec output and hardware antialiasing can vary. The rig/geometry parity and painted atlas are deterministic checks.
