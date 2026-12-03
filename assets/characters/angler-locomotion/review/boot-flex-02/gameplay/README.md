# Boot Flex 02 · capture adapter

From the repository root (Node 22+ on `PATH`, Chromium, GStreamer with WebM/VP8, Python/Pillow):

```sh
review=assets/characters/angler-locomotion/review/boot-flex-02/gameplay
node "$review/capture.mjs" --dry-b             # B only; publishes under /tmp/opencode
node "$review/capture.mjs" --sha256 "$GLB_SHA" # only after coordinator provides verified hash
bundle="$review/evidence-$GLB_SHA"
python3 "$review/filmstrip.py" "$bundle"
/usr/bin/python3 "$review/check-media.py" "$bundle" # GStreamer PyGObject
```

The second command publishes `evidence-$GLB_SHA/` only after the Riverside
and native capture checks pass. It will not overwrite a nonempty bundle.
It serves the bytes it hashed in private Chromium sessions. It does not
read the Boot Flex 02 GLB in dry mode. Do not substitute a locally discovered
hash for the coordinator lock.

## Evidence and limits

- **Riverside:** the viewer streams **the original Trial B WebM**, not a
  new B movie or any Rough 01 movie. The archived trace comes from Rough 01,
  but is byte-identical to the independently verified B trace. B is freshly
  sampled only for the raw matrix audit and matching marked stills. Candidate
  capture uses the hashed existing replay script/probes, actual trusted browser
  keydown/up events, the same 26 events at the same 60 Hz ticks, and the same
  follow camera, GLB scale and 1440×900 DPR 1 viewport. The gameplay movie uses
  the same 30 fps frame grid and VP8 encode settings as B. Extra stills at
  odd ticks do not change the movie grid.
- `validation.json` records demo source and atlas hashes, material/sampler equality, and parity of
  the same-tick world bone/root and camera matrices, rounded sole/contact
  records, schedule, Cast switching and +1.250 s release with locked tip.
  Only the old `near.boots` upper-nearness heuristic is allowed to change;
  its changed ticks are logged. Exact posed-surface, all-sole and triangle
  intersection checks belong to the geometry gate, not the browser probe.
- `riverside-run.png` marks B's same-tick sole lows at t316, t519, t606,
  t608 and t628; `riverside-sprint.png` shows t676/686 entry and t746/747/748/758
  expiry/recovery. Both use the same bounds/marks in the two raw-image columns
  and 1:1 source pixels. Marks identify projected contact landmarks, not defect
  locations; pink rings identify the cuff/roll interface at t316/t608. These
  are same-tick gameplay views, not exact native Sprint poses.
- `riverside-cast.png` presents both exact handoffs and release frames. The
  paired source captures at t938, t1011, t1094 and t1167 are checked byte for byte.
- **Native:** `native/{sprint,run}.webm` is one composited Three render per
  sample, both GLBs at the same unblended clip time, with no possibility of drift
  between columns. It holds native scale, the unchanged baked atlas with the
  exact Riverside unlit conversion, and a fixed full-body outer 3Q plus two
  same-scale heel close-ups (translation follows B's foot, no zoom/rotation).
  Playback at 48 samples/s means 1× in authored time, with a sample on every
  24 fps grid point and halfway between. f4 R and f10 L are exactly 0.125 and
  0.375 s; Run f3 R and f11 L are 2/24 and 10/24 s. The normal capture includes
  four complete cycles per clip. PNGs include exact 3Q, side and rear views,
  plus the half-frame neighbors in 3Q. Frame labels sit outside the render;
  playback controls sit outside the player.
- **Blender comparison:** the native diagnostic should track the same
  deformation and painted colour, but is not pixel-matched to Blender's
  renders. It uses WebGL antialiasing and independently specified
  orthographic viewpoints. Riverside instead uses its production perspective
  camera, terrain and ground shadow, where occlusion and distance can hide
  the Sprint heel issue.

## After the hash handoff

Run the locked command above and inspect the two native Sprint exact poses,
their half-frame neighbors and the whole 1× loop; compare Run at the same
scale. If opening the static evidence viewer, start an explicit allowlist
server with the same verified hash:

```sh
node "$review/serve.mjs" "$GLB_SHA" 5188
ip=$(tailscale ip -4)
curl --fail --silent --show-error --head "http://$ip:5188/boot-flex-02/"
curl --fail --silent --show-error --range 0-127 --dump-header - \
  "http://$ip:5188/boot-flex-02/b.webm" --output /dev/null
node "$review/check-viewer.mjs" "http://$ip:5188/boot-flex-02/" "$bundle"
```

Before sharing, verify the exact Tailscale URL in Chromium at 1440×900 and
390×844, save screenshots/console results, and check the synchronized Riverside
playback and exact native buttons (labels f4 and f10). Verify WebM frame counts,
range responses and the served B SHA. If Tailscale is unavailable, report it
instead of sharing a loopback URL. A private viewer can use `--private` as the
third server argument.
