# Retrospective 01 — Minnow rod and equipped Angler fishing

**Retrospective session:** `ses_dca3c9115ffd4VSnYw2S2Rkexw` · report message `msg_235c8bb73001vmn6sJJEP1BEpO`

**Reviewed round:** `ses_ddddee6afffewqUgP1rGKF7irz` · delivery commit `3482923`

## Outcome

The Minnow rod kept its recognizable profile, cork grip, and blue spool at gameplay distance. The approved standalone rod and equipped Angler GLBs shipped with Cast, Reel, and Pull in the Riverside Field Trial. The [asset signoff](runtime-v2/SIGNOFF.md) and [browser QA](../../../../demos/angler-locomotion/review/fishing-v1/README.md) tied the delivered files to the exact export served by the demo. Tideglass and its clips were preserved.

- **Fit and motion:** The revised grip improved from **71 to 84/100** on the likeness review, below the requested **>90** but explicitly accepted as the motion starting point. Reel corrected the palm-up downstroke; Pull gained a full-hand wrap under load; Cast’s free arm read as attached after correction. The sharp rod-side elbow at f41–43 and Pull sleeve–hood overlap remained accepted limitations.
- **Export and gameplay:** The styled rod scored **90/100** and used **1,953 triangles**. Exact-file checks preserved the **+1.25 s Cast release** and the Reel seam. The equipped GLB was **18.68 MB**; validation reported **0 errors and 128 warnings**. Browser QA verified catches, misses, cancel, reset, and return to movement with keyboard and emulated touch. At phone size, the bite beacon obscured part of the prompt and the HUD covered some of the rod. Physical-device performance was not verified.
- **Biggest player-facing miss:** Entering Cast snaps the Angler onto the mark, turns them, and swaps to the equipped model in one frame. This showed up in demo integration, not in the individual clip review.

## Rework and cost

Grip and load-bearing motion earned their iterations: valid sampled hand contact did not guarantee the Reel downstroke looked right or that Pull read as a firm grasp. The lowest-return loop was the right elbow: six associated sessions used **608k uncached input and 11.52M cache reads**, and the original elbow was retained. Some of that work usefully ruled out seam and rod-motion regressions. A gameplay-distance comparison against the left-arm-only fix could have ended the loop sooner.

Independent checks earned their cost. Between-key sampling caught hand drift, the validator caught conflicting material extensions, and the browser caught disappearing eyes and hair. The later Cast-entry snap needed a real gameplay transition test, not another isolated clip review.

OpenCode recorded **10.00M uncached input, 205.16M cache reads, 1.063M output, and 248k reasoning**, with no cache writes, across one coordinator and **57 child sessions**, including five quota failures. Recorded cost was **$0**; actual billing was unknown. Concept to asset signoff took **51 h 40 min**; concept to final gameplay note took **91 h 26 min**, including approval and quota-related waits.

## What to carry forward

1. **Pilot first: test activity transitions at rough motion.** Show standing → Cast and sideways Walk → Cast at 1× under player input before polish. Protect the planted boot, hand-to-grip contact, and +1.25 s release. Test a representative locomotion clip on the intended fishing rig before choosing a shared rig or a matched model swap.
2. **Require visible improvement before repeating a local correction.** Compare one scoped trial against the accepted control at gameplay distance. Keep the control when the result is visually negligible or breaks protected behavior; reopen only with new evidence or explicit user priority.
3. **Run a rough equipped-export preflight.** Check validation, between-key contact, and posed browser culling before styling signoff. Retain the final independent exact-byte audit.

The first retrospective’s follow-up applied the rough-motion comparison and stop rule to the shared workflow and recorded the next Angler scope in the [locomotion refinement brief](../../../characters/angler-locomotion/review/refinement-brief.md). That follow-up led to the round covered in [Retrospective 02](../../../characters/angler-locomotion/review/retrospective-02.md).
