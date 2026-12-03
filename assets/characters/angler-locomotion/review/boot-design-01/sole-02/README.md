# Angler Sole 02 — neutral outsole review

Design 01 had real but shallow, isolated edge cuts; its bottom was largely flat apart from a small transverse arch. Sole 02 is a design iteration, not an ankle or clipping repair. Only the two rigid, foot-weighted outsole meshes change. The cap, upper, padded cuff, strap, buckle, pull loop, rest rig and clips stay as saved in Design 01.

- [Saved Blender candidate](angler-boot-sole-02.blend) · [SHA-256](SHA256SUMS)
- [Matched outer side, front three-quarter and floor-up](shape.png) — bind stance, ortho. Raking clay light and actual face normals on both outsoles for the close-ups.
- [Matched gameplay distance](gameplay.png) — Walk f18 at 24 fps, Design 01's approximation of the Riverside home-facing camera in Blender.
- [Matched bent poses](clearance.png) — Run f4 R / f12 L and Sprint f4.25 R / f10.25 L.
- [Saved-file measurements](measurements.json)

## Geometry

The cuts use the inherited 32-station perimeter and bevels. The obsolete narrow slots are replaced, not added to the new pattern. The new mould has two toe outlets, one heel outlet, offset edge blocks, three toe-facing central doglegs, and an opposing heel pattern. Channels join around the pads and open to the perimeter. Compared with Design 01, there are nine wider tread outlets instead of twelve small ones (separate from the through-arch). Both heel and forefoot retain flat bearing pads. The shoulder is stepped down just behind the toe cup; the toe and heel stay at the original height.

Each sole remains `0.696 × 1.085 × 0.201` Blender units, with bind floor `Z=0.004` and max `Z=0.205`. The new channel floor is recessed `0.071` from the contact plane. The through-arch recess is about `0.108` at the measured center. The forefoot shoulder is about `0.0253` lower at the sidewall probe; the unchanged toe skirt still inserts `0.046` at the nine measured points. The nonplanar inherited bevel's sampled tessellation discrepancy is less than `0.00008`; outer extrema are unchanged. There are 10 forefoot and 6 heel bearing islands per sole, with floor area `0.38850` vs `0.61528` in Design 01. This preserves the contact plane and support extrema, not equal rubber area or pressure distribution.

Each new sole is one closed, outward-oriented piece: 559 vertices and 1,114 triangles (from 298 / 592), with no non-adjoining triangle overlaps or degenerate triangles found. Complete boot: 2,768 triangles per side, up from 2,246 and above the concept's indicative budget. The original paint-atlas slot and UV layer name survive; new cut UVs are review placeholders, not a styling or production pass.

## Blender validation

- The two evaluated soles' minimum Z matches Design 01 **exactly** at all 243 quarter-frame samples (Walk f1–33, Run f1–17, Sprint f1–13). Walk f18 is effectively on the floor: R `−3.13e−7`, L `−2.98e−8`. Both soles are still weighted 100% to their original foot bone.
- Saved-file comparisons match nonsole mesh data (including weights and UVs), object transforms, skeleton, actions and keys, sockets, material and packed-image snapshots. Rebuilding in memory reproduces both saved outsole snapshots.
- Both soles were checked against leg, sock, folded shorts cuffs and denim at the four marked frames and the native/neighbor stress poses listed in `measurements.json` (18 poses total). No sole/clothing intersections at requested Run f4 or f12. Existing denim intersections remain on the marked leg at Sprint f4.25 / f10.25. In each case: 8 intersected denim triangles and 59 cloth samples inside the sole in both versions, no newly inside samples, and deepest nearest-surface sample unchanged within `2e−6`. Raw triangle-pair counts change with tessellation and are not a depth metric. This is a sampled regression screen, not an overlap fix, continuous clearance proof, or playback check.
- The shipped Boot Flex 02 GLB was hash-checked against `94d57a73c5e597dee32ab22df976cfecfbc8fc2e743a51e2f412dae5e13a2447` only. No candidate GLB, runtime capture, or demo changes.

## Rejected construction output

Early Boolean output retained near-zero-area triangles at coplanar roof and border joins; it was not staged. Welded/dissolved redundant edges on the same design and checked the saved topology. Smooth interpolation across long recess-adjacent n-gons produced triangular terminators in raking clay; the final outsole planes use hard face normals. No accessory, motion, or clearance repair variant was attempted.

## Rebuild from the repository root

Blender 4.5.16 and system Python with Pillow. The source hashes are pinned in `build.py`. Rebuild equivalence is checked on mesh snapshots, not on binary-identical Blender saves.

```sh
B=assets/characters/angler-locomotion/review/boot-design-01/sole-02
P=$(mktemp -d /tmp/opencode/angler-sole02.XXXXXX)
blender -b -t 6 --python-exit-code 1 --python "$B/build.py"
blender -b -t 6 --python-exit-code 1 --python "$B/check.py" -- --verify-only
blender -b -t 10 --python-exit-code 1 --python "$B/review.py" -- "$P"
python3 "$B/review.py" "$P"
```

Decision requested: the outsole shape and tread only. Deep-bend fit and runtime integration are not approved by this evidence.
