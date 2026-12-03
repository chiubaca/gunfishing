# Character demos

This directory contains standalone Three.js demos for Gunfishing characters.
Every demo must be a Vite HTML entry and use Three.js.

- [Angler V4 technique demo](angler-v4/technique-demo.html) — inspect the exported character and isolate its shading and equipment layers.
- [Riverside fishing and movement game](angler-locomotion/movement-demo.html) — walk, run, and sprint along the bank, or fish at the landing with the approved equipped Minnow and its Cast, Pull, and Reel clips.

From the repository root, start Vite:

```bash
npm run dev -- --port 5173
```

Open <http://localhost:5173/> to choose a demo, or go straight to the [movement demo](http://localhost:5173/demos/angler-locomotion/movement-demo.html).

## Riverside fishing and movement

Start at the casting mark. Press **F** or tap **Cast** to send the float into the river. Wait until the float dips and **Bite!** appears, then press **F** or **Pull** to set the hook. When **Reel** appears, tap four times to bring the fish ashore. Land three fish to meet the goal; extra catches still count. A missed bite or escaped fish costs the attempt, not a previously landed catch.

**Esc / Cancel** abandons the current cast. **R / Reset** clears the score and returns to the landing. Walk away between attempts to explore; follow the casting mark to fish again. The game uses the equipped Minnow's embedded rod, and creates the flight, water impact, and outgoing line in the demo at the clip's 1.25-second release cue.

Tilt the touch joystick gently to walk and farther to blend into a run. On keyboard, move with WASD or the arrow keys and hold Shift to run. While moving, tap **Sprint** or press **Space** for a short burst, then wait for the cooldown. Press **R** or tap **Reset** to return to the start.

When exploring, the demo plays the in-place clips from the approved `angler-locomotion/export/boot-flex-02/angler-boot-flex-02.glb` and moves the character separately. The nominal travel speeds are 1.782 (Walk), 4.2 (Run), and 8.478 (Sprint) scene units per second, based on supporting-boot travel. At rest the demo still holds Walk frame 18; it does not use the authored Idle clip. Fishing still switches to the approved `angler-minnow-fishing/export/runtime-v2/angler-minnow-fishing.glb` and plants the Angler at the mark. Neither export is modified.

Historical Riverside replays pin the pre-promotion source as well as their GLBs. Use the [isolated replay launcher](../assets/characters/angler-locomotion/review/boot-flex-02/demo-integration/archived-replay.sh) from the repo root, passing the historical command (for example, `bash <path-to-launcher> node demos/angler-locomotion/review/rough-01/replay.mjs baseline` or the same command with `candidate`). It runs the frozen hooks against the verified old source in a scratch copy; any new output stays there, not in the accepted evidence directories.

## Add a demo

Create an HTML file under `demos/<demo-name>/` and import `three` from its `<script type="module">` or linked JavaScript module. Use `new URL('./relative-asset-path', import.meta.url).href` for assets loaded by JavaScript so Vite includes them in the build. `vite.config.js` automatically registers every HTML file under `demos/`; no entry list edits are needed.

Run `npm run build` and then `npm run preview` to check the built demo at the same path on the preview server.
