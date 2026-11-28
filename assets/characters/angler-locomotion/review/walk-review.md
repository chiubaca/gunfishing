# Casual walk · animation review

[Watch four cycles from two angles](../preview/casual-walk.mp4) · [Compare the key poses](../preview/walk-poses.jpg)

The same two animation-review agents evaluated successive renders using a fixed rubric: weight and contact (30), arcs and timing (30), relaxed posing (25), and silhouette and loop (15). Scores are visual judgments; the export and planted-foot checks are separate.

| Pass | Reviewer A | Reviewer B | What changed |
|---|---:|---:|---|
| Original walk | 69 | 67 | Reviewers saw little weight acceptance and a boot that skimmed past the supporting leg. |
| First revision | 80 | 79 | Heel-to-toe support, a deeper load, more swing-foot clearance and a visible floor. |
| Second revision | 85 | 85 | Smoother body rise, earlier swing, later forward reach and wrist follow-through. A second camera exposed overlap at the opposite contact. |
| Third revision | 88 | 88 | Narrower foot tracks, clearer second landing, quieter head and counter-rotation between hips and chest. |
| Fourth revision | 89 | 90 | Shorter satchel-side arm swing, staggered shoulder and wrist reversals, and fingers opening as the hand clears the pouch. |
| Final walk | **91** | **91** | The second heel reaches slightly farther and the body settles one frame later. Moving floor guides make each planted boot easy to check at playback speed. |

| Final criterion | Reviewer A | Reviewer B |
|---|---:|---:|
| Weight and contact | 28/30 | 28/30 |
| Arcs and timing | 28/30 | 27/30 |
| Relaxed posing | 24/25 | 23/25 |
| Silhouette and loop | 11/15 | 13/15 |

Both reviewers saw the supporting boot travel with the floor and the hand continue swinging as the body settled. The remaining difference was how easily they could distinguish the boots in three-quarter view: Reviewer A found the second landing (frame 17) less clear than the first; Reviewer B found the brief overlap during passing (frame 13) more noticeable. Both found the loop continuous.

**Playback:** Select `Walk` in the Action Editor. Play frames 1–32 at 24 fps. Frame 33 is the matching end key. For the in-place clip, translate the character forward at 1.782 Blender units/s to match the supported boot. The GLB includes `Walk`, `Run` and `Sprint`.

**Checks:** `tools/check_angler_walk.py` measures the loaded sole against a stationary world point at that travel speed. Maximum forward/backward drift per frame was 0.0001 units for each boot during support. It also checks the first and last values of every animation channel in all three exported GLB clips. The preview shows four cycles at 24 fps; its floor guides move at the calibrated speed.
