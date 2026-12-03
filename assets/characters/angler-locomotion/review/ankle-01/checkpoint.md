# Ankle 01 — coupled sock and covered shin

**Approved scope:** “Proceed with ankle repair.” Address the sock breaking
through the boot upper without uncovering bare shin. No shorts-hem repair.
Use the reviewed Rough 01, not a rejected trial, as the editable source and
runtime control: `../rough-01/candidate/angler-locomotion-rough.blend` and
`../rough-01/candidate/angler-locomotion-rough.glb` (SHA-256
`9485979dc7ff4356b282561756d71e045f4bf55fa4a78fa3861788c9980c083b`).
Reserve `candidate/angler-ankle-01.{blend,glb}` for the review pair.

**Construction decision:** fit the two hidden surfaces together. The lower
sock and the shin beneath it must deform into the same boot volume, leaving
skin inside the sock and both inside the boot below the collar. Use localized
weights or taper on the covered insertion only; pin the visible shin contour
and exposed top of the sock. No global leg shrink, face deletion, transparency
or camera masking. Leave boot, roll, materials, UVs, skeleton, animations,
fishing assets and runtime unchanged. Test the equivalent ankle on both
sides. If the covered region isn't sufficient, stop and show why.

**Evidence and decision:** compare against `../garment-01/candidate/A-t0316.jpg`
and `../rough-02/boot-diagnosis/t0316-r-sock-upper.jpg` in the same gameplay
camera and side detail. At t316 (5.267 s) and t318 test both the sock/upper and
sock/cuff interfaces AND exposed skin. Recheck t606 (skin witness on the rejected
trial), t628 (opposite swing), settled Idle and the full bilateral locomotion
trace. Identify exterior patches separately from normal covered insertion;
check both new gaps and loss of visible sock coverage. Keep the known outer
shorts-roll crossing at t608 separate; don't claim that it is repaired.

Use the same Riverside 1× input sequence: Idle, starts/stops, Walk↔Run, Sprint
entry/recovery, Idle/sideways Walk→Cast and cancels. Check actual candidate
rig, boot and sole parity, known handoffs and Cast +1.250 s. Compare the
ankle in motion and at both diagnostic views. User decision: keep the local
repair or retain the control. No automatic promotion or polish.

### Candidate under review

Runtime SHA-256: `b05f62be6e6bc3774f65ff02f7ad712065f75c7e0e7a0c7e98258a5d11ac0b23`.
The [marked Walk→Run views](candidate/walk-run-witnesses.jpg) show leather
instead of a cream patch at the outer ankle; the [Run views](candidate/run-witnesses.jpg)
show why this is not a general boot-clipping fix. The deep fold has less
visible sock and the unchanged outer shorts roll shows through more often.
At t316 a small strip of background becomes visible between silhouettes;
this is not an opened mesh edge. The builder reports no sock or shin crossing
of the **upper** on the 1,020 sampled locomotion ticks, not perfect containment
by the **cuff**. Frozen-foot and release parity are in the [candidate record](candidate/README.md).
No further geometry changes pending visual decision; independent reviewer
checks were interrupted by a usage limit and resumed on request.

**Independent art review (stills):** 24/25 silhouette (small projection notch
at t316/t519), 30/30 identity, 22/25 outfit (cream band thins on either side;
existing roll crowds boot at t606/t608), 20/20 style/colour. At gameplay size
the marked limb reads as tucked rather than detached, and at t0/t870 the
resting sock band is continuous. Reviewer recommends retaining the ankle
repair **if** the notch or roll does not flash distractingly at 1×. This
review did not establish continuous-playback quality or technical signoff.

**Independent export result:** [exact-delta check](validation/byte-check.log)
passed on the pinned GLBs. The changed rows map uniquely to the distal sock
and shin rings on both sides (64 source vertices). All 1,008 changed bytes
are positions or joint indices there. All boot/sole rows, index buffers,
atlas, rig and four animation payloads are identical. This verifies edit
scope, not perceptual acceptance of the thinner fold or exposed roll.

**Gameplay checkpoint ready:** [synchronized comparison](gameplay/index.html);
see [viewer and input checks](gameplay/README.md). Runtime parity passed for
1,212 replay ticks, including the two Cast releases at +1.250 s. Browser
playback was verified for the full 20.2 s at 1×; visual judgments use matched
frames and side details, not a human end-to-end pass. Bookmarks: 5.1 s for
the repaired poke, 8.5 s for the projection notch (exact odd tick t519 is on
the still sheet), and 10.0 s for the fold/roll tradeoff. Recommend the ankle
delta alone, pending user approval at game speed. Rough 01 remains locked;
no approval for the unchanged shorts hem or integration is recorded.

**Human checkpoint: returned for revision.** The user did not accept Ankle
01. The [shared recommendations](https://chatgpt.com/share/6b111377-5840-83eb-b4e5-bcb64ea153c1)
call for deformation of the boot itself, not another retraction of the sock
inside a rigid shaft. Rough 01 stays the control; Ankle 01 is a rejected
comparison. Proposed next scope: inspect pivot/topology; try cuff/upper
shin-to-foot weights with sole/toe pinned; local flex loops only if needed.
Compare isolated bilateral bend and Walk→Run blend sweeps as well as the
existing input replay. No approved deletion of hidden body, new rig,
driver/morph contract, or broader garment changes. The shared text was
read; its uploaded reference image is not yet available as original file
bytes in the repo. Await original/reference intake and scope confirmation
before assigning modeling.
