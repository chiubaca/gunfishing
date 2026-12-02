# Minnow fit v3 — static review handoff

[Contact sheet](contact-sheet-fit.png) · [Reference-angle close-up](reference-angle.png) ·
[Gameplay](equipped-gameplay.png) · [Measurements and offset matrix](measurements.json)

Compare with the large grip on [`minnow-rod-grip-front-side-top.jpg`](../../../../../concept%20art/minnow-rod/minnow-rod-grip-front-side-top.jpg). The [front](front.png), [side](side.png), and [top](top.png) are actor-relative orthographics, not new poses. The left glove and reel overlap in the reference-angle projection; use [left dorsal](left-dorsal.png) and [left pad side](left-pads.png) to inspect the pinch. [Right overhand](right-overhand.png) and [underside](right-underwrap.png) show the stagger and the exposed cork. Isolation only hides the other arm and body at render time.

| Static check | Observed |
| --- | --- |
| Left pinch on the real knob | Index −0.00083 BU, thumb −0.00329 BU (most negative sampled signed surface gaps). Contact radials are 156° apart; surface-normal dot is −0.809. Stock crank position is 23.53° from rod +Z toward +X. |
| Left approach and curl | Wrist is 0.108 BU below and 0.258 BU outboard of the knob, and 0.167 BU above the elbow. Back of glove faces the reference camera. Middle/ring/pinky tip centers are 0.149–0.166 BU forward from wrist vs 0.407–0.483 BU in v2. Their across-palm span is 0.149 BU vs 0.159 BU. Nearest nonpinching digit/sleeve to mechanism is 0.010 BU (sampled). |
| Right overhand | Palm center 0.120 BU above the shaft at its axial station. Four digit tip centers 0.069–0.110 BU below their stations. Palm and opposing thumb contact cork at −0.0021 and −0.0022 BU. Index, middle, and ring contact; pinky is tucked under with 0.0063 BU clearance. Deepest grip sample −0.0045 BU. |
| Reel and rod | Shaft rises 35.36°. Housing and spool centers are 0.207 and 0.216 BU below the shaft at their stations. Cork is 0.432 BU long, max Ø 0.124 BU; actual knob is 0.104 × 0.103 × 0.104 BU. Measured axial butt-to-tip length 3.550 BU, unchanged. |
| Intersections | No unintended equipment/character, interhand, or exposed cross-digit pad triangle crossings in the test. Right cuff approaches to ~0.0003 BU from cork (sampled); the left index sleeve comes within ~0.0048 BU of the knob. This is not a continuous clearance or containment proof. |

The only attachment change is `hand.R` → existing `Rod | grip socket` → new `Minnow | fit-v3 attachment offset` → existing Minnow components. The shared hand-relative socket matrix differs by at most `1.94e-7` (float evaluation); its stored transforms and bone link are unchanged. `measurements.json` records the rigid rod-to-socket matrix as rows, using Blender column vectors (`rod_world = socket_world @ offset @ rod_point`). The only component-local exception is the existing hanging set’s gravity rotation; its pivot, shape, and lengths are retained. Rod data, rest skeleton, Angler topology/UVs/weights, non-arm/hand pose channels and original input files are unchanged.

**Limit visible in the hand studies:** one joint per digit can tuck and stagger the fingers, but can’t separately bend the middle and distal segments to round the fingertips around the cork like the drawing. This leaves the right tips longer in profile and the left silhouette more angular than the concept. Don’t infer a closed anatomical fist or clearance at other crank angles. This candidate does not authorize motion, styling, or export.

The editable [v3 Blender file](../../source/fit-v3/minnow-fit-v3.blend) reopened with no actions; attachment, pose, data signatures and measured knob contacts rechecked. A rebuild reproduced all ten review PNGs and `measurements.json` byte for byte.

Rebuild from repo root with Blender 4.5 and system Python/Pillow:

```sh
blender -b --factory-startup -t 6 --python-exit-code 1 \
  --python assets/props/minnow-rod/source/fit-v3/build_fit.py
```
