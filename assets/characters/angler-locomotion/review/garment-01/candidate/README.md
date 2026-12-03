# Garment 01 · trial complete, locked control retained

**Decision:** Neither localized repair passed. The review pair is **byte-for-byte Rough 01**, not a repaired candidate. The source and export are locked for separate runtime and visual review; nothing was promoted.

| Review file | SHA-256 |
|---|---|
| [angler-garment-01.blend](angler-garment-01.blend) | `d8b68782c43014a8b7ff5b6e6676303b5613b5b450fdc87fa49c43cda4cf4421` |
| [angler-garment-01.glb](angler-garment-01.glb) | `9485979dc7ff4356b282561756d71e045f4bf55fa4a78fa3861788c9980c083b` |

[Locked stage at both marked ticks](locked-stage.jpg) · [A at t0316](A-t0316.jpg) · [A neighboring poses](A-neighbors.jpg) · [B at and after t0608](B-t0608.jpg) · [Left swing and settled Idle](bilateral-idle.jpg)

## A · lower-sock weights (rejected after two trials)

Only source vertex IDs **32–47 on each sock** changed. A1 transferred the bottom ring from 100% shin to 100% foot. A2, informed by a fixed-pose [ring leverage check](sock-leverage.json), used 90% shin / 10% foot at that same ring. Source positions, all boot/body weights, and both higher sock rings were locked. No other vertices edited.

At t0316 A1 cleared the **34 R sock/upper triangle crossings** and removed the sock witness, but exposed a new **bare-skin cuff witness** below the rim. The skin triangles and their paths did not change: the sock had been covering them. The t0316 exposed skin had a maximum confirmed outward excess of **0.016 u** in the samples; a separate R skin/upper witness reached **0.064 u** at t0606. Over the trace, 15 R skin/cuff and 23 R skin/upper ticks had strict witnesses in A1; neither pair had any in Rough 01. A1 also changed the continuous cream coverage at the join in the lower-side detail.

A2 produced no strict bare-skin witness, but did not fix the join. It traded less visible sock on the upper for a **new visible sock/cuff poke at the same t0316 tick**. A2 also increased total confirmed sock witness area at the following marked neighbor t0318 and uncovered more of the known trouser roll/upper crossing at some ticks.

| R exact replay tick | Rough 01: upper / cuff | A1: upper / cuff | A2: upper / cuff |
|---|---:|---:|---:|
| t0316 sock: wall-crossing pairs | 34 / 31 | 0 / 41 | 34 / 32 |
| t0316 sock: confirmed projected-area proxy | 37.65 / 0 | 0 / 0 | 13.62 / **32.97** |
| t0318 sock: confirmed projected-area proxy | 48.51 / 0 | 0 / 0 | 41.42 / **49.15** |

At t0316 A2's remaining upper witness reached **0.056 u** outside (control **0.090 u**); the new cuff witness reached **0.022 u**, rising to **0.027 u** at t0318. On the opposite swing t0628, physical L sock/upper crossing pairs fell **45 → 37** with A2, but did not clear. The full-trace R upper result improved **76 → 42 strict ticks**, yet R cuff cumulative proxy worsened **359.63 → 403.39**, and the new marked cuff patches block retention. No third weight trial.

## B · inner turned-hem edge (rejected on marked-face geometry)

The turned hem is a **capped loft**, not a fabric ring with a separate inner wall. The available inside-corner approximation recessed the posterior arc of the bottom bevel/cap edge, IDs **66–74 per side**, by up to **0.02953 u**, tapering to zero. The outer profile rings, weights, atlas/UVs and exported smooth normals stayed fixed. The lower-side Idle comparison did not show a meaningful outline change.

At t0608 the marked R roll/cuff result remains **23 wall-crossing triangle pairs**, **0.02387 u** outside the cuff and **0.03591 u** below its rim, with the same boot **0.03711 u** behind the cloth along the gameplay ray. The strict area proxy for this witness is **16.50 → 16.50**. The actual crossing face, triangle 63 (quad 31, source triangle vertices **31, 52, 32**), belongs to the exterior turned band, not the recessed edge. At t0608 even the reduced roll/upper pair count (**54 → 48**) did not improve the associated confirmed projected proxy (**29.58 → 29.58**). Across the replay the R roll/cuff proxy is unchanged; the R roll/upper proxy increases **343.49 → 435.38**. Other cap-edge offsets cannot move that fixed exterior face. No follow-up that reshapes or flattens the visible band was attempted.

