# Pull v3b — neutral clearance comparison

Render-only evidence, not clearance or motion signoff. The clips play once at **1×**, from scene **f245–303 inclusive**. **Approved hand shape v3a** is left; **Clearance revision v3b** is right. Approval covered v3a's whole-hand reach, closure, and lift timing, not its clearance.

| Evidence | Framing | Verified playback |
|---|---|---|
| [Full gameplay](../../../preview/rough-pull-v3b/media/pull-v3b-matched-gameplay.mp4) | Original v3a gameplay camera, uncropped | 59 decoded frames @ 24 fps, 2.458333333 s |
| [Unobstructed palm](../../../preview/rough-pull-v3b/media/pull-v3b-matched-palmar-close.mp4) | Original rod-relative palmar camera. Render isolation only: the left glove/cuff, rod, line, and reel are visible; the rest of the character is hidden. | 59 decoded frames @ 24 fps, 2.458333333 s |
| [Full-scene clearance phase strip](matched-clearance-phases.png) | v3a above v3b. Wider dorsal for elbow/cuff (f262/275/280/283), original dorsal for bail (f254.5/255/262/287), original underside for release (f287/288/288.5/289). No character or gear isolation. | — |

GStreamer reported 24/1 fps and decoded both clips against the playback clock. Scene frame labels use the same beat clock as the v3a review. The [playback manifest](../../../preview/rough-pull-v3b/media/playback.json) records source and output hashes. Cached v3a gameplay, palmar, and integer dorsal frames matched the v3a panels of the original pre-encode comparison sequences pixel for pixel (59/59 per view).

**Review flag:** the v3b thumb shows a visible pinch/spike in the palm view at f252 (open reach) and f288 (release); the release row also shows it in the full scene. Review the thumb deformation independently of the bail and cuff clearance. These images do not certify contact or clearance between samples.

## Reproduce

From the repo root, use Blender 4.5.16, Python 3.11+ with Pillow, DejaVu Sans, and GStreamer with PNG and H.264 support. This renders scratch PNGs and writes the media above; no `.blend` is saved.

```bash
set -e
a=assets/characters/angler-minnow-fishing
r="$a/review/rough-pull-v3b/media"
old="$a/source/rough-pull-v3/angler-minnow-rough-pull-v3a.blend"
new="$a/source/rough-pull-v3b/angler-minnow-rough-pull-v3b.blend"
d=$(mktemp -d /tmp/opencode/pull-v3b-media.XXXXXXXX)

# Optional: reuse the original v3a render cache read-only.
cache="$HOME/pull-v3a-media.6FmD3Wvw/new"
if [ -d "$cache" ]; then ln -s "$cache" "$d/old"; fi

for v in old new; do
  b="${!v}"
  if [ ! -L "$d/$v" ]; then
    blender -b --factory-startup --disable-autoexec "$b" -t 3 --python-exit-code 1 \
      --python "$a/source/rough-pull-wrap-study/render_wrap.py" -- "$d" "$v"
    blender -b --factory-startup --disable-autoexec "$b" -t 3 --python-exit-code 1 \
      --python "$a/review/rough-pull-v3/v3a-media/render_close.py" -- "$d" "$v"
  fi
  blender -b --factory-startup --disable-autoexec "$b" -t 2 --python-exit-code 1 \
    --python "$r/render_context.py" -- "$d" "$v"
done
PYTHONDONTWRITEBYTECODE=1 python3 "$r/pack_comparison.py" "$d"
```
