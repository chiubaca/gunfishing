# Angler full-body locomotion refinement

**Direction approved for the first rough pass.** Keep the Angler V4 identity, proportions, outfit and cel-shaded look. Refine how the whole character carries weight and moves through **Idle, Walk, Run and Sprint**, starting with a quiet, alert Idle. Start with pose, timing and playback; consider a local weight or mesh adjustment only where the evidence points to deformation rather than a pose or transition. The user approved this direction and asked to begin in a new coordinator session. The rough candidate still needs approval before polish.

## Accepted baseline

- [Locomotion source](../source/angler-locomotion.blend), [current GLB](../export/angler-locomotion.glb), and [asset manifest](../manifest.json). Compare the [Walk cycle](../preview/casual-walk.mp4), [Run and Sprint](../preview/run-and-sprint.mp4), and [Walk pose sheet](../preview/walk-poses.jpg).
- The [movement demo](../../../../demos/angler-locomotion/movement-demo.html) uses in-place gaits with nominal travel speeds of **1.782 / 4.20 / 8.478 units/s** for Walk, Run and Sprint. Its idle is a held Walk pose. Use the current camera, speeds and controls as the comparison baseline.
- The [Walk review](walk-review.md) records **91/100** from both reviewers and notes boot overlap in projection around f13 and the less readable second landing at f17. The [existing validator](../../../../tools/check_angler_walk.py) was rerun: **0.0001 units** maximum longitudinal drift per sampled Walk frame for each boot, and all three GLB loop endpoint checks passed. It does not measure Run or Sprint support drift, intersections, or blended transitions.
- The [fishing export](../../angler-minnow-fishing/export/runtime-v2/angler-minnow-fishing.glb) shares 30 joint names, joint parent relationships and inverse bind matrices with the locomotion export (matrix components match within `1e-6`). Locomotion also animates `belt_cloth`, absent from the fishing export. This is an inventory check. Before proposing a shared runtime rig, play one existing Walk cycle on the intended rig and check binding, facing, foot contact and the belt cloth. Keep both accepted exports as controls.

## Movement direction

| Clip | How it should read |
|---|---|
| **Idle** | Author a quiet, alert stance with subtle breathing and a comfortable hand rest. Keep both boots grounded and the loop unobtrusive. |
| **Walk** | Keep the easy cadence and heel-to-toe weight transfer. Improve boot separation during passing and hand clearance near the satchel and shorts. |
| **Run** | Give the hips a clear drive, with stronger arm counter-swing and an easy-to-read landing. Check the right and left contacts at demo speed. |
| **Sprint** | Make the burst read through a stronger forward lean, sharper arm drive and clean swing-foot lift. Check the entry and recovery as well as the loop. |

## Evidence and approval

1. **Locate the clipping on the current asset.** Capture the same movement at 1× in the gameplay camera and use a side or rear angle for diagnosis. Mark the clip, frame or input transition, and the surfaces involved. Look first at hands against the satchel, cuffs and shorts; boots against each other and the floor. Separate screen overlap, existing construction joins, mesh penetration, and skating from pace or blending. Prioritize what players can see.
2. **Show one rough before/after in the existing demo.** After direction approval, stage a separate candidate and compare starts and stops, Walk ↔ Run, Run → Sprint, and Sprint recovery with hands and boots in frame. Use a ground marker or sole tracking to measure support drift at the actual travel speed. Keep Walk at least as stable on the same measurement window, establish equivalent measurements for Run and Sprint, and recheck loops and between-key contact on the rough GLB. Keep a close-up for the worst hand and boot cases. Approve feel and silhouette before polish.
3. **Verify the exact candidate at signoff.** Check that the authored Idle and all three gaits load, bind, and play at the agreed speed. Recheck movement and fishing entry/exit in the Riverside Field Trial under actual input, including the existing **1.25 s** Cast cue. A smooth fishing entry is a separate motion decision; the locomotion round should keep the known snap from worsening. Record the final files, measurements, accepted limitations and user approval.

**Ownership:** The coordinator owns scope, checkpoints and integration signoff. The Blender worker owns the candidate source and captures; the animation reviewer judges feel and gameplay readability; the export and demo checkers verify contact parity and player-driven transitions.
