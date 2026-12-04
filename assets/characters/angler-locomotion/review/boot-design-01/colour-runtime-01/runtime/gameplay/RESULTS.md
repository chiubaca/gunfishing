# Riverside boot-colour review — preview only

Start with the **1× direct clips**: [Coloured](coloured.webm) · [Fitted neutral control](fitted.webm). [Temporary playable Riverside preview](http://100.123.70.76:18173/demos/angler-locomotion/movement-demo.html) is isolated from the shipped demo. Both clips and all stills are unzoomed and use the stock gameplay camera.

| Same replay time | Coloured | Fitted neutral (archived) |
|---|---|---|
| Ready, 0.000 s | [still](coloured-ready.jpg) | [still](fitted-ready.jpg) |
| Run, 2.400 s | [still](coloured-run.jpg) | [still](fitted-run.jpg) |
| Sprint, 3.467 s | [still](coloured-sprint.jpg) | [still](fitted-sprint.jpg) |
| Stopped, 4.867 s — both boots exposed | [still](coloured-stopped.jpg) | [still](fitted-stopped.jpg) |
| Run, 2.133 s, near f4 R | [still](coloured-run-near-f4r.jpg) | [still](fitted-run-near-f4r.jpg) |
| Run, 2.467 s, near f12 L | [still](coloured-run-near-f12l.jpg) | [still](fitted-run-near-f12l.jpg) |

## What reads in the browser

At **Stopped** and **Run**, the brown upper and dark navy instep separate clearly. The dark strap is distinct on the exposed boot; the brass hoop reads as a small bright clasp, but it can overlap the hands or cuffs on the other boot. The toe and outsole read as one warm colour group; the lighter cap and darker ochre rubber can be separated in exposed Run and Stopped stills, not reliably in every pose. Near f4 R, overlap hides much of the fastening. These are visual notes from actual gameplay frames, not a claim that all six swatches stay separately legible throughout the clip.

Chrome's **live material inventory** after stock conversion contained all six exact sRGB hex values, on visible skinned primitives: leather upper `#805237`, navy instep `#3C4B65`, dark strap `#5F3B2A`, ochre cap `#DDA055`, rubber sole `#BD854B`, and brass buckle `#D9A65E`. Boot materials are opaque, untextured `MeshBasicMaterial` with fog and tone mapping off. Riverside renders flat sRGB midtones, not the Blender Eevee study's directional shading bands or metallic glints. The smaller gameplay view, overlap and capture compression limit fine-detail comparison. Material values here are not inferred from sampling lossy JPEG edges.

## Validation

- **Gate:** Independent [`checks/result.json`](../../checks/result.json) SHA-256 `7eaac9442edb4a304aaec92b56ac7619f2712b99cacec11995aa87608f532203`, `colourOnlyReplay: pass`. This does not clear the known f4 R / f12 L cuff crossings for shipping.
- **Network:** Chrome CDP hashed the actual HTTP 200 response bodies, both in the private capture and on the exact Tailscale preview: coloured `d2df2c21becfc1d5201cfb9d75df2817d933e301202f8842e9fd0db3c8a42d46`, Minnow `66c306154fd2de27c2de41351e31d4ac0c2a1e7c2b8fdd1eeff01b8a941ceb27`. The archived fitted Chrome response was `9f423eabc348bcf8ee67c657c87edfb5920296bc03fda901e8409f88de79926c`. See [replay](replay.json) and [shared preview check](preview-check.json).
- **Build:** Scratch [`npm run build`](build.log) passed with the Vite chunk-size warning. No production edits, rebuild, deploy, or listener changes. Shipped movement source, Boot Flex 02, and Minnow hashes were checked.
- **Browser gameplay:** Chrome 158, hardware ANGLE, 1440×900 DPR 1. No warnings/errors, page exceptions or failed requests. Real trusted desktop input: R reset before timed zero, D at 0.5 s, Shift at 1.5 s, Space at 3.0 s, D+Shift up at 4.1 s, stop through 5.1 s. Runtime action weights verified Standing → Walk (1.78 u/s) → Run (4.20 u/s) → Sprint (8.48 u/s) → Standing. No Cast or touch test.
- **Parity:** Identical start camera and stock follow. Largest event receipt delta against fitted: 1.9 ms; largest gait onset delta: 6.0 ms; final travel 17.4074 vs 17.4068 game units. Both foot anchors stayed in frame throughout (coloured x 674–1184, y 474–601 px); that is a framing proxy, not a surface-visibility check. The 2.400 s Run, 3.467 s Sprint and 4.867 s Stopped shots differ by less than 0.00014 cycles in logged phase. Near-mark stills are neighbouring playable samples, not stress evidence. The fitted and coloured Run clocks were about 0.1303/0.1303 s at the first and 0.4637/0.4636 s at the second, from the capture timestamps.
- **Media:** 5.10 s, 1440×900, 153 decoded frames at 30 fps in both WebMs; coloured compositor capture ran at ~60 Hz, max gap 16.67 ms, zero simulation time loss. [Chrome playback](playback.json) reached the end of both exact shared WebM URLs at 1.0× in ~5.105 s with zero reported drops. All direct stills and clips were fetched from Tailscale and hashed against their files; HTTP byte-range delivery returned 206. Playback verification is not an independent continuous perceptibility judgment.
