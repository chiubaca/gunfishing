# Angler boots — primary shape 01

**For human silhouette review only.** [Isolated Blender source](angler-boot-primary-shape-01.blend) · [Checksums](SHA256SUMS) · [Measurements](measurements.json)

| Evidence | Exact pose and view |
| --- | --- |
| [Neutral orthos](neutral-orthos.png) | Bind/rest; top to bottom: front (pair), outer side (+X, isolated L), top (+Z, isolated L), front three-quarter (pair). Same cameras and clay per row. |
| [Neutral gameplay-distance](neutral-gameplay.png) | Full character in bind, front oblique, 41° vertical FOV. Blender framing approximation, not gameplay capture. |
| [Saved-source contact measurements](measurements.json) | Bind for both feet; Walk f18 at 24 fps for the single loaded-stance witness only. |

The left review column is the exact Sole 03 source with the padded boot cuff, toe cap, strap, buckle and heel loop hidden **for the renders only**; the old outsole's integral tread stays so the control sole is not edited. The gap under the sock in the stripped control is where its cuff was hidden. The right column uses the same visibility rules, with the old decorative objects hidden but retained in the separate saved candidate. The sock remains visible in leg-context views. No cuff, overlay, tread or fastening was added. The collar-like edge visible at close range is the thickness/return of the upper's opening, not a separate part.

## Design read

- The supplied Sole 03 profile reads as assembled shaft, toe and platform; floor-up shows long nearly parallel side rails and blocky ends. These are neutral-form issues, not joint deformation. The new mirrored uppers use a single continuous last from the low rounded-square toe through the falling instep and broad metatarsal area to the narrower oval ankle and upright rounded heel. The sole follows a newly authored closed outline with a waist, rounded heel, small chamfer and a tight buried junction, rather than trimming the old sole.
- On the [original 1536×1024 turnaround](../../../../../../concept%20art/angler-locomotion/angler-boot-design-turnaround-and-material-guide.jpg), compare the Side and Inner Side plates (roughly `x 850–1058` and `1304–1520`, `y 80–272`): note the low toe shoulder, slope up into the ankle, distinct heel counter and sole lifting under the middle. Compare the Back (`x 1100–1257`, same `y`) for the rounded counter and the modular Upper (`x 869–1062, y 792–919`) for the one-piece vamp-to-throat read. Ignore dressed-layer boundaries for this stage. There is no supplied orthographic top; the top view tests the brief's broad forefoot, inset waist and round heel, not an invented reference.
- The [shallow-raised fastening selection](../fastening-trials/neutral-context.png), middle A, is a future look constraint only. This candidate does not test or imply Run/Sprint clearance.

## Saved Blender measurements

All dimensions are in existing Blender units (BU). Overhang is measured in X at common world Y, from upper junction to widest sole wall on the same side; percentages use **local upper width**. Both mirrored feet give the same numbers to the precision shown:

| Section | Y | Upper width | Sole width | Medial overhang | Lateral overhang |
| --- | ---: | ---: | ---: | ---: | ---: |
| Forefoot | −.321 | .600 | .656 | .0281 / 4.7% | .0278 / 4.6% |
| Waist | .037 | .473 | .516 | .0229 / 4.8% | .0200 / 4.2% |
| Heel | .348 | .451 | .495 | .0226 / 5.0% | .0213 / 4.7% |

- **Envelope per foot:** stripped control `0.696 × 1.085 × .588`, candidate `.673 × 1.119 × .688` (width × length × total height). The new upper reaches into the sock so it fits without the hidden cuff; the decorated control was `.725` tall. Max outsole height `.201 → .177`; projected outsole area `.6903 → .5968 BU²` (−13.5%). The smoother outline is narrower and slightly longer, not a uniform reduction. Tip spring is `.024`, the sampled underside arch peaks `.048` above the bind plane, and the 32 skirt witnesses bury `.0240–.0241` below the sole deck.
- **Ground contact:** both feet retain the `.004` bind bearing plane and fore/aft bearing extents `Y −.587656 / .488664`; coplanar area per foot changes `.47655 → .39275 BU²` as the footprint and sole section change. At Walk f18, R heel and L forefoot still reach world `Z 0` within `3.2e−7 BU`, and support-edge Y matches control at `−.210620` R / `.037118` L. The exact contact positions/area are **not** all preserved: the tilted heel contact line is narrower (`.429 → .188 BU` in X), the toe contact line wider (`.341 → .387 BU`). These are geometric single-pose witnesses, not pressure, balance or foot-drift checks.
- **Topology per foot:** upper `514` vertices / `512` quads / `1,024` triangles; sole `264` vertices / `260` quads + `4` triangles / `524` triangles. Visible `1,548` triangles per foot (pair `3,096`) vs stripped control `1,344` (pair `2,688`); retained hidden trim `972` triangles per foot in both. Each changed mesh is a single closed outward-oriented component, with no degenerate triangles or detected triangle crossings between non-adjoining faces in bind.
- **Weights:** soles are rigid to their own `foot` bone. Upper's bottom/toe and lower counter follow `foot`; three 32-vertex rings blend toward `shin` (8%, 35%, 75% shin), and the throat and inset return are shin-led. Vertex sums match `1` within `3e−8`; provisional weights, not deformation approval. Bind BVH checks found no upper/leg or upper/cream-shorts-cuff crossings. Sock insertion intersects only the interior facing (65 R / 68 L triangle pairs), not the visible outer surface.

The saved candidate was reopened and checked in Blender 4.5.16; rerunning the build from the pinned source produced identical four-mesh snapshots. Saved-file snapshots match the control for protected nonboot mesh data and objects, actions/keys, rig and socket state, materials, packed atlas and checked scene settings. Boot object wrappers, transforms, material names and UV-layer identity remain; the rebuilt boot faces carry placeholder atlas samples pending UV/paint work. The locked Sole 03 file and unrelated worktree files were not changed. No export, playback sweep, runtime preview, or demo edit.

## Rejected intermediate

One diagnostic construction used flat terminal sole caps that shaded as a vertical block on the toe, and the vamp-to-ankle correspondence left a diagonal crease in side view. Its constant plan inset was also too prominent at the waist/heel (up to 7.4%). The staged shape closes the sole rails into shared tips, re-indexes and locally relaxes the vamp loops, and cuts the ledge closer through the waist and heel. The final side still has a soft instep shoulder; the three-quarter view may read more streamlined than the concept's dressed chunky boot. Evaluate that deliberately before adding layers.

## Reproduce

From repository root, with Blender 4.5.16 and system Python/Pillow:

```sh
B=assets/characters/angler-locomotion/review/boot-design-01/primary-shape-01
P=$(mktemp -d /tmp/opencode/primary-shape-01.XXXXXX)
blender -b -t 5 --python-exit-code 1 --python "$B/stage.py" -- stage
blender -b -t 8 --python-exit-code 1 --python "$B/stage.py" -- render "$P"
python3 "$B/stage.py" sheets "$P"
```

`SHA256SUMS` identifies the delivered artifact set; a rebuilt Blender container can have a different binary hash. Use the four-mesh snapshot digest in `measurements.json` to compare reproductions.

**Decision requested:** approve the continuous last and narrower sole silhouette in top, side and whole-character views, or specify whether to keep more forefoot bulk or heel width before authoring detail or testing motion.
