# Cast exterior hem — experiment, not for integration

**Partial.** The five-vertex taper passes the sampled protection and clearance checks. It changes the internal cloth-to-skin edge at native gameplay scale, but the right arm's outline against the scene is unchanged and the bend still reads as segmented at f41–43. The enlarged views show where it changed; they do not establish a gameplay-read improvement. Keep `left-only.blend` as the control. No further mask broadening, pose solve, approval or export.

## See the matched evidence

Each frame uses the same neutral camera and intact character, equipment and background; stock right with retained left motion is always at left. The supplied JPEG identifies **f42**, not the retained-left control.

| View | f36 | f41 | f42 | f43 | f48 |
|---|---|---|---|---|---|
| Gameplay, 1×, 704×572 per panel | [36](game-f36.png) | [41](game-f41.png) | [42](game-f42.png) | [43](game-f43.png) | [48](game-f48.png) |
| Throwing-side detail, 650×560 per panel | [36](throwing-f36.png) | [41](throwing-f41.png) | [42](throwing-f42.png) | [43](throwing-f43.png) | [48](throwing-f48.png) |

[Right elbow crop](f42-right-elbow-crop.png) · [Native contour samples over rendered context](f42-contextual-contours.png) · [Full Cast, paired 1×](../../../preview/rough-cast-outer-hem/cast-matched-1x.mp4) · [Media/contour manifest](../../../preview/rough-cast-outer-hem/playback.json)

Native depth samples at f41/42/43 show **17 / 14 / 13** pixel centers switching from bare arm to sleeve, no other owner switches, and **zero** changed boundary edges between the sleeve+skin and any other scene surface or backdrop. The internal cloth-to-skin edge moves horizontally by **1–3 / 1–2 / 1–3 native pixels** on its changed rows. At f42 the projected physical cap/skin crossing visible to the gameplay camera shrinks from **13.634 to 6.410 px of sampled arc**, even though the 3D crossing geometry is identical. The exterior lip covers more of that line; it neither realigns the forearm nor rounds the scene-context silhouette. The remaining edge is noticeable in the crops; the native images and full Cast do not read clearly smoother. The throwing view confirms the localized approach, not a substitute for gameplay evidence. The blank crosses the free glove in projection at f48 in both. Gear was not hidden for the proof; the locked close-up naturally crops the far end of the blank.

## Intervention and causal limits

The saved [experiment](../../../source/rough-cast-outer-hem/cast-outer-hem.blend) was built only from `source/rough-cast-elbow-isolation/left-only.blend` at SHA-256 `55f0740ea79b96f42c3ed86fa47d2d81dc758efebf6f5dbf5610149b41df6374`. Experiment SHA-256: `f185aae251940f04ce3e3c918263f1f4bf581a3c5ab84a96c8b65a0ff290e1aa`.

- A single private relative key on `Sleeve • folded cotton`, with a single C1 weight track: f39=0, f41=1, f43=1, f45.75=0. The rod-side radial patch fades into stock on all sides and throughout recovery. Forward means toward the stock skin r2→r4 centers at f42; inward means toward the local sleeve axis. The displacements are solved through the existing armature, not through altered weights or a new rig.

| Vertex | Ring | Forward / inward coefficients (BU) | Reopened f42 world Δ XYZ (BU) | Stock full-scene f42 pixel centers supported by incident triangles |
|---:|---:|---:|---:|---:|
| 63 | 5 | .002 / .001 | +.00123, −.00107, −.00057 | 85 |
| 64 | 5 | .005 / .002 | +.00268, −.00241, −.00255 | 122 |
| 75 | 6 | .009 / .004 | +.00519, −.00506, −.00284 | 35 |
| 76 | 6 | .019 / .009 | +.01106, −.00806, −.00967 | 48 |
| 88 | 7 | .040 / .014 | +.02016, −.02083, −.02055 | 13 |

- The five vertices form one angular patch (columns 3–4 on the eight 12-vertex rings). After intersecting the coordinator's hood exclusion mask with actual contact support and an outboard-direction check, the first draft's vertex 77 was rejected: its radial vector still pointed toward the hood landmark. No disconnected flank was used. In the final active envelope the minimum dot of moved stock radii against directions **away** from the rolled hood/right vest/collar landmarks was **+.204 / +.203 / +.505**, respectively. These dots classify the sector; triangle tests establish clearance/non-regression.
- All non-mask sleeve positions, including the hood-facing sector, were exact in reopened poses. The only moved cap triangle was the outside ear **(87,88,89)**. The 12-gon itself and every evaluated loop-triangle index remained exact to control. No triangle supporting a stock sleeve/body intersection (including cap support), or any stock sleeve/skin crossing, used the edited vertices. This is why the allowed change does not remove the hood-driven outline.

## Technical checks

[Geometry/rays](geometry.json.gz) · [Reopened scope, offsets and sample counts](scope.json) · [Scratch rebuild check](rebuild.json). The rebuild reproduced all contact, ray and native-depth records exactly at the ten decision poses; the Blender container bytes differ.

