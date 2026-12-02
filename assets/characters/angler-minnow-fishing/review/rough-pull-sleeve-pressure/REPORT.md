Status: partial

Summary:
Implemented a reversible Pull-only nine-vertex folded-cotton pressure patch and localized hood splice/loaded relief on the verified wrist base. Cleared the splice anchors and reduced the gameplay seam. Literal clearance and zero camera-exposed seam both failed again in the loaded hold. Stopped after the second attempt; the `.blend` is a study, not an integration candidate.

Files changed or inspected:
- Added only `source/rough-pull-sleeve-pressure/` (`apply_pressure.py` and `pull-sleeve-pressure-study.blend`) and `review/rough-pull-sleeve-pressure/` (replay, measurement/render scripts, reports, metrics, proof sheets), under `assets/characters/angler-minnow-fishing/`.
- Read the project art and scope instructions, Minnow rod brief, Pull v3d direction and wrist audit, and the published hood-only source, metrics, renderer and proof. Verified both input pins unchanged.

Evidence:
- [Saved study](../../source/rough-pull-sleeve-pressure/pull-sleeve-pressure-study.blend), SHA-256 `815f2e4c7fa07bca14bb5fea0f34ac54a20d50eb8988559ffd9558fcd0f0b11e`.
- [Full findings, methods and proof index](README.md), [metrics](metrics.json), [dense per-frame results](dense-frames.json.gz).

Validation results:
- The reopened f250/f294 anchors have zero cotton–hood crossings and `.00129594` / `.00521757 BU` gaps; all 1,505 protected snapshots and all tested exterior/reverse/direct jumps match the required scope.
- 178,044 skin–hood witnesses remain buried (minimum `.00168427 BU` at f269.25); no new patch–skin pairs or padded patch-envelope hits over 18,864 moved polygon poses. No new sampled garment counterpart starts, increased self-crossing counts, flips or collapsed triangles. Existing cotton/vest and cotton/linen pair counts increase at some poses; this is not overlap-count parity.
- 1,223/1,409 poses still cross; all 897 hold poses still cross. V3 Gameplay mean exposed hold arc is `.02415 BU` vs `.03465` on the verified wrist base and `.03874` on the older hood study. Front hold is `.09882 BU` vs `.10244` and `.09421`, respectively. The later V3 Gameplay release peak is slightly worse than wrist base.

Remaining risks:
- The garment seam remains visible. At f287 hood vertex 56 starts `.11850545 BU` inside stock cotton and `.08278033 BU` inside the unchanged arm; the tested displacement budgets leave at least `.07188903 BU` of burial. Greater compression was not authorized. The results are sampled and the scene-time fabric gates must be revalidated if the Pull strip is retimed.

Recommended next action:
Keep the verified wrist base as the protected source. Have the coordinator decide whether to present the softer contact as an explicitly partial rough option or request separately authorized contact/pose or garment design work. Do not claim clearance, style or export this study.
