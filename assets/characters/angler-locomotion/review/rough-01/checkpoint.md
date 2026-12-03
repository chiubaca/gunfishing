# Angler locomotion · rough 01

**Decision pending:** does the authored Idle feel quiet and alert, and do any
changed gaits read better than the controls at gameplay distance without
trading away hand clearance or planted boots? Approve or return individual
clips; this is not a rig migration, a fishing revision, or a release.

Direction approval is recorded in `assets/characters/angler-locomotion/review/refinement-brief.md`.
This motion-only pass reuses the approved character; no new concept art was
supplied. V4 identity, silhouette, proportions, outfit, palette, mesh, skinning,
rig, toon treatment and equipment are held fixed.

## Comparison contract (paths from repository root)

| Role | Path |
|---|---|
| Accepted editable control | `assets/characters/angler-locomotion/source/angler-locomotion.blend` |
| Accepted on-screen control | `assets/characters/angler-locomotion/export/angler-locomotion.glb` |
| Existing pose/pace references | `assets/characters/angler-locomotion/preview/{walk-poses.jpg,casual-walk.mp4,run-and-sprint.mp4}` |
| Accepted fishing control | `assets/characters/angler-minnow-fishing/export/runtime-v2/angler-minnow-fishing.glb` |
| Actual camera, mixer and input | `demos/angler-locomotion/movement-demo.html`, `movement.js` and `fishing.js` in the same directory |
| Reserved rough files (not shipping) | `assets/characters/angler-locomotion/review/rough-01/candidate/angler-locomotion-rough.blend` and `assets/characters/angler-locomotion/review/rough-01/candidate/angler-locomotion-rough.glb` |
| Isolated player/evidence | `demos/angler-locomotion/review/rough-01/`, `assets/characters/angler-locomotion/review/rough-01/gameplay/` |

Match framing, inputs and travel at 1×: held rest vs authored Idle, start and
stop, Walk → Run → Walk, Run → Sprint → recovery. Preserve easy Walk timing
and the established support window; independently measure both feet in Run
and Sprint. Speeds: 1.782, 4.2 and 8.478 units/s, respectively. Test actual
skinned surfaces; distinguish projected overlap, designed joins, penetration
and drift. Keep protected contact comparisons on the same timebase; do not
equate a stride-average pace fit with a planted-sole check.

Keep accepted locomotion/fishing model switching for this trial. Actual
cross-playback, including the unmatched `belt_cloth`, informs a future rig
decision but does not authorize migration. Preserve Minnow release **1.25 s
from Cast clip start**, grip, rod and existing fishing transitions. Escalate
evidence demanding mesh, weight, skeleton or fishing-transition changes rather
than implementing them. No polish or promotion before rough approval.

## Baseline findings informing the build

- **Keep two runtime models.** A full 1× Walk on the Minnow rig matched
  common-joint and deformed sole trajectories, but its hip-weighted towel
  diverged by 0.05485 units at f7 and the default poses differ. The reverse
  fishing graph was not proven portable. This trial uses the accepted
  locomotion rig, not a partial character transplant.
- **Contact at a key is not contact through the interval.** At the nominal
  speeds, maximum longitudinal drift per keyed interval is about 0.000121
  Walk, 0.000080 Run and 0.002128 Sprint. In between, Run sinks 0.00669 and
  Sprint sinks 0.01950 and lifts 0.04126 units within the loaded bracket.
  Walk stays inside the ±0.003 floor band. Protect Walk's existing window;
  evaluate Run/Sprint on the exported interpolation, not Blender keys alone.
  See [method and separate L/R windows](validation/README.md) and
  [numeric trace, including actual cross-playback](validation/results.log).
- **Move the hands, not the Walk tracks.** At Walk f27.50 the left fingertip
  is inside the denim beside the case; at f23.75 the right thumb pierces the
  sheath. These are separate from the designed wrist/gauntlet join. The boots
  still have at least 0.152 units of lateral clearance at f13 and 0.098 at f17:
  their apparent overlap is a camera read. [Paired hand views](geometry/hands.jpg),
  [boot views](geometry/boots.jpg) and [sampled geometry](geometry/README.md).
  The first rough targets the authored Idle, arm paths and Run/Sprint
  between-key support, without widening the Walk stance.
