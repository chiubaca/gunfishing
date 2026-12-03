# Angler Sole 03 — fixed-bounds neutral candidate

[Saved Blender candidate](angler-boot-sole-03.blend) · [Checksums](SHA256SUMS)  
Control: Sole 02, `70f2dec8a87d8f5c25ee4e1b76329c412f373fde7a75d4f6eeff887c9d7d7409`.
Only the two rigid foot-weighted outsole meshes changed. This is a profile/tread revision; the triangular gap in profile is a moulded arch, not the result of joint deformation. The pre-existing deep-bend clothing overlap was screened, not repaired.

| Matched review evidence | View |
| --- | --- |
| [Registered profiles](profile-overlays.png) / [numeric residuals](profile-residuals.json) | Side and Inner Side intake traces with both mesh sections |
| [Plain profiles](profiles.png) | True X orthographic views of the **left** boot in bind, toes left |
| [Floor-up](floor-up.png) | Both soles isolated, toes up, same raking light on actual recessed geometry |
| [Walk f18](gameplay.png) | Same gameplay-distance approximation as the previous Blender review, not the live renderer |
| [Marked bent poses](marked-poses.png) / [saved-file checks](measurements.json) | Run f4 R/f12 L, Sprint f4.25 R/f10.25 L at 24 fps; numeric screen also covers neighbors on both legs |

## Read of the intake and registration

`trace.py` records manual pixel marks from the original 1536×1024 turnaround, not the 90°/270° turntable. Side's toe is already left; Inner Side is flipped horizontally. Pixel coordinates are `u = x − 846` on Side and `u = 1523 − x` on Inner Side, `v` the original image row. We use the sole's foremost and rear-most actual wall edges (not the ends of the upper or cast shadow) and the broad central bearing pads. Side marks `(u_toe, u_heel, v_floor) = (10.75, 205.75, 269.5)`, Inner Side `(8.75, 217.50, 269.5)`. Map them to `Y = −.592/.493` and `Z = .004`, using **one uniform scale on both axes**: `.00556410` or `.00519760` BU/px respectively. No vertical fit, skew or perspective correction. Half-pixel placement is notation for manual landmarks, not a claim of subpixel accuracy.

Both plates show a ledge dropping behind the toe cup, a gently hollowed waist, a heelward rise, and a broad, heelward-rising arch roof. The central arch and mid-wall lug mouths are the reliable lower contours. The raised upper edge is traced at the sole/upper boundary, not the bright bevel's bottom. At the ends, shaded near/far faces, terminal corners and lugs, and the contact shadow overlap: dashed orange is less certain and not a literal through-cut prescription. The plates label the views orthographic but show some oblique surface cues, and do not agree on heel rise after length normalization. The dashed purple/cyan mesh curves are not pixel fits: the matched mesh section samples ~5% in from the facing wall to show recesses that a through-width projection could hide. See the plain orthos for the actual visible fit with the cap and upper in place.

## Result and residuals (Blender units)

