# Tideglass acceptance

Accepted for the standalone and equipped Angler V4 loadouts. The existing V4 character files are unchanged. The equipped GLB opens in its right-hand hold without requiring animation playback.

## Visual review

| Prop criterion | Score | Evidence |
|---|---:|---|
| Silhouette and shape hierarchy | 27/30 | [Equipped profile](equipped-full.png) separates the rod from the body; the extreme [stress pose](rod-flex-comparison.png) shows short bends between straighter sections. |
| Function, scale and readability | 28/30 | [Front](equipped-grip.png) and [reverse grip](equipped-grip-reverse.png) show the fingers wrapped around the cork, the palm supporting it and the crank outside the knuckles. The smallest guides lose definition against the dark full-body backdrop. |
| Material and detail clarity | 18/20 | The [crank](rod-reel-front.png) and [reverse dial](rod-reel-back.png) read as different faces; the bright spool rims compete with the brass bezel at small sizes. |
| Style and colour | 18/20 | Teal separates from the vest; brass and cork pick up the character’s warm accents. The cork’s light rolls more softly than the stepped reel face. |

**91/100.** The full-body view and closeups support the static hold; no in-game scene, casting animation, or line simulation was evaluated.

## Runtime checks

`check_export.py` passed on Blender 4.5.16 with `--hand hand.R`. Both GLBs are self-contained. The 17,700-triangle rod uses 16 materials and the V4 six-bone rest rig. At test rotations of 0.36 rad (`flex.1`) and 0.70 rad (`crank`), the tip moved 1.009 units and the winding handle 0.084 units, respectively. Isolated comparison vertices did not move. A single near-zero-area Seafoam triangle was flagged in the standalone export with no visible effect.

The equipped export retains all 30 character joints, 22 skinned meshes, both working facial morphs and the original packed atlas. Rotating `hand.R` moved the rod with hand-relative transform drift below 0.000001. The approved hand placement was inspected visually rather than compared to a pre-existing numerical target.

| Validated file | SHA-256 |
|---|---|
| `tideglass-rod.glb` | `5b834b1c2a4a8b33de59ec1f9bec1a4b21fe8ee218e249be729e776764eb97e6` |
| `angler-tideglass-equipped.glb` | `ff6d2a153e49205dfc16d22507977a620c076e89ecee11ee72bc35020c39a83d` |
