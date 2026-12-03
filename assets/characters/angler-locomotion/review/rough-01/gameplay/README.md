# Riverside Field Trial — Rough 01 matched replay

## Run it

From the repository root, with Node 22, the repo's npm dependencies, Chrome, GStreamer (`jpegdec`, `vp8enc`, `webmmux`) and Python/Pillow:

```sh
node demos/angler-locomotion/review/rough-01/replay.mjs baseline
node demos/angler-locomotion/review/rough-01/replay.mjs candidate
```

`CHROME=/path/to/chrome` overrides the Chrome executable. Candidate mode expects
`assets/characters/angler-locomotion/review/rough-01/candidate/angler-locomotion-rough.glb`
with an `Idle` action in addition to `Walk`, `Run` and `Sprint`. The second command
uses the first run's samples for per-tick parity and matched support. Open the
two WebMs side by side, synchronized at **0:00**. Both streams use the original
Riverside layout and follow camera, 1440×900 at DPR 1, and play at normal speed
with no holds, cuts or time scaling. Each video frame `j` corresponds to
simulation tick `2j`; still filenames `tNNNN` index **60 Hz ticks**, not video
frames. Short edge changes are in the 60 Hz data even when the 30 fps movie
falls between ticks.

The script starts a disposable private Vite runner and dispatches actual
Chrome keyboard events into the unchanged game handlers. Serve-only hooks take
over the game clock and renderer scheduling and read back the poses. There is
no gameplay UI, control, layout, character material, or camera override.
Sprint expiry is polled on the fixed simulation clock instead of shell wall
time. Procedural field generation retains the existing seed 381, and the replay
starts only after both GLBs load. Candidate mode substitutes the locomotion
GLB and samples its Idle at `(tick/60) % duration`, continuing the Idle clock
when its weight is zero. Walk's restart phase, weights, speed, turn, and all
game state and fishing logic are the same. The USB keyboard/touch hardware and
wall-time GPU performance are **not** tested by this offline movie.

## Input and playback index

The sample/draw at tick `n` occurs *before* the listed input, which applies to
the step ending at `n+1`. Sprint expiry is checked *inside* the step ending at
747, so that step already uses Run travel speed.

| Tick | Seconds | Input | What to look for |
|---:|---:|---|---|
| 0 | 0.000 | None | Uninterrupted 3.2 s at spawn; baseline held Walk f18 |
| 192 | 3.200 | D down | Walk start, turning out of the landing onto the side-on course |
| 312 | 5.200 | Shift down | Walk → Run |
| 432 | 7.200 | Shift up | Run → Walk |
| 522 | 8.700 | D up | Walk stop and settle |
| 570 | 9.500 | R | Reset at landing to leave room for the burst and recovery |
| 582 | 9.700 | Shift, D down | Run start |
| 672 | 11.200 | Space press | Run → Sprint |
| 747 | 12.450 | Automatic | Sprint → Run recovery with unchanged D+Shift |
| 837 | 13.950 | D, Shift up | Run stop and settle |
| 900 | 15.000 | R | Reset to landing (not a locomotion transition) |
| 936 | 15.600 | F | Idle → Cast |
| 1032 | 17.200 | Escape | Cancel; show locomotion again |
| 1050 | 17.500 | R | Reset at landing |
| 1080 | 18.000 | D down | Walk sideways from mark |
| 1092 | 18.200 | F, D still held | Walk → Cast, including re-center and yaw snap |
| 1098 | 18.300 | D up | Key release while planted |
| 1188 | 19.800 | Escape | Cancel → rest |

## Measurement key

- `*-samples.jsonl`: one row per simulation tick, including root position,
  camera, yaw, normalized phase, gait weights, actual clip sample times
  (Walk/Run/Sprint), HUD and fishing state. Units match the demo; +Y is up.
- `*-metrics.json`: peak per-tick XZ slip by foot, signed projection along
  actual travel and actual facing, source-frame equivalent, phase, world
  coordinate, and contiguous support-window path/net. The latter accumulates
  **same material-point deltas within each step**, but may choose a different
  point next step as the boot rolls. It is not a fixed-point trajectory.
