# Pull v3 transition layer (work in progress)

`build_transitions.py` opens the hash-locked Pull v2 source and writes only to a new output file. It is the outer-window layer, **not** the integrated whole-hand candidate. Run from the repository root:

```sh
out=$(mktemp -d /tmp/opencode/minnow-transition.XXXXXXXX)
blender -b --factory-startup -t 4 --python-exit-code 1 \
  --python assets/characters/angler-minnow-fishing/source/rough-pull-v3/build_transitions.py \
  -- --output "$out/transition.blend"
```

The first probe used a forward hand push. It preserved the loaded interval and removed the return graze, but drove the departing hand into the crank and overbent the wrist on return. It was rejected. The second probe re-seats the approach by rotating about the stationary knob bearing and guiding the elbow from the desired hand axis. It is currently under test. Key edits are confined to the opening (f245 to before f250) and end (after f294 to f303); ready and recovered left grips are adjusted together. No clearance pass is implied.

The separate full-hand component may alter only the left reach/grip between those windows. The approved body/foot/rod beat, right grip, Cast and Reel must match the frozen candidate. In an integrated test, do **not** demand that the entire left hand still match the old two-digit pinch at f250–294: compare the approved body/right/rod data to v2 there, the intended left hand to the wrap study, and the open/close sequence to actual shaft geometry. Test the knob exit and single return separately. Review the rendered transition before approval.

The saved transition-only candidate `pull-transitions-only.blend` delays docking until the forearm is lined up and opens the index about its own joint before closing around the parked knob. An exploratory 1/8-frame outer-window scan found single exit and return contacts, no tested palm/cuff vs vest hits, and a 44.2° peak wrist bend. Confirm independently; the candidate does **not** contain the whole-hand wrap.
