# Accepted Angler baseline — independent technical check

No `.blend`, accepted GLB, demo, or project tool changed. This is a baseline, not a rough-candidate approval or migration.

## Reproduce

From the repo root (first two commands write no project source; the probe writes here):

```sh
V=assets/characters/angler-locomotion/review/rough-01/validation
B=$HOME/.local/opt/blender-4.5.16-linux-x64/blender
N=$HOME/.nvm/versions/node/v22.21.1/bin/node
A=assets/characters/angler-locomotion/source/angler-locomotion.blend
sha256sum -c "$V/inputs.sha256"
"$B" -b "$A" --python-exit-code 1 --python tools/check_angler_walk.py
"$B" -b "$A" --python-exit-code 1 --python "$V/measure-source.py"
"$N" "$V/run-browser.mjs"
python3 "$V/summarize.py"
```

The two intermediate per-vertex JSON files are regenerable and not retained; `series.json.gz` is the compact numerical record. `results.log` reports per-interval signed values, all ranges and extrema. The first two browser logs were harness errors during development (mesh selector/array nesting), not asset validation failures. The final probe uses Chrome and the repo's Three.js 0.164.1 `GLTFLoader`, `AnimationMixer`, and CPU evaluation of actual skinned mesh vertices; no importer approximation or generated pose comparison.

## Steady movement

Blender 4.5.16 source at 24 fps, Z-up/−Y forward; conversion to GLB Y-up/+Z forward is `(X,Z,−Y)`. 1 Blender unit = 1 scene metric unit (scale 1.0). Unturned constant-speed world root translation is along +Z for runtime, at 1.782 / 4.20 / 8.478 units/s. There are 160 actual sole vertices per side, matched at identical bind positions on each GLB (604 split export vertices per side; sole skin influence is the corresponding foot). Sole envelope is minimum animated sole Y, on a flat floor at Y=0. No view/camera threshold is used to infer physical support.

**Window definition:** Start at each near-plane landing key (left at f1, right at f17/9/7), then take the run of consecutive 24 fps keys whose sole envelope is within ±0.003 units. This brackets the loaded phase, not a claim of uninterrupted contact: separately sample each subframe at 32 samples per source-frame interval (768 Hz-equivalent; ~1.30 ms). Walk f34 is the next cycle's f2, with world translation continuous. Time is `(f−1)/24`; Run f5/f13 are last near-plane keys, with first departure keys f6/f14 at +0.050; Sprint f4/f10 last, f5/f11 at +0.166667. Look through the full window even while the sole dives or lifts, rather than omitting those observations. The GLB Run phase leaves +0.003 between takeoff offsets +0.25 and +0.5 frames; Sprint is briefly below plane after its last key then leaves +0.003 within that same quarter-frame bracket. This is geometrical contact only, not pressure/weight or collision physics.

For each interval pick the **same indexed vertex** in the two poses minimizing `Y_before+Y_after`, and take its signed world ΔZ. Sum signed moves (net) and absolute moves (total proxy slip); no jumps between different instantaneous low vertices. The point may change between intervals as the boot rolls. Fine absolute totals are sampling- and interpolation-dependent and are not the actual path of one sole point. Table values are scene units (max / signed net / sum of absolute ΔZ across 24 fps intervals):

| Clip/side | Loaded keys; duration | Source max / net / total | Runtime max / net / total |
|---|---|---|---|
| Walk L | f1–18; 0.708333 s | .0001202 / −.0000589 / .0004317 | .0001209 / −.0000592 / .0004331 |
| Walk R | f17–34; 0.708333 s | .0001208 / −.0000582 / .0004347 | .0001209 / −.0000588 / .0004345 |
| Run L | f1–5; 0.166667 s | .0000788 / +.0000326 / .0001265 | .0000795 / +.0000329 / .0001293 |
| Run R | f9–13; 0.166667 s | .0000793 / +.0000332 / .0001271 | .0000792 / +.0000328 / .0001275 |
| Sprint L | f1–4; 0.125 s | .0021278 / +.0020280 / .0022276 | .0021277 / +.0020277 / .0022277 |
| Sprint R | f7–10; 0.125 s | .0021273 / +.0020281 / .0022265 | .0021272 / +.0020271 / .0022272 |

