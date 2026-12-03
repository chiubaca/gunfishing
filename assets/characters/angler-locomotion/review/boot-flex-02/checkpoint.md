# Boot Flex 02 · Sprint heel, Run held as visual target

**Human decision:** “Run is looking really good, go with ur recommendation.
Try to get the sprint looking as good as the run.” This approves Trial B's
Run bend and the localized heel study, **not** Trial B's failed Sprint heel
or a release. This is a boot deformation revision, not animation retiming.

Start with `../boot-flex-01/candidate/angler-boot-flex-01.{blend,glb}` (B;
GLB `b1dc92e7c517ab7912ff7b82d030b15e490790a9ea1e1722933dd98d7703bbf1`).
Use that same GLB and `../boot-flex-01/candidate/live-flex/candidate.webm`
for the **primary** comparison. Retain `../rough-01/candidate/angler-locomotion-rough.glb`
as the unchanged fallback, not the aesthetic target for Run. Supplied revision
reference: `concept art/angler-locomotion/right-ankle-walk-run-boot-flex-comparison.jpg`
(rejected rigid-boot comparison; the approved bend is B). Proposed candidate
`candidate/angler-boot-flex-02.{blend,glb}`; no edits to previous candidates.

**Spatial decision.** Keep B's rim, forefoot/vamp, sole and toe behavior.
Change the posterior upper locally: spread compression *around and along*
the heel counter rather than letting a single row double back. Begin at
old edge 214–215 and the self-crossing faces in
`../boot-flex-01/candidate/pinch.json`. Use only the necessary local
ankle support loops/retessellation and weights to define a broader bend
between the foot-led lower heel and the upper adjacent to the cuff. Splitting
the same collapsed edge without changing the deformed profile is not a fix.
Keep the bind outline, atlas/UV seams and chunky leather read; no shorts,
sock, shin, skeleton, morph, pose, camera, or runtime edits.

**First gate in the exported candidate:** Sprint f4 R and f10 L (authored
24 fps) and subframes either side. Full-gait 1× native playback including
those frames, with matched side/rear/3Q details. No new non-neighbor
self-intersections and no crushed or flipped strip replacing the old one.
Measure minimum local edge/area relative to rest, trace the same material
landmarks through the new patch, and inspect the heel arc, not just triangle
counts. Compare with B's 5.17% edge and three crossing pairs per side. Check
the rest of Sprint, not only the two failures.

**Regression gate:** compare to B in native Run f3 R / f11 L and Riverside
t316, t519, t606/608/628, at game speed. Preserve B's cuff bend, sock
coverage, boot opening, counter/trim seating and original sole trajectories;
confirm no new pinches, leakage or silhouette pops in other gaits and blend
sweeps. Use the same 20.2 s schedule covering Idle, starts/stops, Walk↔Run,
Sprint entry/recovery, Idle/sideways Walk→Cast and cancel. Release stays
at Cast +1.250 s. The nearest gameplay samples are not substitutes for
the native failing Sprint poses. Present the Sprint improvement and unchanged
Run side by side for the user's decision before polish or integration.

### Locked heel candidate, not promoted

GLB SHA-256 `94d57a73c5e597dee32ab22df976cfecfbc8fc2e743a51e2f412dae5e13a2447`.
The [independent audit](validation/audit.log) confirms the local construction
on each posterior upper: 58 midpoint vertices and 34 reweighted originals.
At Sprint f4 R and f10 L the same measured edge retains 38.11% of rest
length versus B's 5.17%, and three non-neighbor intersections per side drop
to zero. No intersections or local face reversals in the sampled full Sprint
cycle (384 poses per side). Joint trajectories, front upper, toe, sole and
cuff remain fixed to Trial B's behavior.

Run is protected **in direction**, not pixel-identical: at Run f3 R/f11 L
the back-of-heel patch moves up to 0.07077 units relative to B; one local
lower-cuff-to-upper distance increases by 0.01386. Check seating and contour
in matched views before claiming a visual pass. The same input replay reports
unchanged contact probes and both Cast releases at +1.250 s.

**Ready for human rough review.** The [comparison viewer](gameplay/index.html)
includes exact native 1× Sprint and Run playback (Trial B left, 02 right),
with f4 R / f10 L Sprint and f3 R / f11 L Run bookmarks. The complete native
movies include those frames, unlike the sampled 20.2 s gameplay replay.
The matched side/rear views show a localized counter change, not a change
to the gait. In the deep Run side views the cuff remains seated against the
upper; the counter contour beneath it is not an exact copy of B. Check both
loops, then Sprint entry/recovery under input. Recommend the candidate for
the corrected Sprint heel, contingent on the user's visual approval of the
Run fit. Do not promote automatically.

Independent animation review of the locked filmstrips: at native Sprint
f4 R/f10 L the counter reads fuller; at Run f3 R/f11 L the trim still
looks seated. The improvement is subtle at Riverside distance. Scoped
scores B→02: mechanical plausibility 23→27/30 (Sprint extremes); sampled
arcs 27→27/30 (recovery t746–758); pose clarity 22→22/25 (projected foot
overlap t686/t746); silhouette 12→13/15 (Sprint side/rear). The reviewer
could not judge continuous playback or loop feel. Direct composited Sprint
and Run 1× WebMs decoded and served successfully. The optional gameplay
viewer automated bookmark check timed out; do not claim its sync test
passed. Await human approval of Sprint and the small Run contour delta.

### Final decision — approved

The user replied **“Approved”** to the Boot Flex 02 keep-or-revise decision.
This accepts the local Sprint heel repair and the accompanying small change
to the rear Run contour on the exact reviewed pair. It supersedes the pending
decision above. No re-export, polish or transfer to another rig is needed.

**Coordinator signoff for the boot revision:** the independent GLB audit
and the 384-sample-per-side Sprint test pass; the matched gameplay check
preserves the sole probes, timing and both Cast +1.250 s releases. See the
[input and release record](gameplay/evidence-94d57a73c5e597dee32ab22df976cfecfbc8fc2e743a51e2f412dae5e13a2447/validation.json).
The optional viewer bookmark timeout was not used as evidence of playback
quality. The direct 1× native movies and human decision are the visual gate.

Versioned delivery: `../../source/boot-flex-02/angler-boot-flex-02.blend`
and `../../export/boot-flex-02/angler-boot-flex-02.glb`. Keep the locked
review pair for reproducibility. Approval is for the boots on this locomotion
asset, not for replacing the live Field Trial locomotion/fishing controls or
waiving the earlier Idle→Cast and Run start/stop issues.

**Subsequent demo request:** the user explicitly requested loading these
approved assets in the playable demo. For Riverside, use the versioned
Boot Flex 02 delivery directly for locomotion, leaving the production
standing sampler, travel speeds and Minnow fishing system unchanged. The
legacy GLB is still a retained control, not a file to overwrite. This
integration is not a repair or approval of the separate transition issues.

**Demo integration signed off:** the built Riverside Field Trial loads the
approved `94d57a73…a2447` GLB and the unchanged Minnow runtime-v2 export.
The [browser test record](demo-integration/smoke.json) covers keyboard
Walk → Run → Sprint → Run, stop/reset, and Cast from standing and sideways
Walk; both releases occurred at +1.250 s of clip time. Touch controls were
checked in phone emulation, not on a physical device. No full catch-cycle or
device performance result is claimed.
