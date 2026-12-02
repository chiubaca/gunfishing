# Independent transition-only check

Input: `assets/characters/angler-minnow-fishing/source/rough-pull-v3/pull-transitions-only.blend`, SHA-256 `017a9c53a6fd32677986034ecfe79d2a9ffbd792a9c0f85cf8081522ae41911d`, against frozen v2 `d55d9be6af156578e89f46f3527092951bdd7ba8ae64bd2cdd097d33e2b1a75d`. Read-only, Blender 4.5.16. No whole-hand wrap or runtime export in scope.

Command from repository root:

```sh
d=/tmp/opencode/pull-transitions-only-check.mu5RfZfW
bash "$d/run.sh" "$PWD/assets/characters/angler-minnow-fishing/source/rough-pull-v3/pull-transitions-only.blend" "$d/transitions.json" --subdiv 16
```

Method: same evaluated-mesh triangle/containment scan, with 1/16-frame spacing and half-open changes protected by explicit inclusive comparisons on f250–294. The loaded scan stores SHA-256 per evaluated field (instead of retaining vertex buffers). Outer sample signatures cover non-left pose bones, right side geometry, soles/boots and rod equipment. Pad signed contact is measured with 6-way barycentric surface sampling and a 2e-6 BU certified depth cutoff. Opposing angle uses the separation of projected deepest-patch directions around the actual knob-bearing axis, as in v2's checker; no signed-contact depth/angle threshold is specified for the knob. Positive gaps are sampled distances, not exact separation; even a clear scan does not rule out a shorter intersample event.

Additional saved-key check (`scope-extra.log`): 818 changed key records across 32 of 95 channels, all left upper arm/forearm/hand/five-digit quaternions; no key times or metadata changed; changed key centers f245–249.5 and f294.5–303 only. Max ready-to-recovered evaluated left glove displacement in rod space 7.451e-7 BU.
Static check (`static-extra.log`, exit 0): v2 rest/mesh/weights/socket, driver wiring, and shape geometry/material-slot-index signatures match. This is a preservation check, not a dedicated rig-weight or material review.

Completed main run: exit 0. 226 transition poses per file (81 departure, 145 return) and 705 f250–294 poses. All 567 f250–294 fields and all 177 outer protected non-left/right/ankle/gear fields match by SHA-256; 0 shifted samples. Cast/Reel action and evaluated hashes match (241/577 quarter-frame samples); NLA timing and protected Pull curves match. Crank 0 rad. Outer maximum sole XY drift 0.000007065 BU; lowest gap 0.001984825 BU (reference plane z=0.002 BU).

Requested transition measures pass at sample resolution: 0 unintended crossings in 341 left glove/rod pairs and 0 in 54 cuff/palm/clothing pairs at all poses. Minimum sampled cuff/palm–clothing gap 0.00707208 BU (gauntlet/topstitch f247.875). Both valid knob exits after f247.125 and clear at f247.1875. Thumb re-enters f301.0 (−0.00026212 BU) and holds 33 samples; index enters f302.375 (−0.00007786 BU) and holds 11. Deepest return samples thumb −0.00303705 BU at f302.1875 and index −0.00088189 BU at f302.6875. Both recover ready depth at f303 (−0.00303396 / −0.00079434 BU thumb/index); 162.718–162.733° opposition on 11 simultaneous return poses. No sampled graze/separation; thumb leads by 1.375 frames. Wrist peaks 44.2402° f247.25 and 40.2440° f300.1875, zero poses >=45°. Relative wrist speed warning (no threshold): 1080.51°/s f248.75 and 845.84°/s f297.125.

Inherited/retimed overlaps (not cuff/palm blockers): cotton sleeve–gauntlet same-arm join f247.75–250, f294–297.0625 and f297.1875–297.375 (91 poses, peak 34 pairs at f249.5). Baseline sleeve/forearm–undershirt and left leaf pairs remain on all outer poses. Existing welt/topstitch pair timing extends into return; see evidence.txt `new timings`. Cream cuff–tackle case is baseline-present. No new garment/carry pair names. Proceed to integration/visual checkpoint, rerun saved integrated check with protected middle compared selectively (independent approved wrap replaces old left grip).