## Scope, evidence and checks

- [Stage manifest](angler-garment-01.json) is a zero-byte delta. Rejected [A1](trial-A.json), [A2](trial-A2.json), [B](trial-B.json) manifests include each source vertex's data before/after and every matching split export row. Relative to the locked GLB, A1 changes **96 JOINTS_0 rows** (96 bytes); A2 changes **96 JOINTS_0 and 96 WEIGHTS_0 rows** (768 bytes); B changes **54 POSITION rows** (306 bytes). No other GLB bytes changed, including JSON, topology, normals, texture data, node and skin/rest channels, and all animation key data. Source checks compared scene object transforms, rest bones, actions and NLA, packed images, and mesh positions, weights, topology, UVs and material slots outside the exact deltas.
- [Detailed measures](metrics-control-A-A2-B-stage.json) · [entire 60 Hz bilateral wall survey](survey-control-A-A2-B-stage.json.gz). GLB split rows are matched to the indexed face sets before deformation; Three.js replays the locked clip times/weights at **all 1,020 locomotion ticks**. All 31 joint skinning matrices and each vertex of both boots (including the soles) are exact between variants throughout. Replay-vs-browser lower-boot height differed by at most **0.00000556 u** from the rounded recorded inputs. Both upper sock rings have zero posed vertex displacement relative to control. No bind exterior was found. Settled Idle samples such as t0, t550 and t870 have no new strict exterior witness; the staged seams, outline, material reads and occlusion are byte-identical.
- Strict witnesses require a same-side boot wall triangle intersection, a surface sample outside the boot volumes, and actual visible triangle ordering with the same boot behind it in the Riverside view. A crossing or broad proximity without visibility is not a confirmed poke, and the normal insertion through the cuff's capped top is not classified as a wall leak. `strict_px_proxy` sums projected sampled surface portions, **not** a raster pixel count. Side renders use the same GLB posed points with the unlit atlas, from a matched lower camera; the L-side camera at t0628 shows the far limb's outer edge. The survey is conservative and cannot rule out unsampled pixels, camera angles, or sub-tick events in the rejected trials.
- [Live parity](live-parity.json): the Chrome replay of the exact stage and each trial matches all **1,212 rows byte for byte**, also against the original trace (including input, root, yaw, camera, gait phase/blends and boot contact probes); same-tick fishing switch taps, loads, and release data match. Cast releases at **+1.250 s** (t1011, t1167), same world tip. **37** native matched control/stage captures are byte-identical. No unexpected messages in any browser run. Existing Run transition, Idle-to-Cast and boot/garment issues are **not** repaired by this study.

**Escalation:** If either defect is important enough to reopen, get explicit approval for a coupled lower sock/shin-to-boot insertion redesign (A) or clearance at the actual outside lower turned band while preserving its read (B). The constraints and measured blocker are separate. No body, rig, boot, motion, or fishing edit is implied or authorized.

## Reproduce

From the repository root with Blender 4.5.16, repo Node 22 dependencies, Chrome and Python/Pillow:

```sh
D=assets/characters/angler-locomotion/review/garment-01/candidate
B=${B:-blender}
N=${NODE:-node}
export NODE=$N OPENBLAS_NUM_THREADS=1
for m in A A2 B; do
  "$B" -b --factory-startup -t 4 --python-exit-code 1 --python "$D/delta.py" -- "$m"
done
"$B" -b --factory-startup -t 4 --python-exit-code 1 --python "$D/delta.py" -- stage control
"$B" -b --factory-startup -t 4 --python-exit-code 1 --python "$D/probe.py" -- control A A2 B stage
"$B" -b --factory-startup -t 4 --python-exit-code 1 --python "$D/probe.py" -- control A --leverage
"$B" -b --factory-startup -t 4 --python-exit-code 1 --python "$D/probe.py" -- control A A2 B --details
for m in control A A2 B stage; do "$N" "$D/live.mjs" "$m"; done
python3 "$D/evidence.py"
```

The rejected trial pairs and raw captures are disposable. Keep the exact staged pair, manifests, and comparison evidence. Scripts write only in this directory and read both prior reviews without modifying them.
