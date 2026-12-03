# Retrospective 02 — Angler locomotion and boot deformation

**Round:** OpenCode session `ses_dca0b0e46ffevUvttjArnq31Br` · December 2–3, 2026

## Outcome

Boot Flex 02 fixed the Sprint heel collapse while preserving the Run bend the user approved. At Sprint right f4 and left f10, the stressed heel edge retained **38.11%** of its rest length, up from **5.17%**. Three crossing triangle pairs per side dropped to zero, and the exported patch showed no local intersections or face reversals across 384 sampled Sprint poses per side. The improvement was clear in close-ups and subtle at gameplay distance.

The user approved the locked source and GLB, then separately requested Riverside integration. The [browser smoke test](boot-flex-02/demo-integration/smoke.json) loaded the exact approved GLB (`94d57a73…a2447`), exercised Walk → Run → Sprint → Run, and confirmed both Cast entries still released at **+1.250 s of clip time**. The authored Idle exists in the GLB but is not used in Riverside; standing still uses the held Walk pose. Run start/stop and the Cast handoff were not repaired. Touch checks used phone emulation; physical-device performance and a full catch cycle were not verified. At retrospective time the asset and demo update were in the working tree, not a release commit.

## Rework and cost

- [Rough 02](rough-02/checkpoint.md) separated the sock poke at t316 from the outer roll crossing at t608. Pose trials traded clipping for poorer contact. [Garment 01](garment-01/checkpoint.md) exposed skin or missed the affected surface. [Ankle 01](ankle-01/checkpoint.md) passed exact export checks but was rejected because a tucked sock did not make a rigid boot bend.
- [Boot Flex 01](boot-flex-01/checkpoint.md) made Run read better, but the native Sprint poses exposed a heel collapse the matched gameplay replay never sampled. That independent stress check earned its cost. The [Boot Flex 02 checkpoint](boot-flex-02/checkpoint.md) records the repair and approval. Optional comparison-viewer work delayed the media handoff without changing the decision.
- OpenCode recorded **98.34M tokens** across one coordinator and 20 children: **4.80M uncached input, 93.06M cache reads, 387k output, and 91k reasoning**, with no cache writes. The coordinator accounted for **23.5%** and the long pose-diagnosis worker for **38.3%**. About **68%** of recorded traffic preceded the boot-flex stage; that is not a waste estimate. The baseline also caught real hand penetration and a worse Idle→Cast wrist jump. Recorded cost was $0; actual billing was unverified. Elapsed time was roughly **26 h 40 min**, including approvals and an overnight usage-limit pause.

## What we changed for the next round

1. **Compare small fixes before building a full candidate.** Pin the exact gameplay pose and a diagnostic angle. Compare a localized edit to the protruding surface with an edit to the part that should bend. Define which regions stay rigid, follow a joint, or blend. Try existing loops first; add localized topology and redistribute weights only when the existing geometry cannot spread compression. Freeze approved motion and reject fixes that trade clipping for exposed skin, changed contact, or lost volume.
2. **Gate media packaging on the exact exported stress poses.** Test native extrema, nearby subframes, and both sides when relevant. Keep the matched gameplay replay as a separate test. Hand off one GLB hash and direct clips at stable paths before building optional viewers.
3. **Put user decisions at the end.** The coordinator now ends summaries with a **Decisions and gates** table, followed by explicit numbered questions in dependency order when approval is needed.

The deformation workflow was added to [AGENTS.md](../../../../AGENTS.md) and all seven modeling-agent instructions. Pilot the small same-pose comparison first: aim for one fewer rejected full candidate and lower tokens to acceptance on a comparable repair. Keep human approval, independent export and motion checks, and final browser signoff.
