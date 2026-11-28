# Tideglass · Angler fishing rod

A swappable light-tackle rod for [Angler V4](../../characters/angler-v4/README.md). The visual signature is a sea-glass teal reel with a brass tide-dial face, against a dark tapered blank and a warm cork grip. Broad colour breaks, readable line guides and a single crank knob should carry the design at character scale.

| Open | Use |
|---|---|
| [Equipped Angler GLB](export/angler-tideglass-equipped.glb) | Character with the rod attached to the right hand. |
| [Standalone rod GLB](export/tideglass-rod.glb) | Swappable equipment, with the grip socket at the origin. |
| [Editable rod in Blender](source/tideglass-rod.blend) | Adjust the mesh, materials or flex rig. |
| [Rod profile](review/rod-hero.png) · [winding side](review/rod-reel-front.png) · [reverse side](review/rod-reel-back.png) | Full silhouette and matched reel details. |
| [Equipped view](review/equipped-full.png) · [hand fit](review/equipped-grip.png) · [flex study](review/rod-flex-comparison.png) | Character scale, hand contact and range of bend. |

The rod is 3.55 Blender units long. Pose `flex.1` through `flex.4` from base to tip or turn `crank` around its local Y axis to wind the handle. The grip and spool housing stay fixed. Seven open guides are modeled; no fishing line or hook is included. If you add a line, check clearance between the fifth and sixth guides at extreme bends.

## Build contract

- New equipment only: do not replace the accepted character or its original equipment. Use the V4 rod as the scale and rig reference: roughly 3.54 Blender units from butt to tip; socket at the palm, local +Z toward the tip, reel on +X with its axle along Y. Blender Z-up; GLB Y-up.
- Standalone hierarchy: `Rod | grip socket` at the origin → `Rod | casting rig` → `Rod and reel | skinned`. Retain the V4 bone names and rest transforms (`grip`, `flex.1`–`flex.4`, `crank`). The grip must stay rigid while the pole bends; only the winding handle should turn on the crank bone.
- Deliver editable Blender source, a prop-only runtime GLB and a separate equipped Angler GLB. The equipped copy should hold the rod in a fishing-ready pose with hand attachment, not leave it floating beside the character. Do not include loose hooks, a simulated line, a cast clip or a web demo.
- Inspect the complete silhouette, both sides of the reel, flex and hand fit. Validate the re-imported standalone skin and equipped hand attachment; preserve the accepted V4 files.

## Rebuild and check

Run from the repository root with Blender 4.5. The first two commands regenerate the asset files, so checkpoint edited `.blend`, `.glb` and review files before running them. The last command is read-only.

```sh
A=assets/props/tideglass-rod
blender -b -t 6 --python-exit-code 1 --python "$A/source/build_tideglass_rod.py"
blender -b -t 4 --python-exit-code 1 --python "$A/source/equip-tideglass.py" -- --rod "$A/source/tideglass-rod.blend"
blender -b --factory-startup --python-exit-code 1 --python "$A/review/check_export.py" -- "$A/export/tideglass-rod.glb" "$A/export/angler-tideglass-equipped.glb" --hand hand.R
```
