# Pull v3d — integration bases

`wrist-corrected-base.blend` is the arm and hand component only. It still has the v3c hood. Its SHA-256 is `f843ef3677de28b2472814941bbc3c1b345215dcc47fccd1915d4671c49e4db3`. Do not present this file as the completed clothing revision.

The initial transfer bake at 1/128-frame spacing failed before saving. On a single copied `upper_arm.L` quaternion curve, all original exterior records survived point removal and bulk insertion. `FCurve.update()` then reduced 2,589 points to 1,821 and replaced the value of the first protected anchor at action f6, even though its frame number survived. Restoring handles alone could not repair the changed value.

`rebake_wrist.py` keeps the same shoulder solve and profile, uses a 1/64-frame grid in transfer and 1/32 under load, and reuses the v3c index arcs without changes. No protected-key assertion was disabled. To build into fresh paths from the repository root:

```sh
p=assets/characters/angler-minnow-fishing/source/rough-pull-v3d
d=$(mktemp -d /tmp/opencode/minnow-v3d-wrist.XXXXXXXX)
blender -b --factory-startup -t 4 --python-exit-code 1 \
  --python "$p/rebake_wrist.py" -- "$d/shoulder.blend" "$d/wrist-corrected-base.blend"
```

Coordinator transfer probe: the worst sampled wrist-transform bound was `0.00001861 BU` vs `0.00028020 BU` on v3c (`<0.00005 BU` target). This does not certify the entire hand or the eventual combined file. See `../../review/rough-pull-v3d/` for independent checks and checkpoint status.
