# Boot flex 01 · approved rough direction

User approved **boot cuff and upper weights, plus local ankle loops if
needed, with shorts hem, skeleton and animation unchanged**. The goal is a
boot that bends with the leg, not just fewer protruding pixels. Supplied
revision evidence (shows the problem, not an approved solution):
`concept art/angler-locomotion/right-ankle-walk-run-boot-flex-comparison.jpg`,
original JPEG archived unchanged in local LFS commit `8d85c44`.
Technique reference: https://chatgpt.com/share/6b111377-5840-83eb-b4e5-bcb64ea153c1 .

Start from `../rough-01/candidate/angler-locomotion-rough.{blend,glb}`
(GLB `9485979dc7ff4356b282561756d71e045f4bf55fa4a78fa3861788c9980c083b`).
`../ankle-01/candidate/angler-ankle-01.glb` was rejected; use it for
comparison, not as the base. The accepted locomotion and Minnow controls
remain read-only. Candidate: `candidate/angler-boot-flex-01.{blend,glb}`.
Work on both cuffs and uppers with the existing shin and foot joints. Lock
toe box, sole, resting profile, palette, UV appearance and chunky volume;
match weighting at adjoining boundaries. No ankle-pivot relocation, sock,
shin or roll edits, new bones, morphs, clip edits, or runtime changes.
Try existing loops first; a localized subdivision is approved only if an
identified lack of bend geometry calls for it.

Measure the actual ankle range. Test forward/back flex on each side, at
matched front/rear/side/three-quarter views, plus extreme native poses.
Test Walk→Run at 0/25/50/75/100% blend and the actual 1× input sequence
from `../rough-01/gameplay/README.md`. Pay particular attention to t314–320
(supplied comparison), t519 (opening), t606–610 and t628 (fold/other
side). Show leather bending with the shin while the sole stays rigid;
inspect cuff volume, sock coverage, exterior wall pokes versus normal
insertion, and any change in exposure of the locked roll. Verify stable
export, materials, rig/clips, identical posed soles and Cast +1.250 s.
Human decision: does the flex now read naturally, or retain Rough 01?
No promotion or polish before review.

**First rough result: B is a diagnostic, not a replacement.** In the
[matched views](candidate/gameplay-full-body.jpg) its shin-led rim clears
the marked sock poke at t316 while the soles/toes remain fixed relative to
the feet. The [native Sprint stress poses](candidate/native-rom.jpg) reveal
a separate hard failure the archived input sequence misses: the back-of-heel
edge 214–215 collapses from 0.04220 to 0.00218 units (R f4 / L f10), with
three new pairs of crossing triangles on each side. Stop the weight-only
workstream; retain the control. No loops have been added. The next visual
decision is whether B's broader cuff bend is the right target **apart from**
the failed heel. If yes, prioritize these two poses for a coordinator-led
local topology study within the already authorized loop scope. A simple
subdivision carrying the same weights is not a demonstrated fix.

**Independent motion read (stills, not a 1× viewing verdict):** B is easier
to read as one bending boot at t316, and retains a seated collar and cream
band at t519. Its tallest forward fold at t608 looks wedge-like, although
the cuff still meets the vamp. The lifted L cuff is mostly occluded at t628.
This forward-fold silhouette issue is distinct from the bilateral Sprint
self-intersection behind the heel. The reviewer's scoped scores were
25/30 mechanical plausibility (t608 hinge), 28/30 sampled arc (narrow turn
t318–320), 21/25 pose clarity (t608 taper), 13/15 silhouette (t608/t628);
not a loop, continuous-motion, or technical pass.

**Rough checkpoint delivered, not approved.** The [matched player](gameplay/index.html)
uses the two original 20.2 s recordings; [verification](gameplay/README.md)
confirms 26 input events, 1,212 identical state/sole-probe rows and Cast
+1.250 s in both entries. Playback at 1× was verified, not a technical pass
for the unsampled extreme bend. Present B's bend direction only, with
native Sprint f4 R/f10 L shown separately. No promotion; await the user's
direction on the cuff before further dependent work.
