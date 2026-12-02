# Minnow fit v4 — static review handoff

One candidate at frame 1 and the existing 23.53° crank position. No animation, runtime build, styling, or likeness score.

- [Approved reference crop + V3/V4](reference-comparison.png): the two model panels use the same saved V3 camera and the same crop/scale transform. The artwork is cropped without retouching or resizing; the approximate artwork-to-model scale uses the apparent cork diameter, not an assumed camera match.
- [Paired hand studies](matched-isolations.png): V3 underside, overhand, left pad and left dorsal cameras, plus a fixed reverse camera to expose the right distal ends. [Paired front / side / top](matched-orthos.png) use the saved actor-relative orthos.
- [Paired combined / gameplay / crank-side distance](contact-sheet-fit.png): the [complementary both-hands angle](both-hands.png) exposes the winding knob between the pads and the right curl in the same image. Both full-figure cameras use **155.85 px/BU** in their full-resolution images. The saved reference direction still hides most of the left pinch behind the housing.
- [Candidate blend](../../source/fit-v4/minnow-fit-v4.blend) · [Full numerical evidence](measurements.json)

## Evaluated comparison

All lengths are Blender units (BU). Signed gaps sample the evaluated triangles against the actual fitted cork or knob, not the bone, pivot, or a substitute collider. Negative is inside; the primary contact checks use 20 barycentric subdivisions per source triangle.

| Check | V3 → V4 |
| --- | --- |
| Left index / thumb signed knob contact | −0.00083 / −0.00329 → **−0.00027 / −0.00329**. Contact radial separation **156.0° → 159.7°**; V4 contact-normal dot −0.911. |
| Right grip position | Palm center **+0.120** at its shaft station; all four V4 pad centers **0.044–0.047 below** their shaft stations. Reel housing and spool **0.207 / 0.216 below**, unchanged. |
| Right cork contact, index–pinky | V3 −0.0033, −0.0037, −0.0045, +0.0063 → V4 **−0.0067, −0.0056, −0.0054, −0.0016**. The right thumb and palm retain their shallow contacts. |
| Right distal turn, index–pinky | Incoming-to-terminal segment turn **0–3° → 102°, 105°, 97°, 85°**. Pad centerline azimuth travel around the cork goes **87°, 98°, 96°, 75° → 121°, 145°, 131°, 90°**. |
| Right extension past reel side of cork | Index–pinky **0.105 / 0.148 / 0.120 / 0.073 → 0.062 / 0.061 / 0.064 / 0.051**. End caps are still outside the cork by **0.012–0.035** sampled clearance; the reverse view shows the return rather than tips hidden inside the grip. |
| Left free digits | Middle/ring/pinky terminal-ring distance to wrist **0.399 / 0.365 / 0.317 → 0.177 / 0.170 / 0.173**. Maximum palmar drop of their exposed geometry **0.373 / 0.340 / 0.276 → 0.255 / 0.243 / 0.209**. Across-palm pad-center span essentially unchanged (**0.149 → 0.149**); compactness comes from folding, not squeezing the fingers together. |
| Left wrist line | Forearm-to-hand axis break **22.12° → 19.10°**, same global palm approach and wrist position to evaluation precision. |

No unintended equipment/character crossings, no inter-hand or exposed pad-to-pad crossings, no pad self-crossings, and no new within-hand or left-arm-to-body object pairs in the evaluated triangle tests. Free digit or sleeve to mechanism minimum sampled clearance **0.0105 BU**; original right gauntlet-to-cork clearance **0.00031 BU**. The layer overlaps where the original sleeves, palm, cuff and outfit meet are not a blanket clearance claim: clothing has pre-existing intersections and some triangle counts change with the elbow turn (for example left gauntlet vs. existing vest ornament, 20 → 37 pairs). This is a static sampled surface test, not a continuous clearance or containment proof.

## Corrective and invariants

Eight tip mesh datablocks are private single-user copies; object names and rig links are unchanged. All have unchanged `Basis` and one relative key, `Minnow fit v4 | static curl` at `1.0`. Set these eight key values to `0.0` to recover the uncorrected shapes under the candidate's arm pose; reopen/zero-key evaluation matched the separately captured pose-only state exactly. Only `upper_arm.L`, `forearm.L` and `hand.L` pose channels may differ: a small elbow-pole change and forearm roll, with the wrist placement and hand orientation held. To recover the original entire pose and read, open untouched V3.

The sweeps reallocate span between existing rings; they do not change total pad centerline length, ring cross-section size, the sleeve, or the pad base ring (verified within **1.2e−6 BU** of V3). The pad walls do change: local edge ratios **0.35–3.17×**, triangle areas **0.35–3.19×** and maximum evaluated vertex displacement **0.244 BU**. Those limits reflect the four-ring topology and the shifted knuckle station, not an animation-ready deformation. Some creases still read angular in clay. No mesh topology, weights, UV, material slot, or rig rest changes; 30 bones, same socket and offset matrices, unchanged equipped rod geometry and world pose, zero Actions and zero animated object/mesh/rig/scene/shape-key IDs checked. Save/reopen changed analyzed vertex positions by **0.0 BU**.

## Independent test setup

- Open `source/fit-v4/minnow-fit-v4.blend`, scene `02 | Angler static fit`. Rig: `Angler | skeleton`; shared socket: `Rod | grip socket` (bone-parented to `hand.R`). The equipped origin/basis is the unchanged `Minnow | fit-v3 attachment offset`, not the editable display rod.
- Use the equipped descendants `Cork profile proxy.001`, `Single winding knob.001`, `Reel housing.001` and `Spool | stepped flange.001`. The pads of interest are `Digit 0 • tip.001` (left index), `Thumb • exposed tip.001` (left thumb), `Digit 1 • tip.001` through `Digit 3 • tip.001` (left free digits) and `Digit 0 • tip` through `Digit 3 • tip` (right index through pinky). Corrective mesh datablocks append ` | fit-v4 private mesh` to the eight digit tip object names. Nearby glove sleeves and thumbs have no new keys.
- Blender world is +Z up; the actor faces −Y. In equipped rod space **+Z points to the tip**, **+X toward the underslung reel**, **+Y toward the winding/crank side**. Spool axis is rod +Z; crank/knob axis is rod +Y. Knob center `(0.351, 0.245, 0.505)` BU; crank axis goes through `(0.270, 0, 0.319)` BU; 23.53° is measured from rod +Z toward +X. Measure height at the same axial station by projecting world-up into the rod XY plane; rod +X alone is not vertical.

From the repository root with Blender 4.5 and system Python/Pillow:

```sh
blender -b --factory-startup -t 6 --python-exit-code 1 \
  --python assets/props/minnow-rod/source/fit-v4/build_fit.py

# Read-only: reopen and re-evaluate the existing saved candidate
blender -b --factory-startup -t 6 --python-exit-code 1 \
  --python assets/props/minnow-rod/source/fit-v4/build_fit.py -- --verify
```

The build reuses the saved V3 camera matrices, authoring helpers and exact source scene without regenerating V3. Its hashes cover the input blend, scripts, pose JSON and V3 review files. It records 19 passing static checks in `measurements.json`; these do not substitute for independent artwork scoring or approval. A second rebuild reproduced all 16 PNGs and `measurements.json` byte for byte. The `.blend` was checked by reopening and comparing evaluated geometry and contracts, not by byte comparison.