- The [20.2 s Riverside control](gameplay/baseline.webm) uses the
  [fixed input schedule](gameplay/README.md). Its largest **turning-start**
  near-floor XZ step is 0.63505 units (right sole, tick 583); unlike the
  straight-line loaded-key check, this includes yaw and rest→Run blending.
  Neither that near-floor proxy nor boot silhouettes establish penetration.
  Sideways Walk→Cast already recenters the character 0.3564 units and snaps
  yaw 147.3°. Both control Cast entries released at 1.250 s. Compare the rough
  to those switches; don't quietly redesign them.

## Staged rough 01 (not promoted)

The [candidate](candidate/README.md) is locked for this comparison at GLB
SHA-256 `9485979dc7ff4356b282561756d71e045f4bf55fa4a78fa3861788c9980c083b`.
The [independent runtime check](validation/rough/README.md) found exact
sampled Walk sole parity, zero Idle sole travel, unchanged geometry/rig/
atlas, and both fast gaits inside the floor band throughout both loaded
windows. Sprint's pre-existing 0.00431-unit dip immediately *after* those
windows is not fixed. Check left landing/seam and recovery at 1× rather than
treating endpoint closure as a visual pass. See [Walk hands](candidate/walk-hand-ab.jpg)
for the difference between recovered fingertips and the smaller remaining
gauntlet/case contact. These isolated checks do not approve the runtime blends.

### Riverside, same inputs at 1×

Both 20.2-second movies use the same 1,212 simulation ticks. The
[matched replay](gameplay/compare.html) and [input measurements](gameplay/README.md#exact-candidate-ab)
separate improvements inside the loaded phase from problems switching states:

| Sequence | Baseline → rough |
|---|---|
| Straight Walk, Run, Sprint, same loaded samples | Walk unchanged; peak world XZ step in Run 0.004656 → 0.000376 and Sprint 0.007633 → 0.000106 units. This is not a claim that the largest steps anywhere in the loop improved. |
| Turning Run start at 9.70 s / Run stop at 13.95 s | First right-sole near-floor step 0.63505 → 0.67208 / 0.04650 → 0.19478 units. Root travel is zero on the latter. |
| Idle → Cast at 15.60 s | Boots meet the fishing stance more closely, but the near left wrist visibly pops farther: 63.07 → 109.58 px at 1440×900. [Matched switch close-ups](gameplay/ab-cast-sheet.jpg). No change to fishing code or equipment. |
| Sideways Walk → Cast at 18.20 s | Same 147.26° turn and 0.3564-unit recenter. Right wrist +6.72 px, without a distinct new pop. Both Cast releases still occur at 1.250 s and the same tip position. |

**Do not promote rough 01 as a package.** The resting pose improves standing
but fails the no-worse Idle→Cast handoff. Bring the tradeoff and a bounded
locomotion-only recommendation to the user. Retain the accepted control
until the affected switches pass; no approval to modify fishing is implied.

### First rough checkpoint — awaiting human decision

The animation reviewer inspected sampled frames of the same 1× recordings;
their read-only tools could not play the streams continuously. Provisional
rubric (not a continuous-playback pass):

| Criterion | Score | Evidence for deduction (60 Hz replay ticks) |
|---|---:|---|
| Weight/contact | 23/30 | Lead boot retracts during Run stop, t836–848. |
| Arcs/timing | 21/30 | Visible new Idle→grip pop t936–938; continuous arcs unjudged. |
| Posing/clarity | 20/25 | Alert Idle at t90, but stronger gait contrast is not established at t600/t690. |
| Silhouette/loop | 12/15 | Walk passing overlap t258 and weak second heel at f17; visual seam not established. |

**Coordinator recommendation for user decision:** retain the two-foot Idle
direction, the measured Walk hand-clearance gains (with accepted foot tracks),
and the fast-gait support fixes as trial material, not integrated changes.
The animation reviewer favors the control Walk for gameplay until its
arm-only improvement is judged worthwhile at 1×. Don't chase Sprint toe-off
or add lean without a visible reason. Request one bounded **rough**, not
polish, testing a relaxed, slightly forward left forearm in Idle and a small
grounded stance adjustment for the right boot at Run stop/start. Test the
same replay, wrist across breath phase, and both plants. If this compromise
doesn't beat the protected control, retain the control and return the
decision; no automatic escalation into gameplay blends or fishing.
