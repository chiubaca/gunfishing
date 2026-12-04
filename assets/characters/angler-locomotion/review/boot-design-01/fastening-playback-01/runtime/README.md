# Riverside fastening gameplay replay

This is a capture harness for the existing Riverside Field Trial, **not a standalone viewer**. It builds a private scratch copy of the current Vite app, substitutes one hash-addressed locomotion GLB per page load, and adds a read-only observer after each existing render. It does not change the camera, controls, ambience, material conversion, running clock, or game logic. The live server, `dist/`, demo source and production GLBs are not touched.

## Control smoke and gated handoff

Run at the repository root with the installed Node dependencies, Chrome, GStreamer tools (`multifilesrc`, `jpegdec`, `videoconvert`, `vp8enc`, `webmmux`) and `ffprobe`:

```sh
R=assets/characters/angler-locomotion/review/boot-design-01/fastening-playback-01/runtime
node "$R/replay.mjs" --smoke
```

The smoke uses only the shipped boot-flex-02 and Minnow hashes. Both modes print their unique `/tmp/opencode/fastening-playback-*` directory before building. The server listens on a new OS-assigned loopback port in-process and only serves the scratch build and frozen byte buffers. It closes on exit; the URLs in the replay JSON are request audit data, not preview links.

**Do not run candidate capture** until the coordinator supplies both export hashes and the independent stress-check pass, including verification of export binding, default visibility, and the marked Run samples. A pass here means the candidate is verified for the diagnostic (i.e. carries the known fit defect); it is not a geometry acceptance. The coordinator's external JSON handoff should have this shape (no real values supplied here):

```json
{
  "hashes": {"bare": "<bare SHA-256>", "fitted": "<fitted SHA-256>"},
  "independentStress": "pass",
  "exportBindingMarkedSamplesAndVisibility": "pass",
  "checkFile": "<relative path from checks/ to the independent result>"
}
```

```sh
node "$R/replay.mjs" --capture /tmp/opencode/<coordinator-handoff>.json
node "$R/verify-media.mjs"
```

The expected inputs are `../exports/{bare,fitted}.glb` relative to the harness. The harness checks each against the handoff before serving, records the independent result file's hash, and hashes **Chrome's actual response bodies** (including Minnow) via CDP. It does not fetch a second copy as evidence. `CHROME`, `ANGLE` and `FFPROBE` override `/usr/bin/google-chrome`, `gl`, and `/opt/Radarr/ffprobe` respectively. Run both labels in the same capture and on the same backend; if a gate fails, keep the scratch trace and diagnose/re-run both, not just the leg with worse timing.

## Exact input and evidence

- Desktop 1440×900, DPR 1, native Riverside camera. Send trusted Chrome keyboard input: `R` before the timed zero; idle, D down at 0.5 s; Shift down at 1.5 s; Space tap at 3.0 s; D and Shift up at 4.1 s; stop through 5.1 s. No Cast, steering changes, or alternate schedule. Each deadline is absolute and the recorded DOM receipt timestamps, rather than requested timestamps, score the replay.
- The browser runs in real time. Compositor frames are placed on a 30 fps, 5.1 s wall-clock WebM timeline by holding the latest captured frame. No pose resampling, frame stepping, timeline dilation, zoom, or crop. `ffprobe` checks decoded count, duration and dimensions. The JPEG capture/WebM pass is lossy; check the per-stream cadence and the direct JPEG stills (before WebM compression) before making any small-pixel claim.
- Stable output after a completed capture: `runtime/gameplay/{bare,fitted}.webm`, `{bare,fitted}-{ready,run,sprint,stopped}.jpg` (named timeline marks), `replay.json` and `build.log`. The separate media check opens the direct files in Chrome's native media document at 1× and writes `playback.json`. A capture failure leaves completed files and the reason in the printed scratch directory; it does not publish an incomplete A/B.
- JSON includes DOM inputs and focus, GLB request URLs and hashes, runtime gait/position/phase/action weights and clip-local times, camera, visibility and material inventory, projected foot anchors, compositor/renderer cadence, and A/B timing/travel differences. Foot anchors are a framing proxy, not an occlusion or full boot-surface test. Check both clips visually for boots staying in frame and for any perceptible cuff flash or separation at 1×. Named replay marks are **not** the independent native Run stress frames; keep native stress evidence in `checks/`.
- Note browser-versus-Blender differences when reviewing: this is the normal gameplay view at a much smaller boot scale than the marked Blender outer views. Riverside converts the locomotion asset to unlit `MeshBasicMaterial`; renderer/background, normal/specular response, compression and camera can all limit fastening readability. Lack of obvious flash in the replay cannot overturn the known stress failure.
