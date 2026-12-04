# Riverside fastening A/B — diagnostic only

**Review these first at 1×:** [Bare](bare.webm) · [Fitted](fitted.webm). Both are direct 1440×900 Riverside captures, 153 decoded frames at 30 fps, 5.10 s, with the stock desktop camera and no zoom, alternate input, Cast, or slowdown.

**Marked stills:** [Bare Run](bare-run.jpg) / [Fitted Run](fitted-run.jpg) · [Bare Sprint](bare-sprint.jpg) / [Fitted Sprint](fitted-sprint.jpg) · [Bare ready](bare-ready.jpg) / [Fitted ready](fitted-ready.jpg) · [Bare stopped](bare-stopped.jpg) / [Fitted stopped](fitted-stopped.jpg).

## What reads in the gameplay stills

Both boots are inside the frame in the reviewed stills; occlusion is pose-dependent. Both foot anchors stay inside the viewport throughout both replays (combined range approximately x 674–1184 and y 474–601 px). These are joint projections, not a full per-pixel boot-visibility test. The addition reads as a dark instep band and light square hoop on an exposed boot at ready and Run. The far/rear strap and the hoop-to-strap junction are harder to separate when the cuffs and boots overlap. The camera stayed in its native gameplay view; unlike the [Blender right-side stress sheet](../../../fastening-fit-01/run-r.png), it does not isolate the marked outer surface.

Two same-time comparisons extracted from the captured timeline:

| Clip time | Bare | Fitted | Run clip clock, bare / fitted |
|---:|---|---|---:|
| 2.133 s, near f4 R | [still](bare-run-near-f4r.jpg) | [still](fitted-run-near-f4r.jpg) | 0.1137 / 0.1303 s; mark is 0.1250 s |
| 2.467 s, near f12 L | [still](bare-run-near-f12l.jpg) | [still](fitted-run-near-f12l.jpg) | 0.4470 / 0.4637 s; mark is 0.4583 s |

These are nearby gameplay poses, not exact authored frames or native stress samples. At the first mark, the folded cuff and opposite boot overlap the fastening area in projection. At the second, the near strap and hoop read, but the opposite cuff-side junction is not well exposed. Neither image settles whether cuff flash or separation registers in motion. The static visual observations above are from stills; the direct files were tested for real-time browser playback, not used to claim a human motion-perceptibility verdict. The unlit diagnostic witness materials and smaller projected details also limit comparison to Blender. The [independent export check](../../checks/result.json) still finds strap/cuff and buckle/cuff contact and lost seating at exported f4 R / f12 L; earlier subframe contacts are not identical to the native source. Do not treat this replay as fit acceptance.

## Runtime and delivery checks

Both replays saw trusted input on the approved schedule; desktop reset occurred before timed zero. Both reached Standing → Walk (1.78 u/s) → Run (4.20 u/s) → Sprint (8.48 u/s) → Standing. Runtime action weights and clip clocks are in [replay.json](replay.json); the locomotion rig remained visible, common garment primitives stayed present, and only the fitted variant had two visible strap and two buckle primitives.

| Check | Bare | Fitted |
|---|---:|---:|
| Walk / Run / Sprint / stop onset, replay time (ms) | 521.4 / 1521.5 / 3004.7 / 4104.7 | 504.5 / 1504.5 / 3004.5 / 4104.4 |
| Worst DOM input error vs schedule | 10.2 ms | 9.9 ms |
| Travel | 17.338 u | 17.407 u |
| Live render cadence | 60.00 Hz | 60.00 Hz |
| Compositor capture cadence / largest gap | 59.81 Hz / 33.33 ms | 60.00 Hz / 16.67 ms |
| Simulation time lost to dt clamp | 0 ms | 0 ms |

Largest A/B input-receipt difference was 6.4 ms; gait onset differed by up to 17.0 ms (roughly one render frame). Maximum sampled phase offset was 0.0252 cycles; total travel differed by 0.069 u. Initial camera was identical; its stock follow trajectory diverged slightly during movement with the small timing/travel differences. All 153 output frames per file used distinct compositor captures.

- **Chrome response bodies, HTTP 200:** Bare `b3d2c1a9b58366862d07f600ae13b1612ac330a14656546c616d21ebdedd0dfd`; fitted `9f423eabc348bcf8ee67c657c87edfb5920296bc03fda901e8409f88de79926c`. Both also loaded unchanged Minnow `66c306154fd2de27c2de41351e31d4ac0c2a1e7c2b8fdd1eeff01b8a941ceb27`. Exact network URLs are logged in `replay.json`; they were private and are no longer serving.
- **Build:** Scratch [`npm run build`](build.log) passed with the Vite chunk-size warning. No live files or server changed.
- **Browser gameplay:** Chrome 158, hardware ANGLE on Radeon Vega 8, 1440×900 DPR 1, no console warnings or errors, page errors or failed requests.
- **Media decode and playback:** `ffprobe` decoded 153 frames per file. Both direct WebMs played to the end in Chrome's native media document at rate 1.0, with wall times 5.102 s / 5.105 s and zero reported playback drops; [playback.json](playback.json).
