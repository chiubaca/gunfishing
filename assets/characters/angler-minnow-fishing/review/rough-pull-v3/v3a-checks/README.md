# v3a independent saved-source check

Candidate `angler-minnow-rough-pull-v3a.blend`: SHA-256 `724b70640a21275171c34dcc7a9db4cd6ac2c82baa838ba6d7a39774bff7a472`. Controls: frozen v2 `d55d9be6af156578e89f46f3527092951bdd7ba8ae64bd2cdd097d33e2b1a75d`; independently validated transition layer `017a9c53a6fd32677986034ecfe79d2a9ffbd792a9c0f85cf8081522ae41911d`. Blender 4.5.16. No source edits, runtime/export or motion-art signoff. All time ranges are inclusive sample centers.

A direct 1/16-frame triangular-surface scan of all 226 exterior samples in f245–250 and f294–303 found zero cuff/palm hits against 18 wardrobe pieces and only the intended index/thumb–knob contacts among 31 rod gear meshes. Both leave after f247.125. Thumb enters once at f301.0 (0.000262 BU sampled depth; peak 0.003037 at f302.1875), index at f302.375 (0.0000779; peak 0.000882 at f302.6875); there is no sampled separation through f303. Exterior wrist peak 44.240° at f247.25. Scene/NLA timing matches both controls. See `outer-evidence.txt`.

Main diagnostic: 1/8-frame evaluated transfer/hold and protected-signature comparison, actual flexed shaft triangles and parity-sampled depths. It uses the study definitions for distal pad versus cap, thumb/palm opposition around the local shaft centerline, and their thresholds (loaded penetration 0.0001–0.010 BU, opposition >95°, terminal setback >0.035 BU, transit penetration <0.012 BU, wrist <45°). No force estimate or proof of between-sample clearance. Reproduce from repository root, using the isolated scratch diagnostic:

```sh
d=/tmp/opencode/pull-v3a-check.3ZVmcklO
blender -b --factory-startup -t 4 --python-exit-code 1 --python "$d/check.py"
blender -b --factory-startup -t 2 --python-exit-code 1 --python "$d/outer.py"
python3 "$d/summarize.py" "$d"
python3 "$d/outer-summary.py" "$d"
```

Digit gate contract supplemental check (`gates.py`, exit 0): all 10 gate F-curves and all 18 shape-key driver mappings match the frozen wrap-study component `ba6f1427819c8f191ed31fd39a7a598bf2923390c8ddb435ef438df14d1d32a3` exactly. Gate-curve SHA-256 `432ac3321706450ebe5b8090e5a497d558cbb123837193190e0cc1b832e0b4aa`; driver mapping `d3ec6a0981e316de46f7e6450387b65c1b63ef61319aa7453cf163d31745d614`.

**Rough-motion review only — not accepted.** All four finger pads, thumb and palm contact the evaluated blank by f254.625 (lift begins f255), with 257/257 loaded samples and resolved opposition. Cast/Reel hashes match. See `evidence.txt` and `collisions.txt`. The palm and little-finger sleeve intersect the bail during the hold, the gauntlet intersects the hood at f276.5–283.25, the thumb intersects the index sleeve, and the little finger penetrates the blank too deeply on release (0.02566 BU at f288). Gear clearance and whole-clip signoff therefore fail. Aggregate protected-field hashes also need reconciliation despite passing protected curves and spot comparisons in fields.log. Ask for visual direction on the reach/closure before another fit pass. Do not change Reel.

**User checkpoint:** The user approved v3a’s open reach, four-finger closure, and timing, and confirmed the plan to retain them during clearance correction. This is not approval of the clipping or the complete Pull clip. Keep the checkpoints and Cast/Reel intact.
