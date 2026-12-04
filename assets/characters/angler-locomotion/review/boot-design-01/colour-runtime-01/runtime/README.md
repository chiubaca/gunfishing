# Isolated Riverside boot-colour preview

[Review results and matched evidence](gameplay/RESULTS.md). This is the stock Riverside movement demo, built in `/tmp/opencode`, with a fixed hash-addressed locomotion URL and a read-only capture observer. It is not a new viewer. There are no new camera, lighting, material, input, or clock controls. Production code, assets, `dist/` and existing listeners are not used for serving.

## Reproduce

From the repository root, with the project's Node dependencies installed, Chrome and (for capture) GStreamer plus `ffprobe`:

```sh
R=assets/characters/angler-locomotion/review/boot-design-01/colour-runtime-01/runtime
node "$R/replay.mjs" --prepare
# After independent approval only:
node "$R/replay.mjs" --capture /tmp/opencode/riverside-colour-handoff.json
node "$R/replay.mjs" --serve /tmp/opencode/riverside-colour-handoff.json
PREVIEW_ORIGIN="http://$(tailscale ip -4):18173" node "$R/verify-media.mjs"
```

`--prepare` runs a private fitted-only build/Chrome load probe and saves no gameplay media. Capture and serve require a coordinator handoff with `independentExport: "pass"`, `hashes: { fitted, coloured }`, `checkFile: "result.json"` (relative to `../checks/`), and `checkFileSha256`. The harness pins both GLBs and requires the independent report bytes/hashes and its `colourOnlyReplay` pass to match.

`--capture` runs only the coloured timed replay; it reuses the archived fitted clip and stills verbatim. It writes scratch first, then publishes one complete `gameplay/` directory without replacing existing evidence. Its `replay.json` includes event receipt times, active clip weights and clocks, deployment build hashes, and the archived control provenance. Native stress evidence remains under `../checks/`; the similarly named gameplay shots are near the marked Run times, not the native poses. `--serve` checks the existing captured scratch build before binding to the current Tailscale IPv4 (`PREVIEW_PORT` defaults to `18173`), checks both GLB response bodies again in Chrome, and serves only the Riverside page, its loaded build assets, the pinned candidate and review files. Keep the capture scratch build and the serving process for the temporary link to work. `verify-media.mjs` checks direct WebM playback, using the exact shared URLs when `PREVIEW_ORIGIN` is set; it does not build a player.

`CHROME`, `ANGLE` and `FFPROBE` override the default `/usr/bin/google-chrome`, `gl` and `/opt/Radarr/ffprobe` respectively, as in the prior harness.
