# Garment-only trial · user approved study, not integration

Freeze motion from `assets/characters/angler-locomotion/review/rough-01/candidate/angler-locomotion-rough.{blend,glb}`
(GLB `9485979dc7ff4356b282561756d71e045f4bf55fa4a78fa3861788c9980c083b`).
The rough-02 staged pair is identical. Keep accepted locomotion and Minnow
assets, and both previous rough directories, untouched.

**Decision:** are the two localized garment repairs separately worth keeping
in motion? The user approved testing lower-sock weighting and inside-edge
clearance of the turned shorts hem, not a global outfit, animation, joint,
boot, rest-pose, or runtime change. Work on a separate candidate at
`assets/characters/angler-locomotion/review/garment-01/candidate/angler-garment-01.{blend,glb}`.
Do not change UVs, atlas, palette, normals outside edited geometry,
other garment regions, or boot shape. No fishing model edits.

Use the confirmed rough-02 evidence:
`assets/characters/angler-locomotion/review/rough-02/boot-diagnosis/{t0316-r-sock-upper.jpg,t0608-r-roll-collar.jpg,README.md}`
and `assets/characters/angler-locomotion/review/rough-02/candidate/swing-ab.jpg`.
The first patch is the short cream sock breaking through the outer ankle
at 5.267 s (Walk→Run); the other is the rolled shorts hem breaking through
the cuff at 10.133 s (Run). Hidden insertion above the rim is not a defect.
Compare the same camera and input times, around each marked frame and on
the opposite side. Reject chases that flatten the visible roll, pull down
the sock top, expose holes, or merely hide a crossing from one camera.

Use the locked 20.2-second Riverside schedule with Idle, starts/stops,
Walk↔Run, Sprint entry/recovery, Idle and sideways Walk→Cast and cancels.
Check exact animation/rig parity, actual skinned sole trajectories and
unchanged Cast release at +1.250 s; this pass does not claim to repair the
known transitions. Show matched gameplay and side views for each retained
change before approval. If fixing one part would need edits outside that
part's boundary, keep its control and report the decision separately.

**Result: neither change retained.** At t0316 the full lower-ring transfer
exposes shin skin; the smaller transfer moves visible sock onto the cuff.
At t0608 the crossing is on the exterior roll, not on the edited inside
edge. See [sock trials](candidate/A-t0316.jpg), [hem trial](candidate/B-t0608.jpg)
and [trial details](candidate/README.md). Stop lower-sock-only and
inner-edge-only work. No third retry; no new model for acceptance. The
staged pair is identical to rough 01, including its unresolved defects.
Any coupled ankle insertion or exterior turned-band study needs an explicit
new scope decision; do not change running motion or fishing to mask these.
