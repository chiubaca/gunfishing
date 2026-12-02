# Minnow runtime review playback

Three.js r164, actual frozen GLBs. These are rendered test attachments, not a demo or release. Left: portable/default glTF with the harness's neutral lights. Right: renderer-side Eevee-style two-band treatment on the rod only. Both sides preserve default Three.js frustum culling, including the documented Pull close-up regression. No Blender footage is mixed in.

| 1× clip | Frames at 24 fps | Views |
|---|---:|---|
| [Cast](cast-24fps.mp4) | 61 (f1–61) | Fixed gameplay; local hang disappears at f31. |
| [Reel](reel-24fps.mp4) | 144 (4 × f81–116) | Gameplay above, reverse grip below. Duplicate final endpoints omitted for continuous looping. |
| [Pull](pull-24fps.mp4) | 59 (f245–303) | Gameplay above, rod-relative dorsal grip and return below. The default culling error is visible in the lower views during the hold. |

[Native-vs-engine stills, diagnostic, exact pins and reproduction](../../review/runtime-v1/final-engine/REPORT.md). MP4 is H.264/YUV420 on a flat review background; use the stills for appearance and subframe evidence.
