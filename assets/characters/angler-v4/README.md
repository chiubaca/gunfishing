# The Angler · V4

[Matched concept and model views](review/comparison.jpg) · [Orthographic turnaround](review/turnaround.png) · [Detachable equipment](review/loadout.png) · [Review notes](review/review.md)

See [Angler art and technique notes](ART-NOTES.md) for this asset's palette, proportions, and implementation details.

[Editable T-pose source](source/angler-v4.blend): the character faces −Y, with Z up and its origin between the soles. The packed colour atlas, Eevee materials, character rig and equipment rig are included. The [standalone atlas PNG](textures/angler-v4-atlas.png) is an exact copy of the packed image. For a clean silhouette, the `08 • Detachable equipment` collection is initially hidden; enable it to inspect the net and rod.

The interactive [technique demo](../../../demos/angler-v4/technique-demo.html) is served by Vite from the repo root (`npm run dev`). On phones it opens with the character full-screen and a **Controls** button for the toggle panel.

The [skinned GLB export](export/angler-v4.glb) has 17,507 hero triangles excluding equipment, a 30-bone skeleton and 22 weighted mesh groups. The separate rod has a six-bone rig. The mouth has `Reel effort` and `Victory grin` morph targets. No animation clips are included.

The front, side and back technical renders use the neutral bind pose. In the comparison sheet, the quarter and profile studies turn the head independently to match the concept's viewing angles.

**Export check:** `tools/check_angler_export.py` re-imports the GLB into an empty scene, checks weights, packed imagery and morphs, and poses the arm, leg and head to confirm that their meshes follow.

**Delivery:** The [original delivery ZIP](delivery/angler-v4-delivery.zip) retains its as-shipped internal layout. The [manifest](manifest.json) and [checksums](checksums.sha256) describe the files in this directory. Regenerate them from the repo root with `python3 tools/write_asset_manifests.py`; verify the checksums from this directory with `sha256sum -c checksums.sha256`.