- CPU skinning samples bottom boot vertices (bind-space Y ≤ 0.18, primarily
  `footL`/`footR`) through the actual posed mesh and parent world transforms.
  For a drift pair, each sole's minimum height must be within ±0.030 u of the
  nominal trial plane on both ticks, and the **same vertex** must be within
  that band on both ticks (select nearest on average). This is a practical
  near-floor support proxy, not force or contact simulation. Both minima above
  the band count as likely flight; soles below the band are tallied
  separately and excluded from the drift peak. The colored field surface is
  at Y = 0.006 and small course marks sit slightly higher.
- The first 20 simulation steps per start, blend, recovery or stop are kept
  separate from settled gait results. Starts/stops are measured even when
  linear travel is zero; a planted foot displaced by pose or turn still
  moves in world XZ. Cast/Reset are outside these gait aggregates. The
  summary asserts nominal travel on every eligible movement tick so a
  field-boundary clamp cannot contaminate the result. The
  Blender f1–f18 Walk check uses a different metric/window; its published
  tolerance should not be applied directly to these world-XZ results.
- Crops use the exact gameplay frame (nearest-neighbor enlargement only).
  Closest sampled vertex pairs prioritize close-ups, **not** proof of mesh
  penetration or a true minimum triangle clearance. Occlusion and known
  construction joins are still possible.
- `*-run.json`: scripted key events, browser messages and exact source/GLB
  hashes. At fishing switch edges the runner reads matched bone positions
  immediately before and after the real key handler. Root-local displacement
  excludes re-centering/yaw; world displacement includes it. The release tap
  reads actual Cast sampling at `effects.release`, not the HUD caption.

## Rendering comparison

The Blender Walk and Run/Sprint references are tight studio views of looping
clips at 24 fps. Riverside uses the game's wider, higher perspective camera
with a bank-offset composition near the landing. The character translates
across chalk marks, uses the existing unlit baked atlas and simple elliptical
ground shadow, and reads against the colored field instead of the dark
studio. The cream cap, navy vest and ochre soles still read; the higher angle
and smaller field scale make the far hand and boot less visible in some
poses. These are gameplay comparisons, not pixel matches to Blender.

## Baseline results

[Watch the 20.2 s baseline replay](baseline.webm) · [metrics](baseline-metrics.json) ·
[browser and input record](baseline-run.json) · [60 Hz samples](baseline-samples.jsonl).
The baseline held Walk at 0.708333 s (Blender f18) for the first 3.2 s; both
bottom probes were stationary. Chrome 158 captured all 606 movie frames at
1440×900; no console warnings/errors, page errors or failed requests were
recorded. GStreamer decoded the WebM, and `npm run build` passed with Vite's
chunk-size advisory. Two independent captures agreed on every sampled field
through tick 570 (before the added reset that avoids the field boundary).

| Window | Peak left / right XZ slip (u per 1/60 s) | Both soles lifted |
|---|---:|---:|
| Settled Walk, 1.782 u/s | 0.02865 / 0.04629 | 0 / 170 ticks |
| Settled Run, 4.20 u/s | 0.09181 / 0.09181 | 84 / 241 ticks |
| Settled Sprint, 8.478 u/s | 0.17195 / 0.17195 | 16 / 54 ticks |
| Idle → Walk | 0.20481 / 0.25058 | 0 / 20 ticks |
| Walk → Run | 0.09024 / — | 7 / 20 ticks |
| Run → Walk | 0.04071 / — | 0 / 20 ticks |
| Walk → rest | 0.03741 / 0.10030 | 0 / 20 ticks |
| Rest → Run | 0.05997 / 0.63505 | 6 / 20 ticks |
| Run → Sprint | 0.17111 / — | 10 / 20 ticks |
| Sprint → Run | 0.12666 / 0.00549 | 7 / 20 ticks |
| Run → rest | 0.04439 / 0.04650 | 0 / 20 ticks |

`—` means no comparable support pair, not zero slip. The largest transition
peak is the first step out of the landing (t583, right sole); it includes
turn and blend, not just forward travel. The largest steady peaks are the
Sprint landings at t718/t733. Full peak phase, facing, clip samples and actual
travel are in the metrics.

