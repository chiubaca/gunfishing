# Pull v3a — neutral motion evidence

Render-only comparison, not acceptance. All three clips run once at 1×, **f245–303 inclusive (59 decoded frames each, 24 fps, 2.458333 s)**. Frozen v2 is on the left and Pull v3a on the right. On the sheets, Frozen v2 is above Pull v3a. Labels identify the scene beat, not a contact result.

| View | Playback | Stills to inspect |
|---|---|---|
| Full gameplay (original, uncropped camera) | [Matched gameplay](../../../preview/rough-pull-v3/v3a-media/pull-v3a-matched-gameplay.mp4) | [Full poses](matched-gameplay-phases.png): f245 ready, f255→261/262 sharp lift, f275 loaded, f287→289 release, f294→303 recovery. [Same-camera grip crops](matched-gameplay-details.png) provide more pixels without changing the camera. |
| Rod-relative dorsal (full character in scene) | [Matched dorsal](../../../preview/rough-pull-v3/v3a-media/pull-v3a-matched-dorsal.mp4) | [Phase sheet](matched-dorsal-phases.png): f245→248 departure, f252→253.5→254.5 reach and close before f255, f287→288.5→289 release. [Return sequence](matched-knob-return.png): f294, 296, 298–303. |
| Rod-relative underside (full character in scene) | — | [Phase sheet](matched-underside-phases.png): f252 open, f254/255 close, f262/275/287 support, f289/291 release and return. |
| Rod-relative palmar close (render isolation) | [Matched palmar close](../../../preview/rough-pull-v3/v3a-media/pull-v3a-matched-palmar-close.mp4) | [Close phases](matched-palmar-close-phases.png): f252→254.5→255 shows the open palm and closing fingers; f262/275/287 shows the palm, staggered four-finger wrap and thumb; f288.5→289 shows reopening. |

The isolated palmar shot hides the rest of the Angler **for that shot only**, so the head and clothes cannot obscure the palm. It keeps the actual animated glove, blank, line and reel, with the same camera in both versions. Check full-context clearance in the other views; no render can certify pad contact or collision clearance between samples. Grays are Workbench display overrides, not asset styling.

The [playback manifest](../../../preview/rough-pull-v3/v3a-media/playback.json) records exact frame sets, clock-synced decode counts and SHA-256 values. Source SHA-256: Pull v3a `724b70640a21275171c34dcc7a9db4cd6ac2c82baa838ba6d7a39774bff7a472`; Frozen v2 `d55d9be6af156578e89f46f3527092951bdd7ba8ae64bd2cdd097d33e2b1a75d`.

## Reproduce

From the repo root with Blender 4.5.16, Pillow, and GStreamer with PNG/H.264 support. Use a new scratch directory on a filesystem with room for the PNG sequences. The final command writes the named evidence in this review and its corresponding preview directory; the scripts do not save `.blend` files.

```bash
asset=assets/characters/angler-minnow-fishing
src="$asset/source"
out="$asset/review/rough-pull-v3/v3a-media"
d=$(mktemp -d "$HOME/pull-v3a-media.XXXXXXXX")
old="$src/rough-pull-v2/angler-minnow-rough-pull-v2.blend"
new="$src/rough-pull-v3/angler-minnow-rough-pull-v3a.blend"
for v in old new; do
  b="${!v}"
  blender -b --factory-startup --disable-autoexec "$b" -t 3 --python-exit-code 1 \
    --python "$src/rough-pull-wrap-study/render_wrap.py" -- "$d" "$v"
  blender -b --factory-startup --disable-autoexec "$b" -t 3 --python-exit-code 1 \
    --python "$out/render_close.py" -- "$d" "$v"
done
PYTHONDONTWRITEBYTECODE=1 python3 "$out/pack_media.py" "$d"
```

This run reused the frozen v2 renders for the unchanged cameras from `/tmp/opencode/minnow-wrap.UVtDkPim/render/old` (read-only); the palmar angle was freshly rendered for both versions.
