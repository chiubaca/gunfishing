# Minnow Cast — two-arm follow-through, blocked study

**STOP — inspection only.** Both arms read more continuously at f42, but the right shoulder change worsens inherited hood-seam exposure and the between-key rod trajectory check failed twice. The [exact study](../../source/rough-cast-arms-v2/angler-minnow-rough-cast-arms-v2.blend) is SHA-256 `4cfc88f6637f5fa76328b3714e577250c819483348f1c1f66fcbe7c03d889a85`. Do not replace any accepted take or use this file for export.

**Scope:** Cast only, same neutral camera and 24 fps scene clock. The supplied [gameplay JPEG](../../../../../concept%20art/minnow-rod/angler-minnow-cast-disjointed-arm-gameplay.jpg) is scene f42, as established by the [frozen diagnosis](../cast-arm-diagnosis/README.md). Neither arm originally detached. The left free glove lost its own limb in projection and crossed the torso, while the right rod arm had a real localized deformation fold and a foreshortened contour.

## Evidence

- [Matched full Cast at 1×](../../preview/rough-cast-arms-v2/cast-matched-1x.mp4) · [candidate solo at native size](../../preview/rough-cast-arms-v2/cast-candidate-1x.mp4) · [playback manifest](../../preview/rough-cast-arms-v2/playback.json)
- Original gameplay camera, 704×572 per panel: [f36](gameplay-f36.png) · [f41](gameplay-f41.png) · [f42](gameplay-f42.png) · [f43](gameplay-f43.png) · [f48](gameplay-f48.png)
- Same before/after alternate cameras: [reverse](reverse-detail.png) · [right outer](right-detail.png) · [gameplay surface attribution, f42](f42-ownership.png)
- [Reopened-source audit](audit.json) · [per-quarter-frame data](quarter-frames.json.gz)

## Change boundary

The build starts from the approved [Reel/Pull pressure-study source](../../source/rough-pull-sleeve-pressure/pull-sleeve-pressure-study.blend), SHA-256 `815f2e4c7fa07bca14bb5fea0f34ac54a20d50eb8988559ffd9558fcd0f0b11e`. At all 241 Cast quarter-frames the original Cast rig, controls, camera/object transforms, visibility, and evaluated vertices match the pinned rough-v1 source. The added Reel/Pull gate controls and Pull pressure shapes are inactive in Cast. The approved source and rough-v1 are untouched.

Only the `Cast` action changes: six existing quaternion tracks (`upper_arm`, `forearm`, `hand`, both sides; 24 component F-curves), plus the four quaternion component curves for the existing `clavicle.R`. No translation or scale is keyed. At f32 and f52 the actual evaluated pose is the stock pose; the original exterior curves and tangents are retained. A chest-relative sweep takes the left wrist outboard/forward and its elbow onto the same visible contour. On the right, a small down/back clavicle adjustment and a swivel redistribute the bend, with roll shared between the upper arm and forearm. The two-link solve targets the original evaluated right hand as a complete rigid transform; its fingers inherit that endpoint, not a replacement grip or socket. Wrist seams are overlapping lofts and are screened as such. No shared rest rig, mesh, weights, UVs, shape keys, materials, cameras or NLA timing change.

## Read and checks that passed

| Scene f | Left visible sleeve / skin / cuff / hand px, before → study | Right 3D bend from straight, ° | Right projected centerline turn, ° | Right elbow ring minimum opposed span, BU |
|---:|---|---:|---:|---:|
| 36 | 0 / 0 / 10 / 260 → 143 / 162 / 183 / 493 | 60.11 → 36.98 | 54.16 → 38.39 | .217 → .254 |
| 41 | 0 / 0 / 43 / 329 → 205 / 132 / 223 / 573 | 60.18 → 41.02 | 46.05 → 38.69 | .217 → .249 |
| **42** | **0 / 0 / 49 / 348 → 244 / 126 / 230 / 543** | **60.05 → 41.29** | **43.84 → 38.09** | **.219 → .249** |
| 43 | 6 / 1 / 62 / 350 → 281 / 122 / 231 / 531 | 59.73 → 42.12 | 41.90 → 38.17 | .221 → .247 |
| 48 | 110 / 6 / 153 / 512 → 366 / 22 / 216 / 593 | 47.23 → 35.76 | 26.73 → 27.74 | .241 → .250 |

