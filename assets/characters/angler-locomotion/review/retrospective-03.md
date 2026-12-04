# Angler boot redesign retrospective — December 2026

**Verdict:** Test the bare boot in motion before fitting trim. The new silhouette, economical tread and palette were worthwhile. The main avoidable cost was discovering how the ankle folded only after trying to fit collars and hardware to it.

**Scope:** OpenCode session `ses_dc2be67e0ffePYiPPU46rqARD5`, reviewed separately in `ses_dbd95e937ffeq47khc53MrgAyB`. Intake `d8b0259` through archive/push `33bdf40`. The approved Blender colour source was checkpointed at `fdfdd6b`; the isolated Riverside colour export and evidence at `609fb38`. Riverside's shipped loader stayed on Boot Flex 02. The colour preview GLB was `d2df2c21becfc1d5201cfb9d75df2817d933e301202f8842e9fd0db3c8a42d46`. The user judged fastening clipping noticeable but acceptable **for preview**, and approved the runtime palette, including the ochre sole. Neither decision was production fit approval. Cast and touch were not tested in the colour pass.

## Findings and next-round experiments

1. **Gate trim on bare-host deformation (pilot first).** In Run f3 R / f11 L, a foot-driven face crossed the shin-driven opening. Neither face could move under the first trial's permitted weight edits. A supported construction removed that particular crossing but lost about 10% of ankle-section volume at f3 R, exposed more clothing and worsened the marked Sprint poses. The tapered cap, by contrast, could be kept independently. After human silhouette approval, the coordinator and Blender worker should identify the actual crossing faces, their weights and protected contacts on both feet. Check the adjacent Run quarters and Sprint f4 R / f10 L **before** staging trim. Target: catch at least one incompatible trim construction before building it on a comparable round. Reject a fix that trades the initial crossing for lost volume, coverage or cap seating. [Weight diagnostic](boot-design-01/ankle-weights-01/README.md) · [Construction diagnostic](boot-design-01/ankle-flex-section-01/README.md)
2. **Consolidate the decision and verify reviewer capability.** Several candidates produced an approval question followed by another after the art review. The motion reviewer could inspect stills but could not watch the continuous replay; the user answered whether the defect was noticeable. Present one decision after the relevant evidence is ready. The coordinator and demo checker should identify a 1× viewer before capture and reuse a hash-addressed replay entry point and archived control. Do not remove the independent GLB check: it found native-to-export differences of up to about 0.091 Blender units between keys, despite close whole-key agreement. The colour round already reused the neutral capture rather than filming it twice. [Export check](boot-design-01/fastening-playback-01/checks/README.md) · [Browser results](boot-design-01/colour-runtime-01/runtime/gameplay/RESULTS.md)
3. **Decide whether the footprint is fixed before detailing the tread.** Sole 03 legitimately reduced the old sole from 1,114 to 662 triangles per foot. Later, the user deliberately reopened the planform, requiring a new last and new tread. That scope change was not a failed approval. When there is no true reference top view, the coordinator and art reviewer should show an inexpensive bare top/side/gameplay-distance comparison and ask whether the footprint is locked. Target: an explicit footprint decision before detailed tread, while preserving the user's freedom to reopen it. [Sole 03](boot-design-01/sole-03/README.md) · [Rebuilt silhouette](boot-design-01/primary-shape-01/neutral-orthos.png)

## Recorded usage and limits

The coordinator recovered per-session counters from sanitized OpenCode exports for all 28 production child IDs documented in the briefs. Rows count each documented child once. Fields are reported separately, not added into a billable-token total.

| Production role | Sessions | Input | Output | Cache reads | Reasoning |
|---|---:|---:|---:|---:|---:|
| Blender worker | 15 | 1,512,727 | 244,439 | 26,014,720 | 71,728 |
| Export checker | 3 | 180,048 | 31,233 | 1,278,720 | 1,044 |
| Demo checker | 2 | 139,363 | 31,185 | 2,618,624 | 5,021 |
| Art reviewer | 7 | 113,883 | 6,651 | 179,840 | 2,587 |
| Animation reviewer | 1 | 36,969 | 1,933 | 104,448 | 548 |

Blender workers accounted for 244,439 of 315,441 documented child output tokens (77.5%). This identifies leverage for earlier checks, **not a percentage wasted**. Coordinator output was approximately 46,400 at the closeout snapshot; the retrospective reviewer recorded 6,705 separately. The documented IDs do not prove a complete job tree. No billing or exact savings estimate is available. The roughly 23 h 44 min intake-to-push interval includes waiting and is not active labour time.

**Measurement for the next comparable round:** Pilot the bare-host gate first. Record defects caught before trim, rejected full candidates separately from bounded diagnostics, tokens to accepted preview and comparable quality checks. Preserve explicit human approval, independent exported stress checks, and the real-input browser replay. These are recommendations, not changes to project policy.
