# Rough 02 — pose trials stopped; locked control retained

The staged pair is a **byte-for-byte copy of locked Rough 01**, not an improved motion candidate. None of the Run swing, Idle stance, or Idle arm trials passed all protected checks. Work stopped on the failed gates; no broader correction has been made.

- [`angler-locomotion-rough-02.glb`](angler-locomotion-rough-02.glb) SHA-256 `9485979dc7ff4356b282561756d71e045f4bf55fa4a78fa3861788c9980c083b`
- [`angler-locomotion-rough-02.blend`](angler-locomotion-rough-02.blend) SHA-256 `d8b68782c43014a8b7ff5b6e6676303b5613b5b450fdc87fa49c43cda4cf4421`

## Rejected: forward Idle arm

The two Idle arm variants led with the left elbow and brought the forearm and wrist farther forward. Breathing and the other arm were unchanged. [**Idle → Cast**](idle-cast-ab.jpg) uses the actual input replay. At `t936`, the left wrist screen jump was **63.07 px accepted / 109.58 Rough 01 and staged / 82.22 trial A / 72.45 trial B**. Neither trial reached the accepted control. Trial B's pose proxy over all Idle phases was **71.83–72.79 px**; the phase sweep is not an input replay. With B's arm by itself, foot and R wrist Cast-entry metrics match Rough 01, but the L wrist's sideways Cast and cancel jumps grow **+0.88 / +1.00 px** (still below accepted).

**Blocking regression:** the posed-surface check across 118 actual Idle-blend ticks found a new L gauntlet/case-flap crossing during **Walk → rest**. At `t525`, Rough 01 is clear; A penetrates **0.02181 u** (22 triangle pairs for the worst part pair), B with unchanged stance **0.09121 u** (44). Both Idle-only poses look clear in isolation, but the blend is not. The arm variants clear some existing Rough 01 crossings at other edges; the new Walk-stop crossing and residual Cast jump were not acceptable. [Same-tick gameplay](idle-case-ab.jpg) · [L-side detail](idle-case-detail.jpg) · [A blend audit](trial-idleA-validation.json) · [B arm-only audit](trial-armB-validation.json).

The restored control matches the full **1,212-tick real-input replay** including stationary Idle soles, Walk and Run/Sprint planted windows, and both Cast releases at **+1.250 s** (t1011/t1167). Same hashes, same curves, same rig/art; no runtime, blend/turn, fishing, or control edits. See [offline checks](angler-locomotion-rough-02-validation.json) and [input measurements](live-comparison.json).

## Rejected: grounded foot offset

The same modest stance offset used in both arm trials moved the Idle R heel anchor **0.05 u outward, 0.02 u forward** with 6° more toe-out, keeping both soles grounded. The seemingly better Run edge numbers came with a **Walk start regression**, so the locked stance was restored. This leaves the original Run transition regressions unresolved.

| Replay measure, scene units | Accepted | Rough 01 | Trial stance | Staged |
|---|---:|---:|---:|---:|
| t582→583 turning Run start, R | .63505 | .67208 | .58707 | .67208 |
| First 20 Run-start steps, max near-floor R/L | .63505 | .67208 | .60578 (R, t584) | .67208 |
| t837→838 Run stop, R | .04650 | .19478 | .17048 | .19478 |
| t192→193 Walk start, R | .25058 | .23445 | **.59563** | .23445 |

[**Run transitions and rejected stance**](stance-ab.jpg) use the exact control/trial/staged ticks. Sole step is the previous method's nearest-plane material point shared between the **two ticks of each run**, not necessarily the same vertex across models/poses. The offline replayed [contact pairs](angler-locomotion-rough-02-check.json) also list the locked vertex; the stage exactly preserves Rough 01.

## Rejected: swing changes

