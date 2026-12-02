# Pull v3c — shoulder study compared with approved grip v3a

Render-only evidence. The v3a approval covered the whole-hand reach, closure and lift timing, not clearance. This v3c shoulder study is not a clearance pass or an accepted replacement. In both clips v3a is left and v3c is right; on the sheets v3a is above v3c.

| Evidence | View and clock |
|---|---|
| [Matched gameplay](../../../preview/rough-pull-v3c/media/pull-v3c-matched-gameplay.mp4) | Original uncropped gameplay camera, neutral Workbench. f245–303 inclusive, 59 decoded frames at 24 fps. |
| [Matched palmar close-up](../../../preview/rough-pull-v3c/media/pull-v3c-matched-palmar-close.mp4) | Original rod-space palmar camera, with only left glove/cuff and rod, line and reel visible. f245–303 inclusive, 59 decoded frames at 24 fps. |
| [Matched shoulder phases](matched-shoulder-phases.png) | Full-character and gear context, same widened rod-space dorsal camera as the prior elbow evidence. Only the registration floor is hidden. Cheek, rolled hood and elbow at f255, 262, 270, 280, 287 and 289. |
| [Palm at reach and release](matched-palmar-close-phases.png) | Same isolated palmar close-up at f252 and f288. |

Both clips are 1× with a verified duration of 2.458333333 s. The [playback manifest](../../../preview/rough-pull-v3c/media/playback.json) records source and media SHA-256 values. Fresh v3a gameplay and palmar renders were pixel-identical to the original v3a pre-encode frames (59/59 per view). Source hashes matched before and after rendering. Packing the same scratch frames twice produced identical hashes for both MP4s, both sheets and the manifest.

## Observations

- At gameplay size the overall stance and rod lift read similarly; the elbow change is easier to see in the close view. At f255 and throughout the loaded samples, v3c has a more pronounced outward elbow silhouette. The difference is also visible on release at f289.
- At f262 and f270, the v3c elbow still projects over the lower cheek/hood area from this angle. At f280 and f287 the bending sleeve and rolled hood are still visually crowded. The renders do not establish a gap; the [study source notes](../../../source/rough-pull-v3c/README.md) flag rolled-hood crossings in the profile-fit diagnostics.
- The v3c exposed thumb reads rounded and more upright at f252. At f288 it still reads as a broad thumb, and the fingers sit higher relative to the reel than in the v3a panel. These are visual comparisons, not checks for shaft or line clearance at or between frames.

## Reproduce

Run from the repository root with Blender 4.5.16 LTS (`3f6797307da5`), Python 3.11+ with Pillow, DejaVu Sans and GStreamer with PNG/H.264 support. The reviewed pack used Python 3.14.4, Pillow 13.0.0 and GStreamer 1.28.2. This reads two pinned sources, renders PNGs to scratch, and writes only the named evidence and manifest. Nothing saves a `.blend`.

```bash
set -e
a=assets/characters/angler-minnow-fishing
r="$a/review/rough-pull-v3c/media"
p="$a/preview/rough-pull-v3c/media"
d=$(mktemp -d /tmp/opencode/pull-v3c-media.XXXXXXXX)
old="$a/source/rough-pull-v3/angler-minnow-rough-pull-v3a.blend"
new="$a/source/rough-pull-v3c/angler-minnow-rough-pull-v3c-study.blend"
PYTHONDONTWRITEBYTECODE=1 python3 "$r/pack_media.py"  # preflight source hashes
for v in old new; do
  b="${!v}"
  blender -b --factory-startup --disable-autoexec "$b" -t 3 --python-exit-code 1 \
    --python "$a/source/rough-pull-wrap-study/render_wrap.py" -- "$d" "$v"
  blender -b --factory-startup --disable-autoexec "$b" -t 3 --python-exit-code 1 \
    --python "$a/review/rough-pull-v3/v3a-media/render_close.py" -- "$d" "$v"
  blender -b --factory-startup --disable-autoexec "$b" -t 2 --python-exit-code 1 \
    --python "$r/render_shoulder.py" -- "$d" "$v"
done
# Verifies both source hashes and decodes both videos against the 24 fps clock.
PYTHONDONTWRITEBYTECODE=1 python3 "$r/pack_media.py" "$d"
sha256sum "$old" "$new" "$p/"*.mp4 "$r/"*.png "$p/playback.json"
```