- At f42 the visible L sleeve→skin→cuff→hand edges are **25 / 26 / 20**, up from **0 / 0 / 9**. R/L unoccluded limb projection overlap drops **618→0 px** and elbow spacing rises **8.49→33.67 px**. Right forearm projection grows **22.52→24.39 px**; the right r2→r3 longitudinal edges change **.609–1.953× bind → .628–1.674×**, a real reduction in the fold, not correction of a joint gap. At f36 the shortest individual ratio is slightly worse (**.665→.642**) despite wider ring and lower peak stretch. The f48 projected turn is ~1° worse despite better 3D bend and ring span. The transient projection of the glove and reel around f33–34, and of the blank across the glove on return, is still visible; the matched renders do not prove clearance at arbitrary angles.
- **90 quarter-frame samples**, f30.75–53: no newly occurring BVH crossing pair at a sampled pose across the limb/environment scan. L cuff/vest (old f35.75–48), cuff/shirt (old f37.25–47.25), palm/vest (old f40–45.25) and earlier palm/tackle-case contact all drop to zero inside that scan. At f42 minimum sampled L cuff-to-closed-shirt gap improves **−.03618 → +.25555 BU** (surface samples, not a continuous bound). Both wrist and elbow endpoint gaps are **0**; limb length error is **<2.0e−7 BU**. All six sleeve/arm, gauntlet/arm and gauntlet/palm joins have intersecting surfaces and cap centers inside their counterpart at all 90 samples. This is seam continuity, not a tailoring clearance claim.
- Right gauntlet/cork gap is never reduced on the quarter grid; f42 **.00030668→.00260805 BU**, global window minimum **.00030630→.00030663 BU**. Sampled R pad/palm cork contact values change by at most **1.03e−6 BU**; the inherited right thumb tip has **+.000909 BU** in this sampling, not a newly seated pad.
- Across **241 Cast quarter-frames**, R hand/digit origin and axis-direction deltas peak at **8.09e−7 BU** and **4.33e−5°**; rod and R-hand mesh vertex drift peaks at **2.88e−6 BU**, on the flexed blank. Soles are bitwise equal. The right toe contact vertex still moves at most **.00019362 BU**; minimum right outsole/floor gap is **.00094178 BU**. At f30.75 the local lure/drop are visible and at f31 both are hidden; the guide line stays visible. The exact exterior includes 162 samples including f31, f32 and f52; the 42 exterior gameplay integer renders have identical RGB pixels. F32/F52 curve-side quarter steps are in the audit; no edit outside these anchors.
- **Reel 577/577, Pull 233/233 exact** on the reopened quarter-frame grid, including the evaluated Pull pressure shapes. Saved non-Cast action, rest, material, topology, UV, original shape, socket and NLA/clock signatures also match. The matched MP4 and solo MP4 each decode as 61 frames at 24 fps, 2.541666666 seconds. The pre-edit f42 native render vs pinned rough-v1 MP4 decode is 2.915 MAE / 3.019 RMSE in 8-bit luma.

## Blockers and known flaws

1. **New exposure times for an inherited seam.** The right bare arm/rolled hood intersection already exists. The study creates gameplay-visible, outside-cotton intersection witnesses at **25 additional quarter samples** (f34–38.25 and f50–51.5); this rises from **47→72/90** sampled poses with at least one unobscured hood witness. At f42 **29→47**; these are ray-screened triangle intersection witness counts, not pixel areas or depths. The right outer/detail comparison is also provided. There is no new collision counterpart, but that does not satisfy no-new-exposure. Other inherited overlap pair-count peaks increase (R skin/vest **81→87**, R sleeve/vest **99→102**, sleeve/shirt **80→83**, and cuff/palm construction join **44→50**); count is not penetration depth. The old R skin/vest visible seam at f42 does not show a new visible witness in this angle.
2. **Held rod not sufficiently invariant between keys.** Quarter-grid protection passes, but the independent midpoint gate was **<.00005 BU** maximum world vertex delta on the blank. The saved 1/16-frame study gave **.00014370 BU at f32.96875** (320 midpoint samples; R hand origin worst **.00001346 BU**). A single 1/64-frame retry with the same pose intent gave **.00021757 BU at f32.3515625** (1,280 midpoint samples; hand origin **.00002301 BU**), SHA-256 `51bb31cb18ff1c02bd7f6f08c412b224d83326550c145abe77c5953e731960e0`. These are small but real between-key evaluation deltas; interpolation cause is not proved. Stopped after the second failed test. Only the first study is retained in the asset folder for inspection.
3. **Inherited outside scope:** [rough-v1 Cast notes](../rough-v1/review.md) retain knob/vest at f13.75, blank/cap slide around f28.5–28.75, the more upright wind-up, the authored wrist-target redirect, and garment construction overlaps. The [Cast diagnosis](../cast-arm-diagnosis/README.md) also records a separate cuff/vest encounter late in the return outside this local correction. The [approved checkpoint known-flaws register](../rough-pull-v3d/KNOWN-FLAWS.md) remains authoritative for Reel, Pull, rod and static fit; none was fixed or reapproved here. Release effects (outgoing line, lure flight, splash), continuous clearance, runtime animation/export and styling are not tested here.

## Reproduce

From repo root (Blender 4.5.16 LTS, Python with Pillow/NumPy, GStreamer with H.264 decode, x264 and MP4 muxer):

```sh
a=assets/characters/angler-minnow-fishing
s="$a/source/rough-cast-arms-v2"
r="$a/review/rough-cast-arms-v2"
c="$s/angler-minnow-rough-cast-arms-v2.blend"
d=$(mktemp -d /tmp/opencode/minnow-cast-arms-v2.XXXXXXXX)

# Optional rebuild to an unused path. Do not overwrite the frozen candidate.
blender -b --factory-startup -t 4 --python-exit-code 1 --python "$s/build_cast.py" \
  -- --output "$d/rebuilt.blend"

# Reopen and audit. Exit 1 is expected from the documented blockers;
# inspect the written report before running the independent render step.
blender -b --factory-startup -t 4 --python-exit-code 1 --python "$r/audit.py" \
  -- --candidate "$c" --scratch "$d/audit"

blender -b --factory-startup -t 4 --python-exit-code 1 --python "$r/render.py" \
  -- "$c" "$d/renders"
PYTHONDONTWRITEBYTECODE=1 python3 "$r/pack.py" "$d/renders" "$d/audit" "$c"
```

The source hash pins the reviewed save, not file-level metadata produced by a future save. To reproduce the failed dense retry, add `--subdivisions 64` to the optional scratch build and call `audit.compare_off_grid(path, 64)` in background Blender with the review directory on `sys.path`. Only the video packer writes review media to this candidate directory.
