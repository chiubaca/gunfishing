# Angler · Tideglass fishing actions

Animation variant of the [equipped Tideglass Angler](../../props/tideglass-rod/README.md). Use the existing character scale, original sole-level origin, Blender −Y forward/Z-up, GLB Y-up, hero skin, materials, morphs, `hand.R` grip attachment and six-bone rod. Do not change the accepted character, rod or static loadout files. No simulated line, lure or fish is part of this animation set.

| Runtime clip | Playback | Action |
|---|---|---|
| `Cast` | Once | Load the rod back, accelerate it forward, release and let the tip rebound before settling. |
| `Reel` | Loop | Hold the rod in the right hand; the left hand follows the winding knob through a complete revolution. Keep feet planted and the loop continuous. |
| `Pull` | Once | Brace against a hooked fish, lift the rod under sustained bend, then lower and recover. A weighted lift, not another forward cast. |

Keep motion in place. Use a compatible ready pose for entering or leaving the actions; preserve the hand-to-cork fit and make the timing and silhouette readable at character scale. Deliver an editable Blender scene, one equipped GLB with three independently selectable synchronized body/rod clips, and playback/pose evidence from the export.

## Playback

Open the [equipped animation GLB](export/angler-fishing.glb) in an animation-capable viewer and select one clip at a time. Play `Cast` (1.80 s) and `Pull` (2.43 s) once; repeat `Reel` (1.13 s per crank turn). The GLB contains the motion, not game logic for when to switch actions.

In the [editable Blender scene](source/angler-fishing.blend), the character and rod have synchronized NLA strips. The timeline runs at 30 fps: Cast **1–55**, Reel **65–99**, Pull **109–182**. When manually looping the reel in Blender, play frames 65–98; frame 99 matches the starting pose.

[Watch the exported motion](preview/fishing-actions.mp4): Cast at 0:00, Reel at 0:02.54, Pull at 0:05.92. The movie repeats Reel three times. The [cast](review/cast-poses.jpg), [reel](review/reel-poses.jpg) and [pull](review/pull-poses.jpg) sheets label elapsed time and 24 fps **preview** frames, not Blender timeline frames.

### Gameplay cues

- To synchronize your own lure or splash logic, the cast release pose is **0.833 s** after `Cast` starts. This is a timing reference, not an embedded gameplay event.
- `Reel` makes one full turn per cycle. The right hand draws the reel inward on the far half of the circle so the left thumb and index finger can stay on the knob.
- `Pull` reaches the high stop at about **1.23 s** and returns to ready by the end. Use the one-shot for a tug; don't speed up `Cast` to simulate a pull.

### Reproduce

Run from the repository root with Blender 4.5.16. The builder supports `-- --output-root <directory>` to create a side-by-side copy without replacing an existing build.

```sh
A=assets/characters/angler-fishing
blender -b -t 4 --python-exit-code 1 --python "$A/source/build_fishing.py"
blender -b -t 4 --factory-startup --python-exit-code 1 --python "$A/review/check_fishing.py" -- "$A/export/angler-fishing.glb" --seconds 1.8 1.133333333 2.433333333
```