Sprint's largest stride-direction key interval is f2→3/L and f8→9/R. Fine GLB absolute totals L/R are Walk .0084204/.0091023, Run .0224306/.0224303, Sprint .0244933/.0244930; dense net and max increments in the log. Source subframes are **not** representative of GLB subframes: worst source→runtime sole point distances in stance are .025115 Walk, .039580 Run, .088920 Sprint vs ≤.00000554 over whole-frame keys for all gaits. Do not treat the dense source totals as browser slip or upgrade pace based on those totals alone.

| Clip/side | Source: min Y; max Y if notable | Runtime: min Y; max Y if notable | Runtime samples below / inside / above ±.003 |
|---|---|---|---|
| Walk L | −.004992 f11.406 | −.001525 f14.5 | 0 / 545 / 0 |
| Walk R | −.007796 f17.5 | −.002715 f17.5 | 0 / 545 / 0 |
| Run L | −.022392 f2.656 | −.006693 f1.5 | 84 / 45 / 0 |
| Run R | −.021154 f10.656 | −.006693 f9.5 | 84 / 45 / 0 |
| Sprint L | −.035393 f1.625; +.053012 f2.281 | −.019496 f1.5; +.041257 f2.25 | 58 / 12 / 27 |
| Sprint R | −.064042 f7.5; +.049088 f8.25 | −.019496 f7.5; +.041258 f8.25 | 58 / 12 / 27 |

**Interpretation:** The canonical check exited 0: Walk L/R `.0001` rounded (source checks absolute sole height `<.003` at the named keys, drift `<.01`), and Run/Sprint/Walk endpoint values all pass `np.allclose(...,atol=1e-5)` (default relative tolerance also applies). Runtime sampling independently sees maximum endpoint component changes Walk `3.52e-7`, Run `2.86e-7`, Sprint `4.77e-7`; 93 tracks each, 33/17/13 unique timestamps respectively, constant tracks use discrete sampling and moving tracks use Three's linear/quaternion interpolation. This is endpoint pose closure, not a velocity or visual seam pass. Walk GLB passes the ±.003 band across both brackets; **Run and Sprint exceed that diagnostic band** between keys (not a pre-existing formal validator failure). All-vertex min Y over the GLB leg/boot mesh equals the low sole minima, indicating outsole-floor penetration, not evidence of bare skin, cuff, or knee passing through the floor. Sprint alternates between sink and clearance *inside* its keyed support bracket; 224/384 GLB samples are both-soles-above-band, including intended flight and in-bracket loss of support. Run 232/512; Walk 0/1024. Ground markers/overlays, intersections with another boot, actual River bank surfaces, hand/satchel collisions and projection overlap are not classified by this probe.

## Cross-rig Walk

Both assets load with embedded textures. Locomotion: 8 skinned meshes, 17,507 triangles, one illustrated material/PNG. Minnow: 128 character skinned meshes of 167 total, 19,460 asset triangles including equipment, five materials/two PNGs (152 meshes have a loaded color map). With both model parents unrotated, rest visible skin heights are 4.4400 (Locomotion) vs 4.3474 (Minnow); these are **loaded default poses**, not differing bind unit scales. Common-joint parent relationships agree, and matched inverse-bind values are exactly equal in the probe. Loaded local/world joint matrix components differ by up to 1.9318/1.7089 before animation (Minnow has a posed default, not the locomotion T stance). Important for any initial/partial-weight blend. Root stays Y-up, the eyes remain in front of the head along +Z in Walk, sidedness is unchanged; with demo home yaw −π/2 the same local forward becomes world −X.

