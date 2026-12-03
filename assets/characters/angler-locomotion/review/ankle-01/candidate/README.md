# Ankle 01 — coupled sock and distal shin

**Review only; Rough 01 remains the control.** This pair addresses the marked
sock/upper poke without introducing an observed distal bare-shin wall poke.
It does not fix the shorts roll or guarantee boot-cuff clearance and complete
skin-in-sock containment throughout the flexion. Review the resulting coverage
and now more visible roll before deciding whether to retain it. Nothing was
promoted.

| Exact review input | SHA-256 |
|---|---|
| [Ankle 01 source](angler-ankle-01.blend) | `79fe5a06bc9a85d9ce098e70f01a342c04a124fc5dccba925ef4edd3c2eaf27e` |
| [Ankle 01 runtime](angler-ankle-01.glb) | `b05f62be6e6bc3774f65ff02f7ad712065f75c7e0e7a0c7e98258a5d11ac0b23` |
| Locked [Rough 01 source](../../rough-01/candidate/angler-locomotion-rough.blend) | `d8b68782c43014a8b7ff5b6e6676303b5613b5b450fdc87fa49c43cda4cf4421` |
| Locked [Rough 01 runtime](../../rough-01/candidate/angler-locomotion-rough.glb) | `9485979dc7ff4356b282561756d71e045f4bf55fa4a78fa3861788c9980c083b` |

**Evidence:** synchronized tick indexing and 1× timing in the [locked Riverside
movie](../../rough-01/gameplay/candidate.webm) and [Ankle 01 movie](live-ankle/candidate.webm).
[t0316/t0318 and tracked neighbors](walk-run-witnesses.jpg) ·
[t0606, separate t0608 roll, neighbors](run-witnesses.jpg) ·
[t0628 opposite swing](opposite-swing.jpg) · [Idle](idle-coverage.jpg) ·
[coverage stress samples](coverage-witnesses.jpg) · [t0316 silhouette detail](gap-t0316.png)
· [other outline openings](gap-survey.png).
Native crops stay at 1:1 except the labelled 3× nearest-neighbor detail. Lower-side
views are the same GLB triangle poses with the unchanged UV/atlas, not new poses.

## Construction and bounded diff

- On **each** side, `Sock • short cream rib` vertices **32–47** and
  `Leg • knee flex rings` vertices **96–111** change from 100% `shin` to
  100% `foot`. Both upper sock rings and all shin vertices above the
  distal ring are pinned. The ring attachments are mirrored; source IDs and
  UVs stay fixed. Keep the sock's rest position; taper the covered shin ring
  to 84% width and 86% depth around its own center, and lower it 0.028 u
  (rest z **0.680 → 0.652**, 0.002 above the sock base at 0.650).
- [Exact per-vertex and split-row manifest](angler-ankle-01.json):
  64 source vertices total, with position changes on the 32 skin vertices only.
  Accessor **35 `POSITION`** changes **96** split rows, **38 `JOINTS_0`** changes
  **192**; **1,008 runtime bytes** differ. `WEIGHTS_0` is bit-identical because
  the one nonzero lane stays at 1. Header/JSON and every other BIN byte are
  unchanged, including UVs, normals, indices, atlas/materials, nodes/bind,
  rigs/animations. The source check compares Blender tessellation, mesh
  topology, UVs, slots, packed textures, transforms, rest bones, actions and NLA.
- The first coupled fit used the same paired foot attachments with only a
  0.022 u drop at the shin end. It cleared the upper but failed full containment
  at the endpoint: just 8/16 distal shin vertices were inside that sock at
  t0606. [Trial 1 measurements](trial-01/results-selected.json). The tapered
  second fit was the last trial. [Actual export distal check](fit-exact.json):
  32,640 sampled distal skin vertices (both legs across 1,020 ticks) inside
  the sock, minimum nearest sock-surface distance 0.00054 u; both distal
  rings stay inside the boot cuff. This is a **ring** check, not a proof of
  whole-face nesting between the pinned shoulder and the insertion.
- The former A1 bare-skin cuff witness at t0316 is on skin triangle **182**
  (IDs **91, 107, 108**), and the upper witness at t0606 is on triangle **184**
  (**92, 108, 109**). In each witness the two now foot-led vertices carry
  85% of the point's barycentric position; the remaining 15% follows the
  pinned shin. The exact same material points now lie **inside the cuff
  volume**, even though in the fold they are outside the closed sock by
  0.0021 / 0.0224 u. This is physical containment by the overlapping
  boot, not a camera trick or a claim of fully nested sleeves.

## Marked poses and coverage

Values below are **triangle-pair** intersections with the boot upper and
outer cuff, before → after. The cuff's top-cap intersections are separate.

| Tick and limb | Sock / upper | Sock / cuff | Skin / upper | Skin / cuff |
|---|---:|---:|---:|---:|
| t0316 R | 34 → 0 | 31 → 41 | 14 → 0 | 64 → 68 |
| t0318 R | 38 → 0 | 28 → 45 | 24 → 0 | 51 → 55 |
| t0606 R | 38 → 0 | 34 → 45 | 28 → 0 | 53 → 62 |
| t0608 R | 45 → 0 | 29 → 41 | 28 → 0 | 35 → 39 |
| t0628 L | 45 → 0 | 28 → 44 | 29 → 0 | 33 → 41 |

