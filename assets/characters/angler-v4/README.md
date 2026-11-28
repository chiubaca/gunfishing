# The Angler · V4

[Matched concept and model views](comparison.jpg) · [Orthographic turnaround](turnaround.png) · [Detachable equipment](loadout.png)

`angler-v4.blend` is the editable T-pose source. The character faces −Y, with Z up and its origin between the soles. The packed colour atlas, Eevee materials, character rig and equipment rig are included. For a clean silhouette, the `08 • Detachable equipment` collection is initially hidden; enable it to inspect the net and rod.

The interactive [technique demo](technique-demo.html) is served by Vite from the repo root (`npm run dev`). On phones it opens with the character full-screen and a **Controls** button for the toggle panel.

`angler-v4.glb` is the skinned export. The hero has 17,507 triangles excluding equipment, a 30-bone skeleton and 22 weighted mesh groups. The separate rod has a six-bone rig. The mouth has `Reel effort` and `Victory grin` morph targets. No animation clips are included.

The front, side and back technical renders use the neutral bind pose. In the comparison sheet, the quarter and profile studies turn the head independently to match the concept's viewing angles.

**Export check:** `tools/check_angler_export.py` re-imports the GLB into an empty scene, checks weights, packed imagery and morphs, and poses the arm, leg and head to confirm that their meshes follow.
