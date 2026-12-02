# Pull v3d — fabric decision playback

**Current Pull checkpoint:** The user approved the pressure study (right side of the matched playback) for rough motion with the known sleeve–hood overlap documented. This supersedes earlier pending-decision language, not the failed loaded-clearance result. See the [known-flaws register and exact approved source](../KNOWN-FLAWS.md). No styling or runtime export signoff.

Render evidence for the rough-motion decision; not a clearance pass. **Wrist
base** is left in both clips and above **Pressure study** on the still sheet.
Both clips play the original scene frames f245–303 inclusive at 1×, 24 fps (59
decoded frames, 2.458333333 s). No holds, interpolated frames, or speed changes
were added.

| Evidence | What to look at |
|---|---|
| [Matched V3 Gameplay](../../../preview/rough-pull-v3d/fabric-decision/pull-v3d-fabric-matched-gameplay.mp4) | Uncropped saved gameplay camera. Judge the seam in motion at the intended scale. |
| [Matched front shoulder detail](../../../preview/rough-pull-v3d/fabric-decision/pull-v3d-fabric-matched-front-shoulder.mp4) | Same front angle as V3 Front, widened and recentered to keep the cheek, rolled hood, sleeves, hands and reel in frame. |
| [Front phase sheet](matched-front-shoulder-phases.png) | f250 and f294 splices; f259, f270 and f287 under load; f289 release. |
| [Playback manifest](../../../preview/rough-pull-v3d/fabric-decision/playback.json) | Pinned source and media hashes, actual camera transforms and dimensions, front framing bounds, and decode results. |

Both sides use the same neutral Workbench settings. Only the ground-registration
plane was omitted; no character mesh, clothing or equipment was hidden for
either view. Normal scene occlusion remains.

Watch the contact between the upper sleeve and the rolled hood, just below the
raised forearm on screen right, during the hold and again around f288–289.
The known seam remains visible. The [pressure study measurements](../../rough-pull-sleeve-pressure/README.md)
report a shorter average exposed arc in V3 Gameplay during the hold, but a
slightly higher peak on release. For the sampled release peak at f288.65625,
see the earlier [front](../../rough-pull-sleeve-pressure/extrema-matched-front.png)
and [gameplay](../../rough-pull-sleeve-pressure/extrema-matched-v3-gameplay.png)
stills; that subframe is not a separate sample in the 24 fps clips.

## Reproduce

From the repository root, with Blender 4.5.16 LTS (`3f6797307da5`), Python
3.11+ with Pillow and DejaVu Sans, and GStreamer with PNG and H.264
encode/decode support. The packer reuses the v3c media encoder and decoder check.
Neither pinned `.blend` is saved or modified. Use a scratch location with at
least 300 MB available to your user; if `/tmp/opencode` is quota-limited, use
`mktemp -d "$HOME/.cache/pull-fabric-decision.XXXXXXXX"` instead.

```sh
r=assets/characters/angler-minnow-fishing/review/rough-pull-v3d/fabric-media
d=$(mktemp -d /tmp/opencode/pull-fabric-decision.XXXXXXXX)
TMPDIR="$d" PYTHONDONTWRITEBYTECODE=1 python3 "$r/fabric_media.py" "$d"
# Repack the same scratch frames without reopening Blender:
TMPDIR="$d" PYTHONDONTWRITEBYTECODE=1 python3 "$r/fabric_media.py" "$d" --pack-only
```