- At all five marked ticks, the candidate has no strict gameplay wall
  witnesses for sock **or** skin, on either boot interface of the marked
  leg. The cuff still crosses tissue triangles geometrically; do not
  equate that with a clean wall or with a visible leak. At t0316/0318,
  for example, multiple *pinned* shoulder points are already outside
  the sloping cuff in boot coordinates. Tucking a lower ring cannot guarantee
  all-angle clearance of those protected portions.
- **Real change in coverage:** at t0316, 27 native pixel-center rays now see
  open projection between the folded R ankle and neighboring silhouette where
  the old sock patch bridged it. All 27 previously hit sock outside the same
  boot volume (18 classified upper, 9 cuff). The sock and skin source meshes
  remain closed; this is a visible screen-space opening, not a deleted face
  or an open mesh seam. Normal cream is thinner/often interrupted in the
  folded side views t0316–0318 and t0604–0608. At t0606, 299 former sock rays
  now see the roll, of which 292 hit sock previously outside the boot.
  At Idle t0/t870 the band stays continuous; some rays see more cream at
  the rim (49/81 cuff → sock on the pictured sides), not a new bare strip.
  t0465 and t0675 show outline changes around the sock, including up to
  14/34 lost outline rays not classified as wall excess. The single L
  sock → skin ray at t0733 hits pinned skin triangle **49** (IDs 24, 41, 25),
  not the edited distal shin or a strict wall witness, and the native frame
  shows the glove covering that pixel. Across the trace the lower-body-only
  ray test finds enclosed openings at 14 R ticks (peak **31** at t0519) and
  4 L ticks (peak **10** at t0286/t0483). At peak t0519, 26 of the 31 rays
  formerly hit sock classified outside the boot and five were unclassified.
  See the native crop: the opening is visible, not a numerical-only change.
- **Separate roll:** t0608 outer roll/cuff remains **23** crossing pairs and
  strict projected-area proxy **16.50 → 16.50**. Its actual R roll/upper
  geometry remains **54** pairs, but exposure rises from **29.58 → 39.90**
  in the same proxy. At t0606 the tucked sock uncovers parts of the
  existing roll poke that had zero strict proxy under control. Roll geometry
  itself is identical, but it is **not visually invariant**.

## Measurements and limits

[Selected and aggregate results](results-full.json) · [full bilateral survey](survey.json.gz)
· [live parity](live-parity.json). Wall scans use Three.js `GLTFLoader`/`AnimationMixer`
at the archived 60 Hz sample times and actual play blends. A strict witness needs
a same-side triangle intersection with the appropriate boot wall, tissue outside
the boot volumes, and the same boot behind a visible sample on the gameplay ray.
Area is projected quadrature (not raster pixel count). Separate, native
pixel-center rays track visible-part changes and lower-body silhouette openings.
Both are finite samples and don't rule out off-camera, sub-tick, or unsampled
incidences. The capped cuff is an overlap volume, not a modeled hollow boot.

Across **1,020 locomotion ticks** on each limb:

| Same-side interface | L strict witness ticks | R strict witness ticks |
|---|---:|---:|
| Sock / upper | 5 → 0 | 76 → 0 |
| Sock / cuff | 0 → 0 | 18 → 0 |
| Skin / upper or cuff | 0 → 0 | 0 → 0 |
| Roll / upper (unchanged geometry) | 0 → 0 | 20 → 28 |
| Roll / cuff (unchanged geometry) | 0 → 0 | 11 → 40 |

The sock and skin had **zero geometric upper-crossing ticks** in Ankle 01 on
either side, even before visibility filtering. The above does not certify the
cuff visually from every angle.

Riverside used the same keyboard sequence, camera, tuning, stock materials and
release logic from the locked trace. All 31 skinning matrices and every boot
vertex (both soles included) are equal across modes at every sampled tick.
Reconstructed vs browser low soles agree within 0.00000556 u. All **1,212**
browser rows, including gait/support, route and every fishing switch record,
match the locked run byte for byte (switch records compare as structured
values). Cast releases at t1011 and t1167 are still **+1.250 s**, with the
same world tip; four filmed Cast/release frames are byte-identical. No
unexpected browser messages. The candidate movie decodes 606 frames at
1440×900, 30 fps (20.2 s). Existing Rough 01 support and Cast handoff
limitations remain.

**Recommendation:** hold the locked control pending independent visual
review. The upper repair is real, but if full nesting, unchanged folded
coverage or all-angle cuff clearance is required, the two bounded fits
do not meet that bar. Stop here rather than moving the pinned shoulder,
the shorts roll, boot or motion without a new scope decision.

## Reproduce

Blender 4.5.16, Node 22, repo JS dependencies, Chrome, GStreamer with VP8/WebM
plugins, and Python/Pillow. Commands write only beneath this directory.

```sh
D=assets/characters/angler-locomotion/review/ankle-01/candidate
B=${B:-blender}
export NODE=${NODE:-node} OPENBLAS_NUM_THREADS=1
"$B" -b --factory-startup -t 4 --python-exit-code 1 --python "$D/build.py"
for m in full fit-exact details; do
  "$B" -b --factory-startup -t 4 --python-exit-code 1 --python "$D/check.py" -- "$m"
done
"$NODE" "$D/live.mjs" control
"$NODE" "$D/live.mjs" ankle --movie
python3 "$D/evidence.py"
```
