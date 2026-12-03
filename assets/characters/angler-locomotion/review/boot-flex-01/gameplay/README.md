# Boot Flex 01 B · independent Riverside replay check

[Play the matched 1× comparison](http://100.123.70.76:5187/boot-flex-01/).
Rough 01 is on the left; Trial B is on the right. Press **Play both** from
0:00 for the original 20.2 s input sequence. The viewer uses the two original
WebMs; neither movie nor any asset was rebuilt. Trial B is not promoted.

## Gameplay versus native ROM

- At t316, the marked cream patch no longer protrudes over the right boot
  upper in the matching gameplay and lower side views. The cuff follows the
  shin while the sole profile stays fixed. The supplied Walk → Run comparison
  is a problem reference (Rough 01 versus rejected Ankle 01), not a B render.
- The [exact t519 gameplay still](http://100.123.70.76:5187/boot-flex-01/gameplay-full-body.jpg)
  does not show the earlier opening. Neither movie contains this odd tick.
  The t608/t628 folds change the cuff silhouette and how much of the locked
  roll shows; this is not a shorts or contact fix.
- The [native ROM diagnostic](http://100.123.70.76:5187/boot-flex-01/native-rom.jpg)
  shows the true authored Sprint f4 right and f10 left poses. The existing
  [mesh stress result](../candidate/pinch.json) reports the heel edge at
  about 5.17% of rest length and three new non-neighbor triangle intersections
  on each marked side. That failure was not found at any sampled tick of the
  archived Riverside input trace; it is not cleared by a gameplay pass.

| Native pose | Closest 60 Hz trace tick | Closest movie frame |
| --- | --- | --- |
| Sprint f4 R | t717, f4.089, 99.9999% Sprint (odd tick) | t686 / 11.433 s, f3.693, 98.5004% Sprint |
| Sprint f10 L | t732, f10.089, 100% Sprint | t732 / 12.200 s, f10.089, 100% Sprint |

“Closest” means Sprint clip time during the commanded burst, using Blender
frame 1 as t=0. This is not a nearest geometric pose test. The closest
settled movie sample (≥99% Sprint) to f4 is t746, f3.689, at 100% Sprint.
The native and lower-side diagnostics are exact GLB poses rendered in Blender
with close orthographic views and the same unlit atlas. Riverside uses a
higher, wider follow camera, field background and simple elliptical
ground shadow; the smaller boot and limb occlusion in the movie make it
unsuitable for ruling out a heel-counter pinch. These are not pixel-matched
Blender and browser renders.

## Verification

- [`check-replay.mjs`](check-replay.mjs) verifies the locked B and Rough 01
  SHA-256s against both capture records and verifies their source hashes.
  The independent GLB-byte comparison found identical headers/JSON and
  changes only in `JOINTS_0` and `WEIGHTS_0` (11,521 bytes).
- Private Chrome replays used the same 1440×900 DPR 1 camera and 60 Hz
  deterministic step. The game received all 26 trusted key events at the
  scheduled ticks, after sampling and before the next step. The locked
  trace covers starts/stops, Walk/Run/Sprint, Idle → Cast and Walk → Cast.
  Both live traces matched all 1,212 archived control rows byte for byte:
  keys, route, root/facing, camera, gait/clip times, sole lows and same-vertex
  contact probes, and fishing state. Both Cast hooks fired at +1.250 s
  (t1011 and t1167) with the same world tip. The browser probe is not an
  all-surface or physical contact check; the existing
  [mesh measurements](../candidate/flex-measurements.json) separately record
  identical posed soles. Only the normal Vite debug messages appeared.
  See [`replay-check.json`](replay-check.json).
- GStreamer decoded 606 VP8 frames in each original movie, 1440×900 at 30 fps.
  The exact Tailscale viewer returned `200`, both full responses matched
  the local WebM SHA-256s, and byte ranges returned `206` with the correct
  span and bytes. All four linked images matched the local files, labels
  and bookmarks were correct, and a non-evidence URL returned `404`.
- Chrome verified matching frame timestamps at all bookmarks and completed
  the 1× comparison in 20.243 s wall time, with maximum sampled playback-clock
  difference 0.3 ms, no corrective seeks and up to 67 ms skew between latest
  frame callbacks. No viewer console, page or HTTP errors.
  [`viewer-check.json`](viewer-check.json) ·
  [`viewer-desktop.jpg`](viewer-desktop.jpg) (1440×900) ·
  [`viewer-mobile.jpg`](viewer-mobile.jpg) (390×844, stacked).
- `npm run build -- --outDir <owned temporary output>` passed with the
  existing large-chunk advisory. This static review page is not a Vite app entry.

The preview checks only the recorded sequence at the recorded camera and
does not establish continuous, all-angle or other-input deformation clearance.
The mobile check covers the evidence viewer layout, not the game’s touch controls.
