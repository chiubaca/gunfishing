# Character demos

This directory contains standalone Three.js demos for Gunfishing characters.
Every demo must be a Vite HTML entry and use Three.js.

- [Angler V4 technique demo](angler-v4/technique-demo.html) — inspect the exported character and isolate its shading and equipment layers.

From the repository root, start Vite:

```bash
npm run dev -- --port 5173
```

Open <http://localhost:5173/demos/angler-v4/technique-demo.html>.

## Add a demo

Create an HTML file under `demos/<demo-name>/` and import `three` from its `<script type="module">` or linked JavaScript module. Use `new URL('./relative-asset-path', import.meta.url).href` for assets loaded by JavaScript so Vite includes them in the build. `vite.config.js` automatically registers every HTML file under `demos/`; no entry list edits are needed.

Run `npm run build` and then `npm run preview` to check the built demo at the same path on the preview server.
