# Cast elbow isolation — neutral evidence

**Skin only, with the stock right sleeve, is the test candidate.** The stock-right control is `left-only.blend`, not the original Cast: all four panels retain the same revised left-arm motion. Sleeve only and the prior combined save are diagnostics, not candidates. The original JPEG was previously registered to scene **f42** (decode index 41); it identifies the pose to review, not a target or a control with the retained left arm.

- **[f42 native gameplay](../../review/rough-cast-elbow-isolation/media/gameplay-f42-native-2x2.png)** — 704×572 per panel, no rescaling. Reading order: stock right elbow + sleeve, skin only, sleeve only, both.
- **[f42 gameplay crop](../../review/rough-cast-elbow-isolation/media/gameplay-f42-crop-2x2.png)** — same render pixels and order, at 3× nearest-neighbor.
- **[Full Cast, stock right vs skin only](cast-stock-vs-skin-1x.mp4)** — matched native gameplay, both f1–61 at **1× / 24 fps**.
- **[Follow-through strip](../../review/rough-cast-elbow-isolation/media/gameplay-follow-through-strip.png)** — stock above skin only, the same fixed gameplay crop at 2×, f36 / f41–43 / f48 / f50 / f52.
- **[f42 throwing-side detail](../../review/rough-cast-elbow-isolation/media/throwing-side-f42-detail-2x2.png)** — fixed 650×560 orthographic close-up of the rod-side elbow, all scene parts left visible. Same four-panel order.
- **[Validation manifest](playback.json)** — hashes, cameras, neutral settings, exact sampled pose/rod comparisons, native RGB deltas, diagnostic pixel ownership and decoded playback checks.

## What the images show

At f42, skin only softens the exposed fold slightly in the 3× crop, but the stock sleeve lip still defines the bend. There is **no clear contour-readability gain at native gameplay scale** in the top-row pair. In the throwing-side detail, the skin-only change is local to the exposed forearm; sleeve only visibly changes the cloth edge, and the combined panel carries that edge change too. Neither diagnostic is evidence that the skin-only test improves the native silhouette. The left forearm remains visible behind its glove across all four f42 views of gameplay; that is the retained left motion, not a result of either right-side shape. In the follow-through strip the blank still crosses the free glove in projection at f48 in both conditions.

As a separate diagnostic, native-camera depth sampling counted **202 → 194** right bare-arm pixel centers owned by skin for stock → skin only (10 lost, 2 gained); sleeve only gives **179**, and both give **176**. Skin only changes ≥4 levels in at least one 8-bit channel at **163** pixels in the f42 elbow ROI. That RGB count includes shading, and neither count measures contour improvement or sleeve/hood clearance. The throwing-side view and enlarged crop are for attribution; judge the gameplay read in the unscaled panels and paired playback.

## Verification and reproduction

The four source SHA-256 values match before rendering and after packing (prefixes in panel order: `55f0740ea79b`, `20ad15aed327`, `6efd80f1f650`, `8e2a7844c56b`). All four sources match in evaluated bone matrices and rod placements/visibility at all 61 sampled integer frames. Both comparison cameras are fixed; the neutral Workbench settings match. The stock and skin-only gameplay frames are RGB-identical at f1–32 and f52–61. GStreamer decoded **61** H.264 frames at **24/1**, **2.541666666 s**, and each decoded frame was compared to its corresponding RGB pair (worst 8-bit luma RMSE **3.319**). This is image/playback evidence, not a subframe seam, geometry clearance, or export signoff.

From the repo root with Blender 4.5.16 LTS, Python with NumPy and Pillow, DejaVu Sans, and GStreamer with x264, MP4 muxer and the libav H.264 decoder:

```sh
set -e
a=assets/characters/angler-minnow-fishing/preview/rough-cast-elbow-isolation
d=$(mktemp -d /tmp/opencode/elbow-isolation.XXXXXXXX)
trap 'rm -rf -- "$d"' EXIT
export OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
blender -b --factory-startup --disable-autoexec -t 4 --python-exit-code 1 \
  --python "$a/render.py" -- "$d/renders"
python3 "$a/pack.py" "$d/renders"
```

Neither script saves a Blender file. Packing stages and validates the outputs before replacing only this isolation preview’s clip and manifest and the four PNGs in its review media directory.