- [Boot overlap near Walk f13](baseline-boots-crop-t0258.jpg): silhouettes
  touch in this projection; the boot proximity probe found no pair within
  its 0.12 u search radius. This doesn't establish triangle clearance.
- [Hand/pouch crop](baseline-handWaist-crop-t0332.jpg): at t332 the near glove
  obscures the pouch edge as the blend reaches 99.75% Run. Closest sampled
  glove/waist vertices were 0.00031 u apart; not a signed penetration result.
- [Before the largest transition slip](baseline-transitionSlip-crop-t0582.jpg)
  and [near the largest steady slip](baseline-steadySlip-crop-t0732.jpg).
  The peaks land on odd ticks, so the crops use the preceding filmed tick.
- **Cast:** Both actual F inputs sampled Cast at 0 and released at clip time
  and elapsed simulation time **1.250 s** (ticks 1011 and 1167). The known
  sideways switch is visible [before](baseline-t1092.jpg) and
  [after](baseline-t1094.jpg): root re-centers 0.3564 u, yaw snaps 147.3°, and
  right hand jumps 1.98367 u in world space (1.20136 u root-local). Even from
  held Idle, the right hand jumps 1.25772 u root-local. Escape swaps the
  locomotion model back; neither swap was changed.

## Exact candidate A/B

[Compare the two streams](compare.html) · [Overview filmstrip](ab-sheet.jpg) ·
[Cast switch filmstrip](ab-cast-sheet.jpg) · [Exact A/B metrics](ab-metrics.json) ·
[Candidate run](candidate-run.json) · [Candidate 60 Hz samples](candidate-samples.jsonl).
The replay used the staged GLB at SHA-256
`9485979dc7ff4356b282561756d71e045f4bf55fa4a78fa3861788c9980c083b`.
Both movies decoded all 606 frames (1440×900, 30 fps, 20.2 s). All 1,212
simulation rows agree in keys, root, yaw, camera, gait phase/sample times,
weights, HUD speed, fishing state and release data. The candidate samples its
3.0 s Idle at 1×, wraps at t180, and reports zero sole drift during the initial
hold. The shots use the actual gameplay camera, not Blender's studio lighting
or close-ups. Filmstrips are extracted from the movies, not alternate renders.

### Protected support versus blends

Protected windows contain only matched, straight, effectively full-weight
gait ticks with **both** endpoints inside authored loaded phases: Walk f1–18,
Run f1–5, Sprint f1–4 and the opposite foot's half-cycle equivalent. A/B
peaks below use only the same tick/foot near-floor pairs in both movies.

| Protected window | Common pairs L / R | Peak world XZ step L, baseline → candidate | Peak world XZ step R, baseline → candidate |
|---|---:|---:|---:|
| Walk | 57 / 86 | 0.000764 → 0.000764 | 0.000669 → 0.000669 |
| Run | 37 / 45 | 0.004656 → 0.000376 | 0.004656 → 0.000376 |
| Sprint | 9 / 5 | 0.007633 → 0.000106 | 0.007632 → 0.000105 |

Run's loaded samples in ±0.003 u rose from 17/42 and 20/50 (L/R) to 42/42
and 50/50. Sprint rose from 2/13 and 1/7 to 13/13 and 7/7. These are
phase-selected frame samples, not force data; Sprint has a small sample.
Whole-gait peaks that also include the rolling edges remain unchanged at
0.04629 / 0.09181 / 0.17195 u for Walk / Run / Sprint. Walk's f13 projection
overlap remains. The candidate settles into a stance instead of holding a
stride at [Walk stop t532 and Run stop t848](ab-sheet.jpg).

| Transition | Peak world XZ step, common pairs only (baseline → candidate) |
|---|---:|
| Idle → Walk | 0.25058 → 0.23445 |
| Walk → Run | 0.09024 → 0.09024 |
| Run → Walk | 0.04071 → 0.04058 |
| Walk → rest | 0.10030 → 0.04599 |
| Rest → Run | **0.63505 → 0.67208** |
| Run → Sprint | 0.17111 → 0.17111 |
| Sprint → Run | 0.12666 → 0.12666 |
| Run → rest | **0.04650 → 0.19478** |

