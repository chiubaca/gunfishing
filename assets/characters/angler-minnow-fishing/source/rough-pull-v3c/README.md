# Pull v3c — shoulder study

This is a rough-motion comparison, not an accepted replacement or runtime export. The user approved the whole-hand grab and allowed posing the existing left shoulder during Pull. The loaded stance, timing, rod, right grip, and Reel remain protected. See `../../review/rough-pull-v3c/direction.md`.

The integrated study is `angler-minnow-rough-pull-v3c-study.blend` (SHA-256 `49258f789a2c78b0bbd63a7462225057d08adccfbe5b66730c57c3da234f09fa`). The clavicle and elbow follow `shoulder-profile.json` with the wrist pinned to the rounded-thumb base. `apply_index_arc.py` adds a brief index rotation during each passage near the spool line; **do not also apply** `apply_index_clearance.py`, which was an earlier experimental tuck with an unwanted early shaft touch.

To rebuild into fresh files, run from the repository root:

```sh
a=assets/characters/angler-minnow-fishing
p="$a/source/rough-pull-v3c"
d=$(mktemp -d /tmp/opencode/minnow-v3c.XXXXXXXX)
blender -b --factory-startup -t 3 --python-exit-code 1 \
  --python "$a/source/rough-pull-shoulder-study/apply_shoulder.py" \
  -- --profile "$p/shoulder-profile.json" --output "$d/shoulder.blend"
blender -b --factory-startup -t 2 --python-exit-code 1 \
  --python "$p/apply_index_arc.py" -- "$d/shoulder.blend" "$d/study.blend"
```

The profile-fit diagnostics suggested improvement at the cheek but still found crossings with the rolled hood. Do not treat those design-time samples as signoff on the integrated file.
