# Cast elbow-local review media

These renders compare the frozen **Pull sleeve pressure study** (left) with the frozen **Cast elbow-local candidate** (right). They do not show the earlier two-arm pose study. The [Cast diagnosis](../../review/cast-arm-diagnosis/README.md) identified the user’s JPEG as scene f42 (video frame index 41).

- [Full matched Cast at 1×](cast-matched-1x.mp4) and [candidate-only native playback](cast-candidate-1x.mp4): original neutral gameplay camera, 704×572 per view, f1–61 at 24 fps.
- [Native f42 pair](../../review/rough-cast-elbow-local/media/gameplay-f42-native.png) and unaltered gameplay crops at 3×: [f36](../../review/rough-cast-elbow-local/media/gameplay-f36-crop.png), [f41](../../review/rough-cast-elbow-local/media/gameplay-f41-crop.png), [f42](../../review/rough-cast-elbow-local/media/gameplay-f42-crop.png), [f43](../../review/rough-cast-elbow-local/media/gameplay-f43-crop.png), [f48](../../review/rough-cast-elbow-local/media/gameplay-f48-crop.png).
- [Reverse](../../review/rough-cast-elbow-local/media/reverse-detail.png) and [throwing-side detail](../../review/rough-cast-elbow-local/media/throwing-side-detail.png): fixed cameras shared across both files, with full-size f42 on top and half-size neighboring samples below. All regular views preserve scene visibility.
- [Supplementary right-elbow silhouettes](../../review/rough-cast-elbow-local/media/f42-right-elbow-silhouette-supplement.png): projected bare arm and sleeve only, drawn without depth ordering to make the local change easier to inspect. Use the unaltered views for appearance and occlusion judgments.
- [Playback manifest](playback.json): frozen input hashes before and after, camera/settings records, actual H.264 decoder counts, and image/video hashes.

Both MP4s decode to **61 frames at 24 fps** (2.541666666 s). The raw gameplay RGB panels are pixel-identical at f1–32 and f52–61. The pressure-source f42 render matches the published rough-v1 f42 framing check (2.915 MAE / 3.019 RMSE in 8-bit luma against the H.264 decode).

At f42 the candidate’s left sleeve and forearm are visible behind the free glove. The right sleeve edge is slightly softer, but the elbow still reads as a sharp bend at native scale. At f48 the blank crosses the free glove in projection. The silhouette supplement isolates the small right contour change; it cannot assess garment intersections or skin coverage.

These are unstyled visual review plates, not a clearance or motion-invariance audit. Integer frames do not test subframe contact, and this Cast-only review does not validate Reel, Pull, release effects, or runtime export.

## Reproduce

From the repo root with Blender 4.5.16 LTS, Python with NumPy/Pillow, DejaVu Sans, and GStreamer with x264, MP4 muxer and the libav H.264 decoder. The pack step refreshes only this preview’s generated clips/manifest and its review-media directory:

```sh
set -e
a=assets/characters/angler-minnow-fishing/preview/rough-cast-elbow-local
# Scratch needs approximately 50 MB; use a private directory on the asset volume
# if the shared /tmp/opencode quota is tight (as on the review machine).
d=$(mktemp -d "$a/.scratch.XXXXXXXX")
trap 'rm -rf -- "$d"' EXIT
PYTHONDONTWRITEBYTECODE=1 blender -b --factory-startup -t 4 --python-exit-code 1 \
  --python "$a/render.py" -- "$d/renders"
PYTHONDONTWRITEBYTECODE=1 python3 "$a/pack.py" "$d/renders"
```
