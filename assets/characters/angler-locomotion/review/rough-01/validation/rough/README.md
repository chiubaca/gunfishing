# Rough 01 — independent export and support check

**Technical check only, not visual approval or signoff.** Exact staged GLB SHA-256 `9485979dc7ff4356b282561756d71e045f4bf55fa4a78fa3861788c9980c083b`; staged Blender SHA-256 `d8b68782c43014a8b7ff5b6e6676303b5613b5b450fdc87fa49c43cda4cf4421`. No protected or staged input modified. See [inputs and script hashes](inputs.sha256), [verification](checksums.log), [static/channel output](integrity.log), [browser log](browser.log), [exact measurements](measure.log), and [compressed stance traces](series.json.gz).

## Passed

- GLB loads in Chrome `158.0.8127.36`, Three.js `0.164.1`. Same Y-up/+Z asset transform, rest bounds, 8 skinned meshes, 17,507 triangles, 31 joints, one illustrated material and a decoded 4096×4096 PNG on all eight meshes. All original non-animation JSON fields (apart from append-only buffer bookkeeping), all 322/323 original accessor/view entries, and all 3,867,288 original BIN bytes are identical. This covers topology, UVs, atlas, weights, skeleton and inverse binds. Source is metrically unchanged at 24 fps; fingerprints agree on 130 mesh objects (positions/topology/UVs/weights/shape keys/slots), rest bones/rig transform, packed image, and the nine source material graph inventories.
- All **93/93** tracks per clip resolve to their intended loaded bone and TRS property. Native mixer stepped 1× at 60 Hz in order, then sampled at 768 Hz. Durations: Idle `3.0`, Walk `1.333333373`, Run `.666666687`, Sprint `.5` seconds. Absolute endpoint channel delta (quaternion sign aligned) Idle `0`, Walk `3.52e−7`, Run `2.86e−7`, Sprint `4.77e−7`, all `<1e−5`. Root-adjusted sole seam position errors `<1e−6`; velocity continuity is **not** established (see below).
- Idle at zero travel: **2,305 samples per side** in both source and GLB. GLB sole point motion `0`; lowest-vertex heights `+3.84e−8 L` and `−2.91e−7 R`. Blender max point motion `3.14e−7`, floor error `<2.79e−7`. Both pass `<1e−6` for absolute height and point motion. Accepted has no authored Idle; no same-clip Idle baseline.
- **Walk soles unchanged exactly** across the entire GLB cycle at all sampled poses. Only six arm rotation channels differ; locomotion, hips, fingers and timing are protected. Blender non-arm Walk F-curves match exactly, with up to `2.90e−6` evaluated sole-point difference on loading/evaluating the respective sources. Run and Sprint retain all original leg rotations at the whole-frame keys (up to quaternion sign); all inserted leg keys are strictly within their own support spans. Outside those spans, full runtime sole trajectories agree within `5.93e−9` units at the sample grid. Source Run/Sprint also adjust hips interpolation in stance; exported hips tracks are unchanged.
- The **canonical** `tools/check_angler_walk.py` is byte-identical to Git HEAD (blob `794b81fbdf83e692ff7683a69873693c9847c288`) and exited `0` on the accepted control: both drift values round to `.0001`; all three legacy endpoint checks pass. It does not target the staged candidate. Worker `build.py`, `check.py`, and the geometry helper are fingerprinted; the worker measurements identify the same candidate hash. The independent checks do not import or run those scripts: `build.py` rewrites candidate assets; `check.py` writes the staged measurements and includes out-of-scope checks.

## 768 Hz steady support, exact loaded GLB

Same baseline windows; 160 mapped original sole vertices per side (604 GLB splits each, seam weights checked). Flat Y=0 plane, straight +Z travel, 32 substeps per 24 fps frame. Frame mapping `t=(f−1)/24`; Walk R f34 wraps. Window includes both endpoints. Horizontal ΔZ compares the same vertex in each interval, selected by minimum summed before/after Y. Fine total sums **absolute** ΔZ over all intervals; it is a rolling contact proxy, not a fixed point's travel, a net stride error or vertical motion. Complete signed key increments, fine max/net and source values are in the log.

