# Rough 02 · approved follow-up, not release approval

The user approved a second pose-only rough: retain the Walk hand clearances
and Run/Sprint support work from rough 01; keep the two-boot Idle direction,
test a slightly forward left forearm and a small grounded stance adjustment
for the Run stop/start. Additional feedback: the leg appears to go through
the boot. Inspect the displayed version before choosing a correction. No
side, frame or clip was specified. This is **not** the previously diagnosed
opposite-boot projection or outsole/floor issue.

**Start from the candidate the user saw**, not a fresh export:
`assets/characters/angler-locomotion/review/rough-01/candidate/angler-locomotion-rough.blend`
and `assets/characters/angler-locomotion/review/rough-01/candidate/angler-locomotion-rough.glb`
(GLB SHA-256 `9485979dc7ff4356b282561756d71e045f4bf55fa4a78fa3861788c9980c083b`).
Use `assets/characters/angler-locomotion/review/rough-01/gameplay/{baseline,candidate}.webm`
and the sibling 60 Hz samples and frame index. Retain the accepted locomotion
and runtime-v2 Minnow controls listed in `../rough-01/checkpoint.md`.

**Leg diagnostic:** examine both same-side lower legs against the rim, shaft
and vamp of their own boot. Distinguish exposed skin *outside* the boot shell
from skin visible normally through the opening, concealed insertion,
intentional trim/upper overlaps, and a far limb seen in projection. Identify
the side, surface, pose, input time and whether the control already does it.
Prefer the gameplay view first and one diagnostic angle of the same pose.
Don't hide it by widening the gait or moving the planted sole.

**Reserved candidate paths, not yet built:**
`assets/characters/angler-locomotion/review/rough-02/candidate/angler-locomotion-rough-02.{blend,glb}`.
Keep the first rough intact. Reuse the same normal-speed sequence: Idle,
starts/stops, Walk ↔ Run, Sprint entry/recovery, Idle and sideways Walk → Cast
and cancels. Protect Walk's loaded soles, Run/Sprint corrected support,
hand/outfit clearance, Idle plants, and Cast +1.250 s. Compare the new Idle
to both earlier versions at the Run stop and the left-hand Cast switch.
If resolving leg exposure requires mesh, weight, rig or boot construction
changes, present the diagnosis and a specific decision before implementation.
Return a matched rough for approval before polish.

**Diagnostic finding (not a fix):** the [same-pose evidence](boot-diagnosis/README.md)
confirms two visible cloth crossings on the right swing leg in both the
accepted and rough-01 exports: [outer sock through the ankle upper at
5.267 s](boot-diagnosis/t0316-r-sock-upper.jpg) and [trouser roll through
the outer boot cuff at 10.133 s](boot-diagnosis/t0608-r-roll-collar.jpg).
No bare-skin crossing was verified in this replay. A knee-direction test
that left the soles fixed did not clear either crossing. Confirm whether
these are the user's target; propose a swing-only pose trial before any
separate decision about garment construction. No candidate revision made.

**Approved to proceed:** the user confirmed both marked frames and the
swing-only pose trial on the reviewed character. This is in addition to
the approved Idle forearm/stance follow-up, not permission to alter cloth,
skin weights, boots, rig, turn/blend logic or Minnow. Judge the new result
against rough 01 at exactly t0316/t0608 and against the accepted control
at the Run stop/start and Idle→Cast handoff. Keep failed local variants out
of the proposed candidate and report any need for a broader repair.

**Coordinator decision after trials: hold, not a new rough for approval.**
The [two swing trials](candidate/swing-ab.jpg) cleared the t316 sock
crossing but failed to clear the t608 trouser roll without compromising
Run-start sole height. The [stance trial](candidate/stance-ab.jpg) worsened
the first Walk step; the forward Idle arm introduced a [new gauntlet/flap
crossing](candidate/idle-case-detail.jpg). Stop these pose workstreams rather
than requesting another pass on the same checks. The staged pair is identical
to rough 01, so its reviewed gameplay and export evidence apply; a duplicate
movie would not show a revision. No polish, promotion, or fishing change.

Next decision for the user: authorize an isolated garment-only trial holding
all motion fixed? First test localized lower-sock weights against the boot
upper; separately study clearance of the trouser roll against the collar.
Retain either change only on matched, visible improvement without a new
garment seam, silhouette change or support regression. Do not include
transition changes in that authorization.
