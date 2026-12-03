# Rough 02 · Riverside gameplay harness

**Prepared only.** No Rough 02 capture or control rerender. Use the
[checkpoint](../checkpoint.md), [boot diagnosis](../boot-diagnosis/README.md)
and [saved Rough 01 gameplay](../../rough-01/gameplay/README.md) for reference.

From the repository root:

```sh
H=demos/angler-locomotion/review/rough-02
node "$H/replay.mjs" --dry-run

# Only on separate capture assignment and with the coordinator's stable SHA:
node "$H/replay.mjs" --capture "$APPROVED_ROUGH02_GLB_SHA256"
```

Prerequisites: Node 22 on `PATH`, installed repo npm dependencies, Chrome
(`/usr/bin/google-chrome`, override with `CHROME`), GStreamer CLI and
`multifilesrc`, `jpegdec`, `videoconvert`, `vp8enc`, `webmmux`, `filesink`;
Python 3 with Pillow; FFmpeg and FFprobe (defaults under
`/usr/lib/jellyfin-ffmpeg`, override with `FFMPEG` and `FFPROBE` executable
paths); writable `/tmp/opencode` and this gameplay directory. Keep both saved
controls and the demo/runtime hashes intact. Dry mode never checks or opens
the candidate path, starts no server or browser, and writes no capture.

The only accepted capture input is
`assets/characters/angler-locomotion/review/rough-02/candidate/angler-locomotion-rough-02.glb`.
It needs the same three gait clips and a 3 s `Idle`. The runner checks the
supplied SHA against the file and the exact browser response. It adapts the
locked Rough 01 replay at runtime, using the same Puppeteer keyboard events,
camera, input schedule, fixed clock, separate Idle clock, and contact/release
probes. The movie is the same 1212 ticks at 60 Hz, downsampled to 606 frames at
30 fps (20.2 s), 1440×900 at DPR 1. The private runner uses a new ephemeral
loopback port and shuts down on exit; it does not use the shared viewer.

## Evidence on capture

- `capture/candidate.webm`, `candidate-run.json`, `candidate-samples.jsonl`,
  `candidate-metrics.json`, and `comparison.json`. Check browser logs,
  1212-tick parity (including keys, movement, camera, clip timing and fishing
  state), and both releases (+1.250 s at t1011/t1167 and identical tip).
- Use Rough 01 for preserved Walk/Run/Sprint loaded/settled gains and before/
  after pose reads. Use original accepted for transition ceilings on **all**
  eligible pairs and separately on common tick/side pairs; review missing
  or additional pairs explicitly. Check t583/t838 right sole individually,
  plus the left wrist world/root-local/projected change immediately before
  and after the t936 F event. A missing near-floor pair is not a pass.
- Native 1:1 crops use fixed boxes for all variants. Compare right sock/upper
  at **t314/316/318**, right trouser roll/collar at **t606/608/610**, Run stop
  **t836/838/840**, and Idle stance and left arm **t934/936/938**. Those are
  ±1 movie frame; t936 is before F and t938 is the next filmed Cast pose.
  Run start uses **t582/583/584**: the controls have exact t583 numeric
  samples but no image at this odd tick. Rough 02 gets an exact 60 Hz t583
  screenshot outside the movie; compare it with the same-even-tick control
  brackets, never with a falsely labeled t583 image. The crop index records
  what was available and whether it came from the movie or sidecar.
- Compare at 1× and review cloth visibility and clearance by eye. The
  gameplay crops are narrower evidence than the same-pose diagnostic angles:
  camera projection cannot establish that the surfaces no longer cross.
  Riverside keeps the wider, higher follow camera and unlit baked atlas;
  Blender's tighter studio reference and lower side diagnostic read
  occluded areas differently. Rough 02 differences have not been observed.

The `capture/` directory is only published after runtime parity, browser
log, media and crop checks. A pose exceeding a control ceiling is recorded in
the report, not hidden or treated as a capture failure. No build, browser
console check, screenshots or viewer changes are part of the dry assignment.
After assignment, run `npm run build` (use `-- --outDir` with an isolated
scratch directory if needed) and return the build log with the capture.
