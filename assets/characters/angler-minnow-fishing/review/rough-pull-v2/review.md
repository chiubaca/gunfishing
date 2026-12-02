# Angler + Minnow — Pull-only neutral revision

For rough-motion review, not for export or final approval. The [editable candidate](../../source/rough-pull-v2/angler-minnow-rough-pull-v2.blend) is SHA-256 `d55d9be6af156578e89f46f3527092951bdd7ba8ae64bd2cdd097d33e2b1a75d`. It opens a copy of the [frozen Reel v3](../../source/rough-reel-v3/angler-minnow-rough-reel-v3.blend), SHA-256 `263839145673e5062080647aadaa316e62ce2c9e5e50e348bb21eaa04aa99382`. The frozen clip's Pull is the “old” comparison. The previously approved Reel hand stays in that copy; its separate wardrobe issues are not addressed here.

- **Real-time, 24 fps:** [Matched gameplay](../../preview/rough-pull-v2/pull-matched-gameplay.mp4) · [New gameplay](../../preview/rough-pull-v2/pull-wide.mp4) · [New support-side](../../preview/rough-pull-v2/pull-support-side.mp4)
- **Stills:** [Matched transfer f248–262](matched-transfer.png) · [Matched hold and recovery](matched-held-and-recovered.png) · [Matched actual grips f255 and f275](matched-grips.png)
- **Data:** [1/8-frame samples, hashes and intersections](measurements.json) · [Verified MP4 metadata](../../preview/rough-pull-v2/playback.json)

The gameplay camera and uncropped coverage are the frozen scene's. Still crops match across versions. The support view is attached to the rod, not the hand or knob; the Workbench grayscale is a render-time override only. The [hooked reaction sheet](../../../../../concept%20art/minnow-rod/angler-cast-idle-bite-sequence.jpg) guides the weight and timing. The [grip sheet](../../../../../concept%20art/minnow-rod/minnow-rod-grip-front-side-top.jpg) and [close-ups](../../../../../concept%20art/minnow-rod/minnow-rod-reeling-hand-cycle-close-ups.jpg) guide the right overwrap and the left hand's ready approach, not its unloaded crank motion during the brace.

## Scene frame map at 24 fps

| Scene frame | Time from f245 | Beat |
|---|---:|---|
| 245 | 0.00 s | Ready; right hand on cork, left pads on stationary knob |
| 247–254 | 0.08–0.38 s | Bite and transfer: left elbow leads forward/out, fingers leave the knob and approach the proximal blank ahead of the reel |
| 255–262 | 0.42–0.71 s | Sharp two-handed lift with hips moving back; flex peaks at f261, body sets back at f262 |
| 263–287 | 0.75–1.75 s | Loaded hold, then unload; both feet planted and both left pads still at the blank |
| 288–302 | 1.79–2.38 s | Release and separate return arc to the parked knob |
| 303 | 2.42 s | Recovered ending; no loop or wrap required |

Only the six arm/hand and five left-digit quaternion channels inside the existing `Pull` action were re-authored. The hips, body, feet, flex, guides, line, crank and strip frame ranges were retained. The right forearm-to-rod fit stays rigid while the upper arm repositions the butt outward; the left hand arcs outboard before it turns, then braces about 0.09 BU farther along the shaft than the old target. The hand target follows the flexed blank during the hold.

## How the checks work

The saved source is reopened for each scan. The checker evaluates 465 poses per version at 1/8-frame intervals, including the grab, peak flex, loaded hold, release and return. Pad contact comes from triangles crossing the actual knob/cork/flexed blank surfaces; reported depths are parity-classified samples inside closed meshes. Opposition is measured about the evaluated shaft centerline. The clearance check uses actual BVH surface crossings plus containment against closed meshes and reports bidirectional sampled unsigned distance only when disjoint. Distances are not exact minima; open clothing leaves are treated as surfaces, not as sealed volumes. The broad overlap table also includes clothing construction joins and intentional pad/rod contacts.

Each video contains 59 frames f245–303, decodes those 59 frames with clock sync enabled, and runs for 2.458 s including the final frame. A second scratch build reproduced the same `Pull` action hash, `ab9f9a1eeb425e954e2e16b33e3f1e3574d57cb6bd49a7c0bbdf02fd7dff796a`.

## Results and remaining blocker