- **Fixed envelope:** Each outsole remains `.696 × 1.085 × .201`, `Z .004–.205`, with all 32 maximum-planform corners and all bearing-plane extrema retained to `2e−6`. The front nine cap skirt samples still enter by `.046`; the other previously covered lower-skirt probes remain covered (minimum `.0295`, versus `.0404` in Sole 02). The top of the sole is continuous under the cap. No upper or cap remodel.
- **Toe step and topline:** Sharper shoulder followed by a shallow waist and longer, visible return into the heel, not a raised shoe. At the registered toe deck the height lock puts the candidate `.049` below Side / `.033` below Inner. At the end of the drop it is `.028` / `.017` low, and at the waist `.024` / `.014` low. The heel peak alone would need up to `.116` / `.051` extra height, before any styling; the two plates differ by `.065` there. The locked crown cannot match either peak. Sole 02 is closer in absolute height at several waist probes; Sole 03 favors the step-to-ramp shape inside the envelope, not a lower absolute contour error at every station.
- **Arch and heel length:** Outer opening goes from `Y .024–.137` to `.018–.160` vs concept `.020–.172`; rear section to `Y max` is `.334` vs `.321` target (`.356` control). Inner opening goes to `.006–.145` vs target `−.001–.140`; heel length is `.348` vs `.353`. The sloped roof probes are within `.012` of the traced heights. Recess is geometric; the pure X render also picks up the far side when it partially masks a roof or mouth.
- **Peripheral gaps:** Main outer forefoot gaps at `Y −.299…−.253` and `−.134…−.096` vs intake `−.310…−.257` and `−.134…−.084`, moved forward from Sole 02. Heel brake is `.271… .313` vs `.272… .325`; Inner brake `.241… .282` vs `.241… .297`. Inner has one extra short heel cut per its plate; the rear tip has one central outlet visible floor-up. Small wraparound end marks are not replicated one-for-one. Toe side opening placement gives priority to the original support extremum.
- **Economy:** Direct section mesh, with no Boolean cutters or hidden tread layers. `333` vertices / **662 evaluated triangles per sole**, down `452` (**40.6%**) from `1,114`; complete boot **2,316** vs `2,768` per side (**16.3%** less). Three broad forefoot and two heel bearing islands replace ten and six respectively. Flat rubber area is `.47655` vs `.38850` per sole; the bearing plane is unchanged, not the area or pressure distribution.

## Saved-file Blender verification

Both soles are single closed outward-oriented meshes with no degenerate triangles or detected non-adjoining triangle overlaps; all vertices use their original rigid foot weights. Nonsole object and mesh data, weights, UVs, packed images/material snapshots, sockets, armatures, and clips/keys match the control. Existing outsole material and UV layer identity is retained; new faces use neutral-review atlas placeholders. In-memory rebuild matches both saved outsole snapshots.

Maximum sampled minimum-Z change is `2.99e−8` R / `4.66e−10` L, at a quarter-frame cadence over Walk f1–33, Run f1–17 and Sprint f1–13 (243 poses). Walk f18 contact values exactly match the control to the stored precision. There are no sole/clothing intersections at either marked Run frame. The two marked Sprint poses retain intersections with the same 8 denim triangles; inside samples on the marked leg go from 59 to 56 and deepest sampled distance from ~`.01679` to `.01413`. No newly inside garment samples or deeper samples in the 18 native/neighbor stress poses, using the same overlap/sampling method as Sole 02. These are sampled Blender checks, not continuous clearance, fit signoff, or playback. No candidate GLB, styling, clip, hardware, or runtime integration was attempted.

## Rejected intermediate constructions

- Initial direct top cap used a second planar CDT; nearly collinear perimeter stations generated non-manifold joins and sub-`1e−9` triangles. Replaced that cap with explicit profile slabs and one chamfer rather than continuing to weld or subdivide.
- First terminal-groove layout removed the exact outer toe bearing witness, shifting the floor X extremum by `.0000625` in bind. Moved that single recess just heelward of the witness; final passes the original extrema and contact checks. No alternative full candidate staged for approval.

## Reproduction

Blender 4.5.16 and system Python with Pillow; run from repo root. Binary Blender saves need not reproduce the same container hash after a rebuild; compare the mesh snapshots. The checksum file identifies this specific reviewed save and evidence.

```sh
B=assets/characters/angler-locomotion/review/boot-design-01/sole-03
P=$(mktemp -d /tmp/opencode/angler-sole03.XXXXXX)
blender -b -t 6 --python-exit-code 1 --python "$B/build.py"
blender -b -t 6 --python-exit-code 1 --python "$B/check.py" -- --verify-only
blender -b -t 6 --python-exit-code 1 --python "$B/trace.py" -- "$P"
blender -b -t 10 --python-exit-code 1 --python "$B/review.py" -- "$P"
python3 "$B/review.py" "$P"
```

**Decision requested:** accept the outsole profile and economy within the fixed bounds, or identify which remaining profile difference to prioritize. A higher heel would require changing the approved height constraint.