The native locomotion clip is the control. Cloned tracks were mapped by raw glTF skin-joint identity to the actual Three.js resolved target node, with `PropertyBinding.findNode` identity checked; only belt cloth translation/rotation/scale dropped. Ran one cycle with forward 1× mixer updates at fixed 60 Hz simulated time (82 chronological samples including endpoints), then 1,025 samples across the full 32-frame cycle as a deterministic verification sweep (flat floor, common parent travel `1.782*t`). All 90 mapped channels play on target; common-joint world matrices, sampled hand/foot/head/hips/finger origins, and both deformed sole meshes agree with the control to measured precision (exact 0 pointwise/matrix differences in this runtime). Cross-rig sole envelopes and signed drift are therefore the Walk GLB result above, not an independent cure for its residual sink. Full XYZ ranges and chronological sample results are in `results.log`/`series.json.gz`.

The towel does **not** disappear: 19/21 mapped towel vertices (73 split vertices in the merged export) have `belt_cloth` influence on the control; all 21 are rigidly hip-weighted on Minnow. The Minnow towel loses secondary flutter but still follows the hips. Largest measured point separation **.054852 units at f7 (t=.250 s)**, predominantly longitudinal; f1 maximum .003856. The away-from-bank camera estimate is up to 2.995 px at 720 px image height; this is a projected displacement, not an occlusion/visibility verdict. Rod/lure, hand clearance and non-sole deformation or expression parity were not accepted by this test. This is a body Walk compatibility pass with a garment exception, not a shared runtime go-ahead.

**Reverse is inventory only, not playback:** Minnow Cast/Pull/Reel each have 95 channels; 60 joint channels and 35 non-joint channels (armature, rod/line/guide/crank, finger/face/clothing morphs, and STEP lure/drop visibility included). A joint-only track transplant cannot validate or preserve them. No reverse Cast/Pull/Reel playback, 1.25 s cue, rod grip, sockets or transition were tested here. No authored Idle in accepted locomotion (demo holds Walk f18), so Idle loop checks do not apply; real-input blends/terrain are assigned to the demo checker. Broader art, morph and material-render comparisons skipped.

## Candidate gates to request

1. Preserve the accepted controls and hashes. On the exact candidate source and loaded GLB, repeat original Walk windows for comparability and also re-derive actual stance windows for each gait. At 24 fps aim at **no worse than .000121 max and .000435 summed displacement** per Walk window at 1.782; preserve its measured GLB floor band (±.003). Proposed rough triage: at 4.2 and 8.478 keep Run/Sprint key displacement and fine absolute-slip totals no worse than their matching L/R controls; explicitly improve/approve deviations from the ±.003 band, prioritizing Sprint f1.5/f2.25 and f7.5/f8.25, Run f1.5/f9.5. Do not 'fix' contact by moving the floor or discarding out-of-band samples. Study swing clearance separately; sample both authored and exported between-key paths and the loop seam at normal playback. For unchanged takes/mapping, use ≤1e-5 sole point key parity and ≤1e-5 endpoint component delta (aligned quaternion signs); check velocity/visual closure independently.
2. If pursuing a shared rig, make the default/rest entry pose explicit and keep complete weights and animation for the towel, or get approval for a controlled fallback. Re-run full-cycle mapped-vs-native world motion with **≤1e-5** max common-joint matrix and hand/foot/sole position error for unchanged control Walk; compare both tolerance-band/contact parity and f7 towel close-up/gameplay read. Any accepted clip authored anew should be compared with its own intended native playback, not forced to match an old pose trajectory.
3. Before migration, test the full **reverse** runtime graph in a separate candidate: Cast/Pull/Reel time mapping, character and armature tracks, correct equipment/morph/sockets/STEP event, planted boot and both grips, facing, f31/1.25 s tip release world transform, and Reel loop; then actual-input idle/sideways Walk→Cast and return in gameplay camera. The existing dual-model behavior remains the control until this passes and is reviewed.
