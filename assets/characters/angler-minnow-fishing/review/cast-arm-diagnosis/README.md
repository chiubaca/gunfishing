# Cast arm diagnostic — rough v1, scene f42

**Read-only diagnosis, no revision.** The supplied JPEG is **scene frame 42** (zero-based decode index 41, 1.7083 s after the first frame, 11 frames after the f31 release). **Neither arm detaches.** The **right rod-arm elbow** folds but stays continuous at the sleeve hem. The strongest silhouette confusion is the **left free glove** emerging beside it: at f42 none of its own sleeve or bare arm is visible, and most of its cuff is hidden. The left cuff also really crosses the vest and undershirt here. The screenshot is unmarked; it does not prove which of those two features the user meant.

## Evidence to open first

1. [Labeled exact match](matched-f42.png), [native full 704×572 decode](gameplay-f42-original.png), [4× matched arm crop](matched-f42-arm-crop.png). The original full frame is the published playback decode, not a rerender or an isolation.
2. [R outer, L outer/opposite, and chest-front neutral renders](matched-f42-other-views.png). Same evaluated f42; no body, clothing, gear or ground hidden. The original animated post-release lure/line-drop visibility is unchanged.
3. [Pixel ownership on the gameplay camera](matched-f42-visibility.png) and [evaluated L/R joint overlay](matched-f42-joints.png). Use the neutral plates for appearance; these two overlays only attribute the shapes.
4. [Gameplay onset/recovery](gameplay-window.png) and [fixed alternate angles at f1, f38, f41–43 and f48](side-neighbors.png).

## Exact match

The JPEG SHA-256 is `62e1ffaf23edc2cbdba7e69cc75e664c27e340f8bc2ea0659afd913e460a115d`, matching the LFS pointer at `a33c803`. The rough-v1 MP4 hash matches `playback.json`: `08737600ee02c3fdfbe7db4fcd6db9bfa8b2d61180799a25909223f222613999`. GStreamer `avdec_h264` decoded **61** frames in presentation order. Removed JPEG bars to box `(334,0)–(1234,731)` (900×731 content in 1568×731); no Y crop. Compared every frame by bilinear resampling, fitting independent X/Y scales around border-derived dimensions (±2.5%) and translation (±8 px), no photometric fit. The winner needs only `dx = −0.337 px`, `dy = −0.006 px`, scale corrections `+0.0480%`, `+0.0024%`. It also wins with just the border-derived scale and with arm-only error using the locked transform.

| Scene f | Body ROI MAE / RMSE, per-frame fit | Body RMSE, f42 transform | Arm RMSE, f42 transform |
|---:|---:|---:|---:|
| **42** | **2.446 / 2.656** | **2.656** | **3.181** |
| 41 | 3.985 / 7.104 | 10.332 | 18.323 |
| 43 | 4.149 / 7.501 | 11.318 | 21.164 |
| 40 | 5.189 / 10.026 | 12.597 | 23.588 |
| 33 | 5.374 / 11.234 | 11.477 | 26.218 |

Errors are 8-bit luma; fit/ranking uses the character-and-rod ROI to avoid letting the empty field dominate. Full content f42 is 2.436 MAE / 3.072 RMSE. The independently reopened source at f42, using the exact original review camera and established neutral override, matches the decoded pose (full 2.915 MAE / 3.019 RMSE at native size). See [all 61 scores, rectangles and fit](registration.json) and [source-render equivalence](render-equivalence.json).

## Physical continuity versus appearance

The scene was reopened with source SHA-256 `093110226fe2cf658678428ccb2d597c6d6d3a2e4097eeeed8b63720d88af4e4`, checked before and after. Arms are mapped by vertex groups: **R** is unsuffixed, **L** is `.001`. Each anatomical arm is one capped, connected seven-ring mesh. Sleeve, gauntlet and palm are separate **capped, overlapping garment lofts**, not exposed open boundaries. Sampled cap centers are inside the adjacent mesh at all 241 quarter-frame samples for each of the three listed interfaces, and every sampled interface has triangulated surface crossings. These crossings support continuity, not a claim of collision-free tailoring.

| Side / sample | Sleeve hem center → inside arm | Cuff proximal center → inside arm | Cuff distal center → inside palm | Sleeve hem to cuff proximal center |
|---|---:|---:|---:|---:|
| R bind | −.1124 | −.1054 | −.0600 | .2802 |
| R f1 ready | −.1123 | −.1054 | −.0583 | .2702 |
| R f41 | −.1050 | −.1054 | −.0583 | .2685 |
| **R f42** | **−.1055** | **−.1054** | **−.0583** | **.2689** |
| R f43 | −.1064 | −.1054 | −.0583 | .2694 |
| **L f42** | **−.0593** | **−.1054** | **−.0607** | **.2153** |

Units are BU. Negative signed nearest distance means the center sample is inside its closed opposing mesh. The radial clearance along the outer R sleeve rim itself is **+.026 to +.069 BU** at f42; that is the sleeve wider than the skin, not the separation of whole parts. The L sleeve rim also has local skin crossings (R/L hem cap center overlaps remain). The bare skin span connecting the sleeve to cuff exists in the rest geometry. The R cuff/arm and cuff/palm joins do not open in this window; neither hand intersects the other in f41–43.

