# Minnow Pull — v3b clearance revision

The user approved v3a’s visible open reach, four-finger grab and lift timing. That approval did not cover v3a’s bail, hood, thumb/sleeve or shaft penetrations. The accepted shape comparison stays in `../rough-pull-v3/angler-minnow-rough-pull-v3a.blend`. No change to Cast, approved Reel, the shared socket, rod geometry, right grip or footing is intended.

**Candidate for validation:** `angler-minnow-rough-pull-v3b.blend` (SHA-256 `205c0a8fc8c58c5acbf12444f1848feab749aaf071a273b108c45cbbcd3bb1ad`). This is not a styled or exported asset.

1. Seat the same four-finger curl slightly farther up the bare blank to leave room below the palm for the bail.
2. Carry the elbow outward during the loaded beat; move the open thumb clear of the index glove root without changing the reel pinch.
3. Steer the wrist around the line during seating and release. The fixed rod-space corrections in `transit-offsets.json` are translations and axis-angle vectors (rotation radians multiplied by 0.32). They were fitted against evaluated digit surfaces and sampled shaft, bail and line centers during transit; no collider or gear geometry was moved. The same Pull gates control the digit shapes, with no new shapes or channels beyond the wrap-study component.
4. Use independent saved-mesh checks and matched gameplay/palm playback for the new rough-motion gate. A scratch collision fit or a clean still does not qualify the clip for acceptance.

Build from the repository root with Blender 4.5.16. The builder takes a fresh output file and guards the transition-layer SHA.

```sh
p=assets/characters/angler-minnow-fishing/source/rough-pull-v3b
d=$(mktemp -d /tmp/opencode/minnow-v3b-build.XXXXXXXX)
blender -b --factory-startup -t 4 --python-exit-code 1 --python "$p/build_v3b.py" -- "$d/rebuilt.blend"
```
