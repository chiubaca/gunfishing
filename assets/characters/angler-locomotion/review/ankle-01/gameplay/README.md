# Ankle 01 · independent Riverside runtime review

[Open the synchronized review](http://100.123.70.76:5186/ankle-01/).
The **left player is locked Rough 01**, not `rough-01/gameplay/baseline.webm`.
The right player is Ankle 01. The 5.1, 8.5 and 10.0 s bookmarks pause just
before the relevant witnesses; press **Play both** for a 1× pass. The five
tick buttons go directly to the movie frames. The exact odd tick t519 is in
the gap sheet; the movie jumps from t518 to t520.

## Findings

| Tick | Runtime visual comparison |
|---|---|
| **316 / 318** (5.267 / 5.300 s) | The bright R sock patch no longer covers the boot upper at the marked contact. The cuff looks cleaner at the witness without the rejected A1 bare-skin wall patch; in the side view the cream band is thinner/interrupted. t316 also opens a small space between projected forms. This is not proof of cuff clearance around the entire ankle. |
| **519** (8.650 s) | The native-pixel 3× still shows a small wedge of field between the folded right ankle and the neighboring outline where cream previously bridged it. The worker's lower-body rays count 31 newly open pixels: 26 previously struck sock classified outside boot, five unclassified. A screen-space opening is not a mesh hole. The archived raw t519 JPEG is not retained in this workspace; the exact visual is from the existing paired sheet, not a new crop or a seek to 8.650 s. |
| **606** (10.100 s) | The rejected A1 bare-skin upper poke is not evident in the gameplay crop or matching side view. The cream patch retracts; more of the underlying shorts roll shows and the remaining cream reads as a smaller broken band. |
| **608** (10.133 s) | The same roll/cuff crossing remains at the marked point. Removing the sock patch changes the roll's visible area, not the roll's geometry; this is not a shorts repair. |
| **628** (10.467 s) | The far L ankle is partially occluded in Riverside. The paired opposite-side detail shows the cream patch retracts on that side too; no clear new skin wall patch is evident. |
| **0 / 870** | Settled Idle keeps a continuous cream band; rim coverage changes slightly, rather than gaining a bare strip. |

The native and lower-side views agree on the direction of the repair. Riverside
is higher and wider than the Blender studio clip reference, uses the unlit baked
atlas and a simple elliptical shadow against the colored field, and lets the near
leg hide the far boot. The lower-side sheets are orthographic re-projections of
the matched exported poses, not matched-camera studio renders or independent
Blender playback. No palette, silhouette above the local repair, or runtime
shading change was requested. The visual judgment is from paired gameplay frames
and diagnostic sheets; a human-style uninterrupted 1× motion judgment was not made.

## Method and validation

- Hashed both `.blend` and both `.glb` files against the candidate README.
  The locked GLBs are Rough 01 `9485979dc7ff4356b282561756d71e045f4bf55fa4a78fa3861788c9980c083b`
  and Ankle 01 `b05f62be6e6bc3774f65ff02f7ad712065f75c7e0e7a0c7e98258a5d11ac0b23`.
  An independent binary diff found identical header/JSON; all 1,008 changed
  bytes are in `POSITION` accessor 35 (96 rows) and `JOINTS_0` accessor 38
  (192 rows). The worker's manifest/triangle checks give the part/vertex scope.
- Reviewed `candidate/live.mjs` and the Rough 01 replay and probe scripts. Both
  captures use candidate-mode Idle timing and the same key schedule through real
  Chrome handlers, a 60 Hz step and the unmodified Riverside follow camera at
  1440×900 DPR 1. Input at tick n is sent after sampling n. Sole probes skin
  foot-led bind-Y ≤ 0.18 vertices; near-boots probes use bind-Y ≤ 0.65.
  Contact pairs track the same sampled vertex at consecutive ticks (±0.03 u
  nominal ground band), not subtracting independent minima. This does not
  measure physical contact or certify surface clearance.
- Ran `node assets/characters/angler-locomotion/review/ankle-01/gameplay/check-replay.mjs`
  from the repo root. No screenshots or recordings generated. The new browser
  rows for both exact GLBs match the archived Rough 01 sample bytes for all
  1,212 ticks, including cameras, travel, gait/clip sampling, sole/boot probes
  and fishing state. Source digests, event order and same-tick handoff probes
  match. Both Cast paths release at t1011/t1167, exactly +1.250 s with the same
  world tip. This preserves known Rough 01 support and handoff issues; it does
  not solve them. Only Vite debug messages. See `replay-check.json`.
- GStreamer decoded 606 frames per original VP8 WebM (1440×900, 30 fps,
  duration 20.2 s). HTTP served the original movie bytes with matching local
  SHA-256s. Verified the exact Tailscale page (`200`), both movie byte ranges
  (`206`) and that unlisted repo paths were not served (`404`). This is a
  dedicated binding and explicit allowlist; no old server was changed.
- `npm run build` passed with the pre-existing large-chunk advisory. The
  static evidence viewer is not a Vite build entry. Test it separately with
  `node assets/characters/angler-locomotion/review/ankle-01/gameplay/check-viewer.mjs`.
  `viewer-check.json` records actual seeked frame PTS, full 1× playback timing
  and synchronization stats: matching PTS at every bookmark, a 20.243 s wall
  pass with 0.3 ms maximum sampled clock difference, zero corrective seeks,
  and 67 ms maximum skew between the latest frame callbacks. No browser
  console/page/HTTP errors in the successful viewer run. `viewer-desktop.jpg` (1440×900) and
  `viewer-mobile.jpg` (390×844) are viewer screenshots; mobile stacks the pair.

**Recommendation:** Hold Rough 01 pending the coordinator/user's 1× review and
coverage decision. Ankle 01 removes the targeted upper bleed in the observed
views, but the folded sock coverage and existing roll read change. Finite
view/tick checks, 30 fps/WebM compression and independent media clocks do not
certify all-angle clearance, full nesting, sub-tick behavior or remote client
playback performance.