**Rig shows no stretch or endpoint split.** In all 241 samples, `upper_arm.tail == forearm.head` and `forearm.tail == hand.head` on both sides; nominal upper/fore/hand lengths are **.430581 / .432088 / .240416 BU**, within \(3\times10^{-7}\) BU of bind. At f42, native gameplay pixel S/E/W are **R (327.6,362.1) / (357.3,376.7) / (365.0,397.9)** and **L (371.8,351.1) / (362.3,369.8) / (378.9,395.3)**. Elbows are **.996 BU apart in 3D** but only **8.49 px** apart in projection; L elbow is **.990 BU farther from this camera**. There is no true gap at either joint.

**Skin does deform.** The R elbow bends **60.05° from straight** at f42 vs **34.51°** at ready; its minimum opposed-vertex span at elbow ring 3 is **.219 BU** vs **.254** at ready and **.264** at bind. The ring 2→3 center step is **.0653 BU** vs **.0611** bind; the twelve attached longitudinal edges locally compress/extend to **0.609–1.953× bind** (f41 **0.619–1.964×**, f43 **0.607–1.940×**). Thus a real skin fold accentuates the sleeve transition, but the centerline does not pull apart and there is no single-frame change. R forearm projects **22.5 px** out of **33.2 px** if it were parallel to the image plane. L at f42 bends **91.33°**, with opposed ring 3 span **.191 BU**; L outer view shows the continuous zigzag from sleeve to glove.

**Local wardrobe clipping, distinct from built-in construction:** triangle tests at f42 give L cuff **26 undershirt / 18 left vest** crossing pairs, L palm **8 left vest** pairs, vs **0** shirt/vest crossings for R cuff/palm. Count isn’t penetration depth: the deepest sampled cuff point is **.036 BU** inside the closed undershirt; no signed depth claimed against the open vest. These L cuff–vest crossings are present at sampled **f35.75–48.00**, cuff–shirt **f37.25–47.25**, and palm–vest **f40.00–45.25**; a second cuff/vest encounter on late return is separate. R sleeve/torso crossings already occur at bind/ready; no evidence of a new R shoulder detachment or cuff/rod collision at f42.

## Readability and next action

The separate [ownership pass](silhouette.json) rasterizes evaluated triangles at native orthographic gameplay pixel centers, without antialiasing or shadows. At f42 it records **202 visible R bare-arm pixels**, and L **0/1035 sleeve**, **0/1031 bare arm**, **49/334 cuff**, **348/821 glove** pixels visible out of each part’s unoccluded projection. The nearer surface is the R arm on **340** of those L bare-arm pixels; the rest are hidden behind the body, hood, and L hand/cuff. The two complete projected arms overlap for **618 px**; their visible outlines meet at **39** horizontal/vertical pixel edges. The violet fingers in the ownership plate are L, not the end of the R cuff; pink is the actual R glove, with its fingers around the cork.

Overlap starts increasing **f32–34** (76 unoccluded R/L overlap pixels at f31, **365 / 532 / 788** at f32/33/34); the L sleeve and bare arm are completely hidden **f35–42** in the integer renders. R/L overlap peaks at **1,179 px at f36** in this follow-through. The glove remains visually ambiguous **f36–44**, including **f40–44** when its fingers re-emerge but most of the limb is still hidden. It begins to separate **f45–46**; at **f48** overlap is down to **153 px** and 153 cuff/512 glove pixels are visible; by **f52** no visible R/L limb pixels share an edge. This recovery is relative to the screenshot read, not a clip-wide wardrobe clearance pass.

**Confidence:** decisive frame identification and no physical separation; high confidence in L-side occlusion/actual torso clipping and the normal R garment seam over a bent arm. The exact offending location in the unmarked screenshot remains less certain. If the goal is the whole gameplay silhouette, the smallest first candidate is a **Cast-only L free-arm wrist-target offset outboard/slightly forward** at the low follow-through, centered about **f41–42**, eased in after f33 and back out by f49–50. Start with an untested **~.10 BU character-left and .03–.05 BU forward** in the chest frame; retain wrist orientation and elbow pole unless the target-only test fails. Preserve the existing right wrist/rod path, grip and f31 release/visibility. Screen actual sleeve/torso and left cuff/rod clearance, remeasure visible L cuff and forearm, rerender the original camera f32–50 at 1×, and do not edit Reel, Pull, the shared rig, weights, sockets, geometry or materials. If the user points specifically to the R hem rather than the apparent second hand, confirm that before tuning the R Cast pose; changing the supported-right chain can redirect the rod, whereas moving the L free arm cannot.

## Reproduce

From repo root (Blender 4.5.16, GStreamer with the libav H.264 decoder, Python with NumPy/SciPy/Pillow):

```sh
p=assets/characters/angler-minnow-fishing
r=$p/review/cast-arm-diagnosis
d=$(mktemp -d /tmp/opencode/cast-arm-register.XXXXXXXX)
PYTHONDONTWRITEBYTECODE=1 python3 "$r/register.py" "$d"
blender -b --factory-startup "$p/source/rough-v1/angler-minnow-rough-v1.blend" \
  -t 4 --python-exit-code 1 --python "$r/evaluate.py" -- "$d"
PYTHONDONTWRITEBYTECODE=1 python3 "$r/sheets.py" "$d"
```

[Geometry data](geometry.json.gz) (JSON compressed with zero timestamp), [per-pixel silhouette summary](silhouette.json), and [source rough-v1 review](../rough-v1/review.md). To inspect geometry: `gzip -dc "$r/geometry.json.gz" | jq '.cast["42"]'`. Uses documented rest topology and measured surfaces; the exact source is never saved. This is a targeted diagnosis, not clip approval or general wardrobe clearance signoff.