| Clip / speed | Side / frame window | Rough keyed max / abs total | Fine horizontal abs total: control → rough | Rough sole Y min at frame; samples within ±.003 |
|---|---|---|---|---|
| Walk 1.782 | L f1–18 | .000120901 / .000433097 | .00842038 → same | −.00152451 f14.5; 545/545 |
| Walk 1.782 | R f17–34 | .000120912 / .000434537 | .00910225 → same | −.00271522 f17.5; 545/545 |
| Run 4.20 | L f1–5 | .000079451 / .000129258 | .0224306 → .00279360 | −.000133772 f1.0625; 129/129 |
| Run 4.20 | R f9–13 | .000079208 / .000127518 | .0224303 → .00279298 | −.000133515 f9.0625; 129/129 |
| Sprint 8.478 | L f1–4 | .002127735 / .002227723 | .0244933 → .00313911 | −.000405975 f1.0625; 97/97 |
| Sprint 8.478 | R f7–10 | .002127173 / .002227206 | .0244930 → .00313905 | −.000405943 f7.0625; 97/97 |

Run's baseline minimum was `−.006693`, with `45/129` in band per side; Sprint's baseline range was about `[−.019496,+.041258]`, with `12/97` in band per side. Rough Run upper envelope `≤+3.75e−7`; rough Sprint `≤+6.54e−7`. All named original Run sink and Sprint sink/lift anchors are now within `2.75e−7` units of Y=0. The fine horizontal total separately falls about **87.55%** in Run and **87.18%** in Sprint. Keyed slip is retained, including Sprint f2→3/f8→9. Candidate source→GLB worst stance point deltas are `4.64e−6` Run and `6.22e−6` Sprint; Walk retains a source-vs-GLB subframe difference up to `.02512` (not a new runtime change).

## Warnings and boundaries

- **Same file, different numerical backend.** The worker's audit uses a reconstructed Blender/mathutils sampler; this check uses the actual browser mixer and its skinning. On this exact candidate, the browser gives a slightly deeper in-window floor minimum than the staged readout (Run `−.000134` vs `−.000090`, Sprint `−.000406` vs `−.000343`). Browser Run fine horizontal total is slightly **higher** (`.002793` vs `.00261`), Sprint **lower** (`.003139` vs `.00363`). Direction and band decisions agree; use the runtime numbers for browser parity. The probe does not isolate the numerical implementation differences further.
- **Sprint takeoff still leaves the band outside the assigned correction.** At f4.125/L and f10.125/R the sole dips `−.004307` (five below-band samples per side in the first interval after support), **unchanged from control**. Run also has an unchanged shallow post-support dip `−.000557` at f5.09375/f13.09375. These are outsole-floor measurements, not bare-skin/cuff contact or terrain collision. Rough Sprint both-soles-above-band count over the cycle drops from `224/384` to `170/384`, consistent with removing the in-bracket lift; not proof of gameplay takeoff feel.
- **Position closure is not velocity closure.** One-sided, 1.302 ms sole-velocity diagnostic at the wrap increases on landing L from `4.96→5.08` units/s Run and `10.51→10.97` Sprint (maximum Euclidean point velocity difference); R and Walk unchanged, Idle zero. No perceptual threshold applied. Check the seam, takeoff and recovery in the gameplay review rather than treating a closed endpoint as a motion pass.
- Skipped: hand/costume collision or art re-review, visual seam/framing/actual input, terrain, reverse rig and fishing cue. No migration, gameplay or release recommendation. No new morph/socket workflow required; existing export data are unchanged.

## Run from repository root

```sh
A=assets/characters/angler-locomotion/review/rough-01
V=$A/validation/rough
B=$HOME/.local/opt/blender-4.5.16-linux-x64/blender
N=$HOME/.nvm/versions/node/v22.21.1/bin/node
C=assets/characters/angler-locomotion/source/angler-locomotion.blend
sha256sum -c "$V/inputs.sha256"
"$B" -b "$C" --python-exit-code 1 --python tools/check_angler_walk.py
"$B" -b "$C" --factory-startup -t 4 --python-exit-code 1 --python "$V/source-probe.py" -- control
"$B" -b "$A/candidate/angler-locomotion-rough.blend" --factory-startup -t 4 --python-exit-code 1 --python "$V/source-probe.py" -- rough
python3 "$V/integrity.py"
"$N" "$V/run-browser.mjs"
python3 "$V/measure.py"
```

Per-point `*.npz` and `runtime-data.json` are regenerable working files, not retained. **Next:** review this exact candidate at 1×. Specifically watch Sprint f4→5/f10→11 and L seam; keep the tested Walk and Idle parity gates, and track any later contact adjustments against both the same support windows and the first post-support interval. Do not widen the patch without a visible reason.