| Check | Result on the saved candidate |
|---|---|
| Right cork grip | All 465 samples kept the four finger pads, thumb and palm against the actual cork. The gripped surface vertices moved no more than 0.00000164 BU in rod space. |
| Cork/butt, vest and right cuff | No cork/butt versus clothing crossings or containment, including the old f252.75–286.25 problem span. Minimum sampled cork/butt–clothing clearance **0.259 BU** at f280.5 (right vest leaf). Right cuff cleared clothing by at least **0.0414 BU** and cork by **0.000306 BU** in the samples. |
| Blank acquisition and release | Both left pads clear the knob at the first sample after **f247.125**. Index first contacts the blank at **f254.0**, thumb at **f254.625**. Both stay in contact through **f287.375**; last index contact is **f287.75**. All **257** loaded samples f255–287 have opposing pad contact at **172.7–173.2°**. Sampled loaded depths: index **0.00118–0.00256 BU**, thumb **0.00180–0.00282 BU**. The crank phase stays zero. |
| Wrist and screen read | Peak left hand/forearm angle drops from **76.0° at f251.375** to **37.5° at f247.625**; at f251.5 it drops from **75.9° to 11.0°**. The new left palm is above the right palm by **4.5–8.1 px** at f253–255 in the 704 px gameplay frames; it was **4.3–5.6 px below** in the frozen clip. At f253 the new left elbow is 0.23 BU farther outboard and 0.20 BU higher. The reach is less folded, **not slower**: peak relative wrist turn rises from ~733 to ~769°/s and the elbow accelerates more sharply just after release. |
| Feet and ending | Maximum horizontal sole drift **0.000101 BU**; minimum height above review plane **0.00186 BU**. At f303 the pose matches f245 to numerical precision; maximum displacement over the last eighth-frame is **0.00199 BU**. The ending does not rely on a loop. |
| Scope | Cast and approved Reel action hashes and evaluated hashes match the frozen copy (241 and 577 quarter-frame samples respectively). Pull's other curves, NLA timing, socket, rig, mesh/shape/UV and driver signatures match. |

**Blocked on clean return to the knob.** The first full check found multiple brief index recontacts. The retest cleared the outbound recontact but still found an index graze at **f298.125–298.375**, a brief separation, then contact from **f298.75**. The thumb returns at **f300.375**. The return also introduced index and middle glove-sleeve crossings against the knob (**f298.75–302.75** and **f300.875–301.25**, respectively). The left palm/cuff still catches the vest badge/leaf, welt and topstitch around **f247.5–248.375**, and the scan records a new left cuff/cotton sleeve join crossing. Those misses are distinct from the resolved cork and right cuff problem. Stopped after the repeat return-contact failure; retain this as review evidence, not as an accepted replacement.

## Rough checkpoint status

The motion review found that the hand transfer and two-handed load read in the matched wide view, with the precise grip closure clearer from the support side. A separate 1× playback check of the two linked MP4s confirmed all 59 frames in order without drops or stalls. That verifies how the videos play, not between-frame grip clearance. The twice-failed knob return remains stopped under coordinator ownership; the outbound cuff catch also remains open. Awaiting user decision on **the grab, lift and hold only**. No full Pull acceptance or polish.

## Reproduce

**Subsequent decision:** The user approved the grab, sharp lift and loaded hold, not the whole clip. Freeze those beats in v2. The next pass is coordinator-owned and limited to the cuff/vest catch on departure and a single clean reacquisition on return; Cast and Reel remain protected.

### Commands

From repository root (Blender 4.5.16, Python/Pillow, GStreamer with PNG decode, x264, MP4 mux/demux, H.264 decode):

```sh
p=assets/characters/angler-minnow-fishing/source/rough-pull-v2
b=assets/characters/angler-minnow-fishing/source/rough-reel-v3/angler-minnow-rough-reel-v3.blend
d=$(mktemp -d /tmp/opencode/minnow-pull-render.XXXXXXXX)
# The builder refuses to overwrite an existing candidate. Use a fresh scratch output.
blender -b --factory-startup -t 4 --python-exit-code 1 --python "$p/build_pull.py" -- --output "$d/rebuild.blend"
blender -b --factory-startup -t 4 --python-exit-code 1 --python "$p/measure_pull.py" -- \
  --candidate "$d/rebuild.blend" --results "$d/rebuild-measurements.json"
# Recreate the review from the frozen candidate (no source writes).
blender -b --factory-startup "$b" -t 4 --python-exit-code 1 --python "$p/render_pull.py" -- "$d" old
blender -b --factory-startup "$p/angler-minnow-rough-pull-v2.blend" -t 4 --python-exit-code 1 \
  --python "$p/render_pull.py" -- "$d" new
python3 "$p/pack_pull.py" "$d"
```

The source hash identifies this exact saved handoff; Blender may change container bytes on a later save. `measure_pull.py` writes its report even if a criterion fails so that misses remain reviewable. Sampling does not prove continuous collision freedom.