Don't waive the transition regressions: the first turning step into Run
(t583, right sole) and first stop step from Run (t838, right sole, zero root
travel) both worsen. Walk stop improves on the common pairs, but the candidate
adds seven pairs; its all-pair peak is **0.10867** (t525) versus **0.10030**
in the baseline. These are blend/pose displacements in world XZ, not changes
to actual travel or turn logic.

### Cast switch and release

The numbers below read the visible model at the **same tick immediately
before/after input**, not two moving frames. Each cell is `world units
(projected pixels at 1440×900)` baseline → candidate. Boot numbers track
foot joints, not sole surface points. The matching stills show the preceding
view and the next filmed frame, 33.3 ms later.

| Switch | Left wrist | Right wrist | Left boot joint | Right boot joint |
|---|---|---|---|---|
| Idle → Cast, 15.600 s | **0.61804 (63.07) → 1.07957 (109.58)** | 1.25772 (122.20) → 1.09155 (98.62) | 0.69709 (72.60) → 0.28327 (27.46) | 0.80145 (77.99) → 0.25010 (22.99) |
| Idle Cast cancel, 17.200 s | 0.69812 (53.73) → 0.47876 (40.89) | 1.67283 (164.63) → 1.49959 (139.58) | 0.69709 (72.60) → 0.28327 (27.46) | 0.68336 (66.97) → 0.22430 (21.33) |
| Walk → Cast, 18.200 s | 1.65406 (135.22) → 1.64986 (130.33) | **1.98367 (196.95) → 2.06830 (203.67)** | 0.92466 (83.02) → 0.92238 (82.48) | 0.57408 (44.13) → 0.57335 (43.53) |
| Walk Cast cancel, 19.800 s | 0.67924 (41.68) → 0.61109 (38.79) | **1.53561 (142.91) → 1.58961 (144.47)** | 0.77499 (76.85) → 0.76733 (76.12) | 0.45426 (44.36) → 0.44400 (43.34) |

**Visible regression at Idle → Cast:** the near left arm now jumps from
hanging at the side to the rod, rather than starting forward as in held Walk.
It is a more obvious local pop in the matched views, despite much smaller
right-hand and boot jumps. The Idle Cast cancel reads steadier at the feet,
though both models still swap abruptly. Walk → Cast still reads primarily as
the same hard turn/re-center (**147.2619° / 0.3564 u**, unchanged); the right
wrist's **+6.72 px** world-projected change is measurable but no distinct new
pop stood out in the pairs. In root-local space that wrist actually drops
from 1.20136 to 1.18442 u. On the Walk Cast cancel the right wrist increase
is **+1.56 px**; the immediate switch reads similarly, then the candidate
settles into a new stance instead of the held stride. Keep both measured
increases in the record; they are not evidence of improved fishing switches.

Both releases matched exactly: **1.250 s** from Cast clip start and from
each F input, t1011 (16.850 s) and t1167 (19.450 s), matching the same world
tip. No fishing or gameplay changes were made. The Idle-entry arm pop and
Run transition regressions remain for coordinator review before signoff.

### Review viewer check

Chrome verified the served viewer at 1440×900 and the stacking at 390×844.
Both videos loaded after opting into the candidate, played at 1×, responded
to shared jumps and pause, and returned valid HTTP byte ranges. At four
sampled playback points across Idle, gait transitions, and both Cast
segments, stream clock differences were 0.2, 4.6, 7.6 and 0.1 ms. Candidate
fullscreen passed, and no console or media errors were recorded. The
evidence-only server does not expose the project tree or candidate GLB.

To regenerate the filmstrips and comparison data from both existing movies:

```sh
P=assets/characters/angler-locomotion/review/rough-01/gameplay
H=demos/angler-locomotion/review/rough-01
python3 "$H/compare_metrics.py" "$P"
python3 "$H/sheets.py" "$P"  # Python GStreamer bindings and Pillow
node "$H/serve-evidence.mjs" 8127  # Tailscale IPv4 only
```