- **Contacts and their visibility:** f31–53 at 1/32, **705 poses**. Compared true segments (>1e−6 BU) and nearest whole-scene rays on both versions at the **215 active** poses and the requested decision poses; other off-gate poses use exact full-geometry equivalence. No changed true contact segment with a visible physical object or inherited hidden counterpart, no added exposed seam samples, no new wrist or skin-wall crossings. Gameplay flanks were ±0.10 native px, with step ≤0.075 px and center depth epsilon .00002 BU; the matched throwing-side angle also passed at the ten decision poses, including f42.625, f43, f46.25, f49.84375, f49.875 and f51.65625. At f43 sleeve/hood exposure remained **30.924 px**; at f46.25 sleeve/vest remained **21.669 px**; at the three late recovery keys skin/hood remained **0 px**. Existing clothing intersections remain, including visible stock portions of the hood/vest boundaries. The comparison does not prove between-sample or arbitrary-angle clearance.
- **Containment, joins and strain:** no sampled rim escapes or new non-adjacent self-crossings. Minimum active skin-to-fitted-rim margin **.025124 → .025137 BU**; f42 **.025256 → .028929 BU**. The rim plane estimate is complemented by the actual frozen cap/skin intersections; the candidate rim is no longer planar (about .026 BU out of plane at f42). Sleeve→skin / cuff→skin / cuff→palm join centers stayed inside with minima of **71/36/44** BVH pairs during the active envelope. On affected edges, stock→candidate longitudinal strain extrema **1.000–1.230× → 1.000–1.568× bind**, circumference **.983–1.000× → .966–1.121×**. Minimum corresponding area ratio **.882**, minimum normal dot **+.592**, edited wall minimum rest-consistent radial dot **+.320**; no collapsed or newly inward triangle.
- **Protection:** saved actions including Cast, rig/bind, rest geometry/UVs/slots/materials/weights, socket/scene signatures matched. Exact compared evaluated buffers at all **481** Cast poses (1/8), **705** whole-scene f31–53 poses (1/32), **2,561** Cast limb/gear/feet poses (1/128), **4** release probes, **1,153** Reel and **1,593** Pull poses. This includes original R FK, skin, wrist, hand, rod, guide-line geometry and visibility, feet, and the retained L motion. The drop and local lure hide at f31 while the guide line stays visible; no gameplay-owned emitted line was authored here. **15** matched replay visits agree, and the candidate key is repeat-stable. Direct-jump vs ordered absolute full-scene digests sometimes differ **within both** saves on the same frames; matched traversal isolates no change from the candidate.
- **Media:** source checksums verified before/after. Workbench renders RGB-identical f1–39 and f46–61. Same game/throw cameras and neutral settings, evaluated gear visibility matched. H.264 decoded **61 frames / 24 fps / 2.541666666 s** at **1408×604**, paired 704×572 native panels plus headers. Worst decoded-frame luma RMSE **3.271** vs paired lossless native inputs.

## Reproduce

From repository root. Blender 4.5.16 LTS, NumPy/Pillow, DejaVu Sans, GStreamer (x264, MP4 mux/demux, `avdec_h264`). If `/tmp/opencode` is quota constrained, set scratch under the home cache as below. No prerequisite asset is ever saved. Omit the build command to use the exact installed candidate; otherwise build to a fresh scratch path and pass that path to each check/render.

```sh
set -e
A=assets/characters/angler-minnow-fishing
O="$A/review/rough-cast-outer-hem/worker"
V="$A/preview/rough-cast-outer-hem"
S=$(mktemp -d "$HOME/.cache/cast-outer-repro.XXXXXXXX")
export TMPDIR="$S" OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
b() { blender -b --factory-startup --disable-autoexec -t 2 --python-exit-code 1 "$@"; }
# Optional, rebuild to a different path (evaluated proof, not a promise of identical .blend bytes):
# b --python "$A/source/rough-cast-outer-hem/build.py" -- "$S/cast-outer-rebuilt.blend"
C="$A/source/rough-cast-outer-hem/cast-outer-hem.blend"
P=$(sha256sum "$C" | cut -d' ' -f1)
b --python "$O/check.py" -- geometry "$S/geometry.json.gz" "$P" "$C"
b --python "$O/check.py" -- scope "$S/scope.json" "$P" "$C"
b --python "$V/render.py" -- "$S/renders" control _
b --python "$V/render.py" -- "$S/renders" outer-hem "$P" "$C"
python3 "$V/pack.py" "$S/renders" "$S/geometry.json.gz" "$S/packet"
```

The pack step refreshes only the outer-hem stills, clip and media manifest. The geometry proof uses the pinned prior exact control sleeve evaluation (`geometry-left-only.json.gz` SHA-256 `58f9fe953bf8aae93e3728464b8065edee26029b213b2c4acb6c9979d1951a59`), rebuilds its contacts on the full reopened scene, and ties the zero-gate shortcut to the separate exact full-scene motion/geometry check. No new assets, rigging, body edits or camera changes were saved.