The same confirmed sock/upper and roll/cuff crossings remain in the stage. Neither trial changed Walk/Sprint tracks or hardware. Each tested the R Run recovery and the L half-cycle counterpart. Trial A uncurls the swing ankle toward the shin by up to 32° without moving the ankle joint. Trial B uses a later 23° uncurl with up to 0.22 u downward ankle travel, IK knee bend, and the same landing/takeoff and loaded key data. Both lowered the camera-visible cloth on the marked frames; this was checked in the actual blended poses, not by masking boots or separating phases.

| Exact replay tick and physical pair | Rough 01 | A | B |
|---|---:|---:|---:|
| t316 R, sock / ankle upper crossing pairs | 34 | 0 | 0 |
| t608 R, trouser roll / exterior boot cuff crossing pairs | 23 | **36** | 16 |
| t608 R, swing sole minimum | +.36836 | +.31162 | **+.08293** |
| t585 L, low sole during Run start | +.05587 | see A pose check | **−.14579** |

Both erased the strict camera witness at t316 and t608; A increased actual roll/cuff crossings at t608 and worsened the t583 L descent from **−.0522 to −.0876 u**. B reduced the physical crossing but did not clear it, flattened the visible swing/roll arc, and increased Run-start ticks below **−.03 u** from **1 to 5** through the Idle blend. B's isolated loaded Run windows still stayed **129/129 samples per side** inside ±.003; that pass does not excuse the input failure. The all-tick pose scan also checks neighbors and the homologous L recovery (t628, Run f11.90); it uses a conservative projected surface proxy rather than a literal pixel-area mask. [Swing silhouettes and rejected B](swing-ab.jpg) · [A scan](trial-swingA-check.json) · [B scan](trial-swingB-check.json). No third trial.

**Decision requested before any broader repair:** a tightly scoped construction/weight study of the lower sock's transition toward the foot could address the upper leak without cutting the swing. The thigh-led trouser roll at deep flexion is independent; it would need its own local roll/collar clearance decision. The Run start/stop and hard Cast swap would likewise need separate transition approval if still prioritized. None is authorized by this pass. Keep the accepted assets and staged pair unchanged.

## Reproduce

From the repo root (Blender 4.5.16, Node 22, system Pillow, Chrome and repo dependencies):

```sh
D=assets/characters/angler-locomotion/review/rough-02/candidate
export OPENBLAS_NUM_THREADS=1
# Set B and N to the Blender and Node executables if not on PATH.
B=${B:-blender}; N=${N:-node}
"$B" -b --factory-startup -t 4 --python-exit-code 1 --python "$D/delta.py"
"$B" -b --factory-startup -t 4 --python-exit-code 1 --python "$D/validate.py"
"$B" -b --factory-startup -t 4 --python-exit-code 1 --python "$D/compare.py" -- angler-locomotion-rough-02.glb
for spec in 'swingA swing 0 32 0' 'swingB swing 0 23 .22 0' \
            'idleA idle 12 42 -.05 -.02 -6' 'idleB idle 16 54 -.05 -.02 -6 36' \
            'armB idle 16 54 0 0 0 36'; do
  "$B" -b --factory-startup -t 4 --python-exit-code 1 --python "$D/delta.py" -- --trial $spec
done
for name in swingA swingB; do
  "$B" -b --factory-startup -t 4 --python-exit-code 1 --python "$D/compare.py" -- "trial-$name.glb"
done
for name in idleA armB swingB; do
  "$B" -b --factory-startup -t 4 --python-exit-code 1 --python "$D/validate.py" -- "trial-$name.glb"
done
for name in baseline rough01 angler-locomotion-rough-02.glb trial-idleA.glb trial-idleB.glb trial-swingB.glb trial-armB.glb; do
  "$N" "$D/live.mjs" "$name"
done
python3 "$D/evidence.py"
"$B" -b --factory-startup -t 4 --python-exit-code 1 --python "$D/case_detail.py"
```

The trial GLBs and full capture directories are disposable; [selected exact replay rows](live-edges.json.gz) and summary evidence are retained. `live.mjs` uses the existing real-input replay with only readback/output and GLB-path substitution. The default builder copies the exact locked originals into this output directory and never writes to controls.
